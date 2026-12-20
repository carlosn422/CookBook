import html as html_lib
import json
import math
import os
import re
import shutil
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime
from urllib.parse import urlparse
from bs4 import BeautifulSoup, Tag
from PIL import Image

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
FONT_DIR = os.path.join(BASE_DIR, "indesign", "Document fonts")
ART_DIR = os.path.join(BASE_DIR, "art")
OUT_DIR = os.path.join(BASE_DIR, "output")

PKG_NAME = "Very_Nearly_Teatime_InDesign_Package"
PKG_DIR = os.path.join(OUT_DIR, PKG_NAME)
LINKS_DIR = os.path.join(PKG_DIR, "Links")
DOC_FONTS_DIR = os.path.join(PKG_DIR, "Document fonts")

# Page geometry in points (8" x 10" KDP, 72 pt/in)
PAGE_W = 576.0
PAGE_H = 720.0
MARGIN_TOP = 56.0       # ~0.78 in
MARGIN_BOTTOM = 55.0    # ~0.76 in
MARGIN_INSIDE = 63.0    # 0.875 in KDP gutter
MARGIN_OUTSIDE = 47.0   # 0.65 in outside
CONTENT_W = PAGE_W - MARGIN_INSIDE - MARGIN_OUTSIDE  # 466 pt
CONTENT_H = PAGE_H - MARGIN_TOP - MARGIN_BOTTOM      # 609 pt

CONNAUGHT_REMADE_PATH = os.path.join(ART_DIR, "connaught_clean.png")
BOTANICAL_CREST_PATH = os.path.join(ART_DIR, "botanical_crest_clean.png")

YEAR_QUOTES = {
    "2019": ("“Each cup of tea represents an imaginary voyage.”", "Catherine Douzel"),
    "2020": ("“Tea is quiet and our thirst for tea is never far from our craving for beauty.”", "James Norwood Pratt"),
    "2021": ("“Where there’s tea there’s hope.”", "Arthur Wing Pinero"),
    "2022": ("“You can never get a cup of tea large enough or a book long enough to suit me.”", "C. S. Lewis"),
    "2023": ("“Come, let us have some tea and continue to talk about happy things.”", "Chaim Potok"),
}

_ID_SEQ = 1000
def next_id(prefix="u"):
    global _ID_SEQ
    _ID_SEQ += 1
    return f"{prefix}{_ID_SEQ}"

def xml_esc(s):
    if not s:
        return ""
    # Strip illegal XML 1.0 control chars
    s = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", s)
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )

def clean_url(url):
    if not url:
        return ""
    url = url.strip()
    if url.startswith("//"):
        url = "https:" + url
    return url

def clean_title(raw_html):
    text = BeautifulSoup(raw_html, "html.parser").get_text()
    text = text.replace("\xa0", " ")
    return re.sub(r"\s+", " ", text).strip()

def format_date(iso_str):
    dt = datetime.fromisoformat(iso_str[:19])
    return dt.strftime("%B %-d, %Y")

def get_categories(item):
    cats = []
    for group in item.get("_embedded", {}).get("wp:term", []):
        for term in group:
            if term.get("taxonomy") == "category":
                name = html_lib.unescape(term.get("name", ""))
                if name and name.lower() != "uncategorized":
                    cats.append(name)
    return cats

def extract_post_blocks(item, image_map):
    """Extract structured (style_name, text) paragraphs and list of local image paths for a post."""
    soup = BeautifulSoup(item["content"]["rendered"], "html.parser")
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

    # Collect unique images in order
    images = []
    seen_imgs = set()

    fm = clean_url(item.get("jetpack_featured_media_url", ""))
    if fm in image_map:
        p = image_map[fm]
        images.append((p, ""))
        seen_imgs.add(p)

    for img in soup.find_all("img"):
        local_path = None
        for attr in ("data-orig-file", "src"):
            u = clean_url(img.get(attr, ""))
            if "connaught-menu-picture" in u.lower():
                local_path = CONNAUGHT_REMADE_PATH
                break
            if u in image_map:
                local_path = image_map[u]
                break
        if local_path and local_path not in seen_imgs:
            cap = ""
            fig = img.find_parent("figure")
            if fig:
                fc = fig.find("figcaption")
                if fc:
                    cap = re.sub(r"\s+", " ", fc.get_text(" ", strip=True))
            images.append((local_path, cap))
            seen_imgs.add(local_path)

    # Extract clean styled paragraphs
    paragraphs = []
    cats = get_categories(item)
    cat_str = " • ".join(cats).upper() if cats else "TEATIME"
    date_str = format_date(item["date"]).upper() if item.get("date") else ""
    if date_str:
        paragraphs.append(("Post Category", f"{cat_str}  ◆  {date_str}"))
    else:
        paragraphs.append(("Post Category", cat_str))
    paragraphs.append(("Post Title", clean_title(item["title"]["rendered"])))

    # Walk content elements in document order
    visited = set()
    for el in soup.find_all(["p", "h2", "h3", "h4", "li", "blockquote", "div"]):
        if id(el) in visited:
            continue
        classes = el.get("class", [])
        if "jetpack-recipe" in classes:
            # Structured recipe extraction
            rt = el.find(class_="jetpack-recipe-title")
            if rt:
                paragraphs.append(("Recipe Title", rt.get_text(" ", strip=True)))
                visited.add(id(rt))
            rm = el.find(class_="jetpack-recipe-meta")
            if rm:
                parts = [re.sub(r"\s+", " ", li.get_text(" ", strip=True)) for li in rm.find_all("li") if "jetpack-recipe-print" not in li.get("class", [])]
                if parts:
                    paragraphs.append(("Recipe Meta", "  •  ".join(p for p in parts if p)))
                for d in rm.find_all(True):
                    visited.add(id(d))
            for ib in el.find_all(class_="jetpack-recipe-ingredients"):
                h = ib.find(["h4", "h5"])
                paragraphs.append(("Recipe Label", (h.get_text(" ", strip=True) if h else "Ingredients").upper()))
                for li in ib.find_all("li"):
                    txt = re.sub(r"\s+", " ", li.get_text(" ", strip=True))
                    if txt:
                        paragraphs.append(("Ingredients", txt))
                for d in ib.find_all(True):
                    visited.add(id(d))
            content_div = el.find(class_="jetpack-recipe-content")
            if content_div:
                paragraphs.append(("Recipe Label", "DIRECTIONS"))
                for sub in content_div.find_all(["p", "li"]):
                    if id(sub) in visited:
                        continue
                    txt = re.sub(r"\s+", " ", sub.get_text(" ", strip=True))
                    if txt and txt.lower() != "directions":
                        paragraphs.append(("Directions", txt))
                    visited.add(id(sub))
            for d in el.find_all(True):
                visited.add(id(d))
            continue

        if el.name == "div":
            continue
        if el.find_parent(class_="jetpack-recipe"):
            continue

        txt = re.sub(r"\s+", " ", el.get_text(" ", strip=True))
        if not txt:
            continue
        if el.name in ("h2", "h3", "h4"):
            paragraphs.append(("Subheading", txt))
        elif el.name == "blockquote":
            paragraphs.append(("Blockquote", txt))
            for d in el.find_all(True):
                visited.add(id(d))
        elif el.name == "li":
            if el.find_parent(class_="wp-block-gallery") or el.find_parent(class_="blocks-gallery-grid") or el.find_parent(class_="wp-block-jetpack-slideshow"):
                continue
            paragraphs.append(("Body Copy", f"• {txt}"))
        elif el.name == "p":
            paragraphs.append(("Body Copy", txt))

    return paragraphs, images

