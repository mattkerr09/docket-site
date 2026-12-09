"""Check every file in a built site for internal markers."""

import argparse
from pathlib import Path


MARKERS = (
    b"~/ops",
    b"/Users/matthewkerr",
    b"kerr-ops",
    b"launch/ORG",
    b"HANDOFF",
    b"the CEO chat",
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    if not folder.is_dir():
        parser.error(f"not a directory: {folder}")

    found = False
    for path in sorted(folder.rglob("*")):
        if not path.is_file():
            continue
        with path.open("rb") as file:
            for line_number, line in enumerate(file, 1):
                for marker in MARKERS:
                    for _ in range(line.count(marker)):
                        print(f"{path}:{line_number}: {marker.decode('ascii')}")
                        found = True
    return int(found)


if __name__ == "__main__":
    raise SystemExit(main())
