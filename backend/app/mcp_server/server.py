"""Moonbites MCP server.

Tools over the Moonbites recipe collection. They use the backend's own
repositories and extractors, so reads, URL imports, dedupe, thumbnail storage
and Gemini normalization behave exactly like the app.

Served two ways:
- Hosted at /api/mcp (see ``api/routes/mcp.py``). Every request carries an
  admin's access token, and writes run as that admin under row-level security.
- Locally over stdio: ``.venv/bin/python -m backend.moonbites_mcp`` from the
  repo root. There is no token, so writes use the service-role key from
  ``backend/.env``; run it only on a trusted machine.
"""

from __future__ import annotations

import logging
from contextvars import ContextVar
from typing import Annotated, Literal, Optional

import anyio
from mcp.server.fastmcp import FastMCP
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from pydantic import Field
from starlette.types import Receive, Scope, Send

from ..core.config import get_settings
from ..repositories.recipe_imports import (
    get_recipe_import,
    iter_recipe_import_records_for_refresh,
    list_cuisine_facets,
    list_recipe_imports,
    save_manual_recipe,
    save_recipe_import,
    toggle_favorite,
    update_image_url,
    update_recipe_cuisines,
    update_recipe_metadata,
    update_recipe_variants,
    update_servings,
    update_times_cooked,
)
from ..schemas.extract import (
    IngredientSection,
    NormalizedRecipe,
    ParseStatus,
    RecipeImportRecord,
    RecipeSortOption,
    RecipeVariant,
    UpdateRecipeMetadataRequest,
)
from ..services.extractor import (
    extract_recipes_from_pasted_text,
    extract_recipes_from_url,
    is_social_video_url,
)
from ..services.instagram.urls import is_instagram_url
from . import views


INSTRUCTIONS = """\
Moonbites is the user's personal recipe collection (Supabase-backed web app).
Each saved item is a "recipe import": one source (URL, video, or manual entry)
holding one or more recipes, plus times_cooked, favorite flag and default
servings. Ingredients/instructions returned here already include the admin's
edits from the app.

- Browse: list_recipes (paged, search/cuisine/favorites/sort), get_recipe.
- Analyze: collection_stats, find_recipes_by_ingredients, list_cuisines,
  export_recipes (whole collection in one call, for broad analysis).
- Add: import_recipe_from_url (preferred whenever a source URL exists; same
  pipeline as the app, dedupes automatically; dry_run=true previews), or
  add_recipe for recipes without a URL. Instagram Reels must be imported in
  the app.
- Update: set_favorite, log_cooked, set_servings, update_recipe_details.
- Versions: set_recipe_variant adds, replaces or removes an alternate version
  of a recipe (e.g. Classic vs Cinnamon) that the app shows as a switcher.
  get_recipe lists a recipe's versions under "variants".
Writes go straight to the live collection. Confirm with the user before adding
or changing recipes unless they explicitly asked for that change.
"""

# FastMCP adds its own handler to the root logger, which would print the app's
# log lines a second time once the hosted endpoint has loaded this module.
_root_handlers = logging.getLogger().handlers[:]
mcp = FastMCP("moonbites", instructions=INSTRUCTIONS, log_level="WARNING")
logging.getLogger().handlers[:] = _root_handlers

# The calling admin's token while a hosted request runs; None over stdio.
_access_token: ContextVar[Optional[str]] = ContextVar(
    "moonbites_mcp_access_token", default=None
)


def _site_url() -> str:
    return get_settings().public_site_url


async def _run(func, *args, **kwargs):
    """Run a blocking Supabase call off the event loop."""
    return await anyio.to_thread.run_sync(lambda: func(*args, **kwargs))


async def _write(func, *args, **kwargs):
    """Run a blocking write as the calling admin."""
    return await _run(func, *args, access_token=_access_token.get(), **kwargs)


async def _require_record(recipe_id: str) -> RecipeImportRecord:
    record = await _run(get_recipe_import, recipe_id)
    if record is None:
        raise ValueError(f"No recipe with id {recipe_id!r}.")
    return record


def _load_all_records() -> list[RecipeImportRecord]:
    return list(iter_recipe_import_records_for_refresh())


# ---------------------------------------------------------------------------
# Read / analyze
# ---------------------------------------------------------------------------


