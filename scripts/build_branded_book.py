import html as html_lib
import json
import os
import re
import sys
from datetime import datetime
from urllib.parse import urlparse
from bs4 import BeautifulSoup, Tag, NavigableString
from PIL import Image
import pymupdf
import weasyprint

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from i18n import (
    format_date_localized,
    get_data_paths,
    get_locale,
    lang_suffix,
    parse_lang_arg,
)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
FONT_DIR = os.path.join(BASE_DIR, "indesign", "Document fonts")
ART_DIR = os.path.join(BASE_DIR, "art")
OUT_DIR = os.path.join(BASE_DIR, "output")
os.makedirs(OUT_DIR, exist_ok=True)

BOTANICAL_CREST_URI = f"file://{ART_DIR}/botanical_crest_clean.png"
CONNAUGHT_REMADE_PATH = os.path.join(ART_DIR, "connaught_clean.png")
CORNER_TL_URI = f"file://{ART_DIR}/corner_tl.png"
CORNER_TR_URI = f"file://{ART_DIR}/corner_tr.png"
CORNER_BL_URI = f"file://{ART_DIR}/corner_bl.png"
CORNER_BR_URI = f"file://{ART_DIR}/corner_br.png"

ORNAMENT_DIVIDER_SVG = """
<svg viewBox="0 0 220 16" width="140" height="10" xmlns="http://www.w3.org/2000/svg">
  <line x1="0" y1="8" x2="92" y2="8" stroke="#C7B293" stroke-width="0.9"/>
  <polygon points="110,2 116,8 110,14 104,8" fill="#A67C46"/>
  <circle cx="98" cy="8" r="1.5" fill="#1C3D38"/>
  <circle cx="122" cy="8" r="1.5" fill="#1C3D38"/>
  <line x1="128" y1="8" x2="220" y2="8" stroke="#C7B293" stroke-width="0.9"/>
</svg>
"""

END_POST_SVG = """
<svg viewBox="0 0 120 14" width="76" height="9" xmlns="http://www.w3.org/2000/svg">
  <line x1="0" y1="7" x2="46" y2="7" stroke="#D9CBB5" stroke-width="0.8"/>
  <polygon points="60,2 65,7 60,12 55,7" fill="#A67C46"/>
  <line x1="74" y1="7" x2="120" y2="7" stroke="#D9CBB5" stroke-width="0.8"/>
</svg>
"""

YEAR_QUOTES = {
    "2019": ("“Each cup of tea represents an imaginary voyage.”", "Catherine Douzel"),
    "2020": ("“Tea is quiet and our thirst for tea is never far from our craving for beauty.”", "James Norwood Pratt"),
    "2021": ("“Where there’s tea there’s hope.”", "Arthur Wing Pinero"),
    "2022": ("“You can never get a cup of tea large enough or a book long enough to suit me.”", "C. S. Lewis"),
    "2023": ("“Come, let us have some tea and continue to talk about happy things.”", "Chaim Potok"),
}

_DIM_CACHE = {}

def img_aspect(path):
    if path not in _DIM_CACHE:
        try:
            with Image.open(path) as im:
                w, h = im.size
                _DIM_CACHE[path] = w / max(h, 1)
        except Exception:
            _DIM_CACHE[path] = 1.2
    return _DIM_CACHE[path]

def load_data(lang="en"):
    posts_path, pages_path = get_data_paths(BASE_DIR, lang)
    with open(posts_path, encoding="utf-8") as f:
        posts = json.load(f)
    with open(pages_path, encoding="utf-8") as f:
        pages = json.load(f)
    with open(os.path.join(DATA_DIR, "image_map.json"), encoding="utf-8") as f:
        image_map = json.load(f)
    return posts, pages, image_map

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
        if "connaught-menu-picture" in u.lower():
            return CONNAUGHT_REMADE_PATH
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

def bold_ingredient_quantity(li_tag, soup):
    """Bold leading measurements like '1 1/2 c.', '250 g.', '2 large' for scannable cookbook sidebar."""
    text = li_tag.get_text(" ", strip=True)
    m = re.match(
        r"^((?:\d+\s*\+\s*\d+/\d+|\d+\s+\d+/\d+|\d+/\d+|\d+(?:\.\d+)?(?:\s*[-–]\s*\d+(?:\.\d+)?)?)"
        r"(?:\s*(?:c\.|cup|cups|tbsp\.?|tsp\.?|oz\.?|g\.?|ml\.?|lb\.?|lbs\.?|stick|sticks|pinch|dash|pkg\.?|packet|packets|large|medium|small))?)\s+(.*)$",
        text,
        re.IGNORECASE,
    )
    if m and not li_tag.find("strong"):
        qty, rest = m.group(1), m.group(2)
        li_tag.clear()
        st = soup.new_tag("strong", **{"class": "ing-qty"})
        st.string = qty + " "
        li_tag.append(st)
        li_tag.append(NavigableString(rest))

