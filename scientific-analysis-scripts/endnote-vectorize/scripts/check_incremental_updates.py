from __future__ import annotations

import argparse
import json
from pathlib import Path

from endnote_core import check_incremental_updates


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare current EndNote inputs with the stored source manifest.")
    parser.add_argument("--root", type=Path, required=True, help="Root directory containing EndNote inputs.")
    parser.add_argument("--output-dir", type=Path, required=True, help="Directory containing previous vector-store outputs.")
    args = parser.parse_args()

    report = check_incremental_updates(args.root.resolve(), args.output_dir.resolve())
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