def make_story_xml(story_id, paragraphs):
    """Build a valid IDML Story XML from a list of (paragraph_style_name, text) tuples."""
    lines = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<idPkg:Story xmlns:idPkg="http://ns.adobe.com/AdobeInDesign/idml/1.0/packaging" DOMVersion="15.0">',
        f'  <Story Self="{story_id}" AppliedTOCStyle="n" TrackChanges="false" StoryTitle="$ID/" AppliedNamedGrid="n">',
        '    <StoryPreference OpticalMarginAlignment="false" OpticalMarginSize="12" FrameType="TextFrameType" StoryOrientation="Horizontal" StoryDirection="LeftToRightDirection"/>',
    ]
    for idx, (style_name, text) in enumerate(paragraphs):
        ps_ref = f"ParagraphStyle/{xml_esc(style_name)}"
        lines.append(f'    <ParagraphStyleRange AppliedParagraphStyle="{ps_ref}">')
        lines.append('      <CharacterStyleRange AppliedCharacterStyle="CharacterStyle/$ID/[No character style]">')
        lines.append(f'        <Content>{xml_esc(text)}</Content>')
        if idx < len(paragraphs) - 1:
            lines.append('        <Br/>')
        lines.append('      </CharacterStyleRange>')
        lines.append('    </ParagraphStyleRange>')
    lines.append('  </Story>')
    lines.append('</idPkg:Story>')
    return "\n".join(lines)

def rect_path_xml(x0, y0, x1, y1):
    return (
        '      <Properties>\n'
        '        <PathGeometry>\n'
        '          <GeometryPathType PathOpen="false">\n'
        '            <PathPointArray>\n'
        f'              <PathPointType Anchor="{x0:.2f} {y0:.2f}" LeftDirection="{x0:.2f} {y0:.2f}" RightDirection="{x0:.2f} {y0:.2f}"/>\n'
        f'              <PathPointType Anchor="{x0:.2f} {y1:.2f}" LeftDirection="{x0:.2f} {y1:.2f}" RightDirection="{x0:.2f} {y1:.2f}"/>\n'
        f'              <PathPointType Anchor="{x1:.2f} {y1:.2f}" LeftDirection="{x1:.2f} {y1:.2f}" RightDirection="{x1:.2f} {y1:.2f}"/>\n'
        f'              <PathPointType Anchor="{x1:.2f} {y0:.2f}" LeftDirection="{x1:.2f} {y0:.2f}" RightDirection="{x1:.2f} {y0:.2f}"/>\n'
        '            </PathPointArray>\n'
        '          </GeometryPathType>\n'
        '        </PathGeometry>\n'
        '      </Properties>'
    )

def make_textframe_xml(tf_id, story_id, x0, y0, x1, y1, prev_tf="n", next_tf="n", fill_swatch="Swatch/None"):
    return (
        f'    <TextFrame Self="{tf_id}" ParentStory="{story_id}" PreviousTextFrame="{prev_tf}" NextTextFrame="{next_tf}" '
        f'ContentType="TextType" FillColor="{fill_swatch}" StrokeColor="Swatch/None" ItemLayer="uLayer1" '
        f'AppliedObjectStyle="ObjectStyle/$ID/[Normal Text Frame]" ItemTransform="1 0 0 1 0 0">\n'
        f'{rect_path_xml(x0, y0, x1, y1)}\n'
        '      <TextFramePreference TextColumnCount="1" TextColumnGutter="12"/>\n'
        '    </TextFrame>'
    )

