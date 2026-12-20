import os
import weasyprint

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT_DIR = os.path.join(BASE_DIR, "indesign", "Document fonts")
IMG_DIR = os.path.join(BASE_DIR, "images")
OUT_DIR = os.path.join(BASE_DIR, "output")

PAGES = 561
BLEED = 0.125
TRIM_W = 8.0
TRIM_H = 10.0
# Amazon KDP Paperback Standard Color / White Paper: 0.002252 in/page
SPINE_W = round(PAGES * 0.002252, 3)  # 1.263 in
TOTAL_W = round(BLEED + TRIM_W + SPINE_W + TRIM_W + BLEED, 3)  # 17.513 in
TOTAL_H = round(BLEED + TRIM_H + BLEED, 3)  # 10.250 in

HERO_IMG = f"file://{IMG_DIR}/841eeabea926ec81.jpg"      # Almond Apricot Scones & Royal Floral Teacup
STRIP_1 = f"file://{IMG_DIR}/8d8b37308a9797bc.jpg"       # Chocolate Scones
STRIP_2 = f"file://{IMG_DIR}/198161496e15f3f4.jpg"       # Mulled Wine Mini-Gugelhupf
STRIP_3 = f"file://{IMG_DIR}/fe128d3c24171494.jpg"       # The Connaught
AUTHOR_IMG = f"file://{IMG_DIR}/0fb279c5937cbe0c.jpg"    # Ellen Portrait

GOLD_CREST_SVG = """
<svg viewBox="0 0 120 72" width="76" height="46" xmlns="http://www.w3.org/2000/svg">
  <path d="M48 22 C45 16, 51 12, 48 6" fill="none" stroke="#D2A96E" stroke-width="1.4" stroke-linecap="round"/>
  <path d="M60 20 C57 13, 63 9, 60 3" fill="none" stroke="#D2A96E" stroke-width="1.4" stroke-linecap="round"/>
  <path d="M72 22 C69 16, 75 12, 72 6" fill="none" stroke="#D2A96E" stroke-width="1.4" stroke-linecap="round"/>
  <path d="M32 28 H84 C84 46, 74 56, 58 56 C42 56, 32 46, 32 28 Z" fill="none" stroke="#F6EFE4" stroke-width="1.8" stroke-linejoin="round"/>
  <line x1="30" y1="28" x2="86" y2="28" stroke="#D2A96E" stroke-width="1.5" stroke-linecap="round"/>
  <path d="M84 33 C95 33, 96 47, 81 48" fill="none" stroke="#F6EFE4" stroke-width="1.8" stroke-linecap="round"/>
  <path d="M22 60 Q58 67 94 60" fill="none" stroke="#F6EFE4" stroke-width="1.8" stroke-linecap="round"/>
  <line x1="42" y1="64" x2="74" y2="64" stroke="#D2A96E" stroke-width="1.3" stroke-linecap="round"/>
  <path d="M16 44 C10 38, 12 30, 19 30 C19 37, 17 42, 16 44 Z" fill="none" stroke="#D2A96E" stroke-width="1.3"/>
  <path d="M104 44 C110 38, 108 30, 101 30 C101 37, 103 42, 104 44 Z" fill="none" stroke="#D2A96E" stroke-width="1.3"/>
</svg>
"""

SPINE_CREST_SVG = """
<svg viewBox="0 0 120 72" width="40" height="24" xmlns="http://www.w3.org/2000/svg">
  <path d="M32 28 H84 C84 46, 74 56, 58 56 C42 56, 32 46, 32 28 Z" fill="none" stroke="#D2A96E" stroke-width="2.4"/>
  <path d="M84 33 C95 33, 96 47, 81 48" fill="none" stroke="#D2A96E" stroke-width="2.4"/>
  <path d="M22 60 Q58 67 94 60" fill="none" stroke="#D2A96E" stroke-width="2.4"/>
</svg>
"""

