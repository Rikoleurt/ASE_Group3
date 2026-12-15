"""Edition releases, votes and the admin override (scholars' workbench, story E).

* An edition's owner (or someone it is shared with at manage) releases it: a snapshot that never
  changes. Releasing opens the edition to everyone for viewing, since releases are for voting.
* Each logged-in account backs at most one release per tablet, and may change or withdraw it.
  Accounts younger than a day may not vote, nor those an admin has removed voting rights from;
  the votes of the latter are kept but not counted while their rights are removed.
* The accepted edition of a tablet is the admin override's release if there is one, otherwise the
  most backed release, the earlier one on a tie. An override needs a reason, which everyone sees.
"""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Request, Response, status

from backend.app import corpus, edition_export, glyph_index
from backend.app.auth import Admin, AdminWrite, AuthenticatedWrite, CurrentUser, optional_user
from backend.app.data_controller.edition_data_controller import EditionDataController
from backend.app.model.analysis import ApiError
from backend.app.model.edition import (
    ClearOverride,
    OverrideRequest,
    Release,
    ReleaseCreate,
    ReleaseSummary,
    TabletEditions,
    VoteRequest,
    VotingRights,
    VotingRightsChange,
)
from backend.app.routes.box_set_routes import Controller
from backend.app.services import editions as editions_service

router = APIRouter(tags=["editions"])
Identifier = Annotated[int, Path(gt=0, le=2**64 - 1)]
Slug = Annotated[str, Path(pattern=r"^[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*$", max_length=64)]
ERRORS = {code: {"model": ApiError} for code in (401, 403, 404, 409, 422, 503)}


def get_edition_data_controller() -> EditionDataController:
    return EditionDataController()


Editions = Annotated[EditionDataController, Depends(get_edition_data_controller)]


@router.post(
    "/box-sets/{set_id}/releases",
    response_model=Release,
    status_code=status.HTTP_201_CREATED,
    responses=ERRORS,
)
def release_edition(
    set_id: Identifier,
    request: ReleaseCreate,
    user: AuthenticatedWrite,
    controller: Controller,
    editions: Editions,
) -> Release:
    """Release your edition as it is now: a numbered snapshot others can vote on and cite. Needs the
    owner or manage level; only editions (merged copies) can be released."""
    return editions_service.release(controller, editions, set_id, user, request.notes)


@router.get("/box-sets/{set_id}/releases", response_model=list[ReleaseSummary], responses=ERRORS)
def edition_releases(
    set_id: Identifier, user: CurrentUser, controller: Controller, editions: Editions
) -> list[ReleaseSummary]:
    """The releases of an edition you can see, newest first."""
    return editions_service.releases_of(controller, editions, set_id, user)


@router.get("/editions/{release_id}", response_model=Release, responses=ERRORS)
def get_release(
    release_id: Identifier, request: Request, editions: Editions, controller: Controller
) -> Release:
    """A release, with its reading and how to cite it: the permalink. Anyone may see the releases of
    an edition open to everyone; otherwise only those who can open the edition."""
    return editions_service.visible_release(
        editions, controller, release_id, lambda: optional_user(request)
    )


EXPORTS = {
    "svg": "image/svg+xml",
    "png": "image/png",
    "csv": "text/csv; charset=utf-8",
    "json": "application/json",
    "xml": "application/tei+xml",
}


@router.get(
    "/editions/{release_id}/export.{fmt}",
    response_class=Response,
    responses={**ERRORS, 200: {"content": {media: {} for media in EXPORTS.values()}}},
)
def export_release(
    release_id: Identifier,
    fmt: Literal["svg", "png", "csv", "json", "xml"],
    request: Request,
    editions: Editions,
    controller: Controller,
) -> Response:
    """The release as a file: SVG (the drawing embedded), PNG, CSV or JSON (a row per box, with its
    marks and source) or TEI-EpiDoc XML. Each carries the citation and the corpus licence."""
    release = editions_service.visible_release(
        editions, controller, release_id, lambda: optional_user(request)
    )
    path = glyph_index.tracing_path(release.tablet) if fmt in ("svg", "png") else None
    if fmt == "png" and path is None:
        raise HTTPException(
            404, f"This tablet's drawing is not on this server. {corpus.DOWNLOAD_HINT}"
        )
    body = {
        "svg": lambda: edition_export.to_svg(release, path),
        "png": lambda: edition_export.to_png(release, path),
        "csv": lambda: edition_export.to_csv(release),
        "json": lambda: edition_export.to_json(release),
        "xml": lambda: edition_export.to_tei(release),
    }[fmt]()
    name = f"{release.tablet}-edition-{release.edition_id}-release-{release.number}.{'tei.xml' if fmt == 'xml' else fmt}"
    return Response(
        body,
        media_type=EXPORTS[fmt],
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


@router.get("/tablets/{slug}/editions", response_model=TabletEditions, responses=ERRORS)
def tablet_editions(slug: Slug, request: Request, editions: Editions) -> TabletEditions:
    """The released editions of a tablet open to everyone, with their votes, the accepted one, any
    admin override and its reason, and whether you may vote."""
    return editions_service.tablet_editions(slug, editions, optional_user(request))


@router.put("/tablets/{slug}/vote", response_model=TabletEditions, responses=ERRORS)
def vote(
    slug: Slug, request: VoteRequest, user: AuthenticatedWrite, editions: Editions
) -> TabletEditions:
    """Back a release of this tablet (replacing your earlier choice for it)."""
    return editions_service.vote(slug, editions, user, request.release_id)


@router.delete("/tablets/{slug}/vote", response_model=TabletEditions, responses=ERRORS)
def withdraw_vote(slug: Slug, user: AuthenticatedWrite, editions: Editions) -> TabletEditions:
    return editions_service.withdraw_vote(slug, editions, user)


@router.put("/tablets/{slug}/edition-override", response_model=TabletEditions, responses=ERRORS)
def override(
    slug: Slug, request: OverrideRequest, admin: AdminWrite, editions: Editions
) -> TabletEditions:
    """Choose the tablet's accepted edition over the vote (admins). The reason (at least 15
    characters) is shown to everyone with the admin's name; the votes stay visible."""
    return editions_service.override(slug, editions, admin, request.release_id, request.comment)


@router.post(
    "/tablets/{slug}/edition-override/clear", response_model=TabletEditions, responses=ERRORS
)
def clear_override(
    slug: Slug, request: ClearOverride, admin: AdminWrite, editions: Editions
) -> TabletEditions:
    """Return the choice to the vote (admins), with a reason kept on record."""
    return editions_service.clear_override(slug, editions, admin, request.comment)


@router.get("/admin/users/{user_id}/voting", response_model=VotingRights, responses=ERRORS)
def voting_rights(user_id: Identifier, admin: Admin, editions: Editions) -> VotingRights:
    return editions_service.voting_rights(editions, user_id)


@router.put("/admin/users/{user_id}/voting", response_model=VotingRights, responses=ERRORS)
def set_voting_rights(
    user_id: Identifier, request: VotingRightsChange, admin: AdminWrite, editions: Editions
) -> VotingRights:
    """Remove or restore an account's voting rights (admins), with a reason of at least 15
    characters that the account is shown. Its votes are kept but not counted while removed.
    Admins cannot change their own."""
    return editions_service.set_voting_rights(
        editions, admin, user_id, request.can_vote, request.reason
    )
