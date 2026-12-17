import os
import socket

import pytest

from ahatadb.build.core import build_core
from ahatadb.config import load_config
from ahatadb.generators.core import generate_core


@pytest.fixture(scope="session", autouse=True)
def deny_network():
    def blocked(*args, **kwargs):
        raise AssertionError("network access is forbidden in the default test suite")

    original_connect = socket.socket.connect
    original_connect_ex = socket.socket.connect_ex
    original_create = socket.create_connection
    original_resolve = socket.getaddrinfo
    live = os.environ.get("AHATADB_TEST_SERVERS") == "1"

    def local_address(address):
        return isinstance(address, tuple) and address[0] in {"127.0.0.1", "::1", "localhost"}

    def connect(sock, address):
        if live and (sock.family == socket.AF_UNIX or local_address(address)):
            return original_connect(sock, address)
        return blocked()

    def connect_ex(sock, address):
        if live and (sock.family == socket.AF_UNIX or local_address(address)):
            return original_connect_ex(sock, address)
        return blocked()

    def create(address, *args, **kwargs):
        if live and local_address(address):
            return original_create(address, *args, **kwargs)
        return blocked()

    def resolve(host, *args, **kwargs):
        if live and host in {"127.0.0.1", "::1", "localhost"}:
            return original_resolve(host, *args, **kwargs)
        return blocked()

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(socket.socket, "connect", connect)
        patch.setattr(socket.socket, "connect_ex", connect_ex)
        patch.setattr(socket, "create_connection", create)
        patch.setattr(socket, "getaddrinfo", resolve)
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
