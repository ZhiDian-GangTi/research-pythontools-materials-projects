# Struct2HTML

Generate self-contained interactive HTML viewers from crystal structures and VASP trajectories.

Struct2HTML is a small, dependency-light toolkit for converting common atomistic structure files into browser-friendly HTML pages. It is designed for fast sharing, lightweight presentation workflows, and quick inspection on desktop or mobile browsers.

## Why This Project Exists

Many structure viewers are excellent for local analysis but less convenient when you want to:

- share a structure with someone who does not use the same desktop software
- open a model directly in a browser on a laptop, tablet, or phone
- embed an interactive structure viewer into a presentation workflow
- export a quick HTML page from CIF, POSCAR, XYZ, or XDATCAR data without extra Python packages

Struct2HTML focuses on that narrow workflow and keeps the output easy to distribute.

## Highlights

- Supports `CIF`, `POSCAR`, `CONTCAR`, `VASP`, `XYZ`, and `XDATCAR`-style data
- Produces self-contained HTML files that open locally in a browser
- Uses VESTA-style element colors for clearer structure presentation
- Includes atom labels and interactive supercell expansion for static structures
- Detects single-frame versus multi-frame content automatically for trajectory workflows
- Adds animation controls, frame slider, FPS control, and a foldable legend for trajectories
- Works without third-party Python dependencies

## Included Tools

| Script | Purpose | Best For |
| --- | --- | --- |
| `scripts/cif_to_html.py` | Convert one static structure into an interactive HTML viewer | CIF, POSCAR, CONTCAR, VASP, XYZ |
| `scripts/xdatcar_to_html.py` | Convert single-frame or multi-frame structure content into static or animated HTML | XDATCAR and multi-frame XYZ workflows |

## Supported Input Formats

| Format | `cif_to_html.py` | `xdatcar_to_html.py` |
| --- | --- | --- |
| CIF | Yes | No |
| POSCAR / CONTCAR / VASP | Yes | Single or multi-frame VASP-style content |
| XYZ | Yes | Single or multi-frame XYZ |
| XDATCAR | No | Yes |

## Repository Layout

```text
Struct2HTML/
|- scripts/
|  |- cif_to_html.py
|  `- xdatcar_to_html.py
|- vendor/
|  |- 3Dmol-min.js
|  `- 3Dmol-min.js.LICENSE.txt
|- examples/
|  |- static/
|  |  `- CONTCAR.cif
|  `- trajectory/
|     `- XDATCAR
|- .gitignore
|- CONTRIBUTING.md
|- LICENSE
|- README.md
`- THIRD_PARTY_NOTICES.md
```

## Requirements

- Python `3.10+`

## Quick Start

Run the scripts from the repository root:

```powershell
python .\scripts\cif_to_html.py .\examples\static\CONTCAR.cif
python .\scripts\xdatcar_to_html.py .\examples\trajectory\XDATCAR
```

By default, each script writes the generated HTML file next to the input file.

## Static Structure Viewer

Use `scripts/cif_to_html.py` when you want a single interactive structure page with atom labels and supercell controls.

### Typical Commands

```powershell
python .\scripts\cif_to_html.py .\examples\static\CONTCAR.cif
python .\scripts\cif_to_html.py .\examples\static\CONTCAR.cif --supercell 2 2 1
python .\scripts\cif_to_html.py .\examples\static\CONTCAR.cif -o .\examples\static\CONTCAR_viewer.html
```

### Static Viewer Features

- atom labels rendered directly in the viewer
- VESTA-style element colors
- browser-side supercell adjustment
- self-contained HTML output for local sharing

## Trajectory Viewer

Use `scripts/xdatcar_to_html.py` when you want automatic static-versus-animated output based on file content.

### Typical Commands

```powershell
python .\scripts\xdatcar_to_html.py .\examples\trajectory\XDATCAR
python .\scripts\xdatcar_to_html.py .\examples\trajectory\XDATCAR --stride 5 --fps 12
python .\scripts\xdatcar_to_html.py
```

### Trajectory Viewer Features

- automatic single-frame or multi-frame detection
- playback controls for multi-frame inputs
- frame slider and adjustable FPS
- foldable element legend
- larger presentation-oriented legend styling

## Example Use Cases

- prepare interactive figures for group meetings or teaching
- share VASP trajectories with collaborators who only need a browser
- inspect structures on mobile devices without installing a dedicated viewer
- link an interactive HTML viewer from a PowerPoint slide

## Limitations

- The generated HTML files are self-contained, but the Python scripts still require `vendor/3Dmol-min.js` at generation time.
- `xdatcar_to_html.py` currently focuses on XYZ and VASP-style multi-frame content rather than full CIF parsing.
- Browser performance may depend on atom count, label density, and trajectory size.

## Development Notes

- Output `.html` files and `__pycache__` directories are intentionally ignored by `.gitignore`.
- Example inputs are included, but generated viewer outputs are not committed by default.
- This repository bundles `3Dmol-min.js`; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for attribution and licensing details.

## Roadmap

- add optional screenshot export helpers
- add lighter label-density presets for very large supercells
- improve batch conversion ergonomics for mixed-format folders

## Contributing

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for a lightweight workflow and contribution guidelines.

## License

The Python scripts and repository materials in this project are released under the [MIT License](LICENSE).

Bundled third-party viewer code remains under its upstream license. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and [vendor/3Dmol-min.js.LICENSE.txt](vendor/3Dmol-min.js.LICENSE.txt).
