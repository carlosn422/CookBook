"""
Translate fetched WordPress posts and pages into Spanish (es) or German (de)
while preserving 100% of HTML structure, images, galleries, and recipe markup.

Engines (--engine):
  auto     (default) Uses GEMINI_API_KEY or OPENAI_API_KEY if set, otherwise
           free GoogleTranslator with automatic fallback to free MyMemoryTranslator.
  google   Free GoogleTranslator (no API key needed)
  mymemory Free MyMemoryTranslator (no API key needed)
  gemini   Google Gemini API (requires GEMINI_API_KEY env var)
  openai   OpenAI API (requires OPENAI_API_KEY env var)

Uses a persistent cache (data/translation_cache_<lang>.json) so re-runs are
instant and resumable if interrupted.

Usage:
  python3 scripts/translate_content.py --lang es
  python3 scripts/translate_content.py --lang de
  python3 scripts/translate_content.py --lang all
"""

import argparse
import copy
import json
import os
import time
import requests
from bs4 import BeautifulSoup, NavigableString

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")

SKIP_TAGS = {"script", "style", "code", "pre", "svg"}
LANG_NAMES = {"es": "Spanish", "de": "German"}
MYMEMORY_CODES = {"es": "es-ES", "de": "de-DE"}


class AutoTranslator:
    """Resilient multi-engine translator supporting free and AI engines."""

    def __init__(self, target_lang, engine="auto"):
        self.target_lang = target_lang
        self.engine = engine
        self._google = None
        self._mymemory = None
        self._google_blocked = False

        if engine == "auto":
            if os.environ.get("GEMINI_API_KEY"):
                self.engine = "gemini"
            elif os.environ.get("OPENAI_API_KEY"):
                self.engine = "openai"
            else:
                self.engine = "free"

    def _get_google(self):
        if self._google is None:
            from deep_translator import GoogleTranslator
            self._google = GoogleTranslator(source="en", target=self.target_lang)
        return self._google

    def _get_mymemory(self):
        if self._mymemory is None:
            from deep_translator import MyMemoryTranslator
            self._mymemory = MyMemoryTranslator(source="en-US", target=MYMEMORY_CODES[self.target_lang])
        return self._mymemory

    def _translate_gemini(self, items):
        api_key = os.environ["GEMINI_API_KEY"]
        lang_name = LANG_NAMES[self.target_lang]
        prompt = (
            f"Translate each string in the JSON array below from English into natural, idiomatic {lang_name} "
            f"appropriate for an afternoon-tea cookbook and guidebook. Keep measurements accurate and return ONLY "
            f"a valid JSON array of translated strings in the exact same order and length.\n\n"
            f"{json.dumps(items, ensure_ascii=False)}"
        )
        r = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}",
            json={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"responseMimeType": "application/json"},
            },
            timeout=90,
        )
        r.raise_for_status()
        raw = r.json()["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(raw)
        if isinstance(parsed, list) and len(parsed) == len(items):
            return [str(x) for x in parsed]
        raise ValueError("Gemini returned mismatched array length")

    def _translate_openai(self, items):
        api_key = os.environ["OPENAI_API_KEY"]
        lang_name = LANG_NAMES[self.target_lang]
        r = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": "gpt-4o-mini",
                "response_format": {"type": "json_object"},
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            f"Translate each string in the JSON array 'items' from English to natural {lang_name} "
                            f"for an afternoon-tea cookbook. Return JSON: {{\"translations\": [...]}} with the exact same length."
                        ),
                    },
                    {"role": "user", "content": json.dumps({"items": items}, ensure_ascii=False)},
                ],
            },
            timeout=90,
        )
        r.raise_for_status()
        parsed = json.loads(r.json()["choices"][0]["message"]["content"])["translations"]
        if isinstance(parsed, list) and len(parsed) == len(items):
            return [str(x) for x in parsed]
        raise ValueError("OpenAI returned mismatched array length")

    def _translate_single_free(self, text):
        if not text.strip():
            return text
        if self.engine in ("google", "free") and not self._google_blocked:
            try:
                res = self._get_google().translate(text)
                if res:
                    return res
            except Exception as e:
                if "too many requests" in str(e).lower() or "429" in str(e):
                    self._google_blocked = True
                elif self.engine == "google":
                    raise
        # MyMemory fallback (500-char limit per request -> split on sentences if needed)
        mm = self._get_mymemory()
        if len(text) <= 480:
            return mm.translate(text) or text
        out_parts = []
        chunk = ""
        for piece in text.split(". "):
            cand = f"{chunk}. {piece}" if chunk else piece
            if len(cand) > 460 and chunk:
                out_parts.append(mm.translate(chunk) or chunk)
                time.sleep(0.05)
                chunk = piece
            else:
                chunk = cand
        if chunk:
            out_parts.append(mm.translate(chunk) or chunk)
        return ". ".join(out_parts)

    def translate_many(self, items, cache):
        missing = [t for t in dict.fromkeys(items) if t and t not in cache]
        if not missing:
            return

        if self.engine in ("gemini", "openai"):
            batch = []
            batch_chars = 0
            for t in missing:
                if batch and (len(batch) >= 25 or batch_chars + len(t) > 5000):
                    self._flush_ai(batch, cache)
                    batch, batch_chars = [], 0
                batch.append(t)
                batch_chars += len(t)
            if batch:
                self._flush_ai(batch, cache)
            return

        for t in missing:
            for attempt in range(2):
                try:
                    cache[t] = self._translate_single_free(t)
                    break
                except Exception as e:
                    if attempt == 1:
                        print(f"  [warn] Keeping original segment after error: {e}")
                        cache[t] = t
                    else:
                        time.sleep(1.0)

    def _flush_ai(self, batch, cache):
        for attempt in range(3):
            try:
                fn = self._translate_gemini if self.engine == "gemini" else self._translate_openai
                results = fn(batch)
                for src, dst in zip(batch, results):
                    cache[src] = dst.strip()
                return
            except Exception as e:
                if attempt == 2:
                    print(f"  [warn] AI batch failed ({e}); falling back to free translator.")
                    for src in batch:
                        try:
                            cache[src] = self._translate_single_free(src)
                        except Exception:
                            cache[src] = src
                else:
                    time.sleep(1.5 * (attempt + 1))


