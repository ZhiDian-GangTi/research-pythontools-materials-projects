---
name: endnote-vectorize
description: Use this skill when the user wants to detect EndNote libraries or exports, create local metadata and full-text vector stores, index linked PDFs, or manage incremental updates for EndNote-based literature search and RAG workflows.
---

# EndNote Vectorize

## Overview

This skill turns EndNote exports plus linked PDFs into local JSON vector stores for semantic search, RAG, and literature mining.

Prefer this skill when the user has EndNote files such as `.enl`, `.enlx`, `.enlp`, `.xml`, `.ris`, or an EndNote `.Data\PDF` attachment folder and wants a repeatable indexing workflow.

## Safety Model

- Treat EndNote inputs as read-only.
- Never modify `.enl`, `.enlx`, `.enlp`, or files inside `.Data\PDF`.
- If the user only has a live `.enl` library, recommend making a safe EndNote copy or compressed library first. Read [references/endnote-sources.md](references/endnote-sources.md) before proceeding.
- For automated indexing, prefer exported `XML` or `RIS` metadata plus attachment PDFs.

## Workflow Decision Tree

1. Detect candidate sources:
   `python scripts/detect_endnote_sources.py --root <folder>`
2. If the user only has a live EndNote library:
   read [references/endnote-sources.md](references/endnote-sources.md) and explain the safe export/copy options.
3. Create a source snapshot and manifest:
   `python scripts/snapshot_endnote_sources.py --root <folder> --output-dir <out>`
4. Build metadata vectors from `XML` / `RIS` exports or directly from `.enl` SQLite metadata:
   `python scripts/build_metadata_vectors.py --root <folder> --output-dir <out>`
5. Build full-text vectors from linked PDFs:
   `python scripts/build_fulltext_vectors.py --root <folder> --output-dir <out>`
6. Before updating an existing store, check source changes:
   `python scripts/check_incremental_updates.py --root <folder> --output-dir <out>`
7. Only after the user confirms, apply updates:
   `python scripts/apply_incremental_updates.py --root <folder> --output-dir <out> --confirm`
8. Verify final outputs:
   `python scripts/verify_vector_store.py --output-dir <out>`

## Recommended Inputs

- Fastest metadata source in practice: a local `.enl` library plus its `.Data\PDF` folder.
- Best portable metadata source: EndNote `XML (.xml)` export.
- Good interoperable metadata source: `RefMan (RIS) Export` saved as plain text, typically `.ris` or `.txt`.
- Best full-text source: PDFs in the EndNote library's `.Data\PDF` folder or absolute attachment paths captured in exported metadata.

If the user needs exact EndNote backup semantics, read [references/endnote-sources.md](references/endnote-sources.md).

## Output Files

The scripts write these files under the chosen output directory:

- `endnote_source_manifest.json`
- `metadata_records.json`
- `metadata_vectors.json`
- `fulltext_vectors.json`
- `vector_store_metadata.json`
- `incremental_update_report.json` when updates are checked

Read [references/output-schema.md](references/output-schema.md) when the user asks about file formats or wants to integrate these outputs into another pipeline.

## Script Notes

- The scripts can parse metadata from `.enl` directly because EndNote libraries use SQLite under the hood.
- The scripts prefer `sentence-transformers` for embeddings when available.
- If embedding packages are unavailable, they fall back to deterministic hashed vectors so the workflow still runs.
- Full-text extraction prefers `PyMuPDF` and falls back to `pypdf`.
- Incremental apply is implemented as a safe rebuild from the current source snapshot after showing the diff first.

## Common Commands

```powershell
python scripts/detect_endnote_sources.py --root "D:\Literature"
python scripts/snapshot_endnote_sources.py --root "D:\Literature" --output-dir "D:\endnote_vectors"
python scripts/build_metadata_vectors.py --root "D:\Literature" --output-dir "D:\endnote_vectors"
python scripts/build_fulltext_vectors.py --root "D:\Literature" --output-dir "D:\endnote_vectors"
python scripts/check_incremental_updates.py --root "D:\Literature" --output-dir "D:\endnote_vectors"
python scripts/apply_incremental_updates.py --root "D:\Literature" --output-dir "D:\endnote_vectors" --confirm
python scripts/verify_vector_store.py --output-dir "D:\endnote_vectors"
```

## When To Read References

- Read [references/endnote-sources.md](references/endnote-sources.md) when the user asks how EndNote libraries, compressed libraries, attachments, or exports should be handled safely.
- Read [references/output-schema.md](references/output-schema.md) when the user wants to consume the produced JSON files programmatically.
