"""Aplicação FastAPI."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes import router
from app.config import get_settings
from app.events.bus import make_bus

settings = get_settings()
logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.bus = make_bus()
    yield
    await app.state.bus.aclose()


app = FastAPI(
    title="Datajud ETL",
    description="Consulta, armazena e acompanha processos judiciais do Datajud (CNJ) com correlação ao DJEN.",
    version="1.0.0",
    lifespan=lifespan,
)
app.include_router(router)
