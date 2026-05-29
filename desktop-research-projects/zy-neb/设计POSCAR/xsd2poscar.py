#!/usr/bin/env python3
"""
xsd2poscar_materials_studio.py - Convert Materials Studio XSD to POSCAR.
Handles the actual structure: SpaceGroup for lattice, Atom3d for atoms.
"""

import os
import sys
import xml.etree.ElementTree as ET
from collections import Counter

def parse_lattice_from_spacegroup(spacegroup_elem):
    """Extract lattice vectors from SpaceGroup element's AVector/BVector/CVector."""
    a_vec = spacegroup_elem.get('AVector')
    b_vec = spacegroup_elem.get('BVector')
    c_vec = spacegroup_elem.get('CVector')
    
    if not (a_vec and b_vec and c_vec):
        raise ValueError("SpaceGroup missing AVector/BVector/CVector")
    
    # Parse vector strings like "16.7445145796318,9.66745000000001,0"
    def parse_vector(v):
        return [float(x) for x in v.split(',')]
    
    return [parse_vector(a_vec), parse_vector(b_vec), parse_vector(c_vec)]

def parse_xsd(xsd_file):
    """Parse XSD file, extract lattice and atoms."""
    tree = ET.parse(xsd_file)
    root = tree.getroot()
    
    # Find SpaceGroup element (contains lattice vectors)
    spacegroup = None
    for elem in root.iter():
        if elem.tag.endswith('SpaceGroup'):
            spacegroup = elem
            break
    
    if spacegroup is None:
        raise ValueError("No SpaceGroup element found (contains lattice vectors)")
    
    lattice = parse_lattice_from_spacegroup(spacegroup)
    
    # Find all Atom3d elements
    atoms = []
    for elem in root.iter():
        if elem.tag.endswith('Atom3d'):
            atoms.append(elem)
    
    if not atoms:
        raise ValueError("No Atom3d elements found")
    
    species = []
    coords = []
    for atom in atoms:
        # Element from Components attribute
        comp = atom.get('Components')
        if not comp:
            print(f"Warning: Atom without Components attribute skipped", file=sys.stderr)
            continue
        
        # Coordinates from XYZ attribute (fractional)
        xyz = atom.get('XYZ')
        if not xyz:
            print(f"Warning: Atom without XYZ attribute skipped", file=sys.stderr)
            continue
        
        x, y, z = map(float, xyz.split(','))
        species.append(comp)
        coords.append([x, y, z])
    
    
    if not species:
        raise ValueError("No valid atoms found")
    
    # Unique species in order of appearance
    unique_species = []
    for s in species:
        if s not in unique_species:
            unique_species.append(s)
    counts = Counter(species)
    species_counts = [counts[s] for s in unique_species]
    
    return lattice, unique_species, species_counts, coords

def write_poscar(lattice, species_list, species_counts, coords, output_path):
    """Write POSCAR file."""
    with open(output_path, 'w') as f:
        f.write("Generated from Materials Studio XSD\n")
        f.write("1.0\n")
        for vec in lattice:
            f.write(f"{vec[0]:15.10f} {vec[1]:15.10f} {vec[2]:15.10f}\n")
        f.write(" ".join(species_list) + "\n")
        f.write(" ".join(str(c) for c in species_counts) + "\n")
     
        f.write("Direct\n")
        for c in coords:
            f.write(f"{c[0]:15.10f} {c[1]:15.10f} {c[2]:15.10f}\n")
    print(f"Converted: {output_path}")

def main():
    folder = os.getcwd()
    xsd_files = [f for f in os.listdir(folder) if f.lower().endswith('.xsd')]
    if not xsd_files:
        print("No .xsd files found in current folder.")
        sys.exit(0)
    
    print(f"Found {len(xsd_files)} XSD file(s).")
    for xsd_file in xsd_files:
        base_name = os.path.splitext(xsd_file)[0]
        output_name = f"POSCAR-{base_name}"
        try:
            lattice, species, counts, coords = parse_xsd(xsd_file)
            write_poscar(lattice, species, counts, coords, output_name)
        except Exception as e:
            print(f"Error processing {xsd_file}: {e}", file=sys.stderr)

if __name__ == "__main__":
    main()