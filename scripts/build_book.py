import html as html_lib
import json
import os
import re
from datetime import datetime
from urllib.parse import urlparse
from bs4 import BeautifulSoup, Tag
import weasyprint

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
OUT_DIR = os.path.join(BASE_DIR, "output")
os.makedirs(OUT_DIR, exist_ok=True)

def load_data():
    with open(os.path.join(DATA_DIR, "posts.json"), encoding="utf-8") as f:
        posts = json.load(f)
    with open(os.path.join(DATA_DIR, "pages.json"), encoding="utf-8") as f:
        pages = json.load(f)
    with open(os.path.join(DATA_DIR, "image_map.json"), encoding="utf-8") as f:
        image_map = json.load(f)
    with open(os.path.join(DATA_DIR, "site_info.json"), encoding="utf-8") as f:
        site_info = json.load(f)
    return posts, pages, image_map, site_info

def clean_url(url):
    if not url:
        return ""
    url = url.strip()
    if url.startswith("//"):
        url = "https:" + url
    return url

def resolve_img(img_tag, image_map):
    for attr in ("data-orig-file", "src"):
        u = clean_url(img_tag.get(attr, ""))
        if u in image_map:
            return image_map[u]
    return None

def filename_stem(url):
    if not url:
        return ""
    p = urlparse(url).path
    base = os.path.basename(p).lower()
    base = re.sub(r"-\d+x\d+(?=\.[a-z]+$)", "", base)
    base = re.sub(r"-small(?=\.[a-z]+$)", "", base)
    return os.path.splitext(base)[0]

def format_date(iso_str):
    dt = datetime.fromisoformat(iso_str[:19])
    return dt.strftime("%B %-d, %Y")

def get_categories(item):
    cats = []
    embedded = item.get("_embedded", {})
    for group in embedded.get("wp:term", []):
        for term in group:
            if term.get("taxonomy") == "category":
                name = html_lib.unescape(term.get("name", ""))
                if name and name.lower() != "uncategorized":
                    cats.append(name)
    return cats

def clean_title(raw_html):
    text = BeautifulSoup(raw_html, "html.parser").get_text()
    text = text.replace("\xa0", " ")
    return re.sub(r"\s+", " ", text).strip()

def build_photo_grid(soup, figures_data):
    """Build a clean 2-column print photo grid from a list of (local_path, caption_html)."""
    grid = soup.new_tag("div")
    count = len(figures_data)
    if count == 1:
        grid["class"] = "photo-single"
    elif count % 3 == 0 and count >= 6:
        grid["class"] = "photo-grid cols-3"
    else:
        grid["class"] = "photo-grid cols-2"

    for local_path, cap_text in figures_data:
        fig = soup.new_tag("figure", **{"class": "grid-item"})
        img = soup.new_tag("img", src=f"file://{local_path}", alt="")
        fig.append(img)
        if cap_text:
            fc = soup.new_tag("figcaption")
            fc.string = cap_text
            fig.append(fc)
        grid.append(fig)
    return grid

