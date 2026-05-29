from __future__ import annotations

import argparse
import json
from pathlib import Path

from endnote_core import snapshot_endnote_sources


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a manifest snapshot of EndNote inputs.")
    parser.add_argument("--root", type=Path, required=True, help="Root directory containing EndNote inputs.")
    parser.add_argument("--output-dir", type=Path, required=True, help="Directory for manifests and optional copies.")
    parser.add_argument("--copy-exports", action="store_true", help="Copy XML and RIS exports into the snapshot folder.")
    parser.add_argument(
        "--copy-packaged-libraries",
        action="store_true",
        help="Copy .enlx and .enlp packaged libraries into the snapshot folder.",
    )
    args = parser.parse_args()

    report = snapshot_endnote_sources(
        args.root.resolve(),
        args.output_dir.resolve(),
        copy_exports=args.copy_exports,
        copy_packaged_libraries=args.copy_packaged_libraries,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
