from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest
from pydantic import ValidationError

from app.repositories.recipe_imports import update_recipe_details
from app.schemas.extract import (
    NormalizedRecipe,
    RecipeDetailsPatch,
    RecipeImportRecord,
)

IMAGE_URL = "https://cdn.example/stored.jpg"


def _record() -> RecipeImportRecord:
    return RecipeImportRecord(
        id="abc",
        submitted_url="https://panlasangpinoy.com/caldereta",
        final_url="https://panlasangpinoy.com/caldereta",
        # Differs from the recipe name, and servings differ from the yield, so
        # any field that gets re-derived shows up in the payload.
        page_title="Caldereta - Panlasang Pinoy",
        recipes_json=[
            NormalizedRecipe(
                name=name,
                recipeYield="6",
                recipeCuisine=["Fiipino"],
                ingredients=["2 lbs beef"],
                instructions=["Simmer."],
            )
            for name in ("Caldereta", "Rice")
        ],
        image_url=IMAGE_URL,
        servings=4,
        created_at=datetime.now(timezone.utc),
    )


def _recipes(*changes: dict) -> list[dict]:
    """The stored recipes with each change applied to the one at its position."""
    recipes = [recipe.model_dump() for recipe in _record().recipes_json]
    return [
        {**recipe, **(changes[index] if index < len(changes) else {})}
        for index, recipe in enumerate(recipes)
    ]


def _update(storage_path=None, **fields):
    existing = _record()
    client = MagicMock()
    table = client.table.return_value
    table.update.return_value.eq.return_value.execute.return_value.data = [
        existing.model_dump(mode="json")
    ]
    with (
        patch("app.repositories.recipe_imports.get_settings"),
        patch(
            "app.repositories.recipe_imports._get_write_client", return_value=client
        ) as get_write_client,
        patch("app.repositories.recipe_imports.get_recipe_import", return_value=existing),
        patch(
            "app.repositories.recipe_imports._get_managed_image_state",
            return_value=(IMAGE_URL, storage_path),
        ),
        patch(
            "app.repositories.recipe_imports.delete_social_thumbnail_best_effort"
        ) as delete_thumbnail,
    ):
        update_recipe_details(
            "abc", RecipeDetailsPatch(**fields), access_token="admin-token"
        )

    assert get_write_client.call_args.args[1] == "admin-token"
    payload = table.update.call_args.args[0] if table.update.called else None
    return payload, delete_thumbnail


@pytest.mark.parametrize(
    ("fields", "payload"),
    [
        (
            {"title": " Beef Caldereta "},
            {
                "page_title": "Beef Caldereta",
                "recipes_json": _recipes({"name": "Beef Caldereta"}),
            },
        ),
        (
            {"recipe_yield": "8 servings"},
            {"servings": 8, "recipes_json": _recipes({"recipeYield": "8 servings"})},
        ),
        (
            {"image_url": "https://cdn.example/new.jpg"},
            {"image_url": "https://cdn.example/new.jpg", "image_storage_path": None},
        ),
        ({"image_url": IMAGE_URL}, {"image_url": IMAGE_URL}),
        (
            {"fallback_video_url": "https://youtu.be/abc"},
            {"fallback_video_url": "https://youtu.be/abc"},
        ),
        ({"fallback_video_url": ""}, {"fallback_video_url": None}),
        (
            {"cuisines": [" Filipino ", "filipino", "Spanish"]},
            {
                "recipes_json": _recipes(
                    *[{"recipeCuisine": ["Filipino", "Spanish"]}] * 2
                )
            },
        ),
        (
            {"cuisines": []},
            {"recipes_json": _recipes(*[{"recipeCuisine": None}] * 2)},
        ),
        (
            {"title": "Beef Caldereta", "cuisines": ["Filipino"]},
            {
                "page_title": "Beef Caldereta",
                "recipes_json": _recipes(
                    {"name": "Beef Caldereta", "recipeCuisine": ["Filipino"]},
                    {"recipeCuisine": ["Filipino"]},
                ),
            },
        ),
        ({}, None),
    ],
)
def test_saves_only_the_given_fields(fields, payload):
    assert _update(**fields)[0] == payload


def test_stored_thumbnail_is_deleted_only_when_the_image_changes():
    path = "instagram/abc/digest.jpg"

    _, delete_thumbnail = _update(storage_path=path, title="Beef Caldereta")
    delete_thumbnail.assert_not_called()

    _, delete_thumbnail = _update(
        storage_path=path, image_url="https://cdn.example/new.jpg"
    )
    assert delete_thumbnail.call_args.args[0] == path


@pytest.mark.parametrize(
    "fields", [{"title": "   "}, {"fallback_video_url": "javascript:alert(1)"}]
)
def test_rejects_invalid_values(fields):
    with pytest.raises(ValidationError):
        RecipeDetailsPatch(**fields)
