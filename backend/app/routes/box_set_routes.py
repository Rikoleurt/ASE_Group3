"""Corrected copies of a tablet's boxes (#83): make one, edit it, see and undo its changes.

Who may do what is decided by backend/app/sharing.py (#84). Someone who may not see a copy
gets 404, as if it did not exist; someone who may see it but not do this gets 403.
"""

from datetime import timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response, status
from fastapi.responses import FileResponse, JSONResponse

from backend.app import corpus, glyph_index
from backend.app.routes.community_routes import tablet_response
from backend.app.auth import AuthenticatedWrite, CurrentUser
from backend.app.box_edits import EditError
from backend.app.data_controller.box_edit_data_controller import BoxEditDataController
from backend.app.data_controller.box_set_data_controller import (
    BoxSetDataController,
    MissingChange,
    NotEditable,
    StaleVersion,
)
from backend.app.data_controller.correction_data_controller import catalogue_sign
from backend.app.model.analysis import ApiError
from backend.app.model.box_set import (
    Author,
    BoxChange,
    BoxChangePage,
    BoxSet,
    BoxSetConflict,
    BoxSetCreate,
    BoxSetEdit,
    BoxState,
    Revert,
)
from backend.app.model.user import UserPublic
from backend.app.services.box_sets import access, build, current_copy

router = APIRouter(tags=["box sets"])
Identifier = Annotated[int, Path(gt=0, le=2**64 - 1)]
ERRORS = {code: {"model": ApiError} for code in (401, 403, 404, 503)}


def get_box_set_data_controller() -> BoxSetDataController:
    return BoxSetDataController()


Controller = Annotated[BoxSetDataController, Depends(get_box_set_data_controller)]


def get_box_edit_data_controller() -> BoxEditDataController:
    return BoxEditDataController()


Edits = Annotated[BoxEditDataController, Depends(get_box_edit_data_controller)]


def _conflict(controller: BoxSetDataController, set_id: int, level: str) -> JSONResponse:
    current = current_copy(controller, set_id, level)
    body = BoxSetConflict(
        detail="Someone else changed this copy since you opened it. Reload to see their changes.",
        current=current,
    )
    return JSONResponse(status_code=409, content=body.model_dump(mode="json"))


@router.post(
    "/box-sets",
    response_model=BoxSet,
    status_code=status.HTTP_201_CREATED,
    responses={
        200: {"model": BoxSet, "description": "The copy already existed"},
        422: {"model": ApiError},
        **ERRORS,
    },
)
def create_box_set(
    request: BoxSetCreate, user: AuthenticatedWrite, controller: Controller, response: Response
) -> BoxSet:
    """Open your corrected copy of one of your analyses or of a corpus tablet, making it the first time:
    an analysis from the model's boxes, a tablet from the model's or the scholars' (`start`).
    A tablet may have several copies: `new` makes another (with an optional `title`) instead of
    opening your most recently changed one."""
    if request.tablet is not None:
        set_id, created = _tablet_copy(request, user, controller)
        if not created:
            response.status_code = status.HTTP_200_OK
        return current_copy(controller, set_id)
    try:
        made = controller.create_from_analysis(user.id, request.analysis_id)
    except NotEditable as error:
        raise HTTPException(422, str(error)) from error
    if made is None:
        raise HTTPException(404, "Analysis not found.")
    set_id, created = made
    if not created:
        response.status_code = status.HTTP_200_OK
    return current_copy(controller, set_id)


def _tablet_copy(
    request: BoxSetCreate, user: UserPublic, controller: BoxSetDataController
) -> tuple[int, bool]:
    slug = request.tablet
    try:
        existing = None if request.new else controller.find_for_tablet(user.id, slug)
        if existing is not None:
            return existing, False
        index = glyph_index.get_index()
        path = glyph_index.tracing_path(slug) if slug in index.slugs else None
        if path is None:
            raise HTTPException(404, "Tablet not found.")
        signs = (
            corpus.scholar_signs(index, slug)
            if request.start == "scholar"
            else corpus.model_signs(slug, path)
        )
        width, height = corpus.image_size(path)
        return controller.create_from_tablet(
            user.id,
            slug,
            request.start,
            [sign.model_dump(mode="json") for sign in signs],
            width,
            height,
            new=request.new,
            title=request.title,
        )
    except glyph_index.CorpusMissing as error:
        raise HTTPException(503, str(error)) from error
    except (corpus.ReaderMissing, corpus.ReaderBusy) as error:
        raise HTTPException(503, str(error)) from error
    except (FileNotFoundError, RuntimeError) as error:
        raise HTTPException(503, "The sign reader is unavailable.") from error


@router.get("/tablets/{slug}/box-set", response_model=BoxSet, responses=ERRORS)
def tablet_box_set(
    slug: Annotated[str, Path(pattern=r"^[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*$", max_length=64)],
    user: CurrentUser,
    controller: Controller,
) -> BoxSet:
    """Your most recently changed copy of a corpus tablet, if you made one (404 otherwise).
    GET /tablets/{slug}/versions lists all of them."""
    set_id = controller.find_for_tablet(user.id, slug)
    if set_id is None:
        raise HTTPException(404, "Corrected copy not found.")
    return build(access(controller, set_id, user))