def make_image_rect_xml(rect_id, link_filename, img_w, img_h, x0, y0, x1, y1, text_wrap=True):
    img_id = next_id("img")
    lnk_id = next_id("lnk")
    frame_w = x1 - x0
    frame_h = y1 - y0
    # Compute proportional fit-to-frame transform
    scale = min(frame_w / max(img_w, 1), frame_h / max(img_h, 1))
    disp_w = img_w * scale
    disp_h = img_h * scale
    tx = x0 + (frame_w - disp_w) / 2.0
    ty = y0 + (frame_h - disp_h) / 2.0

    ext = os.path.splitext(link_filename)[1].lower()
    fmt = "$ID/PNG" if ext == ".png" else "$ID/JPEG"
    wrap_xml = ""
    if text_wrap:
        wrap_xml = (
            '      <TextWrapPreference Inverse="false" ApplyToMasterPageOnly="false" TextWrapSide="BothSides" TextWrapMode="BoundingBoxTextWrap">\n'
            '        <Properties><TextWrapOffset Top="6" Left="12" Bottom="8" Right="12"/></Properties>\n'
            '      </TextWrapPreference>\n'
        )
    return (
        f'    <Rectangle Self="{rect_id}" ContentType="GraphicType" FillColor="Swatch/None" StrokeColor="Color/Antique Gold" StrokeWeight="0.5" '
        f'ItemLayer="uLayer1" AppliedObjectStyle="ObjectStyle/$ID/[Normal Graphics Frame]" ItemTransform="1 0 0 1 0 0">\n'
        f'{rect_path_xml(x0, y0, x1, y1)}\n'
        f'{wrap_xml}'
        f'      <FrameFittingOption AutoFit="true" FittingOnEmptyFrame="Proportionally" FittingAlignment="CenterAnchor"/>\n'
        f'      <Image Self="{img_id}" Space="RGB" ActualPpi="150 150" EffectivePpi="150 150" ImageTypeName="{fmt}" '
        f'ItemTransform="{scale:.5f} 0 0 {scale:.5f} {tx:.2f} {ty:.2f}">\n'
        f'        <Properties><GraphicBounds Left="0" Top="0" Right="{img_w}" Bottom="{img_h}"/></Properties>\n'
        f'        <Link Self="{lnk_id}" AssetURL="$ID/" AssetID="$ID/" LinkResourceURI="file:Links/{xml_esc(link_filename)}" LinkResourceFormat="{fmt}" StoredState="Normal"/>\n'
        '      </Image>\n'
        '    </Rectangle>'
    )

def page_content_box(is_right_page):
    """Return (x0, y0, x1, y1) in spread coordinates for the content area of a left or right page."""
    y0 = -PAGE_H / 2.0 + MARGIN_TOP      # -304
    y1 = PAGE_H / 2.0 - MARGIN_BOTTOM    # +305
    if is_right_page:
        x0 = MARGIN_INSIDE               # +63
        x1 = PAGE_W - MARGIN_OUTSIDE     # +529
    else:
        x0 = -PAGE_W + MARGIN_OUTSIDE    # -529
        x1 = -MARGIN_INSIDE              # -63
    return x0, y0, x1, y1

def build_graphic_xml():
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<idPkg:Graphic xmlns:idPkg="http://ns.adobe.com/AdobeInDesign/idml/1.0/packaging" DOMVersion="15.0">
  <Color Self="Color/Black" Model="Process" Space="CMYK" ColorValue="0 0 0 100" Name="Black" ColorEditable="false" ColorRemovable="false"/>
  <Color Self="Color/Paper" Model="Process" Space="CMYK" ColorValue="0 0 0 0" Name="Paper" ColorEditable="false" ColorRemovable="false"/>
  <Color Self="Color/Registration" Model="Registration" Space="CMYK" ColorValue="100 100 100 100" Name="Registration" ColorEditable="false" ColorRemovable="false"/>
  <Color Self="Color/Botanical Tea Green" Model="Process" Space="RGB" ColorValue="28 61 56" Name="Botanical Tea Green"/>
  <Color Self="Color/Antique Gold" Model="Process" Space="RGB" ColorValue="166 124 70" Name="Antique Gold"/>
  <Color Self="Color/Warm Parchment" Model="Process" Space="RGB" ColorValue="250 246 240" Name="Warm Parchment"/>
  <Color Self="Color/Espresso Ink" Model="Process" Space="RGB" ColorValue="34 28 24" Name="Espresso Ink"/>
  <Color Self="Color/Muted Taupe" Model="Process" Space="RGB" ColorValue="110 98 87" Name="Muted Taupe"/>
  <Swatch Self="Swatch/None" Name="None" ColorEditable="false" ColorRemovable="false"/>
</idPkg:Graphic>
"""

def build_fonts_xml():
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<idPkg:Fonts xmlns:idPkg="http://ns.adobe.com/AdobeInDesign/idml/1.0/packaging" DOMVersion="15.0">
  <FontFamily Self="diPlayfair" Name="Playfair Display">
    <Font Self="diPlayfairRegular" FontFamily="Playfair Display" Name="Playfair Display Regular" PostScriptName="PlayfairDisplay-Regular" FontStyleName="Regular" FontType="TrueType"/>
    <Font Self="diPlayfairBold" FontFamily="Playfair Display" Name="Playfair Display Bold" PostScriptName="PlayfairDisplay-Bold" FontStyleName="Bold" FontType="TrueType"/>
    <Font Self="diPlayfairItalic" FontFamily="Playfair Display" Name="Playfair Display Italic" PostScriptName="PlayfairDisplay-Italic" FontStyleName="Italic" FontType="TrueType"/>
  </FontFamily>
  <FontFamily Self="diLora" Name="Lora">
    <Font Self="diLoraRegular" FontFamily="Lora" Name="Lora Regular" PostScriptName="Lora-Regular" FontStyleName="Regular" FontType="TrueType"/>
    <Font Self="diLoraBold" FontFamily="Lora" Name="Lora Bold" PostScriptName="Lora-Bold" FontStyleName="Bold" FontType="TrueType"/>
    <Font Self="diLoraItalic" FontFamily="Lora" Name="Lora Italic" PostScriptName="Lora-Italic" FontStyleName="Italic" FontType="TrueType"/>
  </FontFamily>
  <FontFamily Self="diMontserrat" Name="Montserrat">
    <Font Self="diMontserratRegular" FontFamily="Montserrat" Name="Montserrat Regular" PostScriptName="Montserrat-Regular" FontStyleName="Regular" FontType="TrueType"/>
    <Font Self="diMontserratSemiBold" FontFamily="Montserrat" Name="Montserrat SemiBold" PostScriptName="Montserrat-SemiBold" FontStyleName="SemiBold" FontType="TrueType"/>
  </FontFamily>
</idPkg:Fonts>
"""

