# EndNote Source Handling

Use this reference when the user wants to index EndNote materials safely.

## Official EndNote facts that matter

- An EndNote library is typically a pair: `library.enl` plus `library.Data`.
- EndNote's `Save a Copy` command creates a full copy of both the `.enl` file and the `.Data` folder.
- EndNote's `Compress Library (.enlx)` command packages the library into a single compressed file that EndNote can later restore.
- EndNote's `XML` export keeps Unicode and text formatting better than plain-text export.
- EndNote's text export supports transfer formats such as `RefMan (RIS) Export`.
- The export command only exports text. It does not export attached images or PDFs.
- EndNote can copy linked attachments into `.Data\PDF` as relative links, and EndNote warns not to rename files inside that folder.

## Practical guidance for this skill

### If the user only has a live `.enl` library

Do not try to modify or "fix" the library in place.

Recommended order:

1. Ask the user to create a safe EndNote copy with `Save a Copy`, or create a compressed library with `Compress Library (.enlx)`.
2. If a direct local indexing workflow is acceptable, parse `.enl` in read-only mode and use `.Data\PDF` for attachments.
3. Ask for an `XML` export when rich portable metadata matters.
4. Ask for an `RIS` export when interoperability matters.
5. Index PDFs from the `.Data\PDF` folder or from absolute attachment paths captured in exported metadata.

### If the user has `.enlx` or `.enlp`

- Treat packaged libraries as read-only source artifacts.
- Do not try to rewrite them.
- Prefer restoring or exporting from EndNote first, then index the exported metadata.

### If the user has `.xml` or `.ris`

- These are the preferred metadata inputs for this skill.
- The scripts can build metadata vectors directly from them.
- Full-text vectors still require access to the actual PDFs.

## Recognized source types

- `.enl`
- `.enlx`
- `.enlp`
- `.xml`
- `.ris`
- `.Data\PDF` attachment directories

## Official references

- Opening libraries: https://docs.endnote.com/docs/endnote/2025/v1/windows/en/content/02library/opening_a_library.htm
- Save a Copy: https://docs.endnote.com/docs/endnote/2025/v1/windows/en/content/02library/saving_a_copy_of_a_lib.htm
- Compress Library (.enlx): https://docs.endnote.com/docs/endnote/2025/v1/windows/en/content/ctxt-sensitive/compressed_library_dialog.htm
- File Attachments field: https://docs.endnote.com/docs/endnote/2025/v1/windows/en/content/03editref/file_attachments.htm
- Linking files to references: https://docs.endnote.com/docs/endnote/2025/v1/windows/en/content/03editref/linking_a_file_toan_enref.htm
- Exporting to EndNote XML: https://docs.endnote.com/docs/endnote/2025/v1/macos/en/content/15independentbibs_export/exporting_to_endnote_xml.htm
- Supported export formats: https://docs.endnote.com/docs/endnote/2025/v1/windows/en/content/15independentbibs_export/supported_formats.htm
- Exporting for other applications: https://docs.endnote.com/docs/endnote/2025/v1/macos/en/content/15independentbibs_export/export_biblio_apps.htm
