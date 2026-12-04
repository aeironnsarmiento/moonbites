from datetime import datetime, timezone

from backend.app.schemas.extract import RecipeImportRecord
from backend.moonbites_mcp import views


SITE = "https://moonbites.example"


def make_record(**overrides) -> RecipeImportRecord:
    data = {
        "id": "r1",
        "submitted_url": "https://blog.example/lemon-chicken",
        "final_url": "https://www.blog.example/lemon-chicken",
        "page_title": "Lemon Chicken",
        "times_cooked": 0,
        "recipes_json": [
            {
                "name": "Lemon Chicken",
                "recipeYield": "4 servings",
                "recipeCuisine": ["Italian"],
                "ingredients": ["2 chicken breasts", "1 lemon", "2 eggs"],
                "instructions": ["Season.", "Bake."],
            }
        ],
        "recipe_overrides_json": {},
        "created_at": datetime(2026, 3, 1, tzinfo=timezone.utc),
    }
    data.update(overrides)
    return RecipeImportRecord.model_validate(data)


def test_effective_recipe_applies_row_layout():
    record = make_record(
        recipe_overrides_json={
            "0": {
                "ingredients": [
                    {"source": 1, "text": None},
                    {"source": 0, "text": "3 chicken thighs"},
                    {"source": None, "text": "salt"},
                ]
            }
        }
    )

    recipe = views.effective_recipe(record, 0)

    assert recipe["ingredients"] == ["1 lemon", "3 chicken thighs", "salt"]
    assert recipe["instructions"] == ["Season.", "Bake."]
    assert recipe["edited_by_admin"] == {"ingredients": True, "instructions": False}


def test_manual_recipe_hides_internal_url():
    record = make_record(submitted_url="manual://abc", final_url="manual://abc")

    detail = views.recipe_detail(record, SITE)

    assert detail["source"] == "manual"
    assert detail["source_url"] is None
    assert detail["final_url"] is None
    assert detail["app_url"] == f"{SITE}/recipes/r1"


def test_find_by_ingredients_whole_word_and_plural():
    eggplant = make_record(
        id="r2",
        page_title="Eggplant Parm",
        recipes_json=[
            {"name": "Eggplant Parm", "ingredients": ["1 eggplant"], "instructions": ["Fry."]}
        ],
    )
    records = [make_record(), eggplant]

    hits = views.find_by_ingredients(records, ["egg"], "all", SITE)

    assert [hit["id"] for hit in hits] == ["r1"]


def test_find_by_ingredients_any_ranks_by_match_count():
    tomato = make_record(
        id="r3",
        page_title="Tomato Soup",
        recipes_json=[
            {"name": "Tomato Soup", "ingredients": ["4 tomatoes"], "instructions": ["Simmer."]}
        ],
    )
    hits = views.find_by_ingredients(
        [tomato, make_record()], ["tomato", "lemon", "chicken"], "any", SITE
    )

    assert [hit["id"] for hit in hits] == ["r1", "r3"]
    assert hits[0]["missing_ingredients"] == ["tomato"]


def test_collection_stats_counts():
    records = [
        make_record(id="a", times_cooked=3, is_favorite=True),
        make_record(
            id="b",
            is_favorite=True,
            submitted_url="https://www.youtube.com/watch?v=x",
            final_url="https://www.youtube.com/watch?v=x",
        ),
    ]

    stats = views.collection_stats(records, SITE)

    assert stats["total_recipes"] == 2
    assert stats["total_times_cooked"] == 3
    assert [r["id"] for r in stats["never_cooked_favorites"]] == ["b"]
    assert stats["sources"] == {"blog.example": 1, "youtube": 1}
    assert stats["cuisines"] == {"Italian": 2}
