import pytest

from evals.offline import configure, server

# Set the database, port and offline credentials before test modules import app.
environment = configure()


@pytest.fixture(scope="session", autouse=True)
def offline_server():
    with server(*environment):
        yield
