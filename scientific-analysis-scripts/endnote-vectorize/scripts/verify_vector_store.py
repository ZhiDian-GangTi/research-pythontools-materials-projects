from __future__ import annotations

import argparse
import json
from pathlib import Path

from endnote_core import verify_vector_store


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify EndNote vector-store outputs.")
    parser.add_argument("--output-dir", type=Path, required=True, help="Directory containing vector-store outputs.")
    args = parser.parse_args()

    report = verify_vector_store(args.output_dir.resolve())
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
