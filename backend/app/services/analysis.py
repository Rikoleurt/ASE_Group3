"""Reading an uploaded image with the sign reader (#56, #82): decode it, run the detector and the
classifier, and read the signs in order. Nothing here touches the database; saving the result is
AnalysisDataController.save_analysis."""

import time
from io import BytesIO

import numpy as np
from PIL import Image, UnidentifiedImageError

from backend.app import tablet_demo
from backend.app.model.analysis import AnalysisResult
from backend.app.reading_pipeline.signs import read_signs, sign_from_prediction


class ImageTooLargeError(ValueError):
    """The image declares more pixels than it is safe to decode."""


def analyze(image_bytes: bytes, filename: str | None = None) -> AnalysisResult | None:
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
