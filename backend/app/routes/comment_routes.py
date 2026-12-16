"""Comments on a corrected copy (#86): a thread on each box, and one on the whole copy.

Anyone who can see the copy reads them; Comment access or higher writes them. An author can
delete their own comment, and the owner and managers can delete any (to moderate).
"""

from datetime import timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response, status
from pydantic import BaseModel, Field, field_validator

from backend.app.auth import AuthenticatedWrite, CurrentUser
from backend.app.data_controller.box_comment_data_controller import BoxCommentDataController
from backend.app.model.analysis import ApiError
from backend.app.model.box_set import Author
from backend.app.notifications import copy_name, notify, quote
from backend.app.rate_limit import COMMENTS
from backend.app.routes.box_set_routes import Controller
from backend.app.services.box_sets import access
from backend.app.sharing import allows

router = APIRouter(tags=["box set comments"])
Identifier = Annotated[int, Path(gt=0, le=2**64 - 1)]
ERRORS = {code: {"model": ApiError} for code in (401, 403, 404, 503)}


def get_box_comment_data_controller() -> BoxCommentDataController:
    return BoxCommentDataController()


Comments = Annotated[BoxCommentDataController, Depends(get_box_comment_data_controller)]


class CommentCreate(BaseModel):
    box_id: int | None = Field(default=None, gt=0, le=2**64 - 1)  # None: about the whole copy
    body: str = Field(max_length=4000)

    @field_validator("body")
    @classmethod
    def plain_text(cls, value: str) -> str:
        value = value.strip()
        if not 1 <= len(value) <= 2000:
            raise ValueError("A comment is 1 to 2000 characters.")
        return value


class Comment(BaseModel):
    id: int
    box_id: int | None
    author: Author
    body: str
    created_at: str
    can_delete: bool  # yours, or you own or manage the copy


class CommentList(BaseModel):
    items: list[Comment]  # oldest first


def _comment(row: dict, user_id: int, moderator: bool) -> Comment:
    return Comment(
        id=row["id"],
        box_id=row["box_id"],
        author=Author(id=row["author_id"], username=row["username"]),
        body=row["body"],
        created_at=row["created_at"]
        .replace(tzinfo=timezone.utc)
        .isoformat()
        .replace("+00:00", "Z"),
        can_delete=moderator or row["author_id"] == user_id,
    )


@router.get("/box-sets/{set_id}/comments", response_model=CommentList, responses=ERRORS)
def list_comments(
    set_id: Identifier,
    user: CurrentUser,
    controller: Controller,
    comments: Comments,
    box_id: Annotated[int | None, Query(gt=0, le=2**64 - 1)] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 500,
) -> CommentList:
    """The copy's newest comments (500 at most), oldest first; with box_id, only that box's thread."""
    record = access(controller, set_id, user)
    rows = comments.comments(set_id, box_id, limit)
    moderator = allows(record["permission"], "manage")
    return CommentList(items=[_comment(row, user.id, moderator) for row in rows])


@router.post(
    "/box-sets/{set_id}/comments",
    response_model=Comment,
    status_code=status.HTTP_201_CREATED,
    responses={**ERRORS, 422: {"model": ApiError}},
)
def add_comment(
    set_id: Identifier,
    request: CommentCreate,
    user: AuthenticatedWrite,
    controller: Controller,
    comments: Comments,
) -> Comment:
    record = access(controller, set_id, user, "comment")
    COMMENTS.check(f"user:{user.id}", "You are commenting very quickly. Please wait a minute.")
    if request.box_id is not None and not any(
        box["id"] == request.box_id and not box["deleted"] for box in record["boxes"]
    ):
        raise HTTPException(422, f"Box {request.box_id} is not on this copy.")
    row = comments.add_comment(set_id, request.box_id, user.id, request.body)
    COMMENTS.record(f"user:{user.id}")
    notify(
        [record["owner_id"]],
        "comment",
        user.id,
        f"{user.username} commented on {copy_name(record)}: {quote(request.body)}",
        f"/box-sets/{set_id}",
        record.get("tablet_slug"),
    )
    return _comment(row, user.id, allows(record["permission"], "manage"))


@router.delete(
    "/box-sets/{set_id}/comments/{comment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=ERRORS,
)
def delete_comment(
    set_id: Identifier,
    comment_id: Identifier,
    user: AuthenticatedWrite,
    controller: Controller,
    comments: Comments,
) -> Response:
    record = access(controller, set_id, user)
    found = comments.comment(set_id, comment_id)
    if found is None:
        raise HTTPException(404, "Comment not found.")
    if found["author_id"] != user.id and not allows(record["permission"], "manage"):
        raise HTTPException(403, "You can only delete your own comments.")
    comments.delete_comment(comment_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