def clean_post_html(raw_html, image_map, featured_url=""):
    soup = BeautifulSoup(raw_html, "html.parser")

    # Remove unwanted tags
    for tag in soup.find_all(["script", "style", "iframe", "noscript", "button", "input", "form", "svg"]):
        tag.decompose()

    # Remove jetpack recipe print buttons & slideshow nav controls
    for sel in [
        ".jetpack-recipe-print",
        ".wp-block-jetpack-slideshow_button-prev",
        ".wp-block-jetpack-slideshow_button-next",
        ".wp-block-jetpack-slideshow_button-pause",
        ".wp-block-jetpack-slideshow_pagination",
        ".sharedaddy",
        ".jp-relatedposts",
    ]:
        for el in soup.select(sel):
            el.decompose()

    # Check if featured image already appears in the body
    fm_stem = filename_stem(featured_url)
    featured_in_body = False
    if fm_stem:
        for img in soup.find_all("img"):
            for attr in ("data-orig-file", "src"):
                if filename_stem(img.get(attr, "")) == fm_stem:
                    featured_in_body = True
                    break

    # Convert slideshows, tiled galleries, coblocks galleries, and block galleries to clean photo grids
    gallery_selectors = [
        ".wp-block-jetpack-slideshow",
        ".wp-block-jetpack-tiled-gallery",
        ".wp-block-coblocks-gallery-stacked",
        ".wp-block-coblocks-gallery-masonry",
        ".wp-block-coblocks-gallery-collage",
        ".coblocks-gallery",
        ".wp-block-gallery",
        ".blocks-gallery-grid",
        ".tiled-gallery",
    ]
    for sel in gallery_selectors:
        for gal in list(soup.select(sel)):
            # Skip if already inside a decomposed parent
            if gal.parent is None:
                continue
            figs = []
            seen_paths = set()
            for img in gal.find_all("img"):
                local_path = resolve_img(img, image_map)
                if not local_path or local_path in seen_paths:
                    continue
                seen_paths.add(local_path)
                # Find caption near this img
                cap = ""
                fig_parent = img.find_parent("figure")
                if fig_parent:
                    fc = fig_parent.find("figcaption")
                    if fc:
                        cap = re.sub(r"\s+", " ", fc.get_text(" ", strip=True))
                figs.append((local_path, cap))
            if figs:
                grid = build_photo_grid(soup, figs)
                gal.replace_with(grid)
            else:
                gal.decompose()

    # Clean remaining standalone images
    for img in list(soup.find_all("img")):
        if img.find_parent(class_="photo-grid") or img.find_parent(class_="photo-single"):
            continue
        local_path = resolve_img(img, image_map)
        if not local_path:
            img.decompose()
            continue
        classes = img.get("class", [])
        is_recipe_img = "jetpack-recipe-image" in classes
        img.attrs = {"src": f"file://{local_path}", "alt": ""}
        if is_recipe_img:
            img["class"] = "recipe-thumb"

    # Unwrap links around images (no blue borders or dead links in print)
    for a in list(soup.find_all("a")):
        if a.find("img"):
            a.unwrap()
        else:
            # Keep text of links cleanly without clickable underline clutter
            a.attrs = {}

    # Strip inline styles that could break print layout
    for tag in soup.find_all(True):
        if tag.has_attr("style"):
            del tag["style"]
        if tag.has_attr("width"):
            del tag["width"]
        if tag.has_attr("height"):
            del tag["height"]

    # Clean empty paragraphs and excessive <br> inside recipes
    for p in list(soup.find_all("p")):
        if not p.find("img") and not p.get_text(strip=True):
            p.decompose()

    for rec in soup.select(".jetpack-recipe-content"):
        # Remove leading <br>
        for child in list(rec.children):
            if isinstance(child, Tag) and child.name == "br":
                child.decompose()
            elif isinstance(child, str) and not child.strip():
                continue
            else:
                break

    return str(soup), featured_in_body

