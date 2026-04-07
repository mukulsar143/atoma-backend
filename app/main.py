from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes import admin, auth, beautician, booking
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.core.config import settings
from app.db.database import init_db

configure_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    logger.info("application_starting", app_name=settings.app_name)
    await init_db()
    yield
    logger.info("application_stopping", app_name=settings.app_name)


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

register_exception_handlers(app)

app.include_router(auth.router, prefix="/api/v1/auth", tags=["Auth"])
app.include_router(beautician.router, prefix="/api/v1/beauticians", tags=["Beauticians"])
app.include_router(booking.router, prefix="/api/v1/bookings", tags=["Bookings"])
app.include_router(admin.router, prefix="/api/v1/admin", tags=["Admin"])


@app.get("/health", tags=["Health"])
async def health_check() -> dict[str, str]:
    return {"status": "ok"}

