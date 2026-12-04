from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import patch

import pytest

from app.repositories.recipe_imports import (
    _build_refetched_recipe_update_payload,
    _sanitize_record,
    update_recipe_variants,
)
from app.schemas.extract import NormalizedRecipe, RecipeImportRecord, RecipeVariant


class _RpcCall:
    def __init__(self, response_data: list[dict]):
        self.response_data = response_data

    def execute(self):
        return type("Response", (), {"data": self.response_data})()


class _RpcClient:
    def __init__(self, response_data: list[dict]):
        self.response_data = response_data
        self.last_call: tuple[str, dict] | None = None

    def rpc(self, fn_name: str, params: dict):
        self.last_call = (fn_name, params)
        return _RpcCall(self.response_data)


def _recipe(ingredients: list[str] | None = None) -> NormalizedRecipe:
    return NormalizedRecipe(
        name="Banana Bread",
        ingredients=ingredients or ["3 bananas", "1/2 cup sugar", "1 egg"],
        instructions=["Mix.", "Bake."],
    )


def _record_dict(**overrides) -> dict:
    data = {
        "id": "recipe-1",
        "submitted_url": "https://example.com/banana-bread",
        "final_url": "https://example.com/banana-bread",
        "page_title": "Banana Bread",
        "times_cooked": 0,
        "recipes_json": [_recipe().model_dump()],
        "recipe_overrides_json": {},
        "recipe_variants_json": {},
        "image_url": None,
        "is_favorite": False,
        "servings": None,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    data.update(overrides)
    return data


def _write(variants: list[RecipeVariant], base_name: str = "Classic"):
    rpc_client = _RpcClient([_record_dict()])
    with (
        patch("app.repositories.recipe_imports.get_settings") as get_settings,
        patch("app.repositories.recipe_imports._get_write_client") as get_write_client,
        patch("app.repositories.recipe_imports.get_recipe_import") as get_recipe_import,
    ):
        get_settings.return_value.supabase_table_name = "recipe_imports"
        get_write_client.return_value = rpc_client
        get_recipe_import.return_value = RecipeImportRecord.model_validate(
            _record_dict()
        )
        update_recipe_variants(
            "recipe-1", 0, base_name, variants, access_token="admin-token"
        )
    return rpc_client.last_call


def test_update_recipe_variants_sends_normalized_set_to_rpc():
    fn_name, params = _write(
        [
            RecipeVariant(
                name="  Cinnamon ",
                ingredients=[
                    {"source": 0, "text": None},
                    {"source": 1, "text": "3 tbsp sugar"},
                    {"source": None, "text": "3 tbsp cinnamon sugar"},
                    {"source": 2, "text": None},
                ],
                instructions=None,
            )
        ]
    )

    assert fn_name == "set_recipe_variants"
    assert params == {
        "p_id": "recipe-1",
        "p_recipe_key": "0",
        "p_variants": {
            "base_name": "Classic",
            "variants": [
                {
                    "name": "Cinnamon",
                    "ingredients": [
                        {"source": 0, "text": None},
                        {"source": 1, "text": "3 tbsp sugar"},
                        {"source": None, "text": "3 tbsp cinnamon sugar"},
                        {"source": 2, "text": None},
                    ],
                    "instructions": None,
                }
            ],
        },
    }


def test_update_recipe_variants_with_no_variants_clears_the_key():
    _, params = _write([])

    assert params["p_variants"] == {}


@pytest.mark.parametrize("names", [["Classic"], ["Cinnamon", "cinnamon"]])
def test_update_recipe_variants_rejects_duplicate_names(names):
    with pytest.raises(ValueError):
        _write([RecipeVariant(name=name) for name in names])


def test_sanitize_drops_bad_variants_and_out_of_range_keys():
    record = _sanitize_record(
        _record_dict(
            recipe_variants_json={
                "0": {
                    "base_name": "Classic",
                    "variants": [
                        {"name": "Cinnamon", "ingredients": [{"source": 9}]},
                        {"name": "classic"},
                        {"name": " "},
                    ],
                },
                "4": {"variants": [{"name": "Ghost"}]},
            }
        )
    )

    assert list(record.recipe_variants_json) == ["0"]
    variant_set = record.recipe_variants_json["0"]
    assert variant_set.base_name == "Classic"
    assert [variant.name for variant in variant_set.variants] == ["Cinnamon"]
    # A layout that drops every parsed row is a real (empty) layout.
    assert variant_set.variants[0].ingredients == []


def test_refetch_carries_variants_over_to_new_rows():
    existing = _sanitize_record(
        _record_dict(
            recipe_variants_json={
                "0": {
                    "base_name": "Classic",
                    "variants": [
                        {
                            "name": "Cinnamon",
                            "ingredients": [
                                {"source": 0, "text": None},
                                {"source": 1, "text": "3 tbsp sugar"},
                                {"source": None, "text": "cinnamon sugar"},
                                {"source": 2, "text": None},
                            ],
                        }
                    ],
                }
            }
        )
    )

    payload = _build_refetched_recipe_update_payload(
        existing,
        title="Banana Bread",
        image_url=None,
        recipes=[_recipe(["3 bananas", "1/2 cup sugar", "1 egg", "1 tsp vanilla"])],
    )

    variant = payload["recipe_variants_json"]["0"]["variants"][0]
    assert variant["ingredients"] == [
        {"source": 0, "text": None},
        {"source": 1, "text": "3 tbsp sugar"},
        {"source": None, "text": "cinnamon sugar"},
        {"source": 2, "text": None},
        {"source": 3, "text": None},
    ]
