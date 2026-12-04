"""Pure shaping helpers for the Moonbites MCP server.

Everything here takes already-loaded ``RecipeImportRecord`` objects and returns
plain dicts, so it can be tested without Supabase.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Iterable, Literal, Optional
from urllib.parse import urlsplit

from ..app.schemas.extract import (
    NormalizedRecipe,
    RecipeImportRecord,
    RecipeRowEntry,
    RecipeTextOverrides,
)


MANUAL_PREFIX = "manual://"


def resolve_rows(
    original: list[str], layout: Optional[list[RecipeRowEntry]]
) -> list[str]:
    """Apply a saved row layout to parsed rows (mirrors src/utils/recipeOverrides.ts)."""
    if layout is None:
        return list(original)

    rows: list[str] = []
    for entry in layout:
        parsed = (
            original[entry.source]
            if entry.source is not None and entry.source < len(original)
            else ""
        )
        text = entry.text if entry.text is not None else parsed
        if text.strip():
            rows.append(text)
    return rows


def _overrides_for(record: RecipeImportRecord, index: int) -> RecipeTextOverrides:
    return record.recipe_overrides_json.get(str(index)) or RecipeTextOverrides()


def effective_recipe(record: RecipeImportRecord, index: int) -> dict:
    """One recipe as the app shows it: admin edits applied over parsed text."""
    recipe = record.recipes_json[index]
    overrides = _overrides_for(record, index)
    ingredients_edited = overrides.ingredients is not None
    instructions_edited = overrides.instructions is not None

    result: dict = {
        "name": recipe.name,
        "yield": recipe.recipeYield,
        "cook_time": recipe.cookTime,
        "cuisines": recipe.recipeCuisine or [],
        "ingredients": resolve_rows(recipe.ingredients, overrides.ingredients),
        "instructions": resolve_rows(recipe.instructions, overrides.instructions),
    }
    # Section grouping only describes the parsed list; once the admin has
    # re-laid-out the ingredients the sections no longer line up with it.
    if recipe.ingredientSections and not ingredients_edited:
        result["ingredient_sections"] = [
            {"title": section.title, "items": section.items}
            for section in recipe.ingredientSections
        ]
    if recipe.nutrition:
        result["nutrition"] = recipe.nutrition
    if ingredients_edited or instructions_edited:
        result["edited_by_admin"] = {
            "ingredients": ingredients_edited,
            "instructions": instructions_edited,
        }
    variants = recipe_variants(record, index)
    if variants is not None:
        # The ingredients/instructions above are the main version, labelled
        # base_name in the app's version switcher.
        result["version_name"] = variants["base_name"]
        result["variants"] = variants["variants"]
    return result


def layout_from_texts(
    texts: list[str], original: list[str]
) -> list[dict]:
    """Turn a full list of row texts into a row layout, pointing rows that
    match a parsed row back at it so they track the source on refetch."""
    unused = {index: text for index, text in enumerate(original)}
    layout: list[dict] = []
    for text in texts:
        if not text.strip():
            continue
        match = next(
            (index for index, parsed in unused.items() if parsed == text), None
        )
        if match is None:
            layout.append({"source": None, "text": text})
        else:
            del unused[match]
            layout.append({"source": match, "text": None})
    return layout


def recipe_variants(record: RecipeImportRecord, index: int) -> Optional[dict]:
    """The recipe's alternate versions, resolved to row text, or None."""
    variant_set = record.recipe_variants_json.get(str(index))
    if variant_set is None:
        return None
    recipe = record.recipes_json[index]
    return {
        "base_name": variant_set.base_name,
        "variants": [
            {
                "name": variant.name,
                "ingredients": resolve_rows(recipe.ingredients, variant.ingredients),
                "instructions": resolve_rows(
                    recipe.instructions, variant.instructions
                ),
            }
            for variant in variant_set.variants
        ],
    }


