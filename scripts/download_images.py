import hashlib
import io
import json
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urlparse, urlunparse
import requests
from bs4 import BeautifulSoup
from PIL import Image, ImageOps

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
IMG_DIR = os.path.join(BASE_DIR, "images")
os.makedirs(IMG_DIR, exist_ok=True)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
}

MAX_DIM = 1200
JPEG_QUALITY = 84

def clean_url(url):
    if not url:
        return ""
    url = url.strip()
    if url.startswith("//"):
        url = "https:" + url
    return url

def strip_query(url):
    p = urlparse(url)
    return urlunparse((p.scheme, p.netloc, p.path, "", "", ""))

def collect_urls():
    with open(os.path.join(DATA_DIR, "posts.json")) as f:
        posts = json.load(f)
    with open(os.path.join(DATA_DIR, "pages.json")) as f:
        pages = json.load(f)

    # Map canonical_url -> list of candidate download urls
    url_set = set()
    for item in posts + pages:
        fm = clean_url(item.get("jetpack_featured_media_url", ""))
        if fm:
            url_set.add(fm)
        soup = BeautifulSoup(item["content"]["rendered"], "html.parser")
        for img in soup.find_all("img"):
            orig = clean_url(img.get("data-orig-file", ""))
            src = clean_url(img.get("src", ""))
            if orig:
                url_set.add(orig)
            if src:
                url_set.add(src)
    return sorted(url_set)

def download_one(url):
    key = hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]
    out_path = os.path.join(IMG_DIR, f"{key}.jpg")
    if os.path.exists(out_path) and os.path.getsize(out_path) > 0:
        return url, out_path, "cached"

    candidates = [url]
    no_q = strip_query(url)
    if no_q != url and "wordpress.com/wp-content/uploads" in url:
        # Prefer full-res without tiny ?w= resize, fallback to exact url
        candidates = [no_q, url]

    last_err = None
    for cand in candidates:
        try:
            resp = requests.get(cand, headers=HEADERS, timeout=25)
            if resp.status_code != 200 or not resp.content:
                last_err = f"HTTP {resp.status_code}"
                continue
            img = Image.open(io.BytesIO(resp.content))
            img = ImageOps.exif_transpose(img)
            if img.mode in ("RGBA", "LA", "P"):
                bg = Image.new("RGB", img.size, (255, 255, 255))
                if img.mode == "P":
                    img = img.convert("RGBA")
                bg.paste(img, mask=img.split()[-1] if img.mode in ("RGBA", "LA") else None)
                img = bg
            elif img.mode != "RGB":
                img = img.convert("RGB")
            w, h = img.size
            if max(w, h) > MAX_DIM:
                img.thumbnail((MAX_DIM, MAX_DIM), Image.Resampling.LANCZOS)
            img.save(out_path, format="JPEG", quality=JPEG_QUALITY, optimize=True)
            return url, out_path, "ok"
        except Exception as e:
            last_err = str(e)
    return url, None, f"FAIL: {last_err}"

def main():
    urls = collect_urls()
    print(f"Total unique image URLs to download: {len(urls)}")
    image_map = {}
    ok = cached = fail = 0
    failed_list = []

    with ThreadPoolExecutor(max_workers=16) as ex:
        futs = {ex.submit(download_one, u): u for u in urls}
        for i, fut in enumerate(as_completed(futs), 1):
            u, path, status = fut.result()
            if path:
                image_map[u] = path
                if status == "cached":
                    cached += 1
                else:
                    ok += 1
            else:
                fail += 1
                failed_list.append((u, status))
            if i % 150 == 0 or i == len(urls):
                print(f"  Progress: {i}/{len(urls)} (ok={ok}, cached={cached}, fail={fail})")

    with open(os.path.join(DATA_DIR, "image_map.json"), "w", encoding="utf-8") as f:
        json.dump(image_map, f, indent=2)

    print(f"DONE: {len(image_map)}/{len(urls)} images ready, {fail} failed.")
    if failed_list:
        print("Failed samples:", failed_list[:10])

if __name__ == "__main__":
    main()