def build_styles_xml():
    def pstyle(name, font, style_name, size, leading, fill, space_before=0, space_after=6, just="LeftAlign", tracking=0, cap="Normal"):
        return (
            f'    <ParagraphStyle Self="ParagraphStyle/{name}" Name="{name}" PointSize="{size}" '
            f'FontStyle="{style_name}" FillColor="Color/{fill}" SpaceBefore="{space_before}" SpaceAfter="{space_after}" '
            f'Justification="{just}" Tracking="{tracking}" Capitalization="{cap}">\n'
            f'      <Properties>\n'
            f'        <AppliedFont type="string">{font}</AppliedFont>\n'
            f'        <Leading type="unit">{leading}</Leading>\n'
            f'      </Properties>\n'
            f'    </ParagraphStyle>'
        )

    styles = [
        pstyle("Book Title", "Playfair Display", "Bold", 36, 40, "Botanical Tea Green", 0, 14, "CenterAlign"),
        pstyle("Subtitle", "Playfair Display", "Italic", 14, 20, "Muted Taupe", 0, 18, "CenterAlign"),
        pstyle("Front Kicker", "Montserrat", "SemiBold", 8, 12, "Antique Gold", 0, 10, "CenterAlign", 180, "AllCaps"),
        pstyle("Front Meta", "Lora", "Regular", 10, 15, "Muted Taupe", 4, 8, "CenterAlign"),
        pstyle("Chapter Year", "Playfair Display", "Bold", 48, 52, "Botanical Tea Green", 0, 10, "CenterAlign"),
        pstyle("Chapter Quote", "Playfair Display", "Italic", 12, 18, "Espresso Ink", 18, 6, "CenterAlign"),
        pstyle("Post Category", "Montserrat", "SemiBold", 7.5, 11, "Antique Gold", 0, 4, "LeftAlign", 120, "AllCaps"),
        pstyle("Post Title", "Playfair Display", "Bold", 18, 22, "Botanical Tea Green", 0, 12, "LeftAlign"),
        pstyle("Subheading", "Playfair Display", "Bold", 12.5, 16, "Botanical Tea Green", 10, 5, "LeftAlign"),
        pstyle("Body Copy", "Lora", "Regular", 9.6, 14.2, "Espresso Ink", 0, 6.5, "LeftJustified"),
        pstyle("Blockquote", "Lora", "Italic", 9.5, 14, "Muted Taupe", 8, 8, "LeftAlign"),
        pstyle("Recipe Title", "Playfair Display", "Bold", 13.5, 17, "Botanical Tea Green", 12, 4, "LeftAlign"),
        pstyle("Recipe Meta", "Lora", "Italic", 8.5, 12, "Muted Taupe", 0, 8, "LeftAlign"),
        pstyle("Recipe Label", "Montserrat", "SemiBold", 7.5, 11, "Antique Gold", 8, 4, "LeftAlign", 140, "AllCaps"),
        pstyle("Ingredients", "Lora", "Regular", 8.6, 12.2, "Espresso Ink", 0, 3, "LeftAlign"),
        pstyle("Directions", "Lora", "Regular", 9.2, 13.6, "Espresso Ink", 0, 5.5, "LeftAlign"),
        pstyle("Caption", "Lora", "Italic", 8, 11, "Muted Taupe", 2, 6, "CenterAlign"),
        pstyle("TOC Year", "Montserrat", "SemiBold", 8.5, 12, "Botanical Tea Green", 10, 4, "LeftAlign", 140, "AllCaps"),
        pstyle("TOC Entry", "Lora", "Regular", 8.5, 12.5, "Espresso Ink", 0, 2, "LeftAlign"),
        pstyle("Running Footer Left", "Montserrat", "Regular", 7, 10, "Botanical Tea Green", 0, 0, "LeftAlign", 100, "AllCaps"),
        pstyle("Running Footer Right", "Montserrat", "Regular", 7, 10, "Muted Taupe", 0, 0, "RightAlign", 100, "AllCaps"),
        pstyle("Running Header", "Montserrat", "SemiBold", 7, 10, "Antique Gold", 0, 0, "CenterAlign", 150, "AllCaps"),
    ]
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<idPkg:Styles xmlns:idPkg="http://ns.adobe.com/AdobeInDesign/idml/1.0/packaging" DOMVersion="15.0">\n'
        '  <RootCharacterStyleGroup Self="uCharStyleRoot">\n'
        '    <CharacterStyle Self="CharacterStyle/$ID/[No character style]" Name="$ID/[No character style]"/>\n'
        '  </RootCharacterStyleGroup>\n'
        '  <RootParagraphStyleGroup Self="uParaStyleRoot">\n'
        '    <ParagraphStyle Self="ParagraphStyle/$ID/[No paragraph style]" Name="$ID/[No paragraph style]"/>\n'
        + "\n".join(styles) + "\n"
        '  </RootParagraphStyleGroup>\n'
        '  <RootObjectStyleGroup Self="uObjStyleRoot">\n'
        '    <ObjectStyle Self="ObjectStyle/$ID/[None]" Name="$ID/[None]"/>\n'
        '    <ObjectStyle Self="ObjectStyle/$ID/[Normal Graphics Frame]" Name="$ID/[Normal Graphics Frame]"/>\n'
        '    <ObjectStyle Self="ObjectStyle/$ID/[Normal Text Frame]" Name="$ID/[Normal Text Frame]"/>\n'
        '  </RootObjectStyleGroup>\n'
        '</idPkg:Styles>\n'
    )