def transform_recipe_card(rec, soup, image_map):
    """Transform Jetpack recipe into a modern two-column cookbook spread (Ingredients left, Directions right)."""
    title_el = rec.find(class_="jetpack-recipe-title")
    title_txt = title_el.get_text(" ", strip=True) if title_el else "Recipe"

    # Extract concise meta (Servings, Time, Difficulty)
    meta_parts = []
    meta_ul = rec.find(class_="jetpack-recipe-meta")
    if meta_ul:
        for li in meta_ul.find_all("li"):
            if "jetpack-recipe-print" in li.get("class", []):
                continue
            txt = re.sub(r"\s+", " ", li.get_text(" ", strip=True))
            if txt:
                meta_parts.append(txt)

    # Ingredients blocks (some recipes have multiple ingredient sub-lists)
    ing_blocks = rec.find_all(class_="jetpack-recipe-ingredients")
    content_div = rec.find(class_="jetpack-recipe-content")

    # If structure is non-standard (no ingredients or no content), keep clean single-col card
    if not ing_blocks or not content_div:
        rec["class"] = ["cookbook-recipe", "recipe-single-col"]
        return

    # Build clean cookbook card
    card = soup.new_tag("div", **{"class": "cookbook-recipe"})
    total_chars = len(rec.get_text(" ", strip=True))
    if total_chars < 2900:
        card["class"].append("recipe-keep-together")

    # Header bar: Title left, Servings/Time right
    hdr = soup.new_tag("div", **{"class": "recipe-header-bar"})
    h3 = soup.new_tag("h3", **{"class": "recipe-card-title"})
    h3.string = title_txt
    hdr.append(h3)
    if meta_parts:
        meta_div = soup.new_tag("div", **{"class": "recipe-card-meta"})
        meta_div.string = "  •  ".join(meta_parts)
        hdr.append(meta_div)
    card.append(hdr)

    # Two-column body
    cols = soup.new_tag("div", **{"class": "recipe-two-col"})

    left_col = soup.new_tag("div", **{"class": "recipe-col-ingredients"})
    for ib in ing_blocks:
        ib.extract()
        h4 = ib.find(["h4", "h5"])
        lbl = soup.new_tag("div", **{"class": "recipe-col-label"})
        lbl.string = h4.get_text(" ", strip=True) if h4 else "Ingredients"
        left_col.append(lbl)
        ul = ib.find("ul") or ib.find("ol")
        if ul:
            new_ul = soup.new_tag("ul", **{"class": "ing-list"})
            for li in ul.find_all("li", recursive=False):
                bold_ingredient_quantity(li, soup)
                new_ul.append(li.extract())
            left_col.append(new_ul)
        else:
            for p in ib.find_all("p"):
                left_col.append(p.extract())

    right_col = soup.new_tag("div", **{"class": "recipe-col-directions"})
    # Unwrap any <div class="jetpack-recipe-directions"> so all direction nodes live cleanly in right_col
    dir_lbl_added = False
    for h4 in content_div.select(".jetpack-recipe-directions-title"):
        lbl = soup.new_tag("div", **{"class": "recipe-col-label"})
        lbl.string = h4.get_text(" ", strip=True) or "Directions"
        h4.replace_with(lbl)
        dir_lbl_added = True

    if not dir_lbl_added:
        lbl = soup.new_tag("div", **{"class": "recipe-col-label"})
        lbl.string = "Directions"
        right_col.append(lbl)

    # Move ALL remaining children of content_div (directions + subsequent paragraphs/lists/notes) into right_col
    for child in list(content_div.children):
        if isinstance(child, Tag):
            if child.name == "br":
                continue
            if "jetpack-recipe-notes" in child.get("class", []):
                n_div = soup.new_tag("div", **{"class": "recipe-tip-box"})
                n_lbl = soup.new_tag("div", **{"class": "recipe-tip-label"})
                n_lbl.string = "Ellen’s Note"
                n_div.append(n_lbl)
                n_p = soup.new_tag("p")
                n_p.string = child.get_text(" ", strip=True)
                n_div.append(n_p)
                right_col.append(n_div)
            elif "jetpack-recipe-directions" in child.get("class", []):
                # Extract inner children cleanly as paragraphs/elements
                for sub in list(child.children):
                    if isinstance(sub, Tag):
                        if sub.name != "br":
                            right_col.append(sub.extract())
                    elif isinstance(sub, NavigableString) and sub.strip():
                        p = soup.new_tag("p")
                        p.string = sub.strip()
                        right_col.append(p)
            else:
                # If a <p> wraps a <div class="jetpack-recipe-directions">, unwrap inner children cleanly
                inner_dir = child.find(class_="jetpack-recipe-directions")
                if inner_dir:
                    for sub in list(inner_dir.children):
                        if isinstance(sub, Tag):
                            if sub.name != "br":
                                right_col.append(sub.extract())
                        elif isinstance(sub, NavigableString) and sub.strip():
                            p = soup.new_tag("p")
                            p.string = sub.strip()
                            right_col.append(p)
                else:
                    if child.get_text(strip=True) or child.find("img"):
                        right_col.append(child.extract())
        elif isinstance(child, NavigableString) and child.strip():
            p = soup.new_tag("p")
            p.string = child.strip()
            right_col.append(p)

    cols.append(left_col)
    cols.append(right_col)
    card.append(cols)
    rec.replace_with(card)

def build_photo_grid(soup, figures_data):
    """Build tight editorial photo collage: 2-col, 3-col, or Magazine Hero + Filmstrip (for 3–4 photos)."""
    count = len(figures_data)
    if count == 1:
        local_path, cap_text = figures_data[0]
        fig = soup.new_tag("figure", **{"class": "editorial-fig"})
        img = soup.new_tag("img", src=f"file://{local_path}", alt="")
        fig.append(img)
        if cap_text:
            fc = soup.new_tag("figcaption")
            fc.string = cap_text
            fig.append(fc)
        return fig

    # Magazine feature collage (like Honey-Lemon Salmon spread): 3 or 4 photos -> small filmstrip + big hero!
    if count in (3, 4):
        collage = soup.new_tag("div", **{"class": "magazine-collage"})
        strip = soup.new_tag("div", **{"class": "collage-strip"})
        # Use last photo as the hero (usually the finished dish!) and first 2-3 as step strip
        steps = figures_data[:-1]
        hero_path, hero_cap = figures_data[-1]
        for local_path, cap_text in steps:
            fig = soup.new_tag("figure", **{"class": "strip-item"})
            fig.append(soup.new_tag("img", src=f"file://{local_path}", alt=""))
            if cap_text:
                fc = soup.new_tag("figcaption")
                fc.string = cap_text
                fig.append(fc)
            strip.append(fig)
        hero = soup.new_tag("figure", **{"class": "collage-hero"})
        hero.append(soup.new_tag("img", src=f"file://{hero_path}", alt=""))
        if hero_cap:
            fc = soup.new_tag("figcaption")
            fc.string = hero_cap
            hero.append(fc)
        collage.append(strip)
        collage.append(hero)
        return collage

    grid = soup.new_tag("div")
    if count % 3 == 0 and count >= 6:
        grid["class"] = ["photo-grid", "cols-3"]
    else:
        grid["class"] = ["photo-grid", "cols-2"]

    for local_path, cap_text in figures_data:
        fig = soup.new_tag("figure", **{"class": "grid-item"})
        fig.append(soup.new_tag("img", src=f"file://{local_path}", alt=""))
        if cap_text:
            fc = soup.new_tag("figcaption")
            fc.string = cap_text
            fig.append(fc)
        grid.append(fig)
    return grid

