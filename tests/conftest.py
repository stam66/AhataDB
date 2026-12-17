import socket

import pytest

from ahatadb.build.core import build_core
from ahatadb.config import load_config
from ahatadb.generators.core import generate_core


@pytest.fixture(scope="session", autouse=True)
def deny_network():
    def blocked(*args, **kwargs):
        raise AssertionError("network access is forbidden in the default test suite")

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(socket.socket, "connect", blocked)
        patch.setattr(socket.socket, "connect_ex", blocked)
        patch.setattr(socket, "create_connection", blocked)
        patch.setattr(socket, "getaddrinfo", blocked)
        yield


@pytest.fixture(scope="session")
def tiny_config():
    return load_config("tiny")


@pytest.fixture(scope="session")
def snapshot(tiny_config):
    return generate_core(tiny_config)


@pytest.fixture
def database(tmp_path, snapshot):
    path = tmp_path / "AhataCore.sqlite"
    build_core(snapshot, path)
    return path