def build_preferences_xml(total_pages):
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<idPkg:Preferences xmlns:idPkg="http://ns.adobe.com/AdobeInDesign/idml/1.0/packaging" DOMVersion="15.0">
  <DocumentPreference PageHeight="{PAGE_H}" PageWidth="{PAGE_W}" PagesPerDocument="{total_pages}" FacingPages="true" DocumentBleedTopOffset="0" DocumentBleedBottomOffset="0" DocumentBleedInsideOrLeftOffset="0" DocumentBleedOutsideOrRightOffset="0" AllowPageShuffle="true"/>
  <MarginPreference ColumnCount="1" ColumnGutter="12" Top="{MARGIN_TOP}" Bottom="{MARGIN_BOTTOM}" Left="{MARGIN_INSIDE}" Right="{MARGIN_OUTSIDE}"/>
  <ViewPreference HorizontalMeasurementUnits="Inches" VerticalMeasurementUnits="Inches"/>
</idPkg:Preferences>
"""

def build_master_spread_xml(master_story_left, master_story_right):
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<idPkg:MasterSpread xmlns:idPkg="http://ns.adobe.com/AdobeInDesign/idml/1.0/packaging" DOMVersion="15.0">
  <MasterSpread Self="uMasterA" Name="A-Master" NamePrefix="A" BaseName="Master" PageCount="2" BindingLocation="1" ItemTransform="1 0 0 1 0 0">
    <Page Self="uMasterPageL" Name="A" GeometricBounds="0 0 {PAGE_H} {PAGE_W}" ItemTransform="1 0 0 1 -{PAGE_W} -{PAGE_H/2}">
      <MarginPreference ColumnCount="1" ColumnGutter="12" Top="{MARGIN_TOP}" Bottom="{MARGIN_BOTTOM}" Left="{MARGIN_INSIDE}" Right="{MARGIN_OUTSIDE}"/>
    </Page>
    <Page Self="uMasterPageR" Name="A" GeometricBounds="0 0 {PAGE_H} {PAGE_W}" ItemTransform="1 0 0 1 0 -{PAGE_H/2}">
      <MarginPreference ColumnCount="1" ColumnGutter="12" Top="{MARGIN_TOP}" Bottom="{MARGIN_BOTTOM}" Left="{MARGIN_INSIDE}" Right="{MARGIN_OUTSIDE}"/>
    </Page>
{make_textframe_xml("uMasterTFL", master_story_left, -PAGE_W + MARGIN_OUTSIDE, PAGE_H/2 - MARGIN_BOTTOM + 12, -MARGIN_INSIDE, PAGE_H/2 - 18)}
{make_textframe_xml("uMasterTFR", master_story_right, MARGIN_INSIDE, PAGE_H/2 - MARGIN_BOTTOM + 12, PAGE_W - MARGIN_OUTSIDE, PAGE_H/2 - 18)}
  </MasterSpread>
</idPkg:MasterSpread>
"""

def make_master_footer_story(story_id, is_right):
    style = "Running Footer Right" if is_right else "Running Footer Left"
    content = (
        '<Content>VERY NEARLY TEATIME   </Content><?ACE 18?>'
        if is_right
        else '<?ACE 18?><Content>   VERY NEARLY TEATIME</Content>'
    )
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<idPkg:Story xmlns:idPkg="http://ns.adobe.com/AdobeInDesign/idml/1.0/packaging" DOMVersion="15.0">\n'
        f'  <Story Self="{story_id}" AppliedTOCStyle="n" TrackChanges="false">\n'
        f'    <ParagraphStyleRange AppliedParagraphStyle="ParagraphStyle/{style}">\n'
        f'      <CharacterStyleRange AppliedCharacterStyle="CharacterStyle/$ID/[No character style]">{content}</CharacterStyleRange>\n'
        '    </ParagraphStyleRange>\n'
        '  </Story>\n'
        '</idPkg:Story>\n'
    )