def extract_single_fig_info(tag):
    """If tag is a standalone figure containing 1 img, return (local_path, caption_text), else None."""
    if not isinstance(tag, Tag):
        return None
    if tag.name == "figure" and "grid-item" not in tag.get("class", []) and "strip-item" not in tag.get("class", []) and "collage-hero" not in tag.get("class", []):
        imgs = tag.find_all("img")
        if len(imgs) == 1:
            src = imgs[0].get("src", "")
            if src.startswith("file://"):
                fc = tag.find("figcaption")
                cap = re.sub(r"\s+", " ", fc.get_text(" ", strip=True)) if fc else ""
                return (src[7:], cap)
    return None

def optimize_editorial_flow(soup):
    """
    1. Merge consecutive standalone figures (with no text between them) into side-by-side photo grids.
    2. Convert remaining standalone figures into alternating float-right / float-left wrapped editorial photos.
    3. If a standalone figure is at the very end with no text after it, move it right before its preceding <p>
       so text wraps beside it instead of leaving whitespace.
    """
    # Work on direct children of soup
    children = [c for c in list(soup.children) if not (isinstance(c, NavigableString) and not c.strip())]

    # Pass 1: Merge consecutive standalone figures
    i = 0
    while i < len(children):
        info = extract_single_fig_info(children[i])
        if info:
            run = [(children[i], info)]
            j = i + 1
            while j < len(children):
                nxt = extract_single_fig_info(children[j])
                if nxt:
                    run.append((children[j], nxt))
                    j += 1
                else:
                    break
            if len(run) >= 2:
                grid = build_photo_grid(soup, [r[1] for r in run])
                run[0][0].replace_with(grid)
                for elem, _ in run[1:]:
                    elem.decompose()
            i = j
        else:
            i += 1

    # Pass 2: Float remaining standalone figures alternating right/left so prose wraps cleanly
    children = [c for c in list(soup.children) if not (isinstance(c, NavigableString) and not c.strip())]
    float_side = 0  # 0 = right, 1 = left

    for idx, el in enumerate(children):
        info = extract_single_fig_info(el)
        if not info:
            continue
        local_path, _ = info
        # Special case: Keep the remade Connaught illustration centered & proud
        if local_path == CONNAUGHT_REMADE_PATH:
            el["class"] = ["editorial-illustration"]
            continue

        # Check neighbors
        prev_el = children[idx - 1] if idx > 0 else None
        next_el = children[idx + 1] if idx + 1 < len(children) else None
        has_text_after = isinstance(next_el, Tag) and next_el.name in ("p", "ul", "ol", "blockquote")
        has_text_before = isinstance(prev_el, Tag) and prev_el.name == "p"

        aspect = img_aspect(local_path)
        size_cls = "float-portrait" if aspect < 0.92 else "float-landscape"
        side_cls = "float-right" if (float_side % 2 == 0) else "float-left"

        if has_text_after:
            el["class"] = ["editorial-float", side_cls, size_cls]
            float_side += 1
        elif has_text_before:
            # Move figure right before the preceding paragraph so the closing paragraph wraps around it!
            el["class"] = ["editorial-float", side_cls, size_cls]
            prev_el.insert_before(el.extract())
            float_side += 1
        else:
            el["class"] = ["editorial-centered"]

def clean_post_html(raw_html, image_map, featured_url="", is_about=False):
    soup = BeautifulSoup(raw_html, "html.parser")

    for tag in soup.find_all(["script", "style", "iframe", "noscript", "button", "input", "form", "svg"]):
        tag.decompose()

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

    fm_stem = filename_stem(featured_url)
    featured_in_body = False
    if fm_stem:
        for img in soup.find_all("img"):
            for attr in ("data-orig-file", "src"):
                if filename_stem(img.get(attr, "")) == fm_stem:
                    featured_in_body = True
                    break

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
            if gal.parent is None:
                continue
            figs = []
            seen_paths = set()
            for img in gal.find_all("img"):
                local_path = resolve_img(img, image_map)
                if not local_path or local_path in seen_paths:
                    continue
                seen_paths.add(local_path)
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

    # Clean remaining images
    for img in list(soup.find_all("img")):
        if img.get("src", "").startswith("file://"):
            continue
        if img.find_parent(class_="photo-grid") or img.find_parent(class_="magazine-collage") or img.find_parent(class_="editorial-fig"):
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

    # Unwrap links
    for a in list(soup.find_all("a")):
        if a.find("img"):
            a.unwrap()
        else:
            a.attrs = {}

    # Unwrap <p> that contain ONLY an <img> into clean <figure> so editorial wrapping handles them
    for p in list(soup.find_all("p")):
        if p.find_parent(class_="jetpack-recipe") or p.find_parent(class_="wp-block-media-text"):
            continue
        imgs = p.find_all("img")
        if len(imgs) == 1 and not p.get_text(strip=True):
            fig = soup.new_tag("figure")
            fig.append(imgs[0].extract())
            p.replace_with(fig)

    # Strip inline styles
    for tag in soup.find_all(True):
        for attr in ("style", "width", "height"):
            if tag.has_attr(attr):
                del tag[attr]

    # Remove empty paragraphs
    for p in list(soup.find_all("p")):
        if not p.find("img") and not p.get_text(strip=True):
            p.decompose()

    # Transform Jetpack recipe blocks into modern 2-column cookbook cards
    for rec in list(soup.select(".jetpack-recipe")):
        transform_recipe_card(rec, soup, image_map)

    # Apply editorial text wrapping & consecutive photo pairing (skip About Me media-text layout)
    if not is_about:
        optimize_editorial_flow(soup)
    else:
        # Style Connaught illustration nicely on About Me page
        for img in soup.find_all("img"):
            if CONNAUGHT_REMADE_PATH in img.get("src", ""):
                fig = img.find_parent("figure")
                if fig:
                    fig["class"] = ["editorial-illustration"]

    return str(soup), featured_in_body

