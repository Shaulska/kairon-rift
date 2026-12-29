"""Loopback views of already downloaded static reference assets."""
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response

from .adapters.riot_catalog import (
    CatalogError, Scope, read_ability_icon, read_catalog, read_catalog_patch_diff, read_champion_kit, read_portrait,
)
from .http_models import CatalogPatchDiffResponse, CatalogView, ChampionKitResponse, TacticalRulesetResponse
from .patch_crosswalk import PatchLookup, PatchQuery, lookup_patch
from .tactical_ruleset import tactical_ruleset


def catalog_routes(cache: Path) -> APIRouter:
    routes = APIRouter(prefix="/v1/catalog")

    @routes.get("/patch-evidence", response_model=PatchLookup)
    def patch_evidence(context: Annotated[PatchQuery, Query()]):
        return lookup_patch(context)

    @routes.get("/champions", response_model=CatalogView)
    def champions(scope: Scope = "current", locale: str = "en_US",
                  patch: str | None = None, version: str | None = None):
        try:
            return read_catalog(cache, scope=scope, locale=locale, patch=patch, version=version)
        except CatalogError as exc:
            raise HTTPException(422, "Invalid catalog selector.") from exc

    @routes.get("/champions/{champion_id}/kit", response_model=ChampionKitResponse)
    def kit(champion_id: str, scope: Scope = "current", locale: str = "en_US",
            patch: str | None = None, version: str | None = None):
        try:
            return read_champion_kit(cache, champion_id, scope=scope, locale=locale, patch=patch, version=version)
        except CatalogError as exc:
            raise HTTPException(422, "Invalid catalog selector.") from exc

    @routes.get("/patch-diff", response_model=CatalogPatchDiffResponse)
    def patch_diff(from_version: str | None = None, to_version: str | None = None, locale: str = "en_US",
                   champion_id: Annotated[str | None, Query(min_length=1, max_length=128)] = None):
        try:
            return read_catalog_patch_diff(cache, from_version=from_version, to_version=to_version,
                                           locale=locale, champion_id=champion_id)
        except CatalogError as exc:
            raise HTTPException(422, "Invalid catalog selector.") from exc

    @routes.get("/tactical-ruleset", response_model=TacticalRulesetResponse)
    def ruleset(patch: Annotated[str | None, Query(pattern=r"^[1-9][0-9]{0,2}\.[0-9]{1,2}$")] = None):
        return tactical_ruleset(patch)

    @routes.get("/images/spells/{version}/{filename}", response_class=Response)
    def ability_image(version: str, filename: str):
        data = read_ability_icon(cache, version, filename)
        if data is None:
            return Response(status_code=404)
        return Response(data, media_type="image/png", headers={
            "Cache-Control": "public, max-age=31536000, immutable", "X-Content-Type-Options": "nosniff",
        })

    @routes.get("/images/{version}/{locale}/{filename}", response_class=Response)
    def image(version: str, locale: str, filename: str):
        data = read_portrait(cache, version, locale, filename)
        if data is None:
            return Response(status_code=404)
        return Response(data, media_type="image/png", headers={
            "Cache-Control": "private, max-age=31536000, immutable", "X-Content-Type-Options": "nosniff",
        })

    return routes