BOOK_CSS = """
@page {
    size: 8in 10in;
    margin-top: 0.75in;
    margin-bottom: 0.75in;
    @bottom-center {
        content: counter(page);
        font-family: "Liberation Serif", Georgia, serif;
        font-size: 9pt;
        color: #555;
    }
}

/* Amazon KDP Mirrored Gutter Margins (0.875in inside gutter, 0.65in outside) */
@page :right {
    margin-left: 0.875in;
    margin-right: 0.65in;
    @top-right {
        content: string(post-title);
        font-family: "Liberation Sans", sans-serif;
        font-size: 7.5pt;
        letter-spacing: 0.06em;
        text-transform: uppercase;
        color: #7A6E63;
    }
}

@page :left {
    margin-left: 0.65in;
    margin-right: 0.875in;
    @top-left {
        content: "VERY NEARLY TEATIME";
        font-family: "Liberation Sans", sans-serif;
        font-size: 7.5pt;
        letter-spacing: 0.08em;
        color: #7A6E63;
    }
}

@page :blank {
    @top-left { content: none; }
    @top-right { content: none; }
    @bottom-center { content: none; }
}

@page frontmatter {
    @top-left { content: none; }
    @top-right { content: none; }
    @bottom-center { content: none; }
}

@page toc {
    @top-left {
        content: "TABLE OF CONTENTS";
        font-family: "Liberation Sans", sans-serif;
        font-size: 7.5pt;
        letter-spacing: 0.08em;
        color: #7A6E63;
    }
    @top-right {
        content: "VERY NEARLY TEATIME";
        font-family: "Liberation Sans", sans-serif;
        font-size: 7.5pt;
        letter-spacing: 0.08em;
        color: #7A6E63;
    }
    @bottom-center {
        content: counter(page, lower-roman);
        font-family: "Liberation Serif", Georgia, serif;
        font-size: 9pt;
        color: #555;
    }
}

@page year_divider {
    @top-left { content: none; }
    @top-right { content: none; }
    @bottom-center { content: none; }
}

* {
    box-sizing: border-box;
}

body {
    font-family: "Liberation Serif", "Bitstream Charter", Georgia, serif;
    font-size: 10pt;
    line-height: 1.48;
    color: #24201C;
    margin: 0;
    padding: 0;
}

/* Title Page */
.title-page {
    page: frontmatter;
    text-align: center;
    padding-top: 2.3in;
    break-after: page;
}

.title-ornament {
    font-size: 14pt;
    color: #8C6D46;
    letter-spacing: 0.3em;
    margin-bottom: 0.25in;
}

.book-title {
    font-family: "Bitstream Charter", "Liberation Serif", serif;
    font-size: 34pt;
    font-weight: bold;
    color: #2C1E16;
    letter-spacing: 0.02em;
    margin: 0 0 0.2in 0;
    line-height: 1.15;
}

.book-subtitle {
    font-style: italic;
    font-size: 14pt;
    color: #6B5B4D;
    margin: 0 0 0.55in 0;
}

.title-rule {
    width: 1.8in;
    height: 1pt;
    background: #B89F82;
    margin: 0 auto 0.55in auto;
}

.book-author {
    font-family: "Liberation Sans", sans-serif;
    font-size: 11pt;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: #4A3C31;
    margin: 0 0 0.18in 0;
}

.book-edition {
    font-size: 10pt;
    color: #7A6E63;
    margin: 0;
}

.book-url {
    font-family: "Liberation Sans", sans-serif;
    font-size: 8.5pt;
    letter-spacing: 0.08em;
    color: #8C7B6B;
    margin-top: 2.1in;
}

/* Copyright Page */
.copyright-page {
    page: frontmatter;
    padding-top: 5.2in;
    font-size: 8.5pt;
    line-height: 1.55;
    color: #5C5248;
    break-after: page;
}

.copyright-page p {
    margin: 0 0 0.12in 0;
}

/* About the Author */
.about-section {
    page: frontmatter;
    break-before: right;
    break-after: page;
}

.section-kicker {
    font-family: "Liberation Sans", sans-serif;
    font-size: 8pt;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: #8C6D46;
    margin: 0 0 0.08in 0;
}

.section-heading {
    font-family: "Bitstream Charter", "Liberation Serif", serif;
    font-size: 22pt;
    font-weight: bold;
    color: #2C1E16;
    margin: 0 0 0.25in 0;
    padding-bottom: 0.12in;
    border-bottom: 1pt solid #D9CBB8;
}

.wp-block-media-text {
    display: flex;
    gap: 0.28in;
    align-items: flex-start;
}

.wp-block-media-text__content {
    flex: 1;
}

.wp-block-media-text__media {
    width: 2.1in;
    flex-shrink: 0;
    margin: 0;
}

.wp-block-media-text__media img {
    width: 100%;
    height: auto;
    border-radius: 3pt;
    border: 0.5pt solid #D9CBB8;
}

/* Table of Contents */
.toc-section {
    page: toc;
    break-before: right;
    break-after: page;
}

.toc-year {
    font-family: "Liberation Sans", sans-serif;
    font-size: 9pt;
    font-weight: bold;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: #8C6D46;
    margin: 0.18in 0 0.06in 0;
    padding-bottom: 2pt;
    border-bottom: 0.6pt solid #E3D8C8;
    break-after: avoid;
}

.toc-list {
    list-style: none;
    margin: 0;
    padding: 0;
}

.toc-item {
    font-size: 8.6pt;
    line-height: 1.4;
    margin: 0 0 1.5pt 0;
    break-inside: avoid;
}

.toc-item a {
    text-decoration: none;
    color: #24201C;
    display: block;
}

.toc-date {
    display: inline-block;
    font-family: "Liberation Sans", sans-serif;
    font-size: 7.4pt;
    color: #7A6E63;
    width: 0.56in;
}

.toc-item a::after {
    content: " " leader('.') " " target-counter(attr(href), page);
    font-family: "Liberation Serif", serif;
    font-size: 8.4pt;
    color: #5C5248;
}

/* Year Divider */
.year-divider {
    page: year_divider;
    break-before: page;
    break-after: page;
    text-align: center;
    padding-top: 3.1in;
}

.year-divider-label {
    font-family: "Liberation Sans", sans-serif;
    font-size: 9pt;
    letter-spacing: 0.22em;
    text-transform: uppercase;
    color: #8C6D46;
    margin-bottom: 0.12in;
}

.year-divider-num {
    font-family: "Bitstream Charter", "Liberation Serif", serif;
    font-size: 42pt;
    font-weight: bold;
    color: #2C1E16;
    margin: 0 0 0.18in 0;
}

.year-divider-count {
    font-style: italic;
    font-size: 11pt;
    color: #6B5B4D;
}

/* Individual Posts */
.post-article {
    break-before: page;
}

.post-header {
    margin-bottom: 0.16in;
    padding-bottom: 0.1in;
    border-bottom: 0.8pt solid #D9CBB8;
    break-after: avoid;
}

.post-meta {
    font-family: "Liberation Sans", sans-serif;
    font-size: 7.5pt;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: #8C6D46;
    margin: 0 0 0.05in 0;
}

.post-title {
    font-family: "Bitstream Charter", "Liberation Serif", serif;
    font-size: 17.5pt;
    font-weight: bold;
    line-height: 1.2;
    color: #2C1E16;
    margin: 0;
    string-set: post-title content();
}

.featured-hero {
    margin: 0 0 0.14in 0;
    text-align: center;
    break-inside: avoid;
}

.featured-hero img {
    max-width: 100%;
    max-height: 2.75in;
    width: auto;
    height: auto;
    border-radius: 2pt;
}

/* Body Typography */
.post-body p {
    margin: 0 0 0.095in 0;
    text-align: left;
    orphans: 3;
    widows: 3;
}

.post-body h2, .post-body h3, .post-body h4 {
    font-family: "Bitstream Charter", "Liberation Serif", serif;
    color: #2C1E16;
    margin: 0.16in 0 0.07in 0;
    break-after: avoid;
}

.post-body h3 { font-size: 13pt; }
.post-body h4 { font-size: 11pt; }

.post-body ul, .post-body ol {
    margin: 0.05in 0 0.1in 0.22in;
    padding: 0;
}

.post-body ul.blocks-gallery-grid,
.post-body ul.wp-block-gallery {
    list-style: none;
    margin: 0.1in 0;
    padding: 0;
}

.post-body li {
    margin-bottom: 0.035in;
}

.post-body blockquote {
    margin: 0.12in 0.25in;
    padding-left: 0.15in;
    border-left: 2pt solid #C8B8A6;
    font-style: italic;
    color: #4A3C31;
}

.post-body figure {
    margin: 0.12in auto;
    text-align: center;
    break-inside: avoid;
}

.post-body figure img {
    max-width: 100%;
    max-height: 2.85in;
    width: auto;
    height: auto;
    display: block;
    margin: 0 auto;
    border-radius: 2pt;
}

.post-body img {
    max-width: 100%;
    max-height: 2.85in;
    height: auto;
}

.post-body figcaption {
    font-style: italic;
    font-size: 8.2pt;
    line-height: 1.3;
    color: #6B5B4D;
    margin-top: 4pt;
    text-align: center;
}

/* Clean Print Photo Grids (Galleries & Slideshows) */
.photo-single {
    margin: 0.12in auto;
    text-align: center;
    break-inside: avoid;
}

.photo-single img {
    max-width: 100%;
    max-height: 2.85in;
    width: auto;
    height: auto;
    display: block;
    margin: 0 auto;
    border-radius: 2pt;
}

.photo-grid {
    display: flex;
    flex-wrap: wrap;
    gap: 0.1in;
    margin: 0.12in 0;
    justify-content: flex-start;
}

.photo-grid.cols-2 .grid-item {
    width: 48.3%;
    margin: 0;
    break-inside: avoid;
}

.photo-grid.cols-3 .grid-item {
    width: 31.5%;
    margin: 0;
    break-inside: avoid;
}

.photo-grid .grid-item img {
    width: 100%;
    max-height: 2.05in;
    object-fit: cover;
    border-radius: 2pt;
    display: block;
}

.photo-grid.cols-3 .grid-item img {
    max-height: 1.65in;
}

.photo-grid .grid-item figcaption {
    font-style: italic;
    font-size: 7.8pt;
    line-height: 1.25;
    color: #6B5B4D;
    margin-top: 3pt;
    text-align: center;
}

/* Jetpack Recipe Cards */
.jetpack-recipe {
    background: #FAF7F2;
    border: 0.8pt solid #D4C5B2;
    border-radius: 3pt;
    padding: 0.18in 0.22in;
    margin: 0.18in 0;
}

.jetpack-recipe-title {
    font-family: "Bitstream Charter", "Liberation Serif", serif;
    font-size: 13.5pt;
    font-weight: bold;
    color: #2C1E16;
    margin: 0 0 0.08in 0 !important;
    padding-bottom: 0.06in;
    border-bottom: 0.6pt solid #D4C5B2;
    break-after: avoid;
}

.jetpack-recipe-meta {
    list-style: none !important;
    margin: 0 0 0.12in 0 !important;
    padding: 0 !important;
    display: flex;
    flex-wrap: wrap;
    gap: 0.16in;
    font-family: "Liberation Sans", sans-serif;
    font-size: 8.2pt;
    color: #5C5248;
    break-after: avoid;
}

.jetpack-recipe-meta li {
    margin: 0 !important;
}

.recipe-thumb {
    float: right;
    max-width: 1.65in !important;
    max-height: 1.65in !important;
    margin: 0 0 0.1in 0.16in !important;
    border-radius: 2pt;
    border: 0.5pt solid #D4C5B2;
}

.jetpack-recipe-ingredients-title,
.jetpack-recipe-directions-title {
    font-family: "Liberation Sans", sans-serif !important;
    font-size: 8.5pt !important;
    font-weight: bold;
    letter-spacing: 0.09em;
    text-transform: uppercase;
    color: #8C6D46 !important;
    margin: 0.12in 0 0.06in 0 !important;
    break-after: avoid;
}

.jetpack-recipe-ingredients ul {
    margin: 0 0 0.1in 0.18in !important;
    font-size: 9.3pt;
    line-height: 1.4;
}

.jetpack-recipe-directions {
    font-size: 9.4pt;
    line-height: 1.45;
    clear: both;
}

.jetpack-recipe-directions ol,
.jetpack-recipe-directions ul {
    margin: 0 0 0.08in 0.18in !important;
}
"""

