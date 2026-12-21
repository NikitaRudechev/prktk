from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user, get_optional_user, require_staff
from app.models import User, Video, VideoComment, VideoReaction
from app.schemas.video import (
    CommentCreate,
    CommentOut,
    ReactionIn,
    ReactionOut,
    RestrictionStatus,
    RestrictionUpdate,
    VideoOut,
)

router = APIRouter(prefix="/api/video", tags=["Видеохостинг"])

VIDEOS_DIR = Path(__file__).resolve().parents[2] / "uploads" / "videos"
ALLOWED_EXTENSIONS = {".mp4", ".webm", ".ogg", ".mov"}
MAX_VIDEO_BYTES = 50 * 1024 * 1024  # 50 МБ


def _is_staff(user: User | None) -> bool:
    return user is not None and user.role in ("manager", "admin")


def _serialize_videos(
    db: Session, rows: list[tuple[Video, str]], current_user: User | None
) -> list[VideoOut]:
    if not rows:
        return []
    video_ids = [v.id for v, _ in rows]

    # Счётчики лайков и дизлайков
    likes_map: dict[int, int] = {}
    dislikes_map: dict[int, int] = {}
    for vid, val, cnt in db.execute(
        select(VideoReaction.video_id, VideoReaction.value, func.count(VideoReaction.id))
        .where(VideoReaction.video_id.in_(video_ids))
        .group_by(VideoReaction.video_id, VideoReaction.value)
    ):
        if val == 1:
            likes_map[vid] = cnt
        elif val == -1:
            dislikes_map[vid] = cnt

    # Счётчики комментариев
    comments_map: dict[int, int] = dict(
        db.execute(
            select(VideoComment.video_id, func.count(VideoComment.id))
            .where(VideoComment.video_id.in_(video_ids))
            .group_by(VideoComment.video_id)
        ).all()
    )

    # Реакции текущего пользователя
    my_map: dict[int, str] = {}
    if current_user is not None:
        for vid, val in db.execute(
            select(VideoReaction.video_id, VideoReaction.value).where(
                VideoReaction.video_id.in_(video_ids),
                VideoReaction.user_id == current_user.id,
            )
        ):
            my_map[vid] = "like" if val == 1 else "dislike"

    result: list[VideoOut] = []
    for video, author_name in rows:
        result.append(
            VideoOut(
                id=video.id,
                author_id=video.author_id,
                author_name=author_name,
                title=video.title,
                description=video.description,
                video_url=video.video_url,
                file_size=video.file_size,
                restriction_status=video.restriction_status,
                restriction_reason=video.restriction_reason,
                likes=likes_map.get(video.id, 0),
                dislikes=dislikes_map.get(video.id, 0),
                comments_count=comments_map.get(video.id, 0),
                my_reaction=my_map.get(video.id),
                created_at=video.created_at,
            )
        )
    return result


def _get_video_or_404(db: Session, video_id: int) -> tuple[Video, str]:
    row = db.execute(
        select(Video, User.name)
        .join(User, User.id == Video.author_id)
        .where(Video.id == video_id)
    ).first()
    if row is None:
        raise HTTPException(404, "Видео не найдено")
    return row[0], row[1]


@router.get("/videos", response_model=list[VideoOut])
def list_videos(
    search: str | None = Query(default=None, max_length=100),
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
):
    stmt = (
        select(Video, User.name)
        .join(User, User.id == Video.author_id)
        .where(Video.restriction_status != "blocked")
        .order_by(Video.id.desc())
    )
    rows = [(v, name) for v, name in db.execute(stmt).all()]
    if search:
        q = search.strip().lower()
        rows = [
            (v, name)
            for v, name in rows
            if q in v.title.lower()
            or (v.description and q in v.description.lower())
            or q in name.lower()
        ]
    return _serialize_videos(db, rows, user)


@router.get("/videos/{video_id}", response_model=VideoOut)
def get_video(
    video_id: int,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
):
    video, author_name = _get_video_or_404(db, video_id)
    if video.restriction_status == "blocked" and not _is_staff(user):
        raise HTTPException(403, "Доступ к видео ограничен администратором")
    return _serialize_videos(db, [(video, author_name)], user)[0]


@router.post("/videos", response_model=VideoOut, status_code=201)
async def upload_video(
    title: str = Form(..., min_length=1, max_length=200),
    description: str | None = Form(default=None, max_length=2000),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    clean_title = title.strip()
    if not clean_title:
        raise HTTPException(422, "Название видео не может быть пустым")
    clean_desc = description.strip() if description and description.strip() else None

    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            400, f"Неподдерживаемый формат. Разрешены: {', '.join(sorted(ALLOWED_EXTENSIONS))}"
        )

    data = await file.read()
    if not data:
        raise HTTPException(400, "Файл пустой")
    if len(data) > MAX_VIDEO_BYTES:
        raise HTTPException(400, "Размер видео не должен превышать 50 МБ")

    VIDEOS_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid4().hex}{ext}"
    (VIDEOS_DIR / filename).write_bytes(data)

    video = Video(
        author_id=user.id,
        title=clean_title,
        description=clean_desc,
        video_url=f"/uploads/videos/{filename}",
        file_size=len(data),
    )
    db.add(video)
    db.commit()
    db.refresh(video)
    return _serialize_videos(db, [(video, user.name)], user)[0]


