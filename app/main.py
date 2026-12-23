from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from limits import RateLimitItemPerSecond
from limits.aio.strategies import FixedWindowRateLimiter
from limits.storage import storage_from_string

from app.api.auth_endpoints import router as auth_router
from app.api.v1_endpoints import router as api_router
from app.core.config import settings
from app.core.database import init_db

STATIC_DIR = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    await init_db()
    yield


app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Google Gemini destekli asenkron doküman analiz ve soru-cevap platformu",
    version=settings.VERSION,
    lifespan=lifespan,
)

storage = (
    storage_from_string("async+" + settings.REDIS_URL, implementation="redispy")
    if settings.REDIS_URL
    else storage_from_string("async+memory://")
)
limiter = FixedWindowRateLimiter(storage)


@app.middleware("http")
async def limit_api(request: Request, call_next):
    if settings.RATE_LIMIT_ENABLED and request.url.path.startswith(settings.API_V1_STR + "/"):
        rule = RateLimitItemPerSecond(
            settings.RATE_LIMIT_REQUESTS, settings.RATE_LIMIT_WINDOW_SECONDS
        )
        address = request.client.host if request.client else "local"
        if not await limiter.hit(rule, address):
            return JSONResponse(
                {"detail": "İstek sınırı aşıldı"},
                status_code=429,
                headers={"Retry-After": str(settings.RATE_LIMIT_WINDOW_SECONDS)},
            )
    return await call_next(request)


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.include_router(auth_router, prefix=settings.API_V1_STR)
app.include_router(api_router, prefix=settings.API_V1_STR)


@app.get("/", include_in_schema=False)
async def serve_frontend() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health", tags=["System"])
async def health_check() -> dict[str, str]:
    return {
        "status": "ok",
        "version": settings.VERSION,
        "message": "DocuMind API is running",
    }
