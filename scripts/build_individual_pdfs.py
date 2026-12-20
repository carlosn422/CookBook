import html as html_lib
import json
import os
import re
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor, as_completed
import weasyprint

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from i18n import (
    format_date_localized,
    get_data_paths,
    get_locale,
    lang_suffix,
    parse_lang_arg,
)
from build_book import (
    BASE_DIR,
    DATA_DIR,
    OUT_DIR,
    BOOK_CSS,
    clean_url,
    clean_title,
    clean_post_html,
    get_categories,
)

INDIV_DIR = os.path.join(OUT_DIR, "individual_pdfs")
os.makedirs(INDIV_DIR, exist_ok=True)

INDIV_EXTRA_CSS = """
@page {
    size: letter;
    margin: 0.75in;
    @top-left {
        content: "VERY NEARLY TEATIME";
        font-family: "Liberation Sans", sans-serif;
        font-size: 7.5pt;
        letter-spacing: 0.08em;
        color: #7A6E63;
    }
    @top-right {
        content: string(post-title);
        font-family: "Liberation Sans", sans-serif;
        font-size: 7.5pt;
        letter-spacing: 0.06em;
        text-transform: uppercase;
        color: #7A6E63;
    }
    @bottom-center {
        content: counter(page);
        font-family: "Liberation Serif", Georgia, serif;
        font-size: 9pt;
        color: #555;
    }
}
@page :first {
    @top-left { content: none; }
    @top-right { content: none; }
}
.post-article {
    break-before: auto;
}
"""

def safe_slug(text, max_len=60):
    s = re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-")
    return s[:max_len].strip("-") or "post"

def render_one(args):
    html_str, out_path = args
    weasyprint.HTML(string=html_str).write_pdf(out_path)
    return out_path

def main():
    args = parse_lang_arg()
    lang = args.lang
    loc = get_locale(lang)
    suf = lang_suffix(lang)

    indiv_dir = os.path.join(OUT_DIR, f"individual_pdfs{suf}")
    os.makedirs(indiv_dir, exist_ok=True)

    posts_path, pages_path = get_data_paths(BASE_DIR, lang)
    with open(posts_path, encoding="utf-8") as f:
        posts = json.load(f)
    with open(pages_path, encoding="utf-8") as f:
        pages = json.load(f)
    with open(os.path.join(DATA_DIR, "image_map.json"), encoding="utf-8") as f:
        image_map = json.load(f)

    posts_sorted = sorted(posts, key=lambda p: p["date"])

    jobs = []

    # About Me page (000)
    if pages:
        pg = pages[0]
        title = clean_title(pg["title"]["rendered"])
        body_html, _ = clean_post_html(pg["content"]["rendered"], image_map)
        doc_html = f"""<!DOCTYPE html><html lang="{loc['html_lang']}"><head><meta charset="utf-8"/>
        <title>{html_lib.escape(title)}</title>
        <style>{BOOK_CSS}\n{INDIV_EXTRA_CSS}</style></head><body>
        <article class="post-article">
            <header class="post-header">
                <div class="post-meta">{html_lib.escape(loc['book_title'].upper())}</div>
                <h1 class="post-title">{html_lib.escape(title)}</h1>
            </header>
            <div class="post-body">{body_html}</div>
        </article></body></html>"""
        jobs.append((doc_html, os.path.join(indiv_dir, "000_About-Me.pdf")))

    # All 117 posts in chronological order
    for idx, p in enumerate(posts_sorted, 1):
        title = clean_title(p["title"]["rendered"])
        date_prefix = p["date"][:10]
        date_str = format_date_localized(p["date"], lang=lang, short=False)
        cats = get_categories(p)
        meta = f"{' • '.join(cats)}  •  {date_str}" if cats else date_str

        fm_url = clean_url(p.get("jetpack_featured_media_url", ""))
        cleaned_body, fm_in_body = clean_post_html(p["content"]["rendered"], image_map, fm_url)
        hero_html = ""
        if fm_url and not fm_in_body and fm_url in image_map:
            hero_html = f'<div class="featured-hero"><img src="file://{image_map[fm_url]}" alt=""/></div>'

        doc_html = f"""<!DOCTYPE html><html lang="{loc['html_lang']}"><head><meta charset="utf-8"/>
        <title>{html_lib.escape(title)}</title>
        <style>{BOOK_CSS}\n{INDIV_EXTRA_CSS}</style></head><body>
        <article class="post-article">
            <header class="post-header">
                <div class="post-meta">{html_lib.escape(meta)}</div>
                <h1 class="post-title">{html_lib.escape(title)}</h1>
            </header>
            {hero_html}
            <div class="post-body">{cleaned_body}</div>
        </article></body></html>"""

        fname = f"{idx:03d}_{date_prefix}_{safe_slug(title)}.pdf"
        jobs.append((doc_html, os.path.join(indiv_dir, fname)))

    print(f"Rendering {len(jobs)} individual PDFs ({lang})...")
    done = 0
    with ProcessPoolExecutor(max_workers=os.cpu_count() or 4) as ex:
        futs = [ex.submit(render_one, j) for j in jobs]
        for fut in as_completed(futs):
            fut.result()
            done += 1
            if done % 25 == 0 or done == len(jobs):
                print(f"  Rendered {done}/{len(jobs)}")

    zip_path = os.path.join(OUT_DIR, f"Very_Nearly_Teatime_All_118_Individual_PDFs{suf}.zip")
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for fname in sorted(os.listdir(indiv_dir)):
            if fname.endswith(".pdf"):
                zf.write(os.path.join(indiv_dir, fname), arcname=fname)

    size_mb = os.path.getsize(zip_path) / (1024 * 1024)
    print(f"DONE: {zip_path} ({size_mb:.1f} MB, {len(jobs)} PDFs, lang={lang})")

if __name__ == "__main__":
    main()
