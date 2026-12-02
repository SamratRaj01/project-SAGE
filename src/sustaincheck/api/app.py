from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request

from sustaincheck import __version__
from sustaincheck.config import get_settings
from sustaincheck.factory import build_retriever
from sustaincheck.retrieval.retriever import Retriever
from sustaincheck.schemas import HealthResponse, SearchRequest, SearchResult


def create_app(retriever: Retriever | None = None) -> FastAPI:
    # the model loads once at startup and stays in memory for every request
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
        app.state.retriever = retriever or build_retriever(get_settings())
        yield

    app = FastAPI(title="SustainCheck", version=__version__, lifespan=lifespan)

    @app.get("/health")
    def health(request: Request) -> HealthResponse:
        store = request.app.state.retriever.store
        return HealthResponse(chunks=store.count(), sources=store.list_sources())

    @app.post("/search")
    def search(body: SearchRequest, request: Request) -> list[SearchResult]:
        try:
            return request.app.state.retriever.search(body.query, k=body.k, source=body.source)
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e)) from e

    return app
