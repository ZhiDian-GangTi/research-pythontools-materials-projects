# Research Python Projects

This repository is a curated, public-leaning collection of research-oriented Python work.
It is organized as a code-first release rather than a full archival backup of all local experiment files.

## Repository Structure

- `scientific-analysis-scripts/`
  Script-first projects for plotting, fitting, spectroscopy analysis, structure conversion, and literature-related utilities.
- `desktop-research-projects/`
  Research projects that originally lived on the desktop or in temporary working folders, then were cleaned up for publication.

## Included Projects

### scientific-analysis-scripts

- `analysis`: Raman-focused analysis, candidate-table building, rematching, and comparison plotting scripts.
- `elements-raman`: element and chalcogen Raman text data plus lightweight supporting notes.
- `edx-plot`: EDX plotting script with a small YAML config.
- `xrd-fwhm`: XRD peak fitting and FWHM analysis scripts.
- `band-dos`: band structure and DOS plotting utilities.
- `cohp-plots`: COHP comparison plotting script.
- `non-linear-analysis`: nonlinear transport plateau summarization and pair plotting scripts.
- `cif-to-html`: convert CIF / structure-style inputs to browser-viewable HTML.
- `xdatcar-to-html`: convert XDATCAR trajectories to HTML visualization.
- `structure-html-tools`: more complete structure-to-HTML utilities with vendor assets and docs.
- `movable-vesta`: structure manipulation helpers around VESTA-style workflows.
- `endnote-vectorize`: EndNote-related vectorization and incremental indexing scripts.
- `exponential-decay-fit`: a compact exponential fitting script.

### desktop-research-projects

- `zhao-paper-small`: paper-oriented XRD, Raman, EDX, and growth-time figure scripts.
- `non-linear-desktop`: desktop nonlinear transport analysis with timestamp-series utilities.
- `zy-neb`: NEB / POSCAR preparation helpers and related small workflow scripts.
- `band-desktop`: simple VASP band / DOS post-processing scripts kept from a desktop workflow.
- `pdf2ppt-tool`: a single-purpose PDF-to-PPT helper script.

## Suggested Entry Points

If you are browsing this repository for the first time, these are the most representative starting files:

- `scientific-analysis-scripts/xrd-fwhm/xrd_fwhm_analysis.py`
- `scientific-analysis-scripts/analysis/peak_first_raman_analysis.py`
- `scientific-analysis-scripts/band-dos/plot_band_dos.py`
- `scientific-analysis-scripts/structure-html-tools/scripts/cif_to_html.py`
- `desktop-research-projects/zhao-paper-small/2b-raman/plot_raman.py`
- `desktop-research-projects/zy-neb/设计POSCAR/prepare_for_neb.py`

## Curation Policy

- Kept:
  Python source files, lightweight configuration files, README/license files, and a small amount of supporting text where useful for understanding the scripts.
- Removed or reduced:
  Local-path notes, editor settings, cache folders, most generated figures, office files, large raw datasets, and bulky intermediate artifacts.
- Notes:
  Some projects may still require private data or locally generated inputs that are not included here. Those should be documented in project-level README files when needed.

## Recommended Next Steps

- Add project-level README files for the folders that currently only contain scripts.
- Review whether any remaining text data should stay private before publishing.
- Consider splitting this monorepo into several smaller repositories if you want cleaner project histories and easier discovery.

## License

No repository-wide license has been assigned yet.
Add a license file before making the repository public if you want others to reuse the code.