@router.delete("/videos/{video_id}", status_code=204)
def delete_video(
    video_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    video = db.get(Video, video_id)
    if video is None:
        raise HTTPException(404, "Видео не найдено")
    if video.author_id != user.id and not _is_staff(user):
        raise HTTPException(403, "Удалять видео может только автор или администратор")

    filename = Path(video.video_url).name
    file_path = VIDEOS_DIR / filename
    db.delete(video)
    db.commit()
    if file_path.is_file():
        file_path.unlink(missing_ok=True)


@router.post("/videos/{video_id}/reaction", response_model=ReactionOut)
def toggle_reaction(
    video_id: int,
    payload: ReactionIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    video = db.get(Video, video_id)
    if video is None:
        raise HTTPException(404, "Видео не найдено")
    if video.restriction_status == "blocked" and not _is_staff(user):
        raise HTTPException(403, "Доступ к видео ограничен администратором")

    target = 1 if payload.reaction == "like" else -1
    existing = db.scalar(
        select(VideoReaction).where(
            VideoReaction.video_id == video_id,
            VideoReaction.user_id == user.id,
        )
    )
    my_reaction: str | None
    if existing is None:
        db.add(VideoReaction(video_id=video_id, user_id=user.id, value=target))
        my_reaction = payload.reaction
    elif existing.value == target:
        db.delete(existing)
        my_reaction = None
    else:
        existing.value = target
        my_reaction = payload.reaction
    db.commit()

    likes = (
        db.scalar(
            select(func.count(VideoReaction.id)).where(
                VideoReaction.video_id == video_id, VideoReaction.value == 1
            )
        )
        or 0
    )
    dislikes = (
        db.scalar(
            select(func.count(VideoReaction.id)).where(
                VideoReaction.video_id == video_id, VideoReaction.value == -1
            )
        )
        or 0
    )
    return ReactionOut(likes=likes, dislikes=dislikes, my_reaction=my_reaction)


@router.get("/videos/{video_id}/comments", response_model=list[CommentOut])
def list_comments(
    video_id: int,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
):
    video = db.get(Video, video_id)
    if video is None:
        raise HTTPException(404, "Видео не найдено")
    if video.restriction_status == "blocked" and not _is_staff(user):
        raise HTTPException(403, "Доступ к видео ограничен администратором")

    rows = db.execute(
        select(VideoComment, User.name, User.role)
        .join(User, User.id == VideoComment.user_id)
        .where(VideoComment.video_id == video_id)
        .order_by(VideoComment.id.desc())
    ).all()
    return [
        CommentOut(
            id=c.id,
            video_id=c.video_id,
            user_id=c.user_id,
            author_name=uname,
            author_role=urole,
            text=c.text,
            created_at=c.created_at,
        )
        for c, uname, urole in rows
    ]


@router.post("/videos/{video_id}/comments", response_model=CommentOut, status_code=201)
def add_comment(
    video_id: int,
    payload: CommentCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    video = db.get(Video, video_id)
    if video is None:
        raise HTTPException(404, "Видео не найдено")
    if video.restriction_status == "blocked" and not _is_staff(user):
        raise HTTPException(403, "Доступ к видео ограничен администратором")

    comment = VideoComment(video_id=video_id, user_id=user.id, text=payload.text)
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return CommentOut(
        id=comment.id,
        video_id=comment.video_id,
        user_id=comment.user_id,
        author_name=user.name,
        author_role=user.role,
        text=comment.text,
        created_at=comment.created_at,
    )


@router.delete("/comments/{comment_id}", status_code=204)
def delete_comment(
    comment_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    comment = db.get(VideoComment, comment_id)
    if comment is None:
        raise HTTPException(404, "Комментарий не найден")
    if comment.user_id != user.id and not _is_staff(user):
        raise HTTPException(403, "Удалять комментарий может только автор или администратор")
    db.delete(comment)
    db.commit()


# ---------- Администрирование видеохостинга ----------
@router.get("/admin/videos", response_model=list[VideoOut])
def admin_list_videos(
    restriction_status: RestrictionStatus | None = None,
    db: Session = Depends(get_db),
    staff: User = Depends(require_staff),
):
    stmt = (
        select(Video, User.name)
        .join(User, User.id == Video.author_id)
        .order_by(Video.id.desc())
    )
    if restriction_status is not None:
        stmt = stmt.where(Video.restriction_status == restriction_status)
    rows = [(v, name) for v, name in db.execute(stmt).all()]
    return _serialize_videos(db, rows, staff)


@router.patch("/admin/videos/{video_id}/restriction", response_model=VideoOut)
def admin_set_restriction(
    video_id: int,
    payload: RestrictionUpdate,
    db: Session = Depends(get_db),
    staff: User = Depends(require_staff),
):
    video, author_name = _get_video_or_404(db, video_id)
    video.restriction_status = payload.restriction_status
    video.restriction_reason = (
        None if payload.restriction_status == "none" else payload.restriction_reason
    )
    db.commit()
    db.refresh(video)
    return _serialize_videos(db, [(video, author_name)], staff)[0]
