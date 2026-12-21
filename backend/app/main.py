from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.routers import admin, auth, cart, catalog, comfort, health, orders, payments, video
from app.seed import init_db

BASE_DIR = Path(__file__).resolve().parents[1]
UPLOADS_DIR = BASE_DIR / "uploads"
STATIC_DIR = BASE_DIR / "static"
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
(UPLOADS_DIR / "videos").mkdir(parents=True, exist_ok=True)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    lifespan=lifespan,
    title="Рога и копыта API",
    description="Учебный интернет-магазин ООО «Рога и копыта» и встроенные учебные сервисы",
    version="0.3.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(catalog.router)
app.include_router(cart.router)
app.include_router(orders.router)
app.include_router(payments.router)
app.include_router(admin.router)
app.include_router(comfort.router)
app.include_router(video.router)
app.mount("/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads")


@app.get("/comfort", include_in_schema=False)
def comfort_page():
    return FileResponse(STATIC_DIR / "comfort.html")


@app.get("/video", include_in_schema=False)
def video_page():
    return FileResponse(STATIC_DIR / "video.html")


# Временная страница-заглушка (будет заменена на шаге 4)
@app.get("/studiokiss", include_in_schema=False)
def service_stub_page():
    return FileResponse(STATIC_DIR / "service-stub.html")


# Простой фронтенд: статическая страница. Подключается последней, чтобы /api и /docs имели приоритет
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="site")
