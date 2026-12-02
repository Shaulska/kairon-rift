"""Loopback views of already downloaded static reference assets."""
from pathlib import Path

from fastapi import APIRouter, HTTPException, Response

from .adapters.riot_catalog import CatalogError, Scope, read_catalog, read_portrait
from .http_models import CatalogView


def catalog_routes(cache: Path) -> APIRouter:
    routes = APIRouter(prefix="/v1/catalog")

    @routes.get("/champions", response_model=CatalogView)
    def champions(scope: Scope = "current", locale: str = "en_US",
                  patch: str | None = None, version: str | None = None):
        try:
            return read_catalog(cache, scope=scope, locale=locale, patch=patch, version=version)
        except CatalogError as exc:
            raise HTTPException(422, "Invalid catalog selector.") from exc

    @routes.get("/images/{version}/{locale}/{filename}", response_class=Response)
    def image(version: str, locale: str, filename: str):
        data = read_portrait(cache, version, locale, filename)
        if data is None:
            return Response(status_code=404)
        return Response(data, media_type="image/png", headers={
            "Cache-Control": "private, max-age=31536000, immutable", "X-Content-Type-Options": "nosniff",
        })

    return routes
