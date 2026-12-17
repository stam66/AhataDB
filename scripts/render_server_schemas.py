"""Regenerate checked-in native DDL, or check it without rewriting files."""

import argparse
from pathlib import Path

from ahatadb.backends.render import ENGINES, render


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1] / "schema"
    for engine in ENGINES:
        for relative, text in render(engine).items():
            destination = root / engine / relative
            if args.check:
                if not destination.exists() or destination.read_text("utf-8") != text:
                    raise SystemExit(f"stale native schema: {destination}")
            else:
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_text(text, encoding="utf-8")
    print(
        "Native schemas match the audited renderer."
        if args.check
        else "Wrote PostgreSQL, MySQL and MariaDB schemas."
    )


if __name__ == "__main__":
    main()