def main():
    # Clean & prepare package folder
    if os.path.exists(PKG_DIR):
        shutil.rmtree(PKG_DIR)
    os.makedirs(LINKS_DIR, exist_ok=True)
    os.makedirs(DOC_FONTS_DIR, exist_ok=True)

    # Copy fonts into Document fonts/ (InDesign auto-activates them!)
    for fname in os.listdir(FONT_DIR):
        if fname.endswith(".ttf"):
            shutil.copy2(os.path.join(FONT_DIR, fname), os.path.join(DOC_FONTS_DIR, fname))

    with open(os.path.join(DATA_DIR, "posts.json"), encoding="utf-8") as f:
        posts = json.load(f)
    with open(os.path.join(DATA_DIR, "pages.json"), encoding="utf-8") as f:
        pages_wp = json.load(f)
    with open(os.path.join(DATA_DIR, "image_map.json"), encoding="utf-8") as f:
        image_map = json.load(f)

    posts_sorted = sorted(posts, key=lambda p: p["date"])

    # Helper to copy image into Links/ and return (link_filename, w, h)
    copied_links = {}
    def register_link(src_path):
        if src_path in copied_links:
            return copied_links[src_path]
        fname = os.path.basename(src_path)
        dst = os.path.join(LINKS_DIR, fname)
        shutil.copy2(src_path, dst)
        try:
            with Image.open(src_path) as im:
                w, h = im.size
        except Exception:
            w, h = 800, 600
        copied_links[src_path] = (fname, w, h)
        return fname, w, h

    # Build a flat list of page specs: each page spec is a dict with:
    #   master: "uMasterA" or "n"
    #   frames: list of frame specs (textframe or image)
    # Textframes belonging to the same story are linked with prev/next IDs!
    stories = {}  # story_id -> xml_str
    page_specs = []

    def add_story(paragraphs):
        sid = next_id("st")
        stories[sid] = make_story_xml(sid, paragraphs)
        return sid

    # Master footer stories
    ms_l = next_id("st")
    ms_r = next_id("st")
    stories[ms_l] = make_master_footer_story(ms_l, False)
    stories[ms_r] = make_master_footer_story(ms_r, True)

    # Page 1: Half-Title (Recto)
    crest_fn, crest_w, crest_h = register_link(BOTANICAL_CREST_PATH)
    s_half = add_story([
        ("Book Title", "Very Nearly Teatime"),
        ("Front Kicker", "An Afternoon Tea Guidebook • 2019–2023"),
    ])
    page_specs.append({
        "master": "n",
        "items": [
            ("img", crest_fn, crest_w, crest_h, 0.35, 0.25, 0.65, 0.38, False),
            ("tf", next_id("tf"), s_half, "n", "n", 0.0, 0.42, 1.0, 0.65),
        ],
    })

    # Page 2: Epigraph (Verso)
    s_epi = add_story([
        ("Chapter Quote", "“There are few hours in life more agreeable than the hour dedicated to the ceremony known as afternoon tea.”"),
        ("Front Kicker", "— Henry James, The Portrait of a Lady"),
    ])
    page_specs.append({
        "master": "n",
        "items": [("tf", next_id("tf"), s_epi, "n", "n", 0.08, 0.40, 0.92, 0.65)],
    })

    # Page 3: Branded Title Page (Recto)
    s_title = add_story([
        ("Front Kicker", "A Collected Guidebook to Afternoon Tea"),
        ("Book Title", "Very Nearly Teatime"),
        ("Subtitle", "Because isn’t it always time for tea?!"),
        ("Front Kicker", "By Ellen"),
        ("Front Meta", "Collected Recipes, Reviews & Tea Traditions • 2019–2023"),
        ("Front Kicker", "Very Nearly Teatime Press"),
        ("Front Meta", "verynearlyteatime.com"),
    ])
    page_specs.append({
        "master": "n",
        "items": [
            ("img", crest_fn, crest_w, crest_h, 0.30, 0.08, 0.70, 0.24, False),
            ("tf", next_id("tf"), s_title, "n", "n", 0.05, 0.28, 0.95, 0.92),
        ],
    })

    # Page 4: Copyright & Colophon (Verso)
    s_copy = add_story([
        ("Front Meta", "Very Nearly Teatime: Collected Recipes, Reviews & Tea Traditions (2019–2023)"),
        ("Front Meta", "Copyright © 2019–2023 Ellen (verynearlyteatime.com). All rights reserved."),
        ("Front Meta", "Originally published online at verynearlyteatime.com between June 2019 and December 2023."),
        ("Front Meta", "Set in Playfair Display, Lora, and Montserrat. Formatted for Amazon KDP 8\" × 10\" print publication (mirrored 0.875\" inside gutter)."),
    ])
    page_specs.append({
        "master": "n",
        "items": [("tf", next_id("tf"), s_copy, "n", "n", 0.0, 0.62, 1.0, 0.96)],
    })

    # Page 5: About Ellen (Recto)
    if pages_wp:
        about_paras, about_imgs = extract_post_blocks(pages_wp[0], image_map)
        s_about = add_story(about_paras)
        items = [("tf", next_id("tf"), s_about, "n", "n", 0.0, 0.0, 1.0, 1.0)]
        if about_imgs:
            fn, w, h = register_link(about_imgs[0][0])
            items.append(("img", fn, w, h, 0.62, 0.08, 1.0, 0.40, True))
        if len(about_imgs) > 1:
            fn2, w2, h2 = register_link(about_imgs[1][0])
            items.append(("img", fn2, w2, h2, 0.18, 0.65, 0.82, 0.98, True))
        page_specs.append({"master": "n", "items": items})

    # Page 6-8: Table of Contents (3 threaded pages)
    by_year = {}
    for p in posts_sorted:
        by_year.setdefault(p["date"][:4], []).append(p)

    toc_paras = [("Post Title", "Table of Contents")]
    for yr in sorted(by_year.keys()):
        toc_paras.append(("TOC Year", yr))
        for p in by_year[yr]:
            dt = datetime.fromisoformat(p["date"][:19]).strftime("%b %-d")
            toc_paras.append(("TOC Entry", f"{dt}  —  {clean_title(p['title']['rendered'])}"))
    s_toc = add_story(toc_paras)
    toc_tfs = [next_id("tf") for _ in range(3)]
    for i, tf_id in enumerate(toc_tfs):
        prev_id = toc_tfs[i - 1] if i > 0 else "n"
        nxt_id = toc_tfs[i + 1] if i < len(toc_tfs) - 1 else "n"
        page_specs.append({
            "master": "uMasterA",
            "items": [("tf", tf_id, s_toc, prev_id, nxt_id, 0.0, 0.0, 1.0, 1.0)],
        })

    # Body: Year Chapter Openers + All 117 Posts (each post gets threaded text frames + linked photo frames)
    for yr in sorted(by_year.keys()):
        yr_posts = by_year[yr]
        q_text, q_auth = YEAR_QUOTES.get(yr, ("", ""))
        s_yr = add_story([
            ("Front Kicker", "The Guidebook Archive"),
            ("Chapter Year", yr),
            ("Front Kicker", f"{len(yr_posts)} Collected Posts"),
            ("Chapter Quote", q_text),
            ("Front Kicker", f"— {q_auth}"),
        ])
        page_specs.append({
            "master": "n",
            "items": [
                ("img", crest_fn, crest_w, crest_h, 0.30, 0.16, 0.70, 0.32, False),
                ("tf", next_id("tf"), s_yr, "n", "n", 0.06, 0.36, 0.94, 0.84),
            ],
        })

        for p in yr_posts:
            paras, imgs = extract_post_blocks(p, image_map)
            story_id = add_story(paras)
            total_chars = sum(len(t) for _, t in paras)
            # Estimate pages needed for clean threaded text + photos (cap photos per page cleanly)
            n_pages = max(1, min(6, math.ceil((total_chars / 2300.0) + (len(imgs) * 0.28))))
            tf_ids = [next_id("tf") for _ in range(n_pages)]

            # Distribute images across this post's pages (up to 3 photos per page, wrapped neatly)
            imgs_per_page = [[] for _ in range(n_pages)]
            for idx_img, img_tuple in enumerate(imgs[: n_pages * 3]):
                imgs_per_page[idx_img % n_pages].append(img_tuple)

            for pi in range(n_pages):
                prev_tf = tf_ids[pi - 1] if pi > 0 else "n"
                nxt_tf = tf_ids[pi + 1] if pi < n_pages - 1 else "n"
                items = [("tf", tf_ids[pi], story_id, prev_tf, nxt_tf, 0.0, 0.0, 1.0, 1.0)]
                page_imgs = imgs_per_page[pi]
                for k, (src_p, _cap) in enumerate(page_imgs):
                    fn, w, h = register_link(src_p)
                    # Alternate right / left editorial float placement
                    if len(page_imgs) == 1:
                        if pi % 2 == 0:
                            items.append(("img", fn, w, h, 0.54, 0.10, 1.0, 0.44, True))
                        else:
                            items.append(("img", fn, w, h, 0.0, 0.06, 0.46, 0.40, True))
                    elif len(page_imgs) == 2:
                        if k == 0:
                            items.append(("img", fn, w, h, 0.54, 0.06, 1.0, 0.38, True))
                        else:
                            items.append(("img", fn, w, h, 0.0, 0.56, 0.46, 0.90, True))
                    else:
                        if k == 0:
                            items.append(("img", fn, w, h, 0.54, 0.04, 1.0, 0.34, True))
                        elif k == 1:
                            items.append(("img", fn, w, h, 0.0, 0.64, 0.48, 0.96, True))
                        else:
                            items.append(("img", fn, w, h, 0.52, 0.64, 1.0, 0.96, True))
                page_specs.append({"master": "uMasterA", "items": items})

    total_pages = len(page_specs)
    print(f"Planned {total_pages} pages, {len(stories)} editable stories, {len(copied_links)} packaged linked images.")

    # Group pages into IDML Spreads:
    # Spread 0: Page 1 (single right-hand page)
    # Spreads 1..N: 2-page facing spreads (left, right), last may be single left page
    spread_groups = []
    spread_groups.append([(1, True, page_specs[0])])
    i = 1
    while i < total_pages:
        grp = [(i + 1, False, page_specs[i])]
        if i + 1 < total_pages:
            grp.append((i + 2, True, page_specs[i + 1]))
        spread_groups.append(grp)
        i += 2

    spread_xmls = {}  # filename -> xml_str
    spread_refs = []

    for s_idx, grp in enumerate(spread_groups):
        sp_id = f"uSpread{s_idx + 1}"
        fname = f"Spreads/Spread_{sp_id}.xml"
        spread_refs.append(fname)

        page_count = len(grp)
        binding_loc = 0 if (s_idx == 0) else 1

        lines = [
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
            '<idPkg:Spread xmlns:idPkg="http://ns.adobe.com/AdobeInDesign/idml/1.0/packaging" DOMVersion="15.0">',
            f'  <Spread Self="{sp_id}" PageCount="{page_count}" BindingLocation="{binding_loc}" AllowPageShuffle="true" ItemTransform="1 0 0 1 0 0">',
        ]

        # Emit <Page> elements
        for p_num, is_right, spec in grp:
            pg_id = f"uPage{p_num}"
            tx = 0.0 if is_right else -PAGE_W
            ty = -PAGE_H / 2.0
            lines.append(
                f'    <Page Self="{pg_id}" Name="{p_num}" AppliedMaster="{spec["master"]}" '
                f'GeometricBounds="0 0 {PAGE_H} {PAGE_W}" ItemTransform="1 0 0 1 {tx:.1f} {ty:.1f}">'
            )
            lines.append(
                f'      <MarginPreference ColumnCount="1" ColumnGutter="12" Top="{MARGIN_TOP}" Bottom="{MARGIN_BOTTOM}" Left="{MARGIN_INSIDE}" Right="{MARGIN_OUTSIDE}"/>'
            )
            lines.append('    </Page>')

        # Emit items (TextFrames + Image Rectangles) in spread coordinates
        for p_num, is_right, spec in grp:
            cx0, cy0, cx1, cy1 = page_content_box(is_right)
            cw = cx1 - cx0
            ch = cy1 - cy0
            for item in spec["items"]:
                if item[0] == "tf":
                    _, tf_id, sid, prev_tf, nxt_tf, rx0, ry0, rx1, ry1 = item
                    lines.append(make_textframe_xml(
                        tf_id, sid,
                        cx0 + rx0 * cw, cy0 + ry0 * ch,
                        cx0 + rx1 * cw, cy0 + ry1 * ch,
                        prev_tf, nxt_tf,
                    ))
                elif item[0] == "img":
                    _, fn, w, h, rx0, ry0, rx1, ry1, wrap = item
                    lines.append(make_image_rect_xml(
                        next_id("rc"), fn, w, h,
                        cx0 + rx0 * cw, cy0 + ry0 * ch,
                        cx0 + rx1 * cw, cy0 + ry1 * ch,
                        text_wrap=wrap,
                    ))

        lines.append('  </Spread>')
        lines.append('</idPkg:Spread>')
        spread_xmls[fname] = "\n".join(lines)

    # Build designmap.xml
    dm_lines = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<?aid style="50" type="document" readerVersion="6.0" featureSet="257" product="15.0(155)" ?>',
        f'<Document xmlns:idPkg="http://ns.adobe.com/AdobeInDesign/idml/1.0/packaging" DOMVersion="15.0" Self="d" '
        f'StoryList="{" ".join(stories.keys())}" Name="Very_Nearly_Teatime.idml" ActiveProcess="false">',
        '  <Language Self="Language/$ID/English%3a USA" Name="$ID/English: USA" PrimaryLanguageName="$ID/English" SublanguageName="$ID/USA"/>',
        '  <idPkg:Graphic src="Resources/Graphic.xml"/>',
        '  <idPkg:Fonts src="Resources/Fonts.xml"/>',
        '  <idPkg:Styles src="Resources/Styles.xml"/>',
        '  <idPkg:Preferences src="Resources/Preferences.xml"/>',
        '  <idPkg:Tags src="XML/Tags.xml"/>',
        '  <Layer Self="uLayer1" Name="Layer 1" Visible="true" Locked="false" IgnoreWrap="false" ShowGuides="true" LockGuides="false" Printable="true"/>',
        '  <idPkg:MasterSpread src="MasterSpreads/MasterSpread_uMasterA.xml"/>',
    ]
    for sref in spread_refs:
        dm_lines.append(f'  <idPkg:Spread src="{sref}"/>')
    dm_lines.append('  <idPkg:BackingStory src="XML/BackingStory.xml"/>')
    for sid in stories.keys():
        dm_lines.append(f'  <idPkg:Story src="Stories/Story_{sid}.xml"/>')
    dm_lines.append('</Document>')
    designmap_xml = "\n".join(dm_lines)

    container_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">\n'
        '  <rootfiles>\n'
        '    <rootfile full-path="designmap.xml" media-type="text/xml"/>\n'
        '  </rootfiles>\n'
        '</container>\n'
    )

    tags_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<idPkg:Tags xmlns:idPkg="http://ns.adobe.com/AdobeInDesign/idml/1.0/packaging" DOMVersion="15.0">\n'
        '  <XMLTag Self="XMLTag/Root" Name="Root"/>\n'
        '</idPkg:Tags>\n'
    )

    backing_story_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<idPkg:BackingStory xmlns:idPkg="http://ns.adobe.com/AdobeInDesign/idml/1.0/packaging" DOMVersion="15.0">\n'
        '  <XmlStory Self="uBackingStory" TrackChanges="false">\n'
        '    <ParagraphStyleRange AppliedParagraphStyle="ParagraphStyle/$ID/[No paragraph style]">\n'
        '      <CharacterStyleRange AppliedCharacterStyle="CharacterStyle/$ID/[No character style]"/>\n'
        '    </ParagraphStyleRange>\n'
        '  </XmlStory>\n'
        '</idPkg:BackingStory>\n'
    )

    # Assemble all XML files and strictly validate every single one with ElementTree!
    idml_files = {
        "META-INF/container.xml": container_xml,
        "designmap.xml": designmap_xml,
        "Resources/Graphic.xml": build_graphic_xml(),
        "Resources/Fonts.xml": build_fonts_xml(),
        "Resources/Styles.xml": build_styles_xml(),
        "Resources/Preferences.xml": build_preferences_xml(total_pages),
        "XML/Tags.xml": tags_xml,
        "XML/BackingStory.xml": backing_story_xml,
        "MasterSpreads/MasterSpread_uMasterA.xml": build_master_spread_xml(ms_l, ms_r),
    }
    idml_files.update(spread_xmls)
    for sid, sxml in stories.items():
        idml_files[f"Stories/Story_{sid}.xml"] = sxml

    for path_key, xml_str in idml_files.items():
        try:
            ET.fromstring(xml_str.encode("utf-8"))
        except Exception as e:
            raise RuntimeError(f"XML validation failed for {path_key}: {e}")
    print(f"Validated all {len(idml_files)} IDML XML files with zero syntax errors!")

    # Write .idml archive (mimetype MUST be first and uncompressed ZIP_STORED!)
    idml_path = os.path.join(PKG_DIR, "Very_Nearly_Teatime.idml")
    with zipfile.ZipFile(idml_path, "w") as zf:
        zf.writestr("mimetype", "application/vnd.adobe.indesign-idml-package", compress_type=zipfile.ZIP_STORED)
        for path_key, xml_str in idml_files.items():
            zf.writestr(path_key, xml_str.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)

    print(f"Wrote IDML: {idml_path} ({os.path.getsize(idml_path)/1024:.1f} KB)")

    # Zip the entire InDesign package (IDML + Links/ + Document fonts/)
    pkg_zip = os.path.join(OUT_DIR, "Very_Nearly_Teatime_InDesign_Package.zip")
    with zipfile.ZipFile(pkg_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for root, _, files in os.walk(PKG_DIR):
            for fn in sorted(files):
                full = os.path.join(root, fn)
                rel = os.path.relpath(full, OUT_DIR)
                zf.write(full, arcname=rel)

    size_mb = os.path.getsize(pkg_zip) / (1024 * 1024)
    print(f"DONE: {pkg_zip} ({size_mb:.1f} MB)")

if __name__ == "__main__":
    main()