def build_book_html():
    posts, pages, image_map, site_info = load_data()

    # Sort posts chronologically (oldest to newest)
    posts_sorted = sorted(posts, key=lambda p: p["date"])

    # Group by year for TOC and year dividers
    by_year = {}
    for idx, p in enumerate(posts_sorted, 1):
        yr = p["date"][:4]
        by_year.setdefault(yr, []).append((idx, p))

    # About Me page
    about_html = ""
    if pages:
        about_cleaned, _ = clean_post_html(pages[0]["content"]["rendered"], image_map)
        about_html = f"""
        <section class="about-section">
            <p class="section-kicker">Introduction</p>
            <h1 class="section-heading">About Ellen</h1>
            <div class="post-body">{about_cleaned}</div>
        </section>
        """

    # Table of Contents
    toc_parts = [
        '<section class="toc-section">',
        '<p class="section-kicker">Very Nearly Teatime</p>',
        '<h1 class="section-heading">Table of Contents</h1>',
    ]
    for yr in sorted(by_year.keys()):
        toc_parts.append(f'<div class="toc-year">{yr}</div><ul class="toc-list">')
        for idx, p in by_year[yr]:
            title = html_lib.escape(clean_title(p["title"]["rendered"]))
            dt = datetime.fromisoformat(p["date"][:19]).strftime("%b %-d")
            toc_parts.append(
                f'<li class="toc-item"><a href="#post-{idx}">'
                f'<span class="toc-date">{dt}</span>'
                f'<span class="toc-title-text">{title}</span>'
                f'</a></li>'
            )
        toc_parts.append("</ul>")
    toc_parts.append("</section>")
    toc_html = "\n".join(toc_parts)

    # Body articles
    body_parts = []
    first_post_done = False
    for yr in sorted(by_year.keys()):
        items = by_year[yr]
        body_parts.append(f"""
        <section class="year-divider">
            <div class="year-divider-label">Archive</div>
            <div class="year-divider-num">{yr}</div>
            <div class="year-divider-count">{len(items)} Posts</div>
        </section>
        """)
        for idx, p in items:
            title = clean_title(p["title"]["rendered"])
            date_str = format_date(p["date"])
            cats = get_categories(p)
            meta = f"{' • '.join(cats)}  •  {date_str}" if cats else date_str

            fm_url = clean_url(p.get("jetpack_featured_media_url", ""))
            cleaned_body, fm_in_body = clean_post_html(p["content"]["rendered"], image_map, fm_url)

            hero_html = ""
            if fm_url and not fm_in_body and fm_url in image_map:
                hero_html = f'<div class="featured-hero"><img src="file://{image_map[fm_url]}" alt=""/></div>'

            first_cls = " first-post" if not first_post_done else ""
            first_post_done = True

            body_parts.append(f"""
            <article id="post-{idx}" class="post-article{first_cls}">
                <header class="post-header">
                    <div class="post-meta">{html_lib.escape(meta)}</div>
                    <h1 class="post-title">{html_lib.escape(title)}</h1>
                </header>
                {hero_html}
                <div class="post-body">{cleaned_body}</div>
            </article>
            """)

    full_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>Very Nearly Teatime — Collected Posts &amp; Recipes (2019–2023)</title>