GOLD_DIVIDER_SVG = """
<svg viewBox="0 0 220 16" width="140" height="10" xmlns="http://www.w3.org/2000/svg">
  <line x1="0" y1="8" x2="92" y2="8" stroke="#D2A96E" stroke-width="0.9"/>
  <polygon points="110,2 116,8 110,14 104,8" fill="#D2A96E"/>
  <circle cx="98" cy="8" r="1.5" fill="#F6EFE4"/>
  <circle cx="122" cy="8" r="1.5" fill="#F6EFE4"/>
  <line x1="128" y1="8" x2="220" y2="8" stroke="#D2A96E" stroke-width="0.9"/>
</svg>
"""

cover_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<style>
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

@page {{
    size: {TOTAL_W}in {TOTAL_H}in;
    margin: 0;
}}

* {{ box-sizing: border-box; }}

html, body {{
    margin: 0;
    padding: 0;
    width: {TOTAL_W}in;
    height: {TOTAL_H}in;
    background: #1C3D38;
    color: #F6EFE4;
    font-family: "Lora", Georgia, serif;
    overflow: hidden;
}}

.wrap {{
    display: flex;
    width: {TOTAL_W}in;
    height: {TOTAL_H}in;
}}

/* BACK COVER PANEL (bleed + 8in trim) */
.back-panel {{
    width: {BLEED + TRIM_W}in;
    height: {TOTAL_H}in;
    padding: {BLEED + 0.55}in 0.65in {BLEED + 0.55}in {BLEED + 0.65}in;
    position: relative;
    background: #1C3D38;
}}

.panel-border-back {{
    position: absolute;
    top: {BLEED + 0.35}in;
    bottom: {BLEED + 0.35}in;
    left: {BLEED + 0.35}in;
    right: 0.35in;
    border: 1.2pt solid #C69B5F;
    padding: 4pt;
    pointer-events: none;
}}

.panel-border-back-inner {{
    width: 100%;
    height: 100%;
    border: 0.5pt solid rgba(210, 169, 110, 0.55);
}}

.back-content {{
    position: relative;
    z-index: 2;
    padding: 0.15in 0.15in 0 0.15in;
    height: 100%;
}}

.back-headline {{
    font-family: "Playfair Display", serif;
    font-style: italic;
    font-size: 20pt;
    color: #E2BE87;
    margin: 0 0 0.16in 0;
    line-height: 1.2;
}}

.back-blurb {{
    font-size: 9.8pt;
    line-height: 1.62;
    color: #F2EAE0;
    margin: 0 0 0.14in 0;
}}

.tasting-strip {{
    display: flex;
    gap: 0.14in;
    margin: 0.24in 0 0.28in 0;
}}

.tasting-photo {{
    flex: 1;
    border: 1pt solid #C69B5F;
    padding: 2.5pt;
    background: #142E2A;
}}

.tasting-photo img {{
    width: 100%;
    height: 1.38in;
    object-fit: cover;
    display: block;
}}

.author-box {{
    display: flex;
    gap: 0.2in;
    align-items: center;
    padding-top: 0.2in;
    border-top: 0.6pt solid rgba(210, 169, 110, 0.45);
}}

.author-portrait {{
    width: 1.15in;
    height: 1.35in;
    flex-shrink: 0;
    border: 1pt solid #C69B5F;
    padding: 2.5pt;
    background: #142E2A;
}}

.author-portrait img {{
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
}}

.author-bio-kicker {{
    font-family: "Montserrat", sans-serif;
    font-size: 7pt;
    font-weight: 600;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    color: #D2A96E;
    margin: 0 0 5pt 0;
}}

.author-bio-text {{
    font-size: 8.8pt;
    line-height: 1.5;
    color: #E8DFD3;
    margin: 0;
}}

.back-footer {{
    position: absolute;
    bottom: 0.08in;
    left: 0.15in;
    right: 0.15in;
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
}}

.back-imprint {{
    font-family: "Montserrat", sans-serif;
    font-size: 7.2pt;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: #D2A96E;
    line-height: 1.6;
}}

