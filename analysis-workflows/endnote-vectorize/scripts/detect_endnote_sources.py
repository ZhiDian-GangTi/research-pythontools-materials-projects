from __future__ import annotations

import argparse
import json
from pathlib import Path

from endnote_core import detect_endnote_sources, manifest_summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Detect EndNote libraries, exports, and linked PDFs.")
    parser.add_argument("--root", type=Path, required=True, help="Root directory to scan.")
    args = parser.parse_args()

    manifest = detect_endnote_sources(args.root.resolve())
    payload = {
        "summary": manifest_summary(manifest),
        "libraries": manifest["libraries"],
        "exports": manifest["exports"],
        "attachment_dirs": manifest["attachment_dirs"],
        "pdf_files": manifest["pdf_files"],
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
