Downloaded SG15 ONCV PBE pseudopotentials (UPF)
Date: 2026-03-29

Files:
- Si.upf  <- http://www.quantum-simulation.org/potentials/sg15_oncv/upf/Si_ONCV_PBE-1.2.upf
- Zr.upf  <- http://www.quantum-simulation.org/potentials/sg15_oncv/upf/Zr_ONCV_PBE-1.0.upf
- I.upf   <- http://www.quantum-simulation.org/potentials/sg15_oncv/upf/I_ONCV_PBE-1.0.upf

For ABACUS/QE:
- Use these UPF files directly.

For VASP (GGA-PBE):
- Use licensed VASP PAW PBE set from your own VASP distribution.
- Recommended POTCAR order for this POSCAR (Si Zr I):
  1) Si
  2) Zr_sv   (recommended for better transferability)
  3) I

Example (Linux):
cat /path/to/potpaw_PBE/Si/POTCAR /path/to/potpaw_PBE/Zr_sv/POTCAR /path/to/potpaw_PBE/I/POTCAR > POTCAR
