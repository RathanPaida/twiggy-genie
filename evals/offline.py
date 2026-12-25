"""Start an isolated loopback service for practice evaluations and tests."""
import argparse
import logging
import os
import socket
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path

import uvicorn


def configure():
    """Call before importing app.config in a fresh process."""
    temp = tempfile.TemporaryDirectory()
    os.environ["DATABASE_URL"] = "sqlite:///" + (Path(temp.name) / "test.db").as_posix()
    os.environ["JWT_SECRET"] = "local-test-only" * 3
    os.environ.update(REQUIRE_ORGANIZER="0", LLM_API_KEY="", REDIS_URL="", EVAL_ENABLED="1", EVAL_ADMIN_KEY="", APP_ENV="local")
    os.environ["TWIGGY_CATALOG"] = os.getenv("OFFLINE_CATALOG", "")
    os.environ["SECONDS_PER_STAGE"] = "1"
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    os.environ["PUBLIC_URL"] = f"http://127.0.0.1:{sock.getsockname()[1]}"
    return temp, sock


@contextmanager
def server(temp, sock):
    from app.main import app
    from app.db import engine

    service = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
    thread = threading.Thread(target=service.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    try:
        for _ in range(200):
            if service.started or not thread.is_alive():
                break
            time.sleep(.05)
        if not service.started:
            raise RuntimeError("Offline service failed to start")
        yield
    finally:
        service.should_exit = True
        thread.join(5)
        sock.close()
        engine.dispose()
        temp.cleanup()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--generate", action="store_true", help="Run constrained local FLAN-T5 generation")
    parser.add_argument("--semantic", action="store_true", help="Run actual MiniLM inference")
    parser.add_argument("--catalog", help="Organizer ZIP or directory containing the three JSON files")
    args = parser.parse_args()
    os.environ["LOCAL_GENERATION"] = "1" if args.generate else "0"
    os.environ["SEMANTIC_SEARCH"] = "1" if args.semantic else "0"
    os.environ["OFFLINE_CATALOG"] = args.catalog or ""
    logging.basicConfig(level=logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    with server(*configure()):
        from evals.run import main
        raise SystemExit(main())