@mcp.tool()
async def list_recipes(
    page: Annotated[int, Field(ge=1)] = 1,
    page_size: Annotated[int, Field(ge=1, le=50)] = 20,
    sort: Literal["recent", "az", "za", "times_cooked", "favorites"] = "recent",
    search: Annotated[
        Optional[str],
        Field(description="Full-text search over titles and ingredients (2+ chars)."),
    ] = None,
    cuisine: Annotated[
        Optional[str], Field(description="Cuisine label from list_cuisines.")
    ] = None,
    favorites_only: bool = False,
) -> dict:
    """List saved recipes as compact summaries (no ingredients/instructions)."""
    search_term = (search or "").strip()
    response = await _run(
        list_recipe_imports,
        page=page,
        page_size=page_size,
        sort=RecipeSortOption(sort),
        cuisine=cuisine,
        favorite=True if favorites_only else None,
        search=search_term if len(search_term) >= 2 else None,
    )
    site_url = _site_url()
    return {
        "page": response.page,
        "page_size": response.page_size,
        "total_count": response.total_count,
        "total_pages": response.total_pages,
        "items": [views.recipe_summary(item, site_url) for item in response.items],
    }


@mcp.tool()
async def get_recipe(recipe_id: str) -> dict:
    """Full recipe: ingredients (with sections), instructions, nutrition, sources."""
    record = await _require_record(recipe_id)
    return views.recipe_detail(record, _site_url())


@mcp.tool()
async def list_cuisines() -> dict:
    """Cuisine labels with recipe counts, for filtering list_recipes."""
    response = await _run(list_cuisine_facets)
    return {"cuisines": [facet.model_dump() for facet in response.facets]}


@mcp.tool()
async def collection_stats() -> dict:
    """Whole-collection analytics: totals, most cooked, never-cooked favorites,
    cuisine and source breakdowns, additions per month."""
    records = await _run(_load_all_records)
    return views.collection_stats(records, _site_url())


@mcp.tool()
async def find_recipes_by_ingredients(
    ingredients: Annotated[
        list[str],
        Field(min_length=1, description='Ingredient words, e.g. ["chicken", "lemon"].'),
    ],
    match: Annotated[
        Literal["all", "any"],
        Field(description="all = recipe must use every ingredient; any = at least one."),
    ] = "all",
    limit: Annotated[int, Field(ge=1, le=100)] = 25,
) -> dict:
    """Find recipes whose ingredient lists mention the given ingredients
    (whole-word, plural-tolerant). Ranked by matches, then times cooked."""
    records = await _run(_load_all_records)
    matches = views.find_by_ingredients(records, ingredients, match, _site_url())
    return {"total_matches": len(matches), "items": matches[:limit]}


@mcp.tool()
async def export_recipes(
    detail: Annotated[
        Literal["summary", "full"],
        Field(description="full includes ingredients and instructions (large)."),
    ] = "summary",
) -> dict:
    """Every saved recipe in one response, for collection-wide analysis."""
    records = await _run(_load_all_records)
    site_url = _site_url()
    shape = views.recipe_detail if detail == "full" else views.recipe_summary
    return {
        "total_count": len(records),
        "items": [shape(record, site_url) for record in records],
    }


# ---------------------------------------------------------------------------
# Add
# ---------------------------------------------------------------------------


@mcp.tool()
async def import_recipe_from_url(
    url: Annotated[str, Field(min_length=1, max_length=2048)],
    page_text: Annotated[
        Optional[str],
        Field(
            max_length=200_000,
            description=(
                "Optional recipe text copied from the page, for sites that block "
                "fetching. Not allowed for video URLs."
            ),
        ),
    ] = None,
    dry_run: Annotated[
        bool, Field(description="Extract and return the recipe without saving.")
    ] = False,
) -> dict:
    """Import a recipe from a blog/site, YouTube or TikTok URL using the app's
    extraction pipeline. Duplicates (same source) are detected and not re-saved."""
    if is_instagram_url(url):
        return {
            "saved": False,
            "message": (
                "Instagram Reels go through the app's paid-provider job queue; "
                "import this one from the Moonbites create page instead."
            ),
        }
    if page_text is not None and is_social_video_url(url):
        raise ValueError("page_text can only be used with a recipe page URL.")

    if page_text is not None:
        result = await extract_recipes_from_pasted_text(url, page_text)
    else:
        result = await extract_recipes_from_url(url)

    extracted = {
        "source_url": result.source_url,
        "final_url": result.final_url,
        "title": result.title,
        "image_url": result.image_url,
        "recipes": [recipe.model_dump(exclude_none=True) for recipe in result.recipes],
    }

    if result.parse_status == ParseStatus.NOT_RECIPE:
        return {
            "saved": False,
            "message": "Skipped: the page does not look like a recipe.",
            "reason": result.parse_reason,
            **extracted,
        }
    if not result.recipes:
        hint = (
            "Recipe data was found but was incomplete."
            if result.recipe_node_count > 0
            else "No recipe data was found on that page."
        )
        return {
            "saved": False,
            "message": f"{hint} Retry with page_text pasted from the page, or use add_recipe.",
            **extracted,
        }
    if dry_run:
        return {"saved": False, "message": "Dry run: nothing saved.", **extracted}

    save_result = await save_recipe_import(
        submitted_url=result.source_url,
        final_url=result.final_url,
        title=result.title,
        recipes=result.recipes,
        image_url=result.image_url,
        provider_thumbnail_url=result.provider_thumbnail_url,
        linked_recipe_url=result.linked_recipe_url,
        access_token=_access_token.get(),
    )
    response = {
        "saved": save_result.saved,
        "message": save_result.message,
        "id": save_result.id,
        **extracted,
        "image_url": save_result.image_url,
    }
    if save_result.id:
        response["app_url"] = views.app_url(_site_url(), save_result.id)
    return response