def source_kind(record: RecipeImportRecord) -> str:
    url = record.final_url or record.submitted_url
    if url.lower().startswith(MANUAL_PREFIX):
        return "manual"
    host = (urlsplit(url).hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    for marker, label in (
        ("youtube.com", "youtube"),
        ("youtu.be", "youtube"),
        ("tiktok.com", "tiktok"),
        ("instagram.com", "instagram"),
    ):
        if host == marker or host.endswith("." + marker):
            return label
    return host or "unknown"


def source_url(record: RecipeImportRecord) -> Optional[str]:
    url = record.submitted_url
    return None if url.lower().startswith(MANUAL_PREFIX) else url


def record_title(record: RecipeImportRecord) -> str:
    if record.page_title:
        return record.page_title
    if record.recipes_json:
        return record.recipes_json[0].name
    return "(untitled)"


def all_cuisines(record: RecipeImportRecord) -> list[str]:
    seen: dict[str, str] = {}
    for recipe in record.recipes_json:
        for cuisine in recipe.recipeCuisine or []:
            key = cuisine.strip().casefold()
            if key and key not in seen:
                seen[key] = cuisine.strip()
    return list(seen.values())


def recipe_summary(record: RecipeImportRecord, site_url: str) -> dict:
    first: Optional[NormalizedRecipe] = (
        record.recipes_json[0] if record.recipes_json else None
    )
    ingredient_count = (
        len(effective_recipe(record, 0)["ingredients"]) if first else 0
    )
    return {
        "id": record.id,
        "title": record_title(record),
        "recipe_names": [recipe.name for recipe in record.recipes_json],
        "cuisines": all_cuisines(record),
        "yield": first.recipeYield if first else None,
        "cook_time": first.cookTime if first else None,
        "ingredient_count": ingredient_count,
        "servings": record.servings,
        "times_cooked": record.times_cooked,
        "is_favorite": record.is_favorite,
        "source": source_kind(record),
        "source_url": source_url(record),
        "created_at": record.created_at.isoformat(),
        "app_url": app_url(site_url, record.id),
    }


def recipe_detail(record: RecipeImportRecord, site_url: str) -> dict:
    detail = recipe_summary(record, site_url)
    detail.pop("recipe_names")
    detail.pop("ingredient_count")
    detail.update(
        {
            "final_url": None
            if record.final_url.lower().startswith(MANUAL_PREFIX)
            else record.final_url,
            "linked_recipe_url": record.linked_recipe_url,
            "fallback_video_url": record.fallback_video_url,
            "image_url": record.image_url,
            "recipes": [
                effective_recipe(record, index)
                for index in range(len(record.recipes_json))
            ],
        }
    )
    return detail


def app_url(site_url: str, recipe_id: str) -> str:
    return f"{site_url.rstrip('/')}/recipes/{recipe_id}"


def _ingredient_pattern(term: str) -> re.Pattern[str]:
    # Whole-word match with simple plurals, so "egg" hits "2 eggs" but not
    # "eggplant", and "tomato" hits "tomatoes".
    escaped = re.escape(term.strip().casefold())
    return re.compile(rf"\b{escaped}(?:e?s)?\b")


def find_by_ingredients(
    records: Iterable[RecipeImportRecord],
    ingredients: list[str],
    match: Literal["all", "any"],
    site_url: str,
) -> list[dict]:
    terms = [term.strip() for term in ingredients if term.strip()]
    patterns = [(term, _ingredient_pattern(term)) for term in terms]
    results: list[dict] = []
    for record in records:
        lines = [
            line.casefold()
            for index in range(len(record.recipes_json))
            for line in effective_recipe(record, index)["ingredients"]
        ]
        matched = [
            term
            for term, pattern in patterns
            if any(pattern.search(line) for line in lines)
        ]
        if not matched:
            continue
        if match == "all" and len(matched) < len(patterns):
            continue
        summary = recipe_summary(record, site_url)
        summary["matched_ingredients"] = matched
        summary["missing_ingredients"] = [t for t in terms if t not in matched]
        results.append(summary)

    results.sort(
        key=lambda item: (
            -len(item["matched_ingredients"]),
            -item["times_cooked"],
            item["title"].casefold(),
        )
    )
    return results


def collection_stats(records: list[RecipeImportRecord], site_url: str) -> dict:
    cuisines: Counter[str] = Counter()
    sources: Counter[str] = Counter()
    by_month: Counter[str] = Counter()
    ingredient_counts: list[int] = []
    for record in records:
        for cuisine in all_cuisines(record):
            cuisines[cuisine.title()] += 1
        sources[source_kind(record)] += 1
        by_month[record.created_at.strftime("%Y-%m")] += 1
        if record.recipes_json:
            ingredient_counts.append(len(effective_recipe(record, 0)["ingredients"]))

    cooked = [record for record in records if record.times_cooked > 0]
    most_cooked = sorted(cooked, key=lambda r: (-r.times_cooked, record_title(r)))

    def brief(record: RecipeImportRecord) -> dict:
        return {
            "id": record.id,
            "title": record_title(record),
            "times_cooked": record.times_cooked,
            "is_favorite": record.is_favorite,
        }

    return {
        "total_recipes": len(records),
        "favorites": sum(1 for record in records if record.is_favorite),
        "total_times_cooked": sum(record.times_cooked for record in records),
        "cooked_at_least_once": len(cooked),
        "never_cooked": len(records) - len(cooked),
        "never_cooked_favorites": [
            brief(r) for r in records if r.is_favorite and r.times_cooked == 0
        ],
        "most_cooked": [brief(r) for r in most_cooked[:10]],
        "cuisines": dict(cuisines.most_common()),
        "without_cuisine": sum(1 for r in records if not all_cuisines(r)),
        "sources": dict(sources.most_common()),
        "added_per_month": dict(sorted(by_month.items())),
        "average_ingredient_count": round(
            sum(ingredient_counts) / len(ingredient_counts), 1
        )
        if ingredient_counts
        else None,
        "newest": [
            brief(r) for r in sorted(records, key=lambda r: r.created_at, reverse=True)[:5]
        ],
        "site_url": site_url,
    }
