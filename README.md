# Very Nearly Teatime — Print-Ready Book Generator

Turn every post, recipe, and photo from **verynearlyteatime.com** into a professionally designed, print-ready **Amazon KDP book** (interior PDF + matching wraparound cover PDF) and an editable **Adobe InDesign** file.

---

## Just Want to Download the Finished Book? (No Tech Steps Needed)

You do **not** need to run any scripts to get the finished book. Download the ready-to-print files directly from **[Releases → v1.0](https://github.com/carlosn422/CookBook/releases/tag/v1.0)**:

| File | What it is |
| --- | --- |
| `Very_Nearly_Teatime_Branded_Book_Interior_8x10_KDP.pdf` | Ready-to-print Amazon KDP interior (561 pages, 8" × 10", No Bleed) |
| `Very_Nearly_Teatime_Amazon_KDP_Cover_8x10_561p.pdf` | Matching Amazon KDP wraparound cover (front, spine, and back) |
| `Very_Nearly_Teatime_InDesign_Package.zip` | Editable Adobe InDesign file (`.idml`) with fonts and all photos |
| `Very_Nearly_Teatime_All_118_Individual_PDFs.zip` | Every blog post and the About Me page saved as its own separate PDF |

### Amazon KDP Upload Settings
When uploading to **kdp.amazon.com**:
- **Book Type:** Paperback
- **Paper / Ink:** Standard Color (or Black & White on White Paper)
- **Trim Size:** `8" × 10"`
- **Bleed Settings:** `No Bleed`
- **Manuscript:** Upload `Very_Nearly_Teatime_Branded_Book_Interior_8x10_KDP.pdf`
- **Cover:** Choose *"Upload a cover you already have"* and upload `Very_Nearly_Teatime_Amazon_KDP_Cover_8x10_561p.pdf`

---

## How to Generate a Fresh Copy Yourself (Step-by-Step)

Follow these steps if you add new blog posts later or want to rebuild the book on your own computer.

### Step 1: Download This Folder to Your Computer
1. Click the green **`<> Code`** button at the top of this page.
2. Click **`Download ZIP`**.
3. Double-click the downloaded ZIP file to unzip it (for example, into your **Downloads** or **Desktop** folder).

### Step 2: Install Python (One-Time Setup)
1. Go to [python.org/downloads](https://www.python.org/downloads/) and click the big **Download Python** button.
2. Open the installer and follow the prompts.
   - **Windows users:** Check the box that says **"Add Python to PATH"** before clicking Install.
3. **Mac users only:** Install the PDF print library by opening the **Terminal** app (press `Cmd + Space`, type `Terminal`, press Enter) and pasting:
   ```bash
   brew install pango
   ```
   *(If you don't have Homebrew yet, install it first from [brew.sh](https://brew.sh).)*

### Step 3: Open Your Terminal Inside the Unzipped Folder
- **On Mac:** Open **Terminal**, type `cd ` (with a space at the end), drag the unzipped `CookBook` folder from Finder into the Terminal window, and press **Enter**.
- **On Windows:** Open the unzipped `CookBook` folder, click the address bar at the top, type `cmd`, and press **Enter**.

### Step 4: Install the Helper Tools (One-Time Setup)
Copy and paste this command, then press **Enter**:

```bash
pip install -r requirements.txt
```
*(If `pip` is not recognized on Mac, use `pip3 install -r requirements.txt`.)*

### Step 5: Generate the Book (English, Spanish, or German)
Copy and paste the command for the language you want, then press **Enter**:

| Language | Command to copy & paste |
| --- | --- |
| **English** | `python3 generate_book.py --lang en` |
| **Spanish (Español)** | `python3 generate_book.py --lang es` |
| **German (Deutsch)** | `python3 generate_book.py --lang de` |
| **All Three Languages** | `python3 generate_book.py --lang all` |

*(On Windows, use `python` instead of `python3`. If you already ran it once and want to build another language faster without re-downloading photos, add `--skip-fetch`, e.g. `python3 generate_book.py --lang es --skip-fetch`.)*

Wait a few minutes while it automatically:
1. Pulls all posts and pages from `verynearlyteatime.com`
2. Downloads and optimizes all photos
3. Translates all text, headings, dates, recipe labels, and covers (for Spanish/German — saved in a cache so re-runs are fast)
4. Builds the print-ready **Amazon KDP Interior PDF** (`..._KDP.pdf`, `..._KDP_ES.pdf`, or `..._KDP_DE.pdf`)
5. Automatically calculates the exact spine width for that language's page count and builds the matching **Amazon KDP Cover PDF**
6. Builds the editable **Adobe InDesign (`.idml`) package**

When it prints **`ALL DONE!`**, open the **`output/`** folder inside `CookBook` to find your finished files.

---

## Optional: Run Individual Steps

Add `--lang en`, `--lang es`, or `--lang de` to any build command below:

| What you want to do | Command to run |
| --- | --- |
| Re-download latest blog posts | `python3 scripts/fetch_site.py` |
| Re-download blog photos | `python3 scripts/download_images.py` |
| Translate posts to Spanish or German | `python3 scripts/translate_content.py --lang es` *(or `de` / `all`)* |
| Rebuild only the KDP Book Interior PDF | `python3 scripts/build_branded_book.py --lang es` |
| Rebuild only the KDP Cover PDF | `python3 scripts/build_cover.py --lang es` |
| Rebuild only the InDesign (`.idml`) package | `python3 scripts/build_indesign_package.py --lang es` |
| Export every post as its own separate PDF | `python3 scripts/build_individual_pdfs.py --lang es` |

---

## How to Edit the Book in Adobe InDesign
1. Open the **`indesign/`** folder in this repository (or unzip `Very_Nearly_Teatime_InDesign_Package.zip`).
2. Keep `Very_Nearly_Teatime.idml`, `Links/`, and `Document fonts/` together in the same folder.
3. Double-click **`Very_Nearly_Teatime.idml`** to open it in Adobe InDesign — all fonts and photos will load automatically.
4. Choose **File → Save As** to save your editable `.indd` working file.
