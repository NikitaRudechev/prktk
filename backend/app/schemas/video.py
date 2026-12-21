from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

RestrictionStatus = Literal["none", "warning", "blocked"]
ReactionType = Literal["like", "dislike"]


class VideoOut(BaseModel):
    id: int
    author_id: int
    author_name: str
    title: str
    description: str | None
    video_url: str
    file_size: int
    restriction_status: RestrictionStatus
    restriction_reason: str | None
    likes: int
    dislikes: int
    comments_count: int
    my_reaction: ReactionType | None = None
    created_at: datetime


class ReactionIn(BaseModel):
    reaction: ReactionType


class ReactionOut(BaseModel):
    likes: int
    dislikes: int
    my_reaction: ReactionType | None


class CommentCreate(BaseModel):
    text: str = Field(min_length=1, max_length=1000)

    @field_validator("text")
    @classmethod
    def _clean_text(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Комментарий не может быть пустым")
        return v


class CommentOut(BaseModel):
    id: int
    video_id: int
    user_id: int
    author_name: str
    author_role: str
    text: str
    created_at: datetime


class RestrictionUpdate(BaseModel):
    restriction_status: RestrictionStatus
    restriction_reason: str | None = Field(default=None, max_length=500)

    @field_validator("restriction_reason")
    @classmethod
    def _clean_reason(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.strip()
        return v or None
