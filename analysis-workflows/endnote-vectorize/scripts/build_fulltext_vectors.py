from __future__ import annotations

import argparse
import json
from pathlib import Path

from endnote_core import DEFAULT_MODEL_NAME, DEFAULT_VECTOR_DIMENSION, build_fulltext_vectors


def main() -> int:
    parser = argparse.ArgumentParser(description="Build full-text vectors from EndNote-linked PDFs.")
    parser.add_argument("--root", type=Path, required=True, help="Root directory containing EndNote inputs.")
    parser.add_argument("--output-dir", type=Path, required=True, help="Directory for vector-store outputs.")
    parser.add_argument("--model-name", default=DEFAULT_MODEL_NAME, help="Embedding model name.")
    parser.add_argument("--vector-dimension", type=int, default=DEFAULT_VECTOR_DIMENSION, help="Fallback vector size.")
    parser.add_argument("--chunk-size", type=int, default=220, help="Approximate words per full-text chunk.")
    parser.add_argument("--chunk-overlap", type=int, default=40, help="Word overlap between chunks.")
    args = parser.parse_args()

    report = build_fulltext_vectors(
        args.root.resolve(),
        args.output_dir.resolve(),
        model_name=args.model_name,
        vector_dimension=args.vector_dimension,
        chunk_size=args.chunk_size,
        chunk_overlap=args.chunk_overlap,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
