"""Install a wheel outside the checkout and build native sets on local servers."""

import argparse
import json
import os
import subprocess
import tempfile
import uuid
import venv
from contextlib import closing
from pathlib import Path

from ahatadb.backends.server import ENGINES, Session
from ahatadb.model.snapshot import read_snapshot


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path)
    parser.add_argument("--wheelhouse", type=Path, required=True)
    parser.add_argument("--from-snapshot", type=Path, required=True)
    parser.add_argument("--engine", choices=ENGINES, action="append", required=True)
    args = parser.parse_args()
    expected = read_snapshot(args.from_snapshot).dataset_id
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix="ahatadb-native-wheel-") as directory:
        scratch = Path(directory)
        venv.EnvBuilder(with_pip=True).create(scratch / "venv")
        python = scratch / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

        def run(arguments):
            return subprocess.run(
                [str(python), *arguments], cwd=scratch, check=True, capture_output=True, text=True
            ).stdout

        for lock in ("media.txt", "servers.txt"):
            run(
                [
                    "-m",
                    "pip",
                    "install",
                    "--no-index",
                    "--find-links",
                    str(args.wheelhouse.resolve()),
                    "--require-hashes",
                    "-r",
                    str(root / "requirements" / lock),
                ]
            )
        run(["-m", "pip", "install", "--no-index", "--no-deps", str(args.wheel.resolve())])
        command = r"""
import os,sys,json,socket
engine=sys.argv[sys.argv.index('--engine')+1]
if engine=='postgresql':
    from psycopg.conninfo import conninfo_to_dict
    options=conninfo_to_dict(os.environ['AHATADB_POSTGRES_DSN'])
    hosts=options.get('host','').split(',')
    assert all(h.startswith('/') or h in {'127.0.0.1','::1','localhost'} for h in hosts)
    assert not options.get('hostaddr') or options['hostaddr'] in {'127.0.0.1','::1'}
else:
    options=json.loads(os.environ['AHATADB_'+engine.upper()+'_JSON'])
    host=options.get('unix_socket') or options.get('host','')
    assert host.startswith('/') or host in {'127.0.0.1','::1','localhost'}
connect=socket.socket.connect
create=socket.create_connection
resolve=socket.getaddrinfo
def local(sock,address):
    if sock.family==socket.AF_UNIX or address[0] in {'127.0.0.1','::1','localhost'}:
        return connect(sock,address)
    raise AssertionError('external network forbidden')
def local_create(address,*a,**k):
    assert address[0] in {'127.0.0.1','::1','localhost'}
    return create(address,*a,**k)
def local_resolve(host,*a,**k):
    assert host in {'127.0.0.1','::1','localhost'}
    return resolve(host,*a,**k)
socket.socket.connect=local
socket.create_connection=local_create
socket.getaddrinfo=local_resolve
from ahatadb.cli import main
raise SystemExit(main(sys.argv[1:]))
"""
        for engine in args.engine:
            prefix = "wheel_" + uuid.uuid4().hex[:12]
            created = []
            try:
                report = json.loads(
                    run(
                        [
                            "-I",
                            "-c",
                            command,
                            "build-server-set",
                            "--engine",
                            engine,
                            "--from-snapshot",
                            str(args.from_snapshot.resolve()),
                            "--prefix",
                            prefix,
                        ]
                    )
                )
                assert report["dataset_id"] == expected and len(report["distributions"]) == 6
                created = [d["namespace"] for d in report["distributions"]]
                for namespace in created:
                    checked = json.loads(
                        run(
                            [
                                "-I",
                                "-c",
                                command,
                                "validate-server",
                                "--engine",
                                engine,
                                "--namespace",
                                namespace,
                            ]
                        )
                    )
                    assert checked["valid"] and checked["dataset_id"] == expected
                print(f"Installed wheel native conformance passed: {engine}", flush=True)
            finally:
                if created:
                    with closing(Session(engine)) as session:
                        for namespace in reversed(created):
                            session.drop_owned(namespace)


if __name__ == "__main__":
    main()