.barcode-box {{
    width: 2.0in;
    height: 1.2in;
    background: #FFFFFF;
    border: 0.5pt solid #D2A96E;
    display: flex;
    align-items: center;
    justify-content: center;
    color: #999;
    font-family: "Montserrat", sans-serif;
    font-size: 6.5pt;
    letter-spacing: 0.12em;
    text-transform: uppercase;
}}

/* SPINE PANEL */
.spine-panel {{
    width: {SPINE_W}in;
    height: {TOTAL_H}in;
    background: #15312D;
    border-left: 0.5pt solid rgba(210, 169, 110, 0.35);
    border-right: 0.5pt solid rgba(210, 169, 110, 0.35);
    position: relative;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: space-between;
    padding: {BLEED + 0.65}in 0 {BLEED + 0.55}in 0;
}}

.spine-rule {{
    width: 0.55in;
    height: 1pt;
    background: #C69B5F;
}}

.spine-text-wrap {{
    position: absolute;
    top: 50%;
    left: 50%;
    width: 7.2in;
    text-align: center;
    white-space: nowrap;
    transform: translate(-50%, -50%) rotate(90deg);
}}

.spine-title {{
    font-family: "Playfair Display", serif;
    font-size: 16pt;
    font-weight: 700;
    color: #F6EFE4;
    letter-spacing: 0.08em;
}}

.spine-sep {{
    color: #D2A96E;
    font-size: 10pt;
    margin: 0.18in 0;
}}

.spine-author {{
    font-family: "Montserrat", sans-serif;
    font-size: 9pt;
    font-weight: 500;
    letter-spacing: 0.22em;
    color: #E2BE87;
}}

/* FRONT COVER PANEL (8in trim + bleed) */
.front-panel {{
    width: {TRIM_W + BLEED}in;
    height: {TOTAL_H}in;
    padding: {BLEED + 0.55}in {BLEED + 0.6}in {BLEED + 0.55}in 0.6in;
    position: relative;
    background: #1C3D38;
    text-align: center;
}}

.panel-border-front {{
    position: absolute;
    top: {BLEED + 0.35}in;
    bottom: {BLEED + 0.35}in;
    left: 0.35in;
    right: {BLEED + 0.35}in;
    border: 1.4pt solid #C69B5F;
    padding: 4.5pt;
    pointer-events: none;
}}

.panel-border-front-inner {{
    width: 100%;
    height: 100%;
    border: 0.6pt solid rgba(210, 169, 110, 0.55);
}}

.front-content {{
    position: relative;
    z-index: 2;
    padding-top: 0.08in;
}}

.front-kicker {{
    font-family: "Montserrat", sans-serif;
    font-size: 7.5pt;
    font-weight: 500;
    letter-spacing: 0.24em;
    text-transform: uppercase;
    color: #D2A96E;
    margin: 0.12in 0 0.14in 0;
}}

.front-title {{
    font-family: "Playfair Display", serif;
    font-size: 42pt;
    font-weight: 700;
    line-height: 1.06;
    color: #FAF6F0;
    margin: 0 0 0.14in 0;
}}

.front-subtitle {{
    font-family: "Playfair Display", serif;
    font-style: italic;
    font-size: 13.5pt;
    color: #E2BE87;
    margin: 0 0 0.2in 0;
}}

.front-hero-frame {{
    margin: 0.18in auto 0.26in auto;
    width: 5.55in;
    border: 1.4pt solid #C69B5F;
    padding: 5pt;
    background: #142E2A;
}}

.front-hero-frame img {{
    width: 100%;
    height: 3.45in;
    object-fit: cover;
    display: block;
}}

.front-author {{
    font-family: "Montserrat", sans-serif;
    font-size: 12pt;
    font-weight: 600;
    letter-spacing: 0.28em;
    text-transform: uppercase;
    color: #FAF6F0;
    margin: 0.18in 0 0.08in 0;
}}

