#!/usr/bin/env python3
"""
prepare_neb_folders.py
Create folders for each POSCAR-* file and copy the file as POSCAR inside.
"""

import os
import shutil
import re

def main():
    # Get all files in current directory
    files = os.listdir('.')
    # Filter files that match POSCAR-* pattern (case sensitive)
    poscar_files = [f for f in files if f.startswith('POSCAR-')]
    
    if not poscar_files:
        print("No POSCAR-* files found in current directory.")
        return
    
    for file in poscar_files:
        # Extract suffix after the last dash
        # Example: POSCAR-01 -> 01
        suffix = file.split('-')[-1]
        if not suffix:
            print(f"Skipping {file}: no suffix after dash")
            continue
        
        folder_name = suffix
        # If folder exists, we can optionally remove it (be careful!)
        if os.path.exists(folder_name):
            # Option: ask user before overwriting? We'll just warn and skip.
            print(f"Warning: Folder '{folder_name}' already exists. Skipping {file}.")
            continue
        
        # Create folder
        os.makedirs(folder_name, exist_ok=True)
        # Destination path: folder_name/POSCAR
        dest = os.path.join(folder_name, 'POSCAR')
        # Copy file
        shutil.copy2(file, dest)
        print(f"Copied {file} -> {dest}")

if __name__ == "__main__":
    main()