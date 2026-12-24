from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db import Base, Dish, Restaurant
from app.prepare_render import load_catalog, render_url
from app.seed import verify


def test_external_url_is_required():
    url = render_url("postgresql://example:test@dpg-example.oregon-postgres.render.com/test")
    assert url.query["sslmode"] == "require"
    with pytest.raises(SystemExit):
        render_url("postgresql://example:test@dpg-example/test")


def test_render_import_preserves_existing_catalog():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db, db.begin():
        venues = {"R001": Restaurant(id="R001")}
        dishes = {"D0001": Dish(id="D0001", restaurant_id="R001")}
        assert "Imported" in load_catalog(db, venues, dishes)
        assert "already present" in load_catalog(db, venues, dishes)
        with pytest.raises(SystemExit):
            load_catalog(db, venues, {"other": Dish(id="other")})
        assert db.get(Dish, "D0001") and not db.get(Dish, "other")


def test_supplied_archive_when_present():
    archive = next(Path.cwd().glob("*twiggy_genie_v1.zip"), None)
    if not archive:
        pytest.skip("Organizer archive is kept private")
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db, db.begin():
        assert load_catalog(db, *verify(archive)) == "Imported 120 restaurants and 3000 dishes."
