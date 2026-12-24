"""Opt-in ranking tests. Run after python -m app.semantic downloads the pinned model."""
import os
import pytest
from app import semantic

@pytest.mark.skipif(os.getenv("SEMANTIC_TEST") != "1", reason="Requires downloaded MiniLM weights")
def test_food_ranking():
    model = semantic.Ranker()
    for request, expected in [("a chocolatey dessert", "Chocolate Cake"),
                              ("something made with lentils", "Lentil Soup"),
                              ("a refreshing mango drink", "Mango Lassi")]:
        venues = [{"matching_dishes": [{"name": name} for name in
                   ("Plain Dosa", "Chocolate Cake", "Lentil Soup", "Mango Lassi")]}]
        dish, count = model.choose(request, venues)
        assert count == 4 and dish["name"] == expected


def test_missing_flavor_cannot_select_an_unrelated_dessert():
    ranker = object.__new__(semantic.Ranker)
    choices = [{"matching_dishes": [{"name": "Fruit Custard"}]}]
    for request in ("I want a dessert with mango", "a chocolate dessert"):
        assert ranker.choose(request, choices) == (None, 0)
