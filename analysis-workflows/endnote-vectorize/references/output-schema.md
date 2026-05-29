# Output Schema

The EndNote vectorization scripts write several JSON files.

## endnote_source_manifest.json

Snapshot of detected sources:

- `root`
- `generated_at`
- `libraries`
- `exports`
- `attachment_dirs`
- `pdf_files`

Each source entry includes path, size, mtime, and a content fingerprint.

## metadata_records.json

Normalized records parsed from `XML` or `RIS`:

- `record_id`
- `source_file`
- `source_format`
- `title`
- `authors`
- `year`
- `journal`
- `abstract`
- `keywords`
- `doi`
- `urls`
- `attachment_candidates`
- `resolved_pdf_paths`

When the source is `.enl`, records are read from the EndNote SQLite library and linked to attachments using the `file_res` table.

## metadata_vectors.json

One vector per normalized record:

- `record_id`
- `source_file`
- `fingerprint`
- `text`
- `vector`
- `metadata`

## fulltext_vectors.json

Chunk-level vectors extracted from PDFs:

- `doc_id`
- `chunk_id`
- `pdf_path`
- `source_record_ids`
- `text`
- `vector`
- `metadata`

## vector_store_metadata.json

High-level run summary:

- embedding backend and model
- vector dimension
- metadata record count
- PDF count
- full-text chunk count
- last build timestamps

## incremental_update_report.json

Diff between the latest detected sources and the previously stored manifest:

- `libraries`
- `exports`
- `pdf_files`
- each category split into `added`, `modified`, and `deleted`
- `requires_rebuild`
