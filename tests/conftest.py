import os
import socket
import tempfile
import threading
import time
from pathlib import Path

import pytest
import uvicorn

temp = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = "sqlite:///" + (Path(temp.name) / "test.db").as_posix()
os.environ["JWT_SECRET"] = "local-test-only" * 3
os.environ["LLM_API_KEY"] = ""
os.environ["SECONDS_PER_STAGE"] = "1"
sock = socket.socket()
sock.bind(("127.0.0.1", 0))
os.environ["PUBLIC_URL"] = f"http://127.0.0.1:{sock.getsockname()[1]}"

from app.main import app
from app.db import engine


@pytest.fixture(scope="session", autouse=True)
def server():
    service = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
    thread = threading.Thread(target=service.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    for _ in range(200):
        if service.started:
            break
        time.sleep(.05)
    assert service.started
    yield
    service.should_exit = True
    thread.join(5)
    engine.dispose()
    temp.cleanup()
