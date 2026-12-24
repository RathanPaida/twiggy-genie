"""Import the private organizer ZIP after Render has applied Twiggy migrations."""
import os
from getpass import getpass
from pathlib import Path
from secrets import token_hex

from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session


def render_url(raw):
    try:
        url = make_url(raw.strip())
        if (url.drivername not in ("postgres", "postgresql") or not url.host
                or not url.host.endswith(".render.com") or not url.username
                or not url.password or not url.database or set(url.query) - {"sslmode"}):
            raise ValueError()
        return url.set(drivername="postgresql+psycopg", query={"sslmode": "require"})
    except Exception:
        raise SystemExit("Use the External Database URL from Render Postgres > Connect.") from None


def load_catalog(db, venues, dishes):
    from .db import Dish, Restaurant
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("LOCK TABLE restaurants, dishes IN SHARE ROW EXCLUSIVE MODE"))

    def ids(model):
        return set(db.scalars(select(model.id)))

    current = ids(Restaurant), ids(Dish)
    expected = set(venues), set(dishes)
    if current == expected:
        return "Organizer IDs already present. Check the web service DATABASE_URL."
    if any(current):
        raise SystemExit(f"Existing catalog ({len(current[0])} restaurants, {len(current[1])} dishes) "
                         "differs from the organizer ZIP. Stopped without replacing anything.")
    db.add_all(venues.values())
    db.flush()
    db.add_all(dishes.values())
    db.flush()
    if (ids(Restaurant), ids(Dish)) != expected:
        raise RuntimeError("Catalog verification failed")
    return f"Imported {len(venues)} restaurants and {len(dishes)} dishes."


def main():
    files = list(Path.cwd().glob("*twiggy_genie_v1.zip"))
    if len(files) != 1:
        raise SystemExit("Place exactly one organizer v1 ZIP in the project root.")
    os.environ.update(DATABASE_URL="sqlite://", JWT_SECRET=token_hex(32))
    from .seed import verify
    venues, dishes = verify(files[0])
    if len(venues) != 120 or len(dishes) != 3000 or "R001" not in venues or "D0001" not in dishes:
        raise SystemExit("Unexpected organizer ZIP. No database changes made.")
    private = Path(".local/render-url.txt")
    raw = private.read_text(encoding="utf-8-sig").strip() if private.exists() else ""
    url = render_url(raw or getpass("Render External Database URL (hidden): "))
    engine = create_engine(url, connect_args={"connect_timeout": 15}, hide_parameters=True)
    try:
        with Session(engine) as db, db.begin():
            version = db.scalar(text("SELECT version_num FROM alembic_version"))
            if version != "002_audit":
                raise SystemExit("Twiggy migrations missing or incompatible. Check the target database.")
            result = load_catalog(db, venues, dishes)
        print(result)
    except Exception as exc:
        raise SystemExit(f"Import failed ({type(exc).__name__}). Check the external URL, network access "
                         "and that the web service migrated this database.") from None
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