.front-edition {{
    font-family: "Lora", serif;
    font-style: italic;
    font-size: 9.5pt;
    color: #D2A96E;
    margin: 0;
}}
</style>
</head>
<body>
<div class="wrap">
    <!-- BACK COVER -->
    <div class="back-panel">
        <div class="panel-border-back"><div class="panel-border-back-inner"></div></div>
        <div class="back-content">
            <h2 class="back-headline">Pull up a chair.<br/>Put the kettle on.</h2>
            <p class="back-blurb">
                For nearly five years, <em>Very Nearly Teatime</em> has celebrated the quiet joy of afternoon tea&mdash;from heirloom scones, delicate tea sandwiches, and German <em>Torte</em> to storied London tea rooms and cozy kitchen rituals at home.
            </p>
            <p class="back-blurb">
                Gathered here in one keepsake volume are all 117 posts from 2019 through 2023: over eighty kitchen-tested recipes (&ldquo;Scrummies&rdquo;), candid afternoon tea reviews across Europe and America, favorite teaware essentials, and timeless traditions meant to be savored slowly and shared generously.
            </p>

            <div class="tasting-strip">
                <div class="tasting-photo"><img src="{STRIP_1}" alt=""/></div>
                <div class="tasting-photo"><img src="{STRIP_2}" alt=""/></div>
                <div class="tasting-photo"><img src="{STRIP_3}" alt=""/></div>
            </div>

            <div class="author-box">
                <div class="author-portrait"><img src="{AUTHOR_IMG}" alt=""/></div>
                <div>
                    <p class="author-bio-kicker">About the Author</p>
                    <p class="author-bio-text">
                        <strong>Ellen</strong> is a transplanted Minnesotan now living in Conroe, Texas. A transatlantic trip to Germany at age sixteen sparked a lifelong passion for travel, <em>Kaffeeklatsch</em> traditions, British afternoon tea, and baking from scratch.
                    </p>
                </div>
            </div>

            <div class="back-footer">
                <div class="back-imprint">
                    VERY NEARLY TEATIME PRESS<br/>
                    verynearlyteatime.com
                </div>
                <div class="barcode-box"></div>
            </div>
        </div>
    </div>

    <!-- SPINE -->
    <div class="spine-panel">
        <div class="spine-rule"></div>
        <div class="spine-text-wrap">
            <span class="spine-title">VERY NEARLY TEATIME</span>
            <span class="spine-sep">&nbsp;&nbsp;&#9670;&nbsp;&nbsp;</span>
            <span class="spine-author">ELLEN</span>
        </div>
        <div>{SPINE_CREST_SVG}</div>
    </div>

    <!-- FRONT COVER -->
    <div class="front-panel">
        <div class="panel-border-front"><div class="panel-border-front-inner"></div></div>
        <div class="front-content">
            <div>{GOLD_CREST_SVG}</div>
            <p class="front-kicker">A Collected Anthology of Afternoon Tea</p>
            <h1 class="front-title">Very Nearly<br/>Teatime</h1>
            <p class="front-subtitle">Because isn&#8217;t it always time for tea?!</p>
            <div>{GOLD_DIVIDER_SVG}</div>
            <div class="front-hero-frame">
                <img src="{HERO_IMG}" alt=""/>
            </div>
            <p class="front-author">Ellen</p>
            <p class="front-edition">Collected Recipes, Reviews &amp; Tea Traditions &bull; 2019&#8211;2023</p>
        </div>
    </div>
</div>
</body>
</html>
"""

html_path = os.path.join(OUT_DIR, "cover.html")
with open(html_path, "w", encoding="utf-8") as f:
    f.write(cover_html)

pdf_path = os.path.join(OUT_DIR, "Very_Nearly_Teatime_Amazon_KDP_Cover_8x10_561p.pdf")
weasyprint.HTML(html_path).write_pdf(pdf_path)
size_mb = os.path.getsize(pdf_path) / (1024 * 1024)
print(f"DONE: {pdf_path} ({size_mb:.2f} MB) | dims={TOTAL_W}in x {TOTAL_H}in | spine={SPINE_W}in")