<style>{BOOK_CSS}</style>
</head>
<body>
    <section class="title-page">
        <div class="title-ornament">&#10086; &nbsp; &#10086; &nbsp; &#10086;</div>
        <h1 class="book-title">Very Nearly Teatime</h1>
        <p class="book-subtitle">Because isn&#8217;t it always time for tea?!</p>
        <div class="title-rule"></div>
        <p class="book-author">By Ellen</p>
        <p class="book-edition">Collected Posts, Recipes &amp; Tea Traditions &bull; 2019&#8211;2023</p>
        <p class="book-url">verynearlyteatime.com</p>
    </section>

    <section class="copyright-page">
        <p><strong>Very Nearly Teatime: Collected Posts, Recipes &amp; Tea Traditions (2019&#8211;2023)</strong></p>
        <p>Copyright &copy; 2019&#8211;2023 Ellen (verynearlyteatime.com). All rights reserved.</p>
        <p>Originally published online at <em>verynearlyteatime.com</em> between June 2019 and December 2023.</p>
        <p>Formatted for Amazon KDP print publication (8&Prime; &times; 10&Prime; trim size, no bleed).</p>
    </section>

    {about_html}
    {toc_html}
    {''.join(body_parts)}
</body>
</html>
"""
    html_path = os.path.join(OUT_DIR, "book.html")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(full_html)
    print(f"Wrote {html_path} ({len(full_html):,} bytes)")
    return html_path

def main():
    html_path = build_book_html()
    pdf_path = os.path.join(OUT_DIR, "Very_Nearly_Teatime_Amazon_KDP_8x10.pdf")
    print("Rendering Amazon KDP PDF with WeasyPrint...")
    weasyprint.HTML(html_path).write_pdf(pdf_path)
    size_mb = os.path.getsize(pdf_path) / (1024 * 1024)
    print(f"DONE: {pdf_path} ({size_mb:.1f} MB)")

if __name__ == "__main__":
    main()
