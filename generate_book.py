"""
One-step book generator for Very Nearly Teatime (verynearlyteatime.com).

Run this script to automatically:
  1. Download all blog posts and pages from WordPress
  2. Download and optimize all blog photos
  3. Build the print-ready Amazon KDP Book Interior PDF (8" x 10")
  4. Build the matching Amazon KDP Wraparound Cover PDF
  5. Build the editable Adobe InDesign (.idml) package
  6. Build individual PDFs for every single post (optional)

Usage:
  python3 generate_book.py
"""

import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(ROOT, "scripts")

STEPS = [
    ("1/5 Downloading blog posts and pages from WordPress...", "fetch_site.py"),
    ("2/5 Downloading and optimizing all blog photos...", "download_images.py"),
    ("3/5 Creating the Amazon KDP Book Interior PDF (8x10)...", "build_branded_book.py"),
    ("4/5 Creating the matching Amazon KDP Wraparound Cover PDF...", "build_cover.py"),
    ("5/5 Creating the editable Adobe InDesign (.idml) package...", "build_indesign_package.py"),
]


def main():
    print("\n=== Very Nearly Teatime — Book Generator ===\n")
    for label, script in STEPS:
        print(f"\n>>> {label}")
        script_path = os.path.join(SCRIPTS, script)
        res = subprocess.run([sys.executable, script_path], cwd=ROOT)
        if res.returncode != 0:
            print(f"\nSomething went wrong during {script}. Please check the error above.")
            sys.exit(res.returncode)

    out_dir = os.path.join(ROOT, "output")
    print("\n============================================")
    print("ALL DONE! Your finished files are inside:")
    print(f"  {out_dir}")
    print("============================================\n")


if __name__ == "__main__":
    main()
