"""Work queues that need the editions (scholars' workbench, story J); see work_queues.py."""

from backend.app import corpus, glyph_index, work_queues
from backend.app.data_controller.edition_data_controller import EditionDataController
from backend.app.services.editions import tablet_editions


def edition_disagreements(
    editions: EditionDataController, index: glyph_index.GlyphIndex
) -> list[dict]:
    """For each corpus tablet with an accepted edition and a scholars' transcription, how their
    boxes compare (work_queues.compare), with the release and edition compared."""
    rows = []
    for slug in editions.released_tablets():
        accepted = tablet_editions(slug, editions, None).accepted_release_id
        row = editions.release(accepted) if accepted else None
        if row is None or slug not in index.slugs:
            continue
        scholars = [
            {"id": sign.id, "box": sign.box.model_dump(), "sign": sign.sign}
            for sign in corpus.scholar_signs(index, slug)
        ]
        if not scholars:
            continue
        rows.append(
            {
                "slug": slug,
                "tablet": index.slugs[slug],
                "release_id": row["id"],
                "edition_id": row["set_id"],
                **work_queues.compare(scholars, row["boxes"], "scholar", "edition"),
            }
        )
    return rows
