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
