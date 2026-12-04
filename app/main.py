import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from .api.v1 import router as api_router
from .db import Base, SessionLocal, engine
from .service import purge_expired
from .web.routes import router as web_router

logging.basicConfig(level=logging.INFO, format="%(levelname)s:     %(name)s - %(message)s")
log = logging.getLogger("pollen")

PURGE_INTERVAL_SECONDS = 6 * 3600


async def _purge_loop():
    while True:
        with SessionLocal() as db:
            purged = purge_expired(db)
            if purged:
                log.info("purged %d expired polls", purged)
        await asyncio.sleep(PURGE_INTERVAL_SECONDS)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    task = asyncio.create_task(_purge_loop())
    yield
    task.cancel()


app = FastAPI(
    title="pollen",
    description=(
        "Anonymous group scheduling polls. The web UI needs no account; "
        "the REST API needs a key — request one at /request-key."
    ),
    version="0.1.0",
    lifespan=lifespan,
)
app.include_router(api_router)
app.include_router(web_router)
app.mount("/static", StaticFiles(directory=str(Path(__file__).parent / "static")), name="static")
