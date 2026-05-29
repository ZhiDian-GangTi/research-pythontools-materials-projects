from __future__ import annotations

import argparse
import json
from pathlib import Path

from endnote_core import DEFAULT_MODEL_NAME, DEFAULT_VECTOR_DIMENSION, apply_incremental_updates


def main() -> int:
    parser = argparse.ArgumentParser(description="Apply EndNote source updates by rebuilding from the current snapshot.")
    parser.add_argument("--root", type=Path, required=True, help="Root directory containing EndNote inputs.")
    parser.add_argument("--output-dir", type=Path, required=True, help="Directory containing previous vector-store outputs.")
    parser.add_argument("--confirm", action="store_true", help="Required to rebuild after change detection.")
    parser.add_argument("--model-name", default=DEFAULT_MODEL_NAME, help="Embedding model name.")
    parser.add_argument("--vector-dimension", type=int, default=DEFAULT_VECTOR_DIMENSION, help="Fallback vector size.")
    parser.add_argument("--chunk-size", type=int, default=220, help="Approximate words per full-text chunk.")
    parser.add_argument("--chunk-overlap", type=int, default=40, help="Word overlap between chunks.")
    args = parser.parse_args()

    report = apply_incremental_updates(
        args.root.resolve(),
        args.output_dir.resolve(),
        confirm=args.confirm,
        model_name=args.model_name,
        vector_dimension=args.vector_dimension,
        chunk_size=args.chunk_size,
        chunk_overlap=args.chunk_overlap,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
