"""The versions of a corpus tablet, comparing them and merging them (scholars' workbench, stories
C and D). The work is in services/versions.py; these routes read the request and the user."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query, Request, Response, status

from backend.app.auth import COOKIE_NAME, AuthenticatedWrite, CurrentUser, current_user
from backend.app.model.analysis import ApiError
from backend.app.model.box_set import BoxSet
from backend.app.model.user import UserPublic
from backend.app.model.versions import MergeRequest, TabletComparison, TabletVersions
from backend.app.routes.box_set_routes import Controller
from backend.app.services import versions
from backend.app.services.box_sets import current_copy
from backend.app.services.versions import MAX_COMPARE

router = APIRouter(tags=["tablet versions"])
Slug = Annotated[str, Path(pattern=r"^[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*$", max_length=64)]
ERRORS = {code: {"model": ApiError} for code in (401, 404, 422, 503)}


def _optional_user(request: Request) -> UserPublic | None:
    try:
        return current_user(Response(), request.cookies.get(COOKIE_NAME))
    except HTTPException:
        return None


@router.get("/tablets/{slug}/versions", response_model=TabletVersions, responses=ERRORS)
def tablet_versions(slug: Slug, request: Request, controller: Controller) -> TabletVersions:
    """The versions of a tablet you can see: the scholars' boxes, the model's (with a login), and
    the corrected copies you can open, your own first. Logged out, only the first two."""
    return versions.list_versions(controller, slug, _optional_user(request))


@router.get("/tablets/{slug}/compare", response_model=TabletComparison, responses=ERRORS)
def compare_versions(
    slug: Slug,
    user: CurrentUser,
    controller: Controller,
    v: Annotated[
        list[str],
        Query(
            min_length=2, max_length=MAX_COMPARE, description="Version keys from /versions, 2 to 6"
        ),
    ],
) -> TabletComparison:
    """Two to six versions of a tablet side by side: their boxes matched by overlap into places,
    each place marked as agreeing, differing in sign, or missing from some versions, in reading
    order; and how often each pair of versions agrees. Needs a login (the model's boxes run the reader)."""
    return versions.compare(controller, slug, v, user)


@router.post(
    "/box-sets/merge",
    response_model=BoxSet,
    status_code=status.HTTP_201_CREATED,
    responses={**ERRORS, 403: {"model": ApiError}, 409: {"model": ApiError}},
)
def merge_versions(
    request: MergeRequest, user: AuthenticatedWrite, controller: Controller
) -> BoxSet:
    """Merge versions of a tablet into a new edition of your own (workbench, story D).

    The places are worked out again here, from the versions as they are now, exactly as
    GET /compare does for the same sources in the same order; `picks` chooses, place by place,
    whose box to keep (or none). A copy that changed since the merge page loaded it (its
    `version` differs) is refused with 409, as is a different number of places. Each box keeps
    where it came from and its author, who is credited on the edition.
    """
    set_id = versions.merge(controller, request, user)
    return current_copy(controller, set_id)