@router.get("/analysis/{analysis_id}/box-set", response_model=BoxSet, responses=ERRORS)
def analysis_box_set(analysis_id: Identifier, user: CurrentUser, controller: Controller) -> BoxSet:
    """Your corrected copy of an analysis, if you made one (404 otherwise)."""
    set_id = controller.find_for_analysis(user.id, analysis_id)
    if set_id is None:
        raise HTTPException(404, "Corrected copy not found.")
    return build(access(controller, set_id, user))


@router.get("/box-sets/{set_id}", response_model=BoxSet, responses=ERRORS)
def get_box_set(set_id: Identifier, user: CurrentUser, controller: Controller) -> BoxSet:
    return build(access(controller, set_id, user))


@router.patch(
    "/box-sets/{set_id}",
    response_model=BoxSet,
    responses={409: {"model": BoxSetConflict}, 422: {"model": ApiError}, **ERRORS},
)
def edit_box_set(
    set_id: Identifier,
    edit: BoxSetEdit,
    user: AuthenticatedWrite,
    controller: Controller,
    edits: Edits,
):
    """Apply one save: add, move, resize, relabel and delete boxes. All or nothing."""
    level = access(controller, set_id, user, "edit")["permission"]
    try:
        edits.apply(set_id, user.id, edit.version, edit.changes, catalogue_sign)
    except StaleVersion:
        return _conflict(controller, set_id, level)
    except EditError as error:
        raise HTTPException(422, str(error)) from error
    return current_copy(controller, set_id, level)


@router.delete("/box-sets/{set_id}", status_code=status.HTTP_204_NO_CONTENT, responses=ERRORS)
def delete_box_set(
    set_id: Identifier, user: AuthenticatedWrite, controller: Controller
) -> Response:
    """Throw the copy away, with its history and shares. The analysis itself stays."""
    access(controller, set_id, user, "owner")
    controller.delete(set_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/box-sets/{set_id}/changes", response_model=BoxChangePage, responses=ERRORS)
def box_set_changes(
    set_id: Identifier,
    user: CurrentUser,
    controller: Controller,
    edits: Edits,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    before: Annotated[int | None, Query(gt=0, le=2**64 - 1)] = None,
) -> BoxChangePage:
    """Every change to the copy, newest first."""
    access(controller, set_id, user)
    rows = edits.changes(set_id, limit, before)
    items = [
        BoxChange(
            id=row["id"],
            author=Author(id=row["author_id"], username=row["username"]),
            created_at=row["created_at"].replace(tzinfo=timezone.utc),
            version=row["version"],
            action=row["action"],
            box_id=row["box_id"],
            before=BoxState(**row["before_state"]) if row["before_state"] else None,
            after=BoxState(**row["after_state"]),
            reverts=row["reverts_id"],
            reverted_by=row["reverted_by_id"],
        )
        for row in rows[:limit]
    ]
    return BoxChangePage(items=items, next_before=items[-1].id if len(rows) > limit else None)


@router.post(
    "/box-sets/{set_id}/changes/{change_id}/revert",
    response_model=BoxSet,
    responses={409: {"model": BoxSetConflict}, 422: {"model": ApiError}, **ERRORS},
)
def revert_change(
    set_id: Identifier,
    change_id: Identifier,
    request: Revert,
    user: AuthenticatedWrite,
    controller: Controller,
    edits: Edits,
):
    """Undo one change. Refused if the box was changed again since, or the change was already undone."""
    level = access(controller, set_id, user, "edit")["permission"]
    try:
        edits.revert(set_id, user.id, change_id, request.version, catalogue_sign)
    except StaleVersion:
        return _conflict(controller, set_id, level)
    except MissingChange as error:
        raise HTTPException(404, "Change not found.") from error
    except EditError as error:
        raise HTTPException(422, str(error)) from error
    return current_copy(controller, set_id, level)


@router.get(
    "/box-sets/{set_id}/image",
    response_class=FileResponse,
    responses={
        200: {"content": {"image/png": {}, "image/jpeg": {}}, "description": "The tablet image"},
        **ERRORS,
    },
)
def box_set_image(set_id: Identifier, user: CurrentUser, controller: Controller) -> FileResponse:
    """The image the copy's boxes are drawn on."""
    record = access(controller, set_id, user)
    if record["tablet_slug"] is not None:
        # A corpus tablet's published tracing.
        try:
            path = glyph_index.tracing_path(record["tablet_slug"])
        except glyph_index.CorpusMissing as error:
            raise HTTPException(503, str(error)) from error
        if path is None:
            raise HTTPException(404, "Image not found.")
        return FileResponse(path, media_type="image/png", headers={"Cache-Control": "no-store"})
    stored = controller.image(set_id)
    # #93's image storage: the kept upload, never cached, served as the type it was checked to be.
    return tablet_response(stored)