def translate_html(html_str, translator, cache):
    if not html_str or not html_str.strip():
        return html_str
    soup = BeautifulSoup(html_str, "html.parser")
    nodes = []
    for node in soup.descendants:
        if isinstance(node, NavigableString):
            parent = node.parent
            if parent and parent.name in SKIP_TAGS:
                continue
            raw = str(node)
            stripped = raw.strip()
            if not stripped:
                continue
            nodes.append((node, raw, stripped))

    translator.translate_many([s for _, _, s in nodes], cache)

    for node, raw, stripped in nodes:
        lead = raw[: len(raw) - len(raw.lstrip())]
        trail = raw[len(raw.rstrip()) :]
        translated = cache.get(stripped, stripped)
        node.replace_with(NavigableString(f"{lead}{translated}{trail}"))
    return str(soup)


def translate_item(item, translator, cache):
    out = copy.deepcopy(item)

    raw_title = out.get("title", {}).get("rendered", "")
    if raw_title:
        out["title"]["rendered"] = translate_html(raw_title, translator, cache)

    raw_content = out.get("content", {}).get("rendered", "")
    if raw_content:
        out["content"]["rendered"] = translate_html(raw_content, translator, cache)

    for group in out.get("_embedded", {}).get("wp:term", []):
        for term in group:
            if term.get("taxonomy") == "category" and term.get("name"):
                name = term["name"]
                translator.translate_many([name], cache)
                term["name"] = cache.get(name, name)

    return out


def translate_language(lang, engine="auto"):
    posts_in = os.path.join(DATA_DIR, "posts.json")
    pages_in = os.path.join(DATA_DIR, "pages.json")
    if not os.path.exists(posts_in) or not os.path.exists(pages_in):
        raise SystemExit("English data not found. Run 'python3 scripts/fetch_site.py' first.")

    with open(posts_in, encoding="utf-8") as f:
        posts = json.load(f)
    with open(pages_in, encoding="utf-8") as f:
        pages = json.load(f)

    cache_path = os.path.join(DATA_DIR, f"translation_cache_{lang}.json")
    cache = {}
    if os.path.exists(cache_path):
        with open(cache_path, encoding="utf-8") as f:
            cache = json.load(f)

    translator = AutoTranslator(lang, engine=engine)
    print(
        f"Translating {len(pages)} page(s) and {len(posts)} posts to '{lang}' "
        f"(engine: {translator.engine}, cache: {len(cache)} entries)..."
    )

    t_pages = []
    for idx, pg in enumerate(pages, 1):
        t_pages.append(translate_item(pg, translator, cache))
        print(f"  Page {idx}/{len(pages)} done")

    t_posts = []
    for idx, post in enumerate(posts, 1):
        t_posts.append(translate_item(post, translator, cache))
        if idx % 10 == 0 or idx == len(posts):
            with open(cache_path, "w", encoding="utf-8") as f:
                json.dump(cache, f, ensure_ascii=False, indent=2)
            print(f"  Posts {idx}/{len(posts)} translated (cache: {len(cache)} segments)")

    with open(os.path.join(DATA_DIR, f"pages_{lang}.json"), "w", encoding="utf-8") as f:
        json.dump(t_pages, f, ensure_ascii=False, indent=2)
    with open(os.path.join(DATA_DIR, f"posts_{lang}.json"), "w", encoding="utf-8") as f:
        json.dump(t_posts, f, ensure_ascii=False, indent=2)
    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2)

    print(f"DONE translating content to '{lang}' -> data/posts_{lang}.json & data/pages_{lang}.json")


def main():
    parser = argparse.ArgumentParser(description="Translate Very Nearly Teatime content.")
    parser.add_argument(
        "--lang",
        required=True,
        choices=["es", "de", "all"],
        help="Target language: es (Spanish), de (German), or all.",
    )
    parser.add_argument(
        "--engine",
        default="auto",
        choices=["auto", "google", "mymemory", "gemini", "openai"],
        help="Translation engine (default: auto).",
    )
    args = parser.parse_args()
    langs = ["es", "de"] if args.lang == "all" else [args.lang]
    for lang in langs:
        translate_language(lang, engine=args.engine)


if __name__ == "__main__":
    main()
