"""Run the same practice intents against the isolated offline HTTP/MCP service."""
import httpx
import pytest

from app.config import PUBLIC_URL
from evals.run import CASES, evaluate, violations


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_practice_intent(case):
    with httpx.Client(base_url=PUBLIC_URL, timeout=30) as client:
        models = set()
        problem = evaluate(client, case, {}, models)
        assert not problem, problem
        assert models == {"offline"}


def test_checker_rejects_mismatched_receipts():
    case = next(case for case in CASES if case["id"] == "dosa")
    order = {"restaurant_id": "2", "total": 1, "items": [
        {"dish_id": "1", "name": "Wrong item", "quantity": 1, "price": 1}]}
    assert set(violations(case, order)) == {"restaurant", "price", "catalog mismatch"}
