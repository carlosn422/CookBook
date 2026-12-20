import json
import os
import time
import requests

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
}

SITE = "verynearlyteatime.com"
API_BASE = f"https://public-api.wordpress.com/wp/v2/sites/{SITE}"

def fetch_all(endpoint):
    items = []
    page = 1
    while True:
        url = f"{API_BASE}/{endpoint}?per_page=50&page={page}&_embed"
        resp = requests.get(url, headers=HEADERS, timeout=30)
        if resp.status_code == 400:
            break
        resp.raise_for_status()
        batch = resp.json()
        if not batch:
            break
        items.extend(batch)
        total_pages = int(resp.headers.get("X-WP-TotalPages", 1))
        total = int(resp.headers.get("X-WP-Total", len(items)))
        print(f"  {endpoint}: page {page}/{total_pages} (fetched {len(items)}/{total})")
        if page >= total_pages:
            break
        page += 1
        time.sleep(0.2)
    return items

def main():
    # Site info from WordPress.com v1.1 API
    site_resp = requests.get(
        f"https://public-api.wordpress.com/rest/v1.1/sites/{SITE}",
        headers=HEADERS,
        timeout=30,
    )
    site_info = site_resp.json() if site_resp.ok else {}
    with open(os.path.join(DATA_DIR, "site_info.json"), "w", encoding="utf-8") as f:
        json.dump(site_info, f, indent=2, ensure_ascii=False)
    print("Site:", site_info.get("name"), "|", site_info.get("description"))

    posts = fetch_all("posts")
    with open(os.path.join(DATA_DIR, "posts.json"), "w", encoding="utf-8") as f:
        json.dump(posts, f, indent=2, ensure_ascii=False)

    pages = fetch_all("pages")
    with open(os.path.join(DATA_DIR, "pages.json"), "w", encoding="utf-8") as f:
        json.dump(pages, f, indent=2, ensure_ascii=False)

    categories = fetch_all("categories")
    with open(os.path.join(DATA_DIR, "categories.json"), "w", encoding="utf-8") as f:
        json.dump(categories, f, indent=2, ensure_ascii=False)

    print(f"DONE: {len(posts)} posts, {len(pages)} pages, {len(categories)} categories")

if __name__ == "__main__":
    main()
