# Contributing

Thanks for your interest in improving Struct2HTML.

## Scope

This project is intentionally small and focused. Good contributions include:

- parser fixes for supported file formats
- UI improvements that make generated HTML viewers easier to read or present
- performance improvements for large structures or long trajectories
- documentation improvements and additional examples

## Development Workflow

1. Fork the repository and create a branch for your change.
2. Keep changes small and easy to review.
3. Verify the touched script still runs on the included example input files.
4. Open a pull request with a short explanation of the motivation and result.

## Style Notes

- Prefer simple Python with no extra dependencies unless there is a strong reason.
- Keep generated HTML self-contained.
- Preserve offline usage as a core project property.
- Avoid changes that make the default output heavier without a clear user benefit.

## Verification

Typical local checks:

```powershell
python -m py_compile .\scripts\cif_to_html.py
python -m py_compile .\scripts\xdatcar_to_html.py
python .\scripts\cif_to_html.py .\examples\static\CONTCAR.cif
python .\scripts\xdatcar_to_html.py .\examples\trajectory\XDATCAR
```

## Issues and Pull Requests

When possible, include:

- the input format involved
- a small sample file or a minimal reproducible example
- what you expected to happen
- what happened instead
