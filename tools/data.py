#!/usr/bin/env python3
"""Where research-kit's data lives.

  data.py dir    print the data directory

The data directory is $RESEARCH_KIT_DATA, else $XDG_DATA_HOME/research-kit
(default ~/.local/share/research-kit). Empty variables count as unset.
Layout: profile.md at the top, shared by every skill; one folder per skill
(money/, ...), each written only by its own skill (see its SKILL.md).
The skills never commit or push it; versioning it is up to you.
"""
import argparse
import os
from pathlib import Path


def data_dir() -> Path:
    if custom := os.environ.get("RESEARCH_KIT_DATA"):
        return Path(custom).expanduser()
    return Path(os.environ.get("XDG_DATA_HOME") or "~/.local/share").expanduser() / "research-kit"


def main() -> None:
    parser = argparse.ArgumentParser(description="Where research-kit's data lives.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("dir", help="print the data directory")
    parser.parse_args()
    print(data_dir())


if __name__ == "__main__":
    main()