@mcp.tool()
async def add_recipe(
    name: Annotated[str, Field(min_length=1, max_length=200)],
    ingredients: Annotated[
        list[str], Field(min_length=1, description="One ingredient per line, with amounts.")
    ],
    instructions: Annotated[
        list[str], Field(min_length=1, description="One step per entry, in order.")
    ],
    recipe_yield: Annotated[
        Optional[str], Field(description='e.g. "4 servings" (sets default servings).')
    ] = None,
    cook_time: Annotated[
        Optional[str], Field(description='Total time, e.g. "45 minutes".')
    ] = None,
    cuisines: Optional[list[str]] = None,
    ingredient_sections: Annotated[
        Optional[list[IngredientSection]],
        Field(
            description=(
                "Optional grouping, e.g. [{title: 'Sauce', items: [...]}]. Items "
                "must also appear in ingredients."
            )
        ),
    ] = None,
    nutrition: Annotated[
        Optional[dict[str, str]],
        Field(description='schema.org-style keys, e.g. {"calories": "420 kcal"}.'),
    ] = None,
    image_url: Annotated[Optional[str], Field(max_length=2048)] = None,
) -> dict:
    """Add a recipe that has no source URL (family recipe, cookbook, one you
    wrote together with the user). Prefer import_recipe_from_url when a URL exists."""
    recipe = NormalizedRecipe(
        name=name.strip(),
        recipeYield=recipe_yield,
        cookTime=cook_time,
        recipeCuisine=cuisines or None,
        nutrition=nutrition or None,
        ingredients=[line.strip() for line in ingredients if line.strip()],
        ingredientSections=ingredient_sections or None,
        instructions=[step.strip() for step in instructions if step.strip()],
    )
    record = await _write(save_manual_recipe, recipe, title=recipe.name)
    if image_url:
        record = await _write(update_image_url, record.id, image_url) or record
    return {"saved": True, **views.recipe_detail(record, _site_url())}


# ---------------------------------------------------------------------------
# Update
# ---------------------------------------------------------------------------


@mcp.tool()
async def set_favorite(recipe_id: str, favorite: bool) -> dict:
    """Mark or unmark a recipe as a favorite."""
    record = await _require_record(recipe_id)
    if record.is_favorite != favorite:
        record = await _write(toggle_favorite, recipe_id) or record
    return views.recipe_summary(record, _site_url())


@mcp.tool()
async def log_cooked(
    recipe_id: str,
    undo: Annotated[bool, Field(description="Decrement instead (fix a mistaken log).")] = False,
) -> dict:
    """Record that the user cooked this recipe (times_cooked + 1)."""
    record = await _require_record(recipe_id)
    if undo and record.times_cooked <= 0:
        return views.recipe_summary(record, _site_url())
    updated = await _write(update_times_cooked, recipe_id, -1 if undo else 1)
    return views.recipe_summary(updated or record, _site_url())


@mcp.tool()
async def set_servings(recipe_id: str, servings: Annotated[int, Field(ge=1)]) -> dict:
    """Set the default servings the app scales ingredients to."""
    record = await _require_record(recipe_id)
    updated = await _write(update_servings, recipe_id, servings)
    return views.recipe_summary(updated or record, _site_url())


