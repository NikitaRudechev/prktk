import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.main import app
from app.models import User
from app.routers import video as video_router
from app.services.phone import normalize_phone

FAKE_MP4 = b"\x00\x00\x00\x18ftypmp42" + b"0" * 64


@pytest.fixture
def staff(client, engine):
    with Session(engine) as db:
        db.scalar(select(User).where(User.phone == normalize_phone("89001234567"))).role = "manager"
        db.commit()
    return client


@pytest.fixture
def video_storage(tmp_path, monkeypatch):
    monkeypatch.setattr(video_router, "VIDEOS_DIR", tmp_path)
    return tmp_path


def test_video_guest_can_view_only(engine, other_client, video_storage):
    guest = TestClient(app)
    page = guest.get("/video")
    assert page.status_code == 200
    assert "Видеохостинг" in page.text

    # Гость видит список (пока пустой), но не может загружать
    assert guest.get("/api/video/videos").status_code == 200
    res = guest.post(
        "/api/video/videos",
        data={"title": "Гостевой ролик"},
        files={"file": ("clip.mp4", FAKE_MP4, "video/mp4")},
    )
    assert res.status_code == 401


def test_video_upload_reactions_comments_and_restrictions(staff, other_client, video_storage):
    # Обычный пользователь загружает видео
    up = other_client.post(
        "/api/video/videos",
        data={"title": "Тестовый ролик", "description": "Описание ролика"},
        files={"file": ("demo.mp4", FAKE_MP4, "video/mp4")},
    )
    assert up.status_code == 201
    vid = up.json()["id"]
    assert up.json()["restriction_status"] == "none"

    # Неподдерживаемый формат отклоняется
    bad = other_client.post(
        "/api/video/videos",
        data={"title": "Плохой файл"},
        files={"file": ("note.txt", b"hello", "text/plain")},
    )
    assert bad.status_code == 400

    # Лайк -> переключение на дизлайк -> снятие
    r1 = other_client.post(f"/api/video/videos/{vid}/reaction", json={"reaction": "like"})
    assert r1.status_code == 200
    assert r1.json() == {"likes": 1, "dislikes": 0, "my_reaction": "like"}

    r2 = other_client.post(f"/api/video/videos/{vid}/reaction", json={"reaction": "dislike"})
    assert r2.status_code == 200
    assert r2.json() == {"likes": 0, "dislikes": 1, "my_reaction": "dislike"}

    r3 = other_client.post(f"/api/video/videos/{vid}/reaction", json={"reaction": "dislike"})
    assert r3.status_code == 200
    assert r3.json() == {"likes": 0, "dislikes": 0, "my_reaction": None}

    # Комментарии
    c = other_client.post(f"/api/video/videos/{vid}/comments", json={"text": "Отличное видео!"})
    assert c.status_code == 201
    cid = c.json()["id"]
    assert len(other_client.get(f"/api/video/videos/{vid}/comments").json()) == 1

    # Обычный пользователь не может модерировать
    assert other_client.get("/api/video/admin/videos").status_code == 403
    assert (
        other_client.patch(
            f"/api/video/admin/videos/{vid}/restriction",
            json={"restriction_status": "blocked", "restriction_reason": "Тест"},
        ).status_code
        == 403
    )

    # Администратор видит список и накладывает блокировку
    admin_list = staff.get("/api/video/admin/videos")
    assert admin_list.status_code == 200
    assert any(v["id"] == vid for v in admin_list.json())

    blocked = staff.patch(
        f"/api/video/admin/videos/{vid}/restriction",
        json={"restriction_status": "blocked", "restriction_reason": "Нарушение правил"},
    )
    assert blocked.status_code == 200
    assert blocked.json()["restriction_status"] == "blocked"

    # Заблокированное видео скрыто от обычного пользователя и недоступно по прямой ссылке
    assert all(v["id"] != vid for v in other_client.get("/api/video/videos").json())
    assert other_client.get(f"/api/video/videos/{vid}").status_code == 403

    # Администратор по-прежнему может его открыть и снять ограничение
    assert staff.get(f"/api/video/videos/{vid}").status_code == 200
    unblocked = staff.patch(
        f"/api/video/admin/videos/{vid}/restriction",
        json={"restriction_status": "none"},
    )
    assert unblocked.status_code == 200
    assert other_client.get(f"/api/video/videos/{vid}").status_code == 200

    # Удаление комментария и видео
    assert other_client.delete(f"/api/video/comments/{cid}").status_code == 204
    assert other_client.delete(f"/api/video/videos/{vid}").status_code == 204
