from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sqlite3
import shutil
import unicodedata
import xml.etree.ElementTree as et
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import unquote


DEFAULT_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
DEFAULT_VECTOR_DIMENSION = 256
PDF_GLOB = "*.pdf"
RIS_PATTERN = re.compile(r"^([A-Z0-9]{2})  - ?(.*)$")
YEAR_PATTERN = re.compile(r"(19|20)\d{2}")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def normalize_whitespace(text: str | None) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def normalize_string(text: str) -> str:
    value = unicodedata.normalize("NFKD", text)
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return normalize_whitespace(value.lower())


def slugify(text: str) -> str:
    normalized = normalize_string(text)
    normalized = re.sub(r"[^a-z0-9]+", "-", normalized)
    normalized = normalized.strip("-")
    return normalized or "item"


def unique_preserve_order(values: list[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        normalized = normalize_whitespace(value)
        if not normalized:
            continue
        marker = normalize_string(normalized)
        if marker in seen:
            continue
        seen.add(marker)
        result.append(normalized)
    return result


def ensure_output_dir(output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir


def configure_local_ml_runtime(runtime_root: Path) -> dict[str, str]:
    runtime_root = runtime_root.resolve()
    hf_home = runtime_root / ".hf_home"
    transformers_cache = hf_home / "transformers"
    sentence_cache = hf_home / "sentence_transformers"
    temp_root = runtime_root / ".tmp"

    hf_home.mkdir(parents=True, exist_ok=True)
    transformers_cache.mkdir(parents=True, exist_ok=True)
    sentence_cache.mkdir(parents=True, exist_ok=True)
    temp_root.mkdir(parents=True, exist_ok=True)

    values = {
        "HF_HOME": str(hf_home),
        "TRANSFORMERS_CACHE": str(transformers_cache),
        "SENTENCE_TRANSFORMERS_HOME": str(sentence_cache),
        "TMP": str(temp_root),
        "TEMP": str(temp_root),
        # On Windows without developer-mode symlink privileges, force the
        # fallback cache layout documented by Hugging Face.
        "HF_HUB_DISABLE_SYMLINKS": "1",
        "HF_HUB_DISABLE_SYMLINKS_WARNING": "1",
    }
    for key, value in values.items():
        os.environ.setdefault(key, value)
    return values


def save_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def fingerprint_entry(path: Path, *, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    stat = path.stat()
    payload = {
        "path": str(path.resolve()),
        "size": stat.st_size,
        "mtime": stat.st_mtime,
        "sha256": file_sha256(path),
    }
    if extra:
        payload.update(extra)
    return payload


def local_name(tag: str) -> str:
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def detect_endnote_sources(root: Path) -> dict[str, Any]:
    root = root.resolve()
    libraries: list[dict[str, Any]] = []
    exports: list[dict[str, Any]] = []
    attachment_dirs: list[dict[str, Any]] = []
    pdf_files: list[dict[str, Any]] = []

    seen_attachment_dirs: set[Path] = set()
    seen_pdfs: set[Path] = set()

    for path in sorted(root.rglob("*.enl")):
        data_dir = path.with_suffix(".Data")
        attachment_dir = data_dir / "PDF"
        extra = {
            "type": "library",
            "data_dir": str(data_dir.resolve()) if data_dir.exists() else None,
            "attachment_dir": str(attachment_dir.resolve()) if attachment_dir.exists() else None,
        }
        libraries.append(fingerprint_entry(path, extra=extra))
        if attachment_dir.exists():
            seen_attachment_dirs.add(attachment_dir.resolve())

    for suffix, library_type in (("*.enlx", "compressed-library"), ("*.enlp", "packaged-library")):
        for path in sorted(root.rglob(suffix)):
            libraries.append(fingerprint_entry(path, extra={"type": library_type}))

    for suffix, export_format in (("*.xml", "xml"), ("*.ris", "ris")):
        for path in sorted(root.rglob(suffix)):
            exports.append(fingerprint_entry(path, extra={"format": export_format}))

    for attachment_dir in sorted(seen_attachment_dirs):
        attachment_dirs.append(
            {
                "path": str(attachment_dir),
                "kind": "library-pdf-dir",
            }
        )
        for pdf_path in sorted(attachment_dir.rglob(PDF_GLOB)):
            pdf_resolved = pdf_path.resolve()
            if pdf_resolved in seen_pdfs:
                continue
            seen_pdfs.add(pdf_resolved)
            pdf_files.append(fingerprint_entry(pdf_resolved))

    recommendations: list[str] = []
    if libraries and not exports:
        recommendations.append(
            "Detected EndNote libraries but no XML/RIS exports. Prefer exporting metadata before vectorization."
        )
    if not libraries and not exports and not pdf_files:
        recommendations.append("No EndNote libraries, exports, or PDFs were detected under the selected root.")

    return {
        "root": str(root),
        "generated_at": utc_now_iso(),
        "libraries": libraries,
        "exports": exports,
        "attachment_dirs": attachment_dirs,
        "pdf_files": pdf_files,
        "recommendations": recommendations,
    }


def source_manifest_path(output_dir: Path) -> Path:
    return output_dir / "endnote_source_manifest.json"


def vector_metadata_path(output_dir: Path) -> Path:
    return output_dir / "vector_store_metadata.json"


def metadata_records_path(output_dir: Path) -> Path:
    return output_dir / "metadata_records.json"


def metadata_vectors_path(output_dir: Path) -> Path:
    return output_dir / "metadata_vectors.json"


def fulltext_vectors_path(output_dir: Path) -> Path:
    return output_dir / "fulltext_vectors.json"


def incremental_report_path(output_dir: Path) -> Path:
    return output_dir / "incremental_update_report.json"


def snapshot_endnote_sources(
    root: Path,
    output_dir: Path,
    *,
    copy_exports: bool = False,
    copy_packaged_libraries: bool = False,
) -> dict[str, Any]:
    output_dir = ensure_output_dir(output_dir.resolve())
    manifest = detect_endnote_sources(root.resolve())
    save_json(source_manifest_path(output_dir), manifest)

    copied_exports: list[str] = []
    copied_packages: list[str] = []
    snapshot_dir = output_dir / "snapshots"

    if copy_exports or copy_packaged_libraries:
        snapshot_dir.mkdir(parents=True, exist_ok=True)

    if copy_exports:
        export_dir = snapshot_dir / "exports"
        export_dir.mkdir(parents=True, exist_ok=True)
        for export_entry in manifest["exports"]:
            source = Path(export_entry["path"])
            target = export_dir / source.name
            shutil.copy2(source, target)
            copied_exports.append(str(target))

    if copy_packaged_libraries:
        package_dir = snapshot_dir / "packaged_libraries"
        package_dir.mkdir(parents=True, exist_ok=True)
        for library_entry in manifest["libraries"]:
            if library_entry.get("type") not in {"compressed-library", "packaged-library"}:
                continue
            source = Path(library_entry["path"])
            target = package_dir / source.name
            shutil.copy2(source, target)
            copied_packages.append(str(target))

    return {
        "manifest_file": str(source_manifest_path(output_dir)),
        "copied_exports": copied_exports,
        "copied_packaged_libraries": copied_packages,
        "summary": manifest_summary(manifest),
    }


def manifest_summary(manifest: dict[str, Any]) -> dict[str, Any]:
    return {
        "root": manifest["root"],
        "library_count": len(manifest.get("libraries", [])),
        "export_count": len(manifest.get("exports", [])),
        "attachment_dir_count": len(manifest.get("attachment_dirs", [])),
        "pdf_count": len(manifest.get("pdf_files", [])),
        "recommendations": manifest.get("recommendations", []),
    }


def split_attachment_values(raw_values: list[str]) -> list[str]:
    result: list[str] = []
    for raw in raw_values:
        for part in re.split(r"[;\n\r]+", raw):
            cleaned = normalize_whitespace(part)
            if cleaned:
                result.append(cleaned)
    return unique_preserve_order(result)


def normalize_attachment_candidate(value: str) -> str:
    cleaned = value.strip().strip('"').strip("'")
    cleaned = unquote(cleaned)
    cleaned = cleaned.replace("file:///", "")
    cleaned = cleaned.replace("file://", "")
    cleaned = cleaned.replace("file:", "")
    cleaned = cleaned.strip()
    if re.match(r"^/[A-Za-z]:/", cleaned):
        cleaned = cleaned[1:]
    return cleaned


def extract_pdf_candidates(values: list[str]) -> list[str]:
    candidates = []
    for value in values:
        normalized = normalize_attachment_candidate(value)
        if ".pdf" in normalized.lower():
            candidates.append(normalized)
    return unique_preserve_order(candidates)


def first_present(mapping: dict[str, list[str]], keys: list[str]) -> str:
    for key in keys:
        values = mapping.get(key, [])
        if values:
            return normalize_whitespace(values[0])
    return ""


def all_present(mapping: dict[str, list[str]], keys: list[str]) -> list[str]:
    values: list[str] = []
    for key in keys:
        values.extend(mapping.get(key, []))
    return unique_preserve_order(values)


def infer_record_id(raw_id: str, source_file: Path, index: int) -> str:
    candidate = normalize_whitespace(raw_id)
    if candidate:
        return candidate
    return f"{source_file.stem}:{index}"


def normalize_ris_record(source_file: Path, index: int, fields: dict[str, list[str]]) -> dict[str, Any]:
    attachments = extract_pdf_candidates(
        all_present(fields, ["L1", "L2", "L4", "UR", "N1"])
    )
    year = first_present(fields, ["PY", "Y1", "DA"])
    year_match = YEAR_PATTERN.search(year)
    year = year_match.group(0) if year_match else year
    record_id = infer_record_id(first_present(fields, ["ID", "M1", "CN"]), source_file, index)

    return {
        "record_id": record_id,
        "source_file": str(source_file.resolve()),
        "source_format": "ris",
        "record_type": first_present(fields, ["TY"]),
        "title": first_present(fields, ["TI", "T1", "CT"]),
        "authors": all_present(fields, ["AU", "A1", "A2", "A3"]),
        "year": year,
        "journal": first_present(fields, ["JO", "JF", "JA", "T2"]),
        "abstract": first_present(fields, ["AB", "N2"]),
        "keywords": all_present(fields, ["KW"]),
        "doi": first_present(fields, ["DO", "M3"]),
        "urls": all_present(fields, ["UR"]),
        "attachment_candidates": attachments,
        "raw_fields": fields,
    }


def parse_ris_file(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    current: dict[str, list[str]] = {}
    last_tag = ""
    index = 0

    for raw_line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        match = RIS_PATTERN.match(raw_line)
        if not match:
            if last_tag and raw_line.strip():
                current.setdefault(last_tag, []).append(normalize_whitespace(raw_line))
            continue
        tag, value = match.groups()
        value = normalize_whitespace(value)
        if tag == "TY" and current:
            index += 1
            records.append(normalize_ris_record(path, index, current))
            current = {}
        if tag == "ER":
            if current:
                index += 1
                records.append(normalize_ris_record(path, index, current))
            current = {}
            last_tag = ""
            continue
        current.setdefault(tag, []).append(value)
        last_tag = tag

    if current:
        index += 1
        records.append(normalize_ris_record(path, index, current))

    return records


def collect_xml_leaf_values(element: et.Element, prefix: str = "") -> list[tuple[str, str]]:
    path_name = local_name(element.tag)
    full_path = f"{prefix}/{path_name}" if prefix else path_name
    children = [child for child in element if isinstance(child.tag, str)]

    if not children:
        text = normalize_whitespace(" ".join(element.itertext()))
        return [(full_path, text)] if text else []

    values: list[tuple[str, str]] = []
    inline_text = normalize_whitespace(element.text)
    if inline_text:
        values.append((full_path, inline_text))
    for child in children:
        values.extend(collect_xml_leaf_values(child, full_path))
    return values


def pick_xml_first(pairs: list[tuple[str, str]], suffixes: list[str]) -> str:
    for suffix in suffixes:
        for path, value in pairs:
            if path.endswith(suffix) and value:
                return value
    return ""


def pick_xml_all(pairs: list[tuple[str, str]], suffixes: list[str]) -> list[str]:
    values: list[str] = []
    for suffix in suffixes:
        for path, value in pairs:
            if path.endswith(suffix) and value:
                values.append(value)
    return unique_preserve_order(values)


def normalize_xml_record(source_file: Path, index: int, element: et.Element) -> dict[str, Any]:
    pairs = collect_xml_leaf_values(element)
    attachment_candidates = extract_pdf_candidates(
        [
            value
            for path, value in pairs
            if ".pdf" in value.lower()
            or "file-attachment" in path
            or path.endswith("attachments/attachment")
            or path.endswith("related-urls/url")
        ]
    )

    year = pick_xml_first(
        pairs,
        [
            "record/dates/year",
            "record/ref-date/year",
            "record/year",
        ],
    )
    year_match = YEAR_PATTERN.search(year)
    year = year_match.group(0) if year_match else year

    record_id = infer_record_id(
        pick_xml_first(
            pairs,
            [
                "record/rec-number",
                "record/record-number",
                "record/record-id",
                "record/source-app-id",
                "record/accession-number",
            ],
        ),
        source_file,
        index,
    )

    authors = unique_preserve_order(
        [
            value
            for path, value in pairs
            if ("/authors/" in path and (path.endswith("/style") or path.endswith("/author")))
            or path.endswith("contributors/authors/author/style")
            or path.endswith("contributors/authors/author")
        ]
    )
    keywords = unique_preserve_order(
        [value for path, value in pairs if "/keywords/" in path or path.endswith("/keyword")]
    )
    urls = unique_preserve_order(
        [value for path, value in pairs if path.endswith("/url") and value.startswith(("http://", "https://"))]
    )

    return {
        "record_id": record_id,
        "source_file": str(source_file.resolve()),
        "source_format": "xml",
        "record_type": pick_xml_first(pairs, ["record/ref-type/style", "record/ref-type/name", "record/ref-type"]),
        "title": pick_xml_first(
            pairs,
            [
                "record/titles/title",
                "record/title",
                "record/titles/secondary-title",
                "record/secondary-title",
            ],
        ),
        "authors": authors,
        "year": year,
        "journal": pick_xml_first(
            pairs,
            [
                "record/periodical/full-title",
                "record/secondary-title",
                "record/full-title",
                "record/journal",
            ],
        ),
        "abstract": pick_xml_first(pairs, ["record/abstract", "record/notes", "record/research-notes"]),
        "keywords": keywords,
        "doi": pick_xml_first(
            pairs,
            [
                "record/electronic-resource-num",
                "record/doi",
            ],
        ),
        "urls": urls,
        "attachment_candidates": attachment_candidates,
        "raw_fields": {path: value for path, value in pairs},
    }


def parse_endnote_xml(path: Path) -> list[dict[str, Any]]:
    try:
        tree = et.parse(path)
    except et.ParseError as exc:
        raise RuntimeError(f"Failed to parse XML export: {path}") from exc

    record_elements = [element for element in tree.iter() if local_name(element.tag) == "record"]
    records: list[dict[str, Any]] = []
    for index, record_element in enumerate(record_elements, start=1):
        records.append(normalize_xml_record(path, index, record_element))
    return records


def collect_records_from_exports(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for export_entry in manifest.get("exports", []):
        source_file = Path(export_entry["path"])
        export_format = export_entry.get("format")
        if export_format == "ris":
            records.extend(parse_ris_file(source_file))
        elif export_format == "xml":
            records.extend(parse_endnote_xml(source_file))
    return records


def parse_endnote_library(path: Path, library_entry: dict[str, Any]) -> list[dict[str, Any]]:
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.text_factory = lambda b: b.decode("utf-8", errors="ignore")
    try:
        cur = conn.cursor()
        query = """
        SELECT
            refs.id,
            refs.reference_type,
            refs.author,
            refs.year,
            refs.title,
            refs.secondary_title,
            refs.abstract,
            refs.keywords,
            refs.url,
            refs.electronic_resource_number,
            refs.notes,
            refs.research_notes,
            refs.accession_number,
            refs.publisher,
            refs.place_published,
            refs.label,
            refs.last_modified_date,
            refs.added_to_library,
            refs.record_last_updated,
            GROUP_CONCAT(file_res.file_path, '||') AS attachment_paths
        FROM refs
        LEFT JOIN file_res ON file_res.refs_id = refs.id
        WHERE refs.trash_state = 0
        GROUP BY refs.id
        ORDER BY refs.id
        """
        cur.execute(query)
        rows = cur.fetchall()
    finally:
        conn.close()

    records: list[dict[str, Any]] = []
    attachment_dir = Path(library_entry["attachment_dir"]) if library_entry.get("attachment_dir") else None

    for row in rows:
        authors = split_attachment_values([row["author"]]) if row["author"] else []
        keywords = split_attachment_values([row["keywords"]]) if row["keywords"] else []
        attachment_candidates = []
        if row["attachment_paths"]:
            for part in str(row["attachment_paths"]).split("||"):
                cleaned = normalize_whitespace(part)
                if cleaned:
                    attachment_candidates.append(cleaned)
                    if attachment_dir is not None:
                        attachment_candidates.append(str((attachment_dir / part).resolve()))
        record = {
            "record_id": str(row["id"]),
            "source_file": str(path.resolve()),
            "source_format": "enl",
            "record_type": str(row["reference_type"]),
            "title": normalize_whitespace(row["title"]),
            "authors": unique_preserve_order(authors),
            "year": normalize_whitespace(row["year"]),
            "journal": normalize_whitespace(row["secondary_title"]),
            "abstract": normalize_whitespace(row["abstract"] or row["research_notes"] or row["notes"]),
            "keywords": unique_preserve_order(keywords),
            "doi": normalize_whitespace(row["electronic_resource_number"]),
            "urls": unique_preserve_order(split_attachment_values([row["url"]])) if row["url"] else [],
            "attachment_candidates": unique_preserve_order(attachment_candidates),
            "raw_fields": {
                "accession_number": normalize_whitespace(row["accession_number"]),
                "publisher": normalize_whitespace(row["publisher"]),
                "place_published": normalize_whitespace(row["place_published"]),
                "label": normalize_whitespace(row["label"]),
                "last_modified_date": normalize_whitespace(row["last_modified_date"]),
                "added_to_library": row["added_to_library"],
                "record_last_updated": row["record_last_updated"],
            },
        }
        records.append(record)
    return records


def collect_records(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    records = collect_records_from_exports(manifest)
    if records:
        return records

    for library_entry in manifest.get("libraries", []):
        if library_entry.get("type") == "library":
            return parse_endnote_library(Path(library_entry["path"]), library_entry)
    return []


def build_record_text(record: dict[str, Any]) -> str:
    lines = [
        f"Title: {record.get('title', '')}",
        f"Authors: {'; '.join(record.get('authors', []))}",
        f"Year: {record.get('year', '')}",
        f"Journal: {record.get('journal', '')}",
        f"DOI: {record.get('doi', '')}",
        f"Keywords: {'; '.join(record.get('keywords', []))}",
        f"Abstract: {record.get('abstract', '')}",
    ]
    return "\n".join(line for line in lines if normalize_whitespace(line.split(":", 1)[-1]))


class Embedder:
    def __init__(self, model_name: str = DEFAULT_MODEL_NAME, dimension: int = DEFAULT_VECTOR_DIMENSION) -> None:
        self.model_name = model_name
        self.dimension = dimension
        self.backend = "hashed-fallback"
        self._model = None

        try:
            from sentence_transformers import SentenceTransformer
        except Exception:
            return

        try:
            self._model = SentenceTransformer(model_name)
            self.backend = "sentence-transformers"
        except Exception:
            self._model = None

    def encode(self, texts: list[str]) -> list[list[float]]:
        if self._model is not None:
            vectors = self._model.encode(texts, normalize_embeddings=True).tolist()
            return [list(map(float, vector)) for vector in vectors]
        return [hashed_vector(text, self.dimension) for text in texts]


def hashed_vector(text: str, dimension: int) -> list[float]:
    values = [0.0] * dimension
    tokens = re.findall(r"[A-Za-z0-9_]+", normalize_string(text))
    if not tokens:
        return values
    for token in tokens:
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=16).digest()
        index = int.from_bytes(digest[:4], "big") % dimension
        sign = -1.0 if digest[4] % 2 else 1.0
        weight = 1.0 + (digest[5] / 255.0)
        values[index] += sign * weight
    norm = math.sqrt(sum(item * item for item in values)) or 1.0
    return [round(item / norm, 8) for item in values]


def candidate_attachment_dirs(manifest: dict[str, Any]) -> list[Path]:
    return [Path(entry["path"]) for entry in manifest.get("attachment_dirs", [])]


def resolve_attachment_candidates(
    raw_candidates: list[str],
    source_file: Path,
    attachment_dirs: list[Path],
) -> list[str]:
    resolved: list[str] = []

    for candidate in raw_candidates:
        normalized = normalize_attachment_candidate(candidate)
        if not normalized:
            continue

        path_candidate = Path(normalized)
        possible_paths: list[Path] = []

        if path_candidate.is_absolute():
            possible_paths.append(path_candidate)
        else:
            possible_paths.append((source_file.parent / normalized).resolve())
            possible_paths.append(Path(normalized).resolve())

        for possible_path in possible_paths:
            if possible_path.exists() and possible_path.suffix.lower() == ".pdf":
                resolved.append(str(possible_path.resolve()))

        filename = path_candidate.name
        if filename:
            for attachment_dir in attachment_dirs:
                for pdf_path in attachment_dir.rglob(filename):
                    if pdf_path.suffix.lower() == ".pdf":
                        resolved.append(str(pdf_path.resolve()))

    return unique_preserve_order(resolved)


def attach_resolved_pdf_paths(records: list[dict[str, Any]], manifest: dict[str, Any]) -> list[dict[str, Any]]:
    attachment_dirs = candidate_attachment_dirs(manifest)
    enriched: list[dict[str, Any]] = []
    for record in records:
        source_file = Path(record["source_file"])
        resolved = resolve_attachment_candidates(record.get("attachment_candidates", []), source_file, attachment_dirs)
        enriched_record = dict(record)
        enriched_record["resolved_pdf_paths"] = resolved
        enriched.append(enriched_record)
    return enriched


def update_vector_store_metadata(output_dir: Path, payload: dict[str, Any]) -> dict[str, Any]:
    metadata = load_json(vector_metadata_path(output_dir), {})
    metadata.update(payload)
    save_json(vector_metadata_path(output_dir), metadata)
    return metadata


def build_metadata_vectors(
    root: Path,
    output_dir: Path,
    *,
    model_name: str = DEFAULT_MODEL_NAME,
    vector_dimension: int = DEFAULT_VECTOR_DIMENSION,
) -> dict[str, Any]:
    root = root.resolve()
    output_dir = ensure_output_dir(output_dir.resolve())
    configure_local_ml_runtime(output_dir)
    manifest = detect_endnote_sources(root)
    save_json(source_manifest_path(output_dir), manifest)

    records = collect_records(manifest)
    if not records:
        raise RuntimeError(
            "No EndNote metadata sources were found. Provide XML/RIS exports or a local .enl library, then rerun this build."
        )

    records = attach_resolved_pdf_paths(records, manifest)
    embedder = Embedder(model_name=model_name, dimension=vector_dimension)
    texts = [build_record_text(record) for record in records]
    vectors = embedder.encode(texts)

    entries = []
    for record, text, vector in zip(records, texts, vectors):
        fingerprint = hashlib.sha256(f"{record['source_file']}::{record['record_id']}::{text}".encode("utf-8")).hexdigest()
        entries.append(
            {
                "record_id": record["record_id"],
                "source_file": record["source_file"],
                "source_format": record["source_format"],
                "fingerprint": fingerprint,
                "text": text,
                "vector": vector,
                "metadata": {
                    "record_type": record.get("record_type"),
                    "title": record.get("title"),
                    "authors": record.get("authors", []),
                    "year": record.get("year"),
                    "journal": record.get("journal"),
                    "doi": record.get("doi"),
                    "keywords": record.get("keywords", []),
                    "urls": record.get("urls", []),
                    "resolved_pdf_paths": record.get("resolved_pdf_paths", []),
                },
            }
        )

    save_json(metadata_records_path(output_dir), records)
    save_json(metadata_vectors_path(output_dir), entries)

    metadata = update_vector_store_metadata(
        output_dir,
        {
            "generated_at": utc_now_iso(),
            "root": str(root),
            "embedding_backend": embedder.backend,
            "embedding_model": embedder.model_name,
            "embedding_dimension": len(entries[0]["vector"]) if entries else vector_dimension,
            "metadata_record_count": len(records),
            "metadata_vector_count": len(entries),
            "export_count": len(manifest.get("exports", [])),
        },
    )
    return {
        "records": len(records),
        "vectors": len(entries),
        "metadata_file": str(metadata_vectors_path(output_dir)),
        "metadata_backend": metadata["embedding_backend"],
    }


def extract_pdf_text(path: Path) -> str:
    try:
        import fitz  # type: ignore

        document = fitz.open(path)
        try:
            return normalize_whitespace("\n".join(page.get_text("text") for page in document))
        finally:
            document.close()
    except Exception:
        pass

    try:
        from pypdf import PdfReader  # type: ignore

        reader = PdfReader(str(path))
        return normalize_whitespace("\n".join((page.extract_text() or "") for page in reader.pages))
    except Exception:
        return ""


def chunk_text(text: str, chunk_size: int = 220, overlap: int = 40) -> list[str]:
    words = text.split()
    if not words:
        return []
    chunk_size = max(chunk_size, 1)
    overlap = min(max(overlap, 0), max(chunk_size - 1, 0))
    chunks: list[str] = []
    start = 0
    while start < len(words):
        end = min(start + chunk_size, len(words))
        chunks.append(" ".join(words[start:end]))
        if end >= len(words):
            break
        start = max(end - overlap, start + 1)
    return chunks


def collect_pdf_index(manifest: dict[str, Any], metadata_records: list[dict[str, Any]]) -> dict[str, list[str]]:
    pdf_index: dict[str, list[str]] = defaultdict(list)
    for record in metadata_records:
        record_id = record["record_id"]
        for pdf_path in record.get("resolved_pdf_paths", []):
            pdf_index[pdf_path].append(record_id)

    for pdf_entry in manifest.get("pdf_files", []):
        pdf_index.setdefault(pdf_entry["path"], [])

    return {path: unique_preserve_order(record_ids) for path, record_ids in pdf_index.items()}


def build_fulltext_vectors(
    root: Path,
    output_dir: Path,
    *,
    model_name: str = DEFAULT_MODEL_NAME,
    vector_dimension: int = DEFAULT_VECTOR_DIMENSION,
    chunk_size: int = 220,
    chunk_overlap: int = 40,
) -> dict[str, Any]:
    root = root.resolve()
    output_dir = ensure_output_dir(output_dir.resolve())
    configure_local_ml_runtime(output_dir)
    manifest = detect_endnote_sources(root)
    save_json(source_manifest_path(output_dir), manifest)

    metadata_records = load_json(metadata_records_path(output_dir), [])
    if not metadata_records:
        parsed_records = collect_records(manifest)
        metadata_records = attach_resolved_pdf_paths(parsed_records, manifest)
        if metadata_records:
            save_json(metadata_records_path(output_dir), metadata_records)

    pdf_index = collect_pdf_index(manifest, metadata_records)
    if not pdf_index:
        raise RuntimeError("No PDF files were detected for full-text vectorization.")

    embedder = Embedder(model_name=model_name, dimension=vector_dimension)
    entries = []
    pdf_count = 0
    skipped_pdfs: list[str] = []

    for pdf_path_string in sorted(pdf_index):
        pdf_path = Path(pdf_path_string)
        text = extract_pdf_text(pdf_path)
        if not text:
            skipped_pdfs.append(str(pdf_path))
            continue
        chunks = chunk_text(text, chunk_size=chunk_size, overlap=chunk_overlap)
        if not chunks:
            skipped_pdfs.append(str(pdf_path))
            continue
        vectors = embedder.encode(chunks)
        pdf_count += 1
        doc_id = f"{slugify(pdf_path.stem)}-{hashlib.sha1(str(pdf_path).encode('utf-8')).hexdigest()[:10]}"
        for chunk_index, (chunk, vector) in enumerate(zip(chunks, vectors), start=1):
            entries.append(
                {
                    "doc_id": doc_id,
                    "chunk_id": f"{doc_id}:{chunk_index}",
                    "pdf_path": str(pdf_path.resolve()),
                    "source_record_ids": pdf_index[pdf_path_string],
                    "text": chunk,
                    "vector": vector,
                    "metadata": {
                        "chunk_index": chunk_index,
                        "chunk_size_words": len(chunk.split()),
                    },
                }
            )

    save_json(fulltext_vectors_path(output_dir), entries)
    metadata = update_vector_store_metadata(
        output_dir,
        {
            "generated_at": utc_now_iso(),
            "root": str(root),
            "embedding_backend": embedder.backend,
            "embedding_model": embedder.model_name,
            "embedding_dimension": len(entries[0]["vector"]) if entries else vector_dimension,
            "pdf_document_count": pdf_count,
            "fulltext_chunk_count": len(entries),
            "skipped_pdfs": skipped_pdfs,
        },
    )
    return {
        "pdf_documents": pdf_count,
        "chunks": len(entries),
        "fulltext_file": str(fulltext_vectors_path(output_dir)),
        "metadata_backend": metadata["embedding_backend"],
        "skipped_pdfs": skipped_pdfs,
    }


def compare_manifest_section(
    previous: list[dict[str, Any]],
    current: list[dict[str, Any]],
) -> dict[str, list[str]]:
    previous_map = {entry["path"]: entry["sha256"] for entry in previous}
    current_map = {entry["path"]: entry["sha256"] for entry in current}

    added = sorted(path for path in current_map if path not in previous_map)
    deleted = sorted(path for path in previous_map if path not in current_map)
    modified = sorted(
        path
        for path, fingerprint in current_map.items()
        if path in previous_map and previous_map[path] != fingerprint
    )
    return {
        "added": added,
        "modified": modified,
        "deleted": deleted,
    }


def check_incremental_updates(root: Path, output_dir: Path) -> dict[str, Any]:
    root = root.resolve()
    output_dir = ensure_output_dir(output_dir.resolve())
    previous_manifest = load_json(source_manifest_path(output_dir), {})
    current_manifest = detect_endnote_sources(root)

    report = {
        "generated_at": utc_now_iso(),
        "root": str(root),
        "libraries": compare_manifest_section(previous_manifest.get("libraries", []), current_manifest.get("libraries", [])),
        "exports": compare_manifest_section(previous_manifest.get("exports", []), current_manifest.get("exports", [])),
        "pdf_files": compare_manifest_section(previous_manifest.get("pdf_files", []), current_manifest.get("pdf_files", [])),
    }
    report["requires_rebuild"] = any(
        report[section][kind]
        for section in ("libraries", "exports", "pdf_files")
        for kind in ("added", "modified", "deleted")
    )
    report["previous_manifest_found"] = source_manifest_path(output_dir).exists()
    save_json(incremental_report_path(output_dir), report)
    return report


def apply_incremental_updates(
    root: Path,
    output_dir: Path,
    *,
    confirm: bool,
    model_name: str = DEFAULT_MODEL_NAME,
    vector_dimension: int = DEFAULT_VECTOR_DIMENSION,
    chunk_size: int = 220,
    chunk_overlap: int = 40,
) -> dict[str, Any]:
    report = check_incremental_updates(root, output_dir)
    if not report["requires_rebuild"]:
        return {
            "action": "noop",
            "reason": "No changes detected.",
            "report_file": str(incremental_report_path(output_dir)),
        }
    if not confirm:
        raise RuntimeError("Changes were detected. Re-run with --confirm to rebuild the vector store.")

    metadata_report = build_metadata_vectors(
        root,
        output_dir,
        model_name=model_name,
        vector_dimension=vector_dimension,
    )
    fulltext_report = build_fulltext_vectors(
        root,
        output_dir,
        model_name=model_name,
        vector_dimension=vector_dimension,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    metadata = update_vector_store_metadata(
        ensure_output_dir(output_dir.resolve()),
        {
            "last_apply_mode": "rebuild-from-current-snapshot",
            "last_incremental_apply_at": utc_now_iso(),
        },
    )
    return {
        "action": "rebuild",
        "report_file": str(incremental_report_path(output_dir)),
        "metadata_report": metadata_report,
        "fulltext_report": fulltext_report,
        "vector_store_metadata": metadata,
    }


def verify_vector_store(output_dir: Path) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    manifest = load_json(source_manifest_path(output_dir), {})
    metadata = load_json(vector_metadata_path(output_dir), {})
    metadata_vectors = load_json(metadata_vectors_path(output_dir), [])
    fulltext_vectors = load_json(fulltext_vectors_path(output_dir), [])

    if not manifest:
        raise RuntimeError("endnote_source_manifest.json is missing.")
    if not metadata:
        raise RuntimeError("vector_store_metadata.json is missing.")
    if not metadata_vectors and not fulltext_vectors:
        raise RuntimeError("No vector files were found.")

    metadata_dims = sorted({len(entry.get("vector", [])) for entry in metadata_vectors if entry.get("vector")})
    fulltext_dims = sorted({len(entry.get("vector", [])) for entry in fulltext_vectors if entry.get("vector")})

    return {
        "manifest_summary": manifest_summary(manifest),
        "metadata_vector_count": len(metadata_vectors),
        "fulltext_chunk_count": len(fulltext_vectors),
        "metadata_vector_dimensions": metadata_dims,
        "fulltext_vector_dimensions": fulltext_dims,
        "vector_store_metadata": metadata,
    }
