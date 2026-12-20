"""
One-step book generator for Very Nearly Teatime (verynearlyteatime.com).

Supports English (en), Spanish (es), German (de), or all three at once!

Examples:
  python3 generate_book.py                 # English (default)
  python3 generate_book.py --lang es       # Spanish (Español)
  python3 generate_book.py --lang de       # German (Deutsch)
  python3 generate_book.py --lang all      # English, Spanish, and German
"""

import argparse
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(ROOT, "scripts")


def run_step(label, script, extra_args=None):
    print(f"\n>>> {label}")
    cmd = [sys.executable, os.path.join(SCRIPTS, script)] + (extra_args or [])
    res = subprocess.run(cmd, cwd=ROOT)
    if res.returncode != 0:
        print(f"\nSomething went wrong during {script}. Please check the error above.")
        sys.exit(res.returncode)


def main():
    parser = argparse.ArgumentParser(
        description="Generate Very Nearly Teatime book in English, Spanish, or German."
    )
    parser.add_argument(
        "--lang",
        default="en",
        choices=["en", "es", "de", "all"],
        help="Language to build: en (English), es (Spanish), de (German), or all. Default: en",
    )
    parser.add_argument(
        "--skip-fetch",
        action="store_true",
        help="Skip re-downloading posts and images if you already have them in data/ and images/.",
    )
    args = parser.parse_args()

    langs = ["en", "es", "de"] if args.lang == "all" else [args.lang]

    print(f"\n=== Very Nearly Teatime — Book Generator (Languages: {', '.join(langs)}) ===\n")

    if not args.skip_fetch:
        run_step("Downloading blog posts and pages from WordPress...", "fetch_site.py")
        run_step("Downloading and optimizing all blog photos...", "download_images.py")

    for lang in langs:
        print(f"\n---------------- Building '{lang.upper()}' Edition ----------------")
        if lang != "en":
            run_step(f"Translating all posts and pages to {lang.upper()}...", "translate_content.py", ["--lang", lang])
        run_step(f"Creating Amazon KDP Book Interior PDF ({lang.upper()})...", "build_branded_book.py", ["--lang", lang])
        run_step(f"Creating matching Amazon KDP Wraparound Cover PDF ({lang.upper()})...", "build_cover.py", ["--lang", lang])
        run_step(f"Creating editable Adobe InDesign (.idml) package ({lang.upper()})...", "build_indesign_package.py", ["--lang", lang])

    out_dir = os.path.join(ROOT, "output")
    print("\n============================================")
    print("ALL DONE! Your finished files are inside:")
    print(f"  {out_dir}")
    print("============================================\n")


if __name__ == "__main__":
    main()