@mcp.tool()
async def update_recipe_details(
    recipe_id: str,
    title: Annotated[Optional[str], Field(min_length=1, max_length=200)] = None,
    recipe_yield: Annotated[Optional[str], Field(max_length=200)] = None,
    image_url: Annotated[Optional[str], Field(max_length=2048)] = None,
    fallback_video_url: Annotated[
        Optional[str],
        Field(max_length=2048, description="Embeddable video shown when the source can't embed."),
    ] = None,
    cuisines: Annotated[
        Optional[list[Annotated[str, Field(min_length=1, max_length=60)]]],
        Field(
            max_length=10,
            description='Replaces all cuisine labels, e.g. ["Filipino"]. Empty list clears them.',
        ),
    ] = None,
) -> dict:
    """Change title, yield, image, fallback video or cuisines. Omitted fields
    stay as-is."""
    record = await _require_record(recipe_id)
    if cuisines is not None:
        record = await _write(update_recipe_cuisines, recipe_id, cuisines) or record
    # The metadata write also re-derives title and servings, so skip it when
    # only cuisines were given.
    if all(
        value is None for value in (title, recipe_yield, image_url, fallback_video_url)
    ):
        return views.recipe_detail(record, _site_url())

    first = record.recipes_json[0] if record.recipes_json else None
    metadata = UpdateRecipeMetadataRequest(
        title=title or views.record_title(record),
        recipe_yield=recipe_yield
        if recipe_yield is not None
        else (first.recipeYield if first else None),
        image_url=image_url if image_url is not None else record.image_url,
        source_url=record.submitted_url,
        fallback_video_url=fallback_video_url
        if fallback_video_url is not None
        else record.fallback_video_url,
    )
    updated = await _write(update_recipe_metadata, recipe_id, metadata)
    return views.recipe_detail(updated or record, _site_url())


@mcp.tool()
async def set_recipe_variant(
    recipe_id: str,
    name: Annotated[
        str,
        Field(min_length=1, max_length=40, description='Version label, e.g. "Cinnamon".'),
    ],
    ingredients: Annotated[
        Optional[list[str]],
        Field(description="Full ingredient list for this version, in order."),
    ] = None,
    instructions: Annotated[
        Optional[list[str]],
        Field(description="Full step list for this version, in order."),
    ] = None,
    base_name: Annotated[
        Optional[str],
        Field(
            min_length=1,
            max_length=40,
            description='Label for the main version, e.g. "Classic". Default "Original".',
        ),
    ] = None,
    recipe_index: Annotated[int, Field(ge=0)] = 0,
    remove: bool = False,
) -> dict:
    """Add, replace or remove an alternate version of a recipe, shown in the
    app as a switcher next to the main version. Omitted lists keep the
    version's current rows; a new version starts as a copy of the main one."""
    record = await _require_record(recipe_id)
    if recipe_index >= len(record.recipes_json):
        raise ValueError(f"Recipe {recipe_id!r} has no recipe_index {recipe_index}.")

    recipe = record.recipes_json[recipe_index]
    key = str(recipe_index)
    current = record.recipe_variants_json.get(key)
    variants = list(current.variants) if current else []
    position = next(
        (
            i
            for i, variant in enumerate(variants)
            if variant.name.casefold() == name.strip().casefold()
        ),
        None,
    )

    if remove:
        if position is None:
            raise ValueError(f"Recipe {recipe_id!r} has no version named {name!r}.")
        variants.pop(position)
    else:
        main = record.recipe_overrides_json.get(key)
        previous = variants[position] if position is not None else main
        variant = RecipeVariant(
            name=name.strip(),
            ingredients=views.layout_from_texts(ingredients, recipe.ingredients)
            if ingredients is not None
            else (previous.ingredients if previous else None),
            instructions=views.layout_from_texts(instructions, recipe.instructions)
            if instructions is not None
            else (previous.instructions if previous else None),
        )
        if position is None:
            variants.append(variant)
        else:
            variants[position] = variant

    updated = await _write(
        update_recipe_variants,
        recipe_id,
        recipe_index,
        base_name or (current.base_name if current else "Original"),
        variants,
    )
    return views.recipe_detail(updated or record, _site_url())


async def handle_http_request(
    scope: Scope, receive: Receive, send: Send, *, access_token: str
) -> None:
    """Answer one MCP request over streamable HTTP. The caller authenticates.

    Stateless with JSON responses, and a manager per request, so any serverless
    instance can answer and nothing depends on app startup events.
    """
    manager = StreamableHTTPSessionManager(
        app=mcp._mcp_server, json_response=True, stateless=True
    )
    token = _access_token.set(access_token)
    try:
        async with manager.run():
            await manager.handle_request(scope, receive, send)
    finally:
        _access_token.reset(token)


def main() -> None:
    mcp.run()
