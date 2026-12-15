import time
import json
from datetime import datetime, timezone
from io import BytesIO

import numpy as np
from PIL import Image, UnidentifiedImageError

from backend.app import tablet_demo
from backend.app.data_controller.data_controller import DataController
from backend.app.image_storage import store_image, remove_image
from backend.app.model.analysis import (AnalysisResult, AnalysisMetadata, AnalysisHistoryDetail)
from backend.app.model.analysis import AnalysisComment
from backend.app.reading_pipeline.signs import read_signs, sign_from_prediction


class ImageTooLargeError(ValueError):
    """The image declares more pixels than it is safe to decode."""


class AnalysisDataController(DataController):
    def save_analysis(self, user_id: int, filename: str, format: str, size_bytes: int,
                      result: AnalysisResult, *, image_bytes: bytes | None = None) -> AnalysisMetadata:
        """Save the snapshot and private image reference in one SQL transaction."""
        created_at = datetime.now(timezone.utc)
        snapshot = result.model_dump(mode="json", exclude={"signs": {"__all__": {"crop"}}})
        key = store_image(image_bytes, format) if image_bytes is not None else None
        try:
            with self.connection() as connection:
                cursor = connection.cursor()
                try:
                    cursor.execute(
                        "INSERT INTO analysis (user_id, created_at, filename, format, size_bytes, result_json) "
                        "VALUES (%s, %s, %s, %s, %s, %s)",
                        (user_id, created_at.replace(tzinfo=None), filename, format, size_bytes, json.dumps(snapshot)),
                    )
                    analysis_id = cursor.lastrowid
                    if key:
                        cursor.execute("INSERT INTO analysis_image (analysis_id, storage_key) VALUES (%s, %s)",
                                       (analysis_id, key))
                finally:
                    cursor.close()
        except Exception:
            if key:
                remove_image(key)
            raise
        return AnalysisMetadata(id=analysis_id, created_at=created_at, filename=filename,
                                format=format, size_bytes=size_bytes)

    def list_analyses(self, user_id: int, limit: int,
                      before: tuple[datetime, int] | None = None) -> list[AnalysisMetadata]:
        """Read one extra row to determine whether another page exists."""
        clause = ""
        params = [user_id]
        if before:
            clause = " AND (created_at < %s OR (created_at = %s AND id < %s))"
            params.extend([before[0], before[0], before[1]])
        params.append(limit + 1)
        with self.connection() as connection:
            cursor = connection.cursor(dictionary=True)
            try:
                cursor.execute(
                    "SELECT id, created_at, filename, format, size_bytes, result_schema_version "
                    "FROM analysis WHERE user_id = %s" + clause +
                    " ORDER BY created_at DESC, id DESC LIMIT %s", tuple(params),
                )
                rows = cursor.fetchall()
            finally:
                cursor.close()
        return [AnalysisMetadata(**{**row, "created_at": row["created_at"].replace(tzinfo=timezone.utc)}) for row in rows]

    def get_analysis(self, user_id: int, analysis_id: int) -> AnalysisHistoryDetail | None:
        """A foreign record is indistinguishable from a missing record."""
        with self.connection() as connection:
            cursor = connection.cursor(dictionary=True)
            try:
                cursor.execute(
                    "SELECT id, created_at, filename, format, size_bytes, result_schema_version, result_json "
                    "FROM analysis WHERE user_id = %s AND id = %s", (user_id, analysis_id),
                )
                row = cursor.fetchone()
                if row is not None:
                    cursor.execute("SELECT i.storage_key, d.id AS discussion_id FROM analysis a "
                                   "LEFT JOIN analysis_image i ON i.analysis_id = a.id "
                                   "LEFT JOIN community_discussion d ON d.analysis_id = a.id AND d.sign_id IS NULL WHERE a.id = %s",
                                   (analysis_id,))
                    shared = cursor.fetchone()
                    row["image_url"] = f"/api/analysis/{analysis_id}/image" if shared["storage_key"] else None
                    row["discussion_id"] = shared["discussion_id"]
            finally:
                cursor.close()
        if row is None:
            return None
        result = json.loads(row.pop("result_json"))
        return AnalysisHistoryDetail(**{**row, "created_at": row["created_at"].replace(tzinfo=timezone.utc)}, result=result)

    def get_image(self, user_id: int, analysis_id: int) -> tuple[str, str] | None:
        with self.connection() as connection:
            cursor = connection.cursor()
            try:
                cursor.execute("SELECT i.storage_key, a.format FROM analysis a "
                               "JOIN analysis_image i ON i.analysis_id = a.id WHERE a.id = %s AND a.user_id = %s",
                               (analysis_id, user_id))
                return cursor.fetchone()
            finally:
                cursor.close()

    def analyze(self, image_bytes: bytes, filename: str | None = None) -> AnalysisResult | None:
        """Read the signs on an uploaded image; None if it is not an image.

        Raises ImageTooLargeError when the image declares more than
        Image.MAX_IMAGE_PIXELS pixels, and FileNotFoundError or RuntimeError
        when no model can run.
        """
        try:
            image = Image.open(BytesIO(image_bytes))
            # Pillow only warns between 1x and 2x MAX_IMAGE_PIXELS, so check before decoding.
            if image.width * image.height > Image.MAX_IMAGE_PIXELS:
                raise ImageTooLargeError
            image.load()
            image = image.convert("RGB")
        except Image.DecompressionBombError as error:
            raise ImageTooLargeError from error
        except (UnidentifiedImageError, OSError):
            return None

        started = time.perf_counter()
        bgr = np.ascontiguousarray(np.asarray(image)[:, :, ::-1])  # the reader expects OpenCV's BGR
        read = tablet_demo.predictions_for(tablet_demo.read_image(bgr))
        classifier = tablet_demo.active_classifier()
        catalogue = tablet_demo.sign_catalogue(classifier) if classifier else {}
        signs = [sign_from_prediction(prediction, catalogue) for prediction in read["predictions"]]
        trained = read["trained"]
        return AnalysisResult(
            **read_signs(signs, trained),
            confidence=round(sum(sign.confidence for sign in signs) / len(signs)) if signs else 0,
            time_taken=round(time.perf_counter() - started, 2),
            width=read["width"],
            height=read["height"],
            trained=trained,
            model_version=tablet_demo.model_version(),
        )


    def _owns_analysis(self, cursor, user_id: int, analysis_id: int) -> bool:
        cursor.execute("SELECT 1 FROM analysis WHERE id = %s AND user_id = %s", (analysis_id, user_id))
        return cursor.fetchone() is not None

    def list_comments(self, user_id: int, analysis_id: int) -> list[AnalysisComment] | None:
        with self.connection() as connection:
            cursor = connection.cursor(dictionary=True)
            try:
                if not self._owns_analysis(cursor, user_id, analysis_id):
                    return None
                cursor.execute(
                    "SELECT id, analysis_id, author_id, created_at, body FROM analysis_comment "
                    "WHERE analysis_id = %s ORDER BY created_at, id LIMIT 500", (analysis_id,),
                )
                rows = cursor.fetchall()
            finally:
                cursor.close()
        return [AnalysisComment(**{**r, "created_at": r["created_at"].replace(tzinfo=timezone.utc)}) for r in rows]

    def add_comment(self, user_id: int, analysis_id: int, body: str) -> AnalysisComment | None:
        created_at = datetime.now(timezone.utc).replace(tzinfo=None)
        with self.connection() as connection:
            cursor = connection.cursor(dictionary=True)
            try:
                if not self._owns_analysis(cursor, user_id, analysis_id):
                    return None
                cursor.execute(
                    "INSERT INTO analysis_comment (analysis_id, author_id, created_at, body) VALUES (%s, %s, %s, %s)",
                    (analysis_id, user_id, created_at, body),
                )
                comment_id = cursor.lastrowid
                connection.commit()
            finally:
                cursor.close()
        return AnalysisComment(id=comment_id, analysis_id=analysis_id, author_id=user_id,
                            created_at=created_at.replace(tzinfo=timezone.utc), body=body)

    def delete_comment(self, user_id: int, comment_id: int) -> bool:
        with self.connection() as connection:
            cursor = connection.cursor()
            try:
                cursor.execute("DELETE FROM analysis_comment WHERE id = %s AND author_id = %s", (comment_id, user_id))
                deleted = cursor.rowcount > 0
                connection.commit()
            finally:
                cursor.close()
        return deleted
