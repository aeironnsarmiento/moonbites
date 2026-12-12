from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest

from app.repositories.recipe_imports import update_recipe_cuisines
from app.schemas.extract import NormalizedRecipe, RecipeImportRecord


def _record() -> RecipeImportRecord:
    return RecipeImportRecord(
        id="abc",
        submitted_url="https://panlasangpinoy.com/caldereta",
        final_url="https://panlasangpinoy.com/caldereta",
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
        servings=4,
        created_at=datetime.now(timezone.utc),
    )


def _update(cuisines: list[str]) -> dict:
    existing = _record()
    client = MagicMock()
    update = client.table.return_value.update
    update.return_value.eq.return_value.execute.return_value.data = [
        existing.model_dump(mode="json")
    ]
    with (
        patch("app.repositories.recipe_imports.get_settings"),
        patch(
            "app.repositories.recipe_imports._get_write_client", return_value=client
        ) as get_write_client,
        patch("app.repositories.recipe_imports.get_recipe_import", return_value=existing),
    ):
        update_recipe_cuisines("abc", cuisines, access_token="admin-token")

    assert get_write_client.call_args.args[1] == "admin-token"
    return update.call_args.args[0]


@pytest.mark.parametrize(
    ("cuisines", "stored"),
    [
        (["Filipino"], ["Filipino"]),
        ([" Filipino ", "filipino", "Spanish"], ["Filipino", "Spanish"]),
        ([], None),
    ],
)
def test_replaces_labels_on_every_recipe_and_nothing_else(cuisines, stored):
    payload = _update(cuisines)

    expected = [recipe.model_dump() for recipe in _record().recipes_json]
    for recipe in expected:
        recipe["recipeCuisine"] = stored
    assert payload == {"recipes_json": expected}
