"""Load the organizer ZIP into an empty Neon database without publishing credentials."""
import os
from getpass import getpass
from pathlib import Path
from secrets import token_hex

from sqlalchemy import create_engine, inspect
from sqlalchemy.engine import make_url


def main():
    archives = list(Path.cwd().glob("*twiggy_genie_v1.zip"))
    if len(archives) != 1:
        raise SystemExit("Place exactly one organizer v1 ZIP at the project root.")
    private = Path(".local/neon-url.txt")
    raw = private.read_text(encoding="utf-8-sig").strip() if private.exists() else ""
    raw = raw or getpass("Direct Neon PostgreSQL URL (hidden): ").strip()
    try:
        url = make_url(raw)
        if (url.drivername != "postgresql" or not url.host or not url.host.endswith(".neon.tech")
                or "-pooler." in url.host or not url.database or not url.password
                or url.query.get("sslmode") not in ("require", "verify-full")):
            raise ValueError()
    except Exception:
        raise SystemExit("Expected a direct postgresql:// Neon URL with TLS.") from None
    os.environ.update(DATABASE_URL=raw, TWIGGY_CATALOG=str(archives[0].resolve()),
                      JWT_SECRET=token_hex(32), LLM_API_KEY="", REQUIRE_ORGANIZER="0")
    from .seed import seed, verify

    venues, dishes = verify()
    if len(venues) != 120 or len(dishes) != 3000 or "R001" not in venues or "D0001" not in dishes:
        raise SystemExit("Unexpected organizer catalog. No database changes made.")
    probe = create_engine(url.set(drivername="postgresql+psycopg"))
    try:
        if inspect(probe).get_table_names():
            raise SystemExit("Database already contains tables. Use a new empty database.")
        seed()
    except Exception as exc:
        raise SystemExit(f"Import failed ({type(exc).__name__}). Check the connection and database state.") from None
    finally:
        probe.dispose()
    print("Organizer catalog loaded. Use the same database for the web service.")


if __name__ == "__main__":
    main()
