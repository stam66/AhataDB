"""Install a wheel in a fresh venv, then build/validate outside the checkout offline.

Prepare the runtime wheelhouse with pip download --require-hashes beforehand.
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import venv
from pathlib import Path

from ahatadb.config import load_config
from ahatadb.generators.core import generate_core


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path)
    parser.add_argument("--wheelhouse", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    expected = generate_core(load_config()).dataset_id
    with tempfile.TemporaryDirectory(prefix="ahatadb-wheel-") as directory:
        scratch = Path(directory)
        venv.EnvBuilder(with_pip=True).create(scratch / "venv")
        python = scratch / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

        def run(arguments):
            return subprocess.run(
                [str(python), *arguments], cwd=scratch, check=True, capture_output=True, text=True
            ).stdout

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
                str(root / "requirements/runtime.txt"),
            ]
        )
        run(["-m", "pip", "install", "--no-index", "--no-deps", str(args.wheel.resolve())])
        offline_cli = """
import socket, sys
def blocked(*args, **kwargs): raise AssertionError('network forbidden in smoke test')
socket.socket.connect = blocked
socket.create_connection = blocked
from ahatadb.cli import main
raise SystemExit(main(sys.argv[1:]))
"""
        built = json.loads(run(["-I", "-c", offline_cli, "build", "--output", "Core.sqlite"]))
        validated = json.loads(run(["-I", "-c", offline_cli, "validate", "Core.sqlite"]))
        assert built["dataset_id"] == validated["dataset_id"] == expected
        assert validated["valid"]
        print(
            json.dumps(
                {
                    "wheel_smoke": "passed",
                    "offline": True,
                    "dataset_id": expected,
                    "python": sys.version.split()[0],
                },
                indent=2,
            )
        )


if __name__ == "__main__":
    main()