def build_css(loc):
    book_upper = loc["book_title"].upper().replace('"', '\\"')
    toc_upper = loc["toc_title"].upper().replace('"', '\\"')
    return f"""
@font-face {{
    font-family: "Playfair Display";
    src: url("file://{FONT_DIR}/PlayfairDisplay-Regular.ttf") format("truetype");
    font-weight: 400 900;
    font-style: normal;
}}
@font-face {{
    font-family: "Playfair Display";
    src: url("file://{FONT_DIR}/PlayfairDisplay-Italic.ttf") format("truetype");
    font-weight: 400 900;
    font-style: italic;
}}
@font-face {{
    font-family: "Lora";
    src: url("file://{FONT_DIR}/Lora-Regular.ttf") format("truetype");
    font-weight: 400 700;
    font-style: normal;
}}
@font-face {{
    font-family: "Lora";
    src: url("file://{FONT_DIR}/Lora-Italic.ttf") format("truetype");
    font-weight: 400 700;
    font-style: italic;
}}
@font-face {{
    font-family: "Montserrat";
    src: url("file://{FONT_DIR}/Montserrat-Regular.ttf") format("truetype");
    font-weight: 300 700;
    font-style: normal;
}}

/* Amazon KDP 8" x 10" No-Bleed Mirrored Margins (0.875in inside gutter, 0.65in outside) */
@page {{
    size: 8in 10in;
    margin-top: 0.78in;
    margin-bottom: 0.76in;
    @top-center {{
        content: string(post-cat);
        font-family: "Montserrat", sans-serif;
        font-size: 6.8pt;
        font-weight: 600;
        letter-spacing: 0.18em;
        text-transform: uppercase;
        color: #A67C46;
        vertical-align: bottom;
        padding-bottom: 8pt;
    }}
}}

@page :right {{
    margin-left: 0.875in;
    margin-right: 0.65in;
    @top-right-corner {{
        content: "";
        background-image: url("{CORNER_TR_URI}");
        background-size: 0.56in 0.56in;
        background-repeat: no-repeat;
        background-position: right 0.16in top 0.16in;
    }}
    @bottom-right-corner {{
        content: "";
        background-image: url("{CORNER_BR_URI}");
        background-size: 0.56in 0.56in;
        background-repeat: no-repeat;
        background-position: right 0.16in bottom 0.16in;
    }}
    @bottom-right {{
        content: string(post-title) "   " counter(page);
        font-family: "Montserrat", sans-serif;
        font-size: 7pt;
        font-weight: 500;
        letter-spacing: 0.1em;
        text-transform: uppercase;
        color: #6E6257;
        border-top: 0.5pt solid #DFD2BE;
        padding-top: 6pt;
        vertical-align: top;
    }}
}}

@page :left {{
    margin-left: 0.65in;
    margin-right: 0.875in;
    @top-left-corner {{
        content: "";
        background-image: url("{CORNER_TL_URI}");
        background-size: 0.56in 0.56in;
        background-repeat: no-repeat;
        background-position: left 0.16in top 0.16in;
    }}
    @bottom-left-corner {{
        content: "";
        background-image: url("{CORNER_BL_URI}");
        background-size: 0.56in 0.56in;
        background-repeat: no-repeat;
        background-position: left 0.16in bottom 0.16in;
    }}
    @bottom-left {{
        content: counter(page) "   {book_upper}";
        font-family: "Montserrat", sans-serif;
        font-size: 7pt;
        font-weight: 500;
        letter-spacing: 0.12em;
        color: #1C3D38;
        border-top: 0.5pt solid #DFD2BE;
        padding-top: 6pt;
        vertical-align: top;
    }}
}}

@page :blank {{
    @top-center {{ content: none; }}
    @top-left-corner {{ background-image: none; }}
    @top-right-corner {{ background-image: none; }}
    @bottom-left-corner {{ background-image: none; }}
    @bottom-right-corner {{ background-image: none; }}
    @bottom-left {{ content: none; border: none; }}
    @bottom-right {{ content: none; border: none; }}
}}

@page frontmatter {{
    @top-center {{ content: none; }}
    @top-left-corner {{ background-image: none; }}
    @top-right-corner {{ background-image: none; }}
    @bottom-left-corner {{ background-image: none; }}
    @bottom-right-corner {{ background-image: none; }}
    @bottom-left {{ content: none; border: none; }}
    @bottom-right {{ content: none; border: none; }}
}}

@page toc {{
    @top-center {{
        content: "{toc_upper}";
        font-family: "Montserrat", sans-serif;
        font-size: 7pt;
        font-weight: 600;
        letter-spacing: 0.18em;
        color: #A67C46;
        vertical-align: bottom;
        padding-bottom: 8pt;
    }}
    @bottom-left {{
        content: counter(page, lower-roman) "   VERY NEARLY TEATIME";
        font-family: "Montserrat", sans-serif;
        font-size: 7pt;
        letter-spacing: 0.12em;
        color: #6E6257;
        border-top: 0.5pt solid #DFD2BE;
        padding-top: 6pt;
        vertical-align: top;
    }}
    @bottom-right {{
        content: "TABLE OF CONTENTS   " counter(page, lower-roman);
        font-family: "Montserrat", sans-serif;
        font-size: 7pt;
        letter-spacing: 0.12em;
        color: #6E6257;
        border-top: 0.5pt solid #DFD2BE;
        padding-top: 6pt;
        vertical-align: top;
    }}
}}

@page chapter_opener {{
    @top-center {{ content: none; }}
    @top-left-corner {{ background-image: none; }}
    @top-right-corner {{ background-image: none; }}
    @bottom-left-corner {{ background-image: none; }}
    @bottom-right-corner {{ background-image: none; }}
    @bottom-left {{ content: none; border: none; }}
    @bottom-right {{ content: none; border: none; }}
}}

* {{
    box-sizing: border-box;
}}

body {{
    font-family: "Lora", Georgia, serif;
    font-size: 9.6pt;
    line-height: 1.48;
    color: #221C18;
    margin: 0;
    padding: 0;
}}

/* Watercolor Botanical Crest */
.crest-img {{
    width: 1.7in;
    height: auto;
    display: block;
    margin: 0 auto 0.14in auto;
}}

.crest-img-sm {{
    width: 1.35in;
    height: auto;
    display: block;
    margin: 0 auto 0.12in auto;
}}

/* Half-Title Page */
.half-title-page {{
    page: frontmatter;
    text-align: center;
    padding-top: 2.8in;
    break-after: page;
}}

.half-title-name {{
    font-family: "Playfair Display", serif;
    font-size: 24pt;
    font-weight: 600;
    color: #1C3D38;
    letter-spacing: 0.04em;
    margin: 0.14in 0 0.08in 0;
}}

.half-title-sub {{
    font-family: "Montserrat", sans-serif;
    font-size: 7.5pt;
    letter-spacing: 0.22em;
    text-transform: uppercase;
    color: #A67C46;
}}

/* Epigraph Page */
.epigraph-page {{
    page: frontmatter;
    text-align: center;
    padding: 3.5in 0.7in 0 0.7in;
    break-after: page;
}}

.epigraph-quote {{
    font-family: "Playfair Display", serif;
    font-style: italic;
    font-size: 13pt;
    line-height: 1.65;
    color: #1C3D38;
    margin: 0 0 0.18in 0;
}}

.epigraph-author {{
    font-family: "Montserrat", sans-serif;
    font-size: 7.5pt;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    color: #A67C46;
}}

/* Branded Title Page */
.title-page {{
    page: frontmatter;
    break-after: page;
}}

.title-frame-outer {{
    border: 1.5pt solid #1C3D38;
    padding: 6pt;
    height: 8.35in;
    position: relative;
}}

.title-frame-inner {{
    border: 0.6pt solid #A67C46;
    height: 100%;
    text-align: center;
    padding: 0.9in 0.55in 0.6in 0.55in;
    position: relative;
}}

.frame-corner {{
    position: absolute;
    width: 0.68in;
    height: 0.68in;
}}
.fc-tl {{ top: 8pt; left: 8pt; }}
.fc-tr {{ top: 8pt; right: 8pt; }}
.fc-bl {{ bottom: 8pt; left: 8pt; }}
.fc-br {{ bottom: 8pt; right: 8pt; }}

.title-kicker {{
    font-family: "Montserrat", sans-serif;
    font-size: 7.8pt;
    font-weight: 500;
    letter-spacing: 0.24em;
    text-transform: uppercase;
    color: #A67C46;
    margin: 0.15in 0 0.2in 0;
}}

.book-title {{
    font-family: "Playfair Display", serif;
    font-size: 38pt;
    font-weight: 700;
    color: #1C3D38;
    line-height: 1.1;
    margin: 0 0 0.2in 0;
}}

.book-subtitle {{
    font-family: "Playfair Display", serif;
    font-style: italic;
    font-size: 13.5pt;
    color: #5C4E43;
    margin: 0 0 0.3in 0;
}}

.title-divider {{
    margin: 0 auto 0.3in auto;
}}

.book-author {{
    font-family: "Montserrat", sans-serif;
    font-size: 10.5pt;
    font-weight: 600;
    letter-spacing: 0.22em;
    text-transform: uppercase;
    color: #221C18;
    margin: 0 0 0.14in 0;
}}

.book-edition {{
    font-family: "Lora", serif;
    font-size: 9.6pt;
    color: #6E6257;
    margin: 0;
}}

.title-imprint {{
    position: absolute;
    bottom: 0.5in;
    left: 0;
    right: 0;
    text-align: center;
}}

.imprint-name {{
    font-family: "Montserrat", sans-serif;
    font-size: 7.5pt;
    font-weight: 600;
    letter-spacing: 0.2em;
    text-transform: uppercase;
    color: #1C3D38;
    margin: 0 0 3pt 0;
}}

.imprint-url {{
    font-family: "Lora", serif;
    font-style: italic;
    font-size: 8.5pt;
    color: #A67C46;
    margin: 0;
}}

/* Copyright & Colophon */
.copyright-page {{
    page: frontmatter;
    padding-top: 4.8in;
    font-size: 8.3pt;
    line-height: 1.6;
    color: #5C5248;
    break-after: page;
}}

.copyright-page p {{
    margin: 0 0 0.11in 0;
}}

.colophon-rule {{
    width: 1.2in;
    height: 0.8pt;
    background: #A67C46;
    margin: 0.18in 0;
}}

/* About the Author */
.about-section {{
    page: frontmatter;
    break-before: right;
    break-after: page;
}}

.section-kicker {{
    font-family: "Montserrat", sans-serif;
    font-size: 7.5pt;
    font-weight: 600;
    letter-spacing: 0.2em;
    text-transform: uppercase;
    color: #A67C46;
    margin: 0 0 0.06in 0;
}}

.section-heading {{
    font-family: "Playfair Display", serif;
    font-size: 23pt;
    font-weight: 700;
    color: #1C3D38;
    margin: 0 0 0.1in 0;
}}

.section-rule {{
    border: none;
    border-top: 1.2pt solid #1C3D38;
    border-bottom: 0.5pt solid #A67C46;
    height: 3pt;
    margin: 0 0 0.22in 0;
}}

.wp-block-media-text {{
    display: flex;
    gap: 0.28in;
    align-items: flex-start;
    margin-bottom: 0.14in;
}}

.wp-block-media-text__content {{
    flex: 1;
}}

.wp-block-media-text__media {{
    width: 1.95in;
    flex-shrink: 0;
    margin: 0;
    padding: 4pt;
    border: 0.7pt solid #C7B293;
    background: #F9F5EE;
}}

.wp-block-media-text__media img {{
    width: 100%;
    height: auto;
    display: block;
}}

.editorial-illustration {{
    margin: 0.14in auto !important;
    text-align: center;
    break-inside: avoid;
    clear: both;
}}

.editorial-illustration img {{
    max-width: 3.6in !important;
    max-height: 3.4in !important;
    width: auto;
    height: auto;
    border: none !important;
    padding: 0 !important;
    background: transparent !important;
    display: block;
    margin: 0 auto;
}}

/* Table of Contents */
.toc-section {{
    page: toc;
    break-before: right;
    break-after: page;
}}

.toc-year {{
    font-family: "Montserrat", sans-serif;
    font-size: 8.5pt;
    font-weight: 600;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    color: #1C3D38;
    margin: 0.15in 0 0.05in 0;
    padding-bottom: 2pt;
    border-bottom: 0.8pt solid #A67C46;
    break-after: avoid;
}}

.toc-list {{
    list-style: none;
    margin: 0;
    padding: 0;
}}

.toc-item {{
    font-size: 8.4pt;
    line-height: 1.4;
    margin: 0 0 1pt 0;
    break-inside: avoid;
}}

.toc-item a {{
    text-decoration: none;
    color: #221C18;
    display: block;
}}

.toc-date {{
    display: inline-block;
    font-family: "Montserrat", sans-serif;
    font-size: 7pt;
    font-weight: 500;
    color: #A67C46;
    width: 0.56in;
}}

.toc-item a::after {{
    content: " " leader('.') " " target-counter(attr(href), page);
    font-family: "Playfair Display", serif;
    font-size: 8.4pt;
    color: #1C3D38;
}}

/* Year Chapter Openers */
.year-divider {{
    page: chapter_opener;
    break-before: page;
    break-after: page;
}}

.year-frame {{
    border: 1pt solid #D9CBB5;
    padding: 5pt;
    height: 8.35in;
}}

.year-frame-inner {{
    border: 0.6pt solid #1C3D38;
    background: #FBF8F3;
    height: 100%;
    text-align: center;
    padding: 1.85in 0.7in 0 0.7in;
    position: relative;
}}

.year-divider-label {{
    font-family: "Montserrat", sans-serif;
    font-size: 8pt;
    font-weight: 600;
    letter-spacing: 0.26em;
    text-transform: uppercase;
    color: #A67C46;
    margin: 0.14in 0 0.08in 0;
}}

.year-divider-num {{
    font-family: "Playfair Display", serif;
    font-size: 52pt;
    font-weight: 700;
    color: #1C3D38;
    line-height: 1;
    margin: 0 0 0.14in 0;
}}

.year-divider-count {{
    font-family: "Montserrat", sans-serif;
    font-size: 8pt;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: #6E6257;
    margin: 0 0 0.3in 0;
}}

.year-quote {{
    font-family: "Playfair Display", serif;
    font-style: italic;
    font-size: 11.5pt;
    line-height: 1.55;
    color: #4A3E35;
    margin: 0.22in 0 0.08in 0;
}}

.year-quote-author {{
    font-family: "Montserrat", sans-serif;
    font-size: 7.2pt;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: #A67C46;
}}

/* Individual Guidebook Entries */
.post-article {{
    break-before: page;
}}

.post-header {{
    margin-bottom: 0.16in;
    padding-bottom: 0.1in;
    border-bottom: 1.1pt solid #1C3D38;
    break-after: avoid;
}}

.post-meta {{
    font-family: "Montserrat", sans-serif;
    font-size: 7pt;
    font-weight: 600;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: #A67C46;
    margin: 0 0 0.05in 0;
}}

.post-cat-str {{
    color: #1C3D38;
    string-set: post-cat content();
}}

.post-title {{
    font-family: "Playfair Display", serif;
    font-size: 18pt;
    font-weight: 700;
    line-height: 1.18;
    color: #1C3D38;
    margin: 0;
    string-set: post-title content();
}}

/* Floated Hero Image beside Opening Paragraphs (Zero Wasted Space) */
.featured-hero-float {{
    float: right;
    width: 2.95in;
    margin: 0.03in 0 0.12in 0.22in;
    padding: 3pt;
    border: 0.6pt solid #D9CBB5;
    background: #FFFFFF;
    break-inside: avoid;
}}

.featured-hero-float.hero-portrait {{
    width: 2.3in;
}}

.featured-hero-float img {{
    width: 100%;
    max-height: 2.85in;
    object-fit: cover;
    display: block;
}}

/* Editorial Body Copy with Justified Text Wrapping */
.post-body {{
    text-align: justify;
    hyphens: auto;
}}

.post-body p {{
    margin: 0 0 0.09in 0;
    orphans: 3;
    widows: 3;
}}

.post-body h2, .post-body h3, .post-body h4 {{
    font-family: "Playfair Display", serif;
    color: #1C3D38;
    margin: 0.16in 0 0.07in 0;
    text-align: left;
    clear: both;
    break-after: avoid;
}}

.post-body h3 {{ font-size: 13pt; }}
.post-body h4 {{ font-size: 11pt; }}

.post-body ul, .post-body ol {{
    margin: 0.05in 0 0.1in 0.22in;
    padding: 0;
    text-align: left;
}}

.post-body li {{
    margin-bottom: 0.035in;
}}

.post-body blockquote {{
    margin: 0.12in 0.18in;
    padding: 0.08in 0.16in;
    border-left: 2.2pt solid #A67C46;
    background: #FBF8F3;
    font-style: italic;
    color: #4A3E35;
    clear: both;
    break-inside: avoid;
}}

/* Wrapped Standalone Editorial Floats */
.editorial-float {{
    margin: 0.04in 0 0.12in 0;
    padding: 3pt;
    border: 0.6pt solid #D9CBB5;
    background: #FFFFFF;
    break-inside: avoid;
    text-align: center;
}}

.editorial-float.float-right {{
    float: right;
    margin-left: 0.22in;
}}

.editorial-float.float-left {{
    float: left;
    margin-right: 0.22in;
}}

.editorial-float.float-portrait {{
    width: 2.25in;
}}

.editorial-float.float-landscape {{
    width: 2.95in;
}}

.editorial-float img {{
    width: 100%;
    max-height: 3.1in;
    object-fit: cover;
    display: block;
}}

.editorial-centered {{
    margin: 0.12in auto;
    text-align: center;
    clear: both;
    break-inside: avoid;
}}

.editorial-centered img {{
    max-width: 100%;
    max-height: 2.8in;
    width: auto;
    height: auto;
    padding: 3pt;
    border: 0.6pt solid #D9CBB5;
    background: #FFFFFF;
    display: block;
    margin: 0 auto;
}}

.post-body figcaption {{
    font-family: "Lora", serif;
    font-style: italic;
    font-size: 7.6pt;
    line-height: 1.28;
    color: #6E6257;
    margin-top: 4pt;
    text-align: center;
}}

/* Magazine Feature Collage (Step Strip + Large Hero, like Reference Spread!) */
.magazine-collage {{
    display: flex;
    gap: 0.12in;
    margin: 0.14in 0;
    clear: both;
    break-inside: avoid;
    align-items: stretch;
}}

.collage-strip {{
    width: 32%;
    display: flex;
    flex-direction: column;
    gap: 0.08in;
    justify-content: space-between;
}}

.collage-strip .strip-item {{
    margin: 0;
    padding: 2pt;
    border: 0.5pt solid #DED2C0;
    background: #FFFFFF;
}}

.collage-strip .strip-item img {{
    width: 100%;
    height: 1.15in;
    object-fit: cover;
    display: block;
}}

.collage-hero {{
    flex: 1;
    margin: 0;
    padding: 3pt;
    border: 0.6pt solid #D9CBB5;
    background: #FFFFFF;
    display: flex;
    flex-direction: column;
    justify-content: center;
}}

.collage-hero img {{
    width: 100%;
    max-height: 3.7in;
    height: 100%;
    object-fit: cover;
    display: block;
}}

/* Standard 2-Col and 3-Col Photo Grids */
.photo-grid {{
    display: flex;
    flex-wrap: wrap;
    gap: 0.1in;
    margin: 0.14in 0;
    clear: both;
    justify-content: flex-start;
}}

.photo-grid.cols-2 .grid-item {{
    width: 48.4%;
    margin: 0;
    padding: 2.5pt;
    border: 0.5pt solid #DED2C0;
    background: #FFFFFF;
    break-inside: avoid;
}}

.photo-grid.cols-3 .grid-item {{
    width: 31.6%;
    margin: 0;
    padding: 2pt;
    border: 0.5pt solid #DED2C0;
    background: #FFFFFF;
    break-inside: avoid;
}}

.photo-grid .grid-item img {{
    width: 100%;
    height: 1.95in;
    object-fit: cover;
    display: block;
}}

.photo-grid.cols-3 .grid-item img {{
    height: 1.5in;
}}

/* Modern Two-Column Cookbook Recipe Spread (Reference Style!) */
.cookbook-recipe {{
    clear: both;
    background: #FAF6F0;
    border: 0.7pt solid #D9CBB5;
    border-top: 2.5pt solid #1C3D38;
    padding: 0.16in 0.2in;
    margin: 0.16in 0;
    box-decoration-break: clone;
    text-align: left;
    hyphens: none;
}}

.cookbook-recipe.recipe-keep-together {{
    break-inside: avoid;
}}

.recipe-header-bar {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    flex-wrap: wrap;
    gap: 0.08in 0.2in;
    padding-bottom: 0.08in;
    margin-bottom: 0.12in;
    border-bottom: 0.7pt solid #C7B293;
    break-after: avoid;
}}

.recipe-card-title {{
    font-family: "Playfair Display", serif !important;
    font-size: 13.5pt !important;
    font-weight: 700;
    color: #1C3D38 !important;
    margin: 0 !important;
    line-height: 1.2;
}}

.recipe-card-meta {{
    font-family: "Lora", serif;
    font-style: italic;
    font-size: 8.2pt;
    color: #6E6257;
    text-align: right;
}}

.recipe-two-col {{
    display: flex;
    gap: 0.22in;
    align-items: flex-start;
}}

.recipe-col-ingredients {{
    width: 33%;
    flex-shrink: 0;
    padding-right: 0.14in;
    border-right: 0.6pt solid #D9CBB5;
}}

.recipe-col-directions {{
    flex: 1;
    font-size: 9pt;
    line-height: 1.46;
}}

.recipe-col-label {{
    font-family: "Montserrat", sans-serif;
    font-size: 7.2pt;
    font-weight: 600;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: #A67C46;
    margin: 0 0 0.07in 0;
    break-after: avoid;
}}

.ing-list {{
    list-style: none !important;
    margin: 0 0 0.1in 0 !important;
    padding: 0 !important;
    font-size: 8.4pt;
    line-height: 1.38;
    color: #2A231E;
}}

.ing-list li {{
    margin-bottom: 4.5pt;
    break-inside: avoid;
}}

.ing-qty {{
    font-weight: 700;
    color: #1C3D38;
}}

.recipe-col-directions p {{
    margin: 0 0 0.075in 0;
    orphans: 3;
    widows: 3;
}}

.recipe-col-directions ol,
.recipe-col-directions ul {{
    margin: 0 0 0.08in 0.16in !important;
    padding: 0 !important;
}}

.recipe-col-directions li {{
    margin-bottom: 4pt;
    break-inside: avoid;
}}

.recipe-tip-box {{
    margin-top: 0.1in;
    padding: 0.08in 0.11in;
    background: #FFFFFF;
    border-left: 2pt solid #A67C46;
    font-size: 8.4pt;
    break-inside: avoid;
}}

.recipe-tip-label {{
    font-family: "Montserrat", sans-serif;
    font-size: 6.8pt;
    font-weight: 600;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: #1C3D38;
    margin-bottom: 3pt;
}}

/* End of Post Flourish */
.post-end-ornament {{
    clear: both;
    text-align: center;
    margin-top: 0.18in;
    break-before: avoid;
}}
"""

def build_book_html(lang="en"):
    loc = get_locale(lang)
    posts, pages, image_map = load_data(lang)
    posts_sorted = sorted(posts, key=lambda p: p["date"])

    by_year = {}
    for idx, p in enumerate(posts_sorted, 1):
        yr = p["date"][:4]
        by_year.setdefault(yr, []).append((idx, p))

    # About Me page (with remade watercolor Connaught illustration!)
    about_html = ""
    if pages:
        about_cleaned, _ = clean_post_html(pages[0]["content"]["rendered"], image_map, is_about=True)
        about_html = f"""
        <section class="about-section">
            <p class="section-kicker">{html_lib.escape(loc["about_author_kicker"])}</p>
            <h1 class="section-heading">{html_lib.escape(loc["cover_bio_heading"])}</h1>
            <hr class="section-rule"/>
            <div class="post-body">{about_cleaned}</div>
        </section>
        """

    # Table of Contents
    toc_parts = [
        '<section class="toc-section">',
        f'<p class="section-kicker">{html_lib.escape(loc["book_title"])}</p>',
        f'<h1 class="section-heading">{html_lib.escape(loc["toc_title"])}</h1>',
        '<hr class="section-rule"/>',
    ]
    for yr in sorted(by_year.keys()):
        toc_parts.append(f'<div class="toc-year">{yr}</div><ul class="toc-list">')
        for idx, p in by_year[yr]:
            title = html_lib.escape(clean_title(p["title"]["rendered"]))
            dt = format_date_localized(p["date"], lang=lang, short=True)
            toc_parts.append(
                f'<li class="toc-item"><a href="#post-{idx}">'
                f'<span class="toc-date">{html_lib.escape(dt)}</span>'
                f'{title}</a></li>'
            )
        toc_parts.append("</ul>")
    toc_parts.append("</section>")
    toc_html = "\n".join(toc_parts)

    # Body articles
    body_parts = []
    for yr in sorted(by_year.keys()):
        items = by_year[yr]
        q_text, q_author = loc["year_quotes"].get(yr, ("", ""))
        body_parts.append(f"""
        <section class="year-divider">
            <div class="year-frame"><div class="year-frame-inner">
                <img class="frame-corner fc-tl" src="{CORNER_TL_URI}" alt=""/>
                <img class="frame-corner fc-tr" src="{CORNER_TR_URI}" alt=""/>
                <img class="frame-corner fc-bl" src="{CORNER_BL_URI}" alt=""/>
                <img class="frame-corner fc-br" src="{CORNER_BR_URI}" alt=""/>
                <img class="crest-img" src="{BOTANICAL_CREST_URI}" alt=""/>
                <div class="year-divider-label">{html_lib.escape(loc["archive_kicker"])}</div>
                <div class="year-divider-num">{yr}</div>
                <div class="year-divider-count">{html_lib.escape(loc["collected_posts_fmt"].format(n=len(items)))}</div>
                <div>{ORNAMENT_DIVIDER_SVG}</div>
                <p class="year-quote">{html_lib.escape(q_text)}</p>
                <p class="year-quote-author">&mdash; {html_lib.escape(q_author)}</p>
            </div></div>
        </section>
        """)
        for idx, p in items:
            title = clean_title(p["title"]["rendered"])
            date_str = format_date_localized(p["date"], lang=lang, short=False)
            cats = get_categories(p)
            cat_label = " • ".join(cats) if cats else loc["default_category"]
            meta_html = f'<span class="post-cat-str">{html_lib.escape(cat_label)}</span> &nbsp;&#9670;&nbsp; {html_lib.escape(date_str)}'

            fm_url = clean_url(p.get("jetpack_featured_media_url", ""))
            cleaned_body, fm_in_body = clean_post_html(p["content"]["rendered"], image_map, fm_url, is_about=False)

            hero_html = ""
            if fm_url and not fm_in_body and fm_url in image_map:
                hp = image_map[fm_url]
                p_cls = " hero-portrait" if img_aspect(hp) < 0.92 else ""
                hero_html = f'<div class="featured-hero-float{p_cls}"><img src="file://{hp}" alt=""/></div>'

            body_parts.append(f"""
            <article id="post-{idx}" class="post-article">
                <header class="post-header">
                    <div class="post-meta">{meta_html}</div>
                    <h1 class="post-title">{html_lib.escape(title)}</h1>
                </header>
                <div class="post-body">
                    {hero_html}
                    {cleaned_body}
                    <div class="post-end-ornament">{END_POST_SVG}</div>
                </div>
            </article>
            """)

    full_html = f"""<!DOCTYPE html>
<html lang="{loc['html_lang']}">
<head>
<meta charset="utf-8"/>
<title>{html_lib.escape(loc['book_title'])} — {html_lib.escape(loc['half_title_sub'])}</title>
<style>{build_css(loc)}</style>
</head>
<body>
    <section class="half-title-page">
        <img class="crest-img-sm" src="{BOTANICAL_CREST_URI}" alt=""/>
        <h1 class="half-title-name">{html_lib.escape(loc['book_title'])}</h1>
        <p class="half-title-sub">{html_lib.escape(loc['half_title_sub'])}</p>
    </section>

    <section class="epigraph-page">
        <p class="epigraph-quote">{html_lib.escape(loc['epigraph_quote'])}</p>
        <p class="epigraph-author">{html_lib.escape(loc['epigraph_author'])}</p>
    </section>

    <section class="title-page">
        <div class="title-frame-outer"><div class="title-frame-inner">
            <img class="frame-corner fc-tl" src="{CORNER_TL_URI}" alt=""/>
            <img class="frame-corner fc-tr" src="{CORNER_TR_URI}" alt=""/>
            <img class="frame-corner fc-bl" src="{CORNER_BL_URI}" alt=""/>
            <img class="frame-corner fc-br" src="{CORNER_BR_URI}" alt=""/>
            <img class="crest-img" src="{BOTANICAL_CREST_URI}" alt=""/>
            <p class="title-kicker">{html_lib.escape(loc['front_kicker'])}</p>
            <h1 class="book-title">{html_lib.escape(loc['book_title'])}</h1>
            <p class="book-subtitle">{html_lib.escape(loc['book_subtitle'])}</p>
            <div class="title-divider">{ORNAMENT_DIVIDER_SVG}</div>
            <p class="book-author">{html_lib.escape(loc['author_byline'])}</p>
            <p class="book-edition">{html_lib.escape(loc['collected_span'])}</p>
            <div class="title-imprint">
                <p class="imprint-name">{html_lib.escape(loc['press_name'])}</p>
                <p class="imprint-url">verynearlyteatime.com</p>
            </div>
        </div></div>
    </section>

    <section class="copyright-page">
        <p><strong>{html_lib.escape(loc['copyright_title'])}</strong></p>
        <p>{html_lib.escape(loc['copyright_line'])}</p>
        <div class="colophon-rule"></div>
        <p>{html_lib.escape(loc['copyright_origin'])}</p>
        <p>{html_lib.escape(loc['copyright_colophon'])}</p>
    </section>

    {about_html}
    {toc_html}
    {''.join(body_parts)}
</body>
</html>
"""
    suf = lang_suffix(lang)
    html_path = os.path.join(OUT_DIR, f"branded_book{suf}.html")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(full_html)
    print(f"Wrote {html_path} ({len(full_html):,} bytes)")
    return html_path

def main():
    args = parse_lang_arg()
    lang = args.lang
    suf = lang_suffix(lang)
    html_path = build_book_html(lang=lang)
    pdf_path = os.path.join(OUT_DIR, f"Very_Nearly_Teatime_Branded_Book_Interior_8x10_KDP{suf}.pdf")
    print(f"Rendering Guidebook Edition Amazon KDP Interior PDF ({lang})...")
    weasyprint.HTML(html_path).write_pdf(pdf_path)
    doc = pymupdf.open(pdf_path)
    page_count = len(doc)
    doc.close()
    with open(os.path.join(OUT_DIR, f"last_page_count_{lang}.txt"), "w", encoding="utf-8") as f:
        f.write(str(page_count))
    size_mb = os.path.getsize(pdf_path) / (1024 * 1024)
    print(f"DONE: {pdf_path} ({page_count} pages, {size_mb:.1f} MB)")

if __name__ == "__main__":
    main()
