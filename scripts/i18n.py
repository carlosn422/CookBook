"""Localization strings and helpers for English (en), Spanish (es), and German (de)."""

import argparse
import os
from datetime import datetime

SUPPORTED_LANGS = ("en", "es", "de")

LOCALE = {
    "en": {
        "name": "English",
        "html_lang": "en",
        "book_title": "Very Nearly Teatime",
        "book_subtitle": "Because isn’t it always time for tea?!",
        "front_kicker": "A Collected Guidebook to Afternoon Tea",
        "half_title_sub": "An Afternoon Tea Guidebook • 2019–2023",
        "author_byline": "By Ellen",
        "collected_span": "Collected Recipes, Reviews & Tea Traditions • 2019–2023",
        "press_name": "Very Nearly Teatime Press",
        "epigraph_quote": "“There are few hours in life more agreeable than the hour dedicated to the ceremony known as afternoon tea.”",
        "epigraph_author": "— Henry James, The Portrait of a Lady",
        "copyright_title": "Very Nearly Teatime: Collected Recipes, Reviews & Tea Traditions (2019–2023)",
        "copyright_line": "Copyright © 2019–2023 Ellen (verynearlyteatime.com). All rights reserved.",
        "copyright_origin": "Originally published online at verynearlyteatime.com between June 2019 and December 2023.",
        "copyright_colophon": "Set in Playfair Display, Lora, and Montserrat. Formatted for Amazon KDP 8\" × 10\" print publication (mirrored 0.875\" inside gutter).",
        "toc_title": "Table of Contents",
        "archive_kicker": "The Guidebook Archive",
        "collected_posts_fmt": "{n} Collected Posts",
        "default_category": "Teatime",
        "ingredients": "Ingredients",
        "directions": "Directions",
        "ellens_note": "Ellen’s Note",
        "about_author_kicker": "About the Author",
        "cover_edition_badge": "THE COMPLETE COLLECTED EDITION • 2019–2023",
        "cover_back_headline": "A Celebration of Afternoon Tea",
        "cover_back_blurb": (
            "From flaky homemade scones and delicate tea sandwiches to charming tearoom reviews "
            "and seasonal tablescapes, Very Nearly Teatime gathers five years of Ellen’s beloved "
            "afternoon tea recipes, stories, and traditions into one heirloom guidebook."
        ),
        "cover_bio_heading": "About Ellen",
        "cover_bio_text": (
            "Ellen is the writer, baker, and afternoon-tea enthusiast behind verynearlyteatime.com, "
            "sharing approachable recipes, fine china inspiration, and joyful tea rituals since 2019."
        ),
        "months_full": [
            "January", "February", "March", "April", "May", "June",
            "July", "August", "September", "October", "November", "December",
        ],
        "months_short": [
            "Jan", "Feb", "Mar", "Apr", "May", "Jun",
            "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
        ],
        "year_quotes": {
            "2019": ("“Each cup of tea represents an imaginary voyage.”", "Catherine Douzel"),
            "2020": ("“Tea is quiet and our thirst for tea is never far from our craving for beauty.”", "James Norwood Pratt"),
            "2021": ("“Where there’s tea there’s hope.”", "Arthur Wing Pinero"),
            "2022": ("“You can never get a cup of tea large enough or a book long enough to suit me.”", "C. S. Lewis"),
            "2023": ("“Come, let us have some tea and continue to talk about happy things.”", "Chaim Potok"),
        },
    },
    "es": {
        "name": "Español",
        "html_lang": "es",
        "book_title": "Casi la Hora del Té",
        "book_subtitle": "Porque, ¿acaso no es siempre hora del té?!",
        "front_kicker": "Guía Recopilada del Té de la Tarde",
        "half_title_sub": "Guía del Té de la Tarde • 2019–2023",
        "author_byline": "Por Ellen",
        "collected_span": "Recetas, Reseñas y Tradiciones del Té • 2019–2023",
        "press_name": "Very Nearly Teatime Press",
        "epigraph_quote": "«Hay pocas horas en la vida más agradables que la hora dedicada a la ceremonia conocida como el té de la tarde.»",
        "epigraph_author": "— Henry James, Retrato de una dama",
        "copyright_title": "Casi la Hora del Té: Recetas, Reseñas y Tradiciones del Té (2019–2023)",
        "copyright_line": "Copyright © 2019–2023 Ellen (verynearlyteatime.com). Todos los derechos reservados.",
        "copyright_origin": "Publicado originalmente en línea en verynearlyteatime.com entre junio de 2019 y diciembre de 2023.",
        "copyright_colophon": "Compuesto en Playfair Display, Lora y Montserrat. Maquetado para impresión en Amazon KDP de 8\" × 10\" (margen interior reflejado de 0,875\").",
        "toc_title": "Índice",
        "archive_kicker": "Archivo de la Guía",
        "collected_posts_fmt": "{n} Publicaciones Recopiladas",
        "default_category": "Hora del Té",
        "ingredients": "Ingredientes",
        "directions": "Preparación",
        "ellens_note": "Nota de Ellen",
        "about_author_kicker": "Sobre la Autora",
        "cover_edition_badge": "EDICIÓN COMPLETA RECOPILADA • 2019–2023",
        "cover_back_headline": "Una Celebración del Té de la Tarde",
        "cover_back_blurb": (
            "Desde tiernos scones caseros y delicados sándwiches de té hasta encantadoras reseñas "
            "de salones de té y mesas de temporada, Casi la Hora del Té reúne cinco años de las "
            "queridas recetas, historias y tradiciones de Ellen en una guía de colección."
        ),
        "cover_bio_heading": "Sobre Ellen",
        "cover_bio_text": (
            "Ellen es la autora, repostera y apasionada del té de la tarde detrás de verynearlyteatime.com, "
            "compartiendo recetas accesibles, inspiración de porcelana fina y alegres rituales del té desde 2019."
        ),
        "months_full": [
            "enero", "febrero", "marzo", "abril", "mayo", "junio",
            "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
        ],
        "months_short": [
            "ene", "feb", "mar", "abr", "may", "jun",
            "jul", "ago", "sep", "oct", "nov", "dic",
        ],
        "year_quotes": {
            "2019": ("«Cada taza de té representa un viaje imaginario.»", "Catherine Douzel"),
            "2020": ("«El té es serenidad, y nuestra sed de té nunca está lejos de nuestro anhelo de belleza.»", "James Norwood Pratt"),
            "2021": ("«Donde hay té, hay esperanza.»", "Arthur Wing Pinero"),
            "2022": ("«Nunca se puede tener una taza de té lo bastante grande ni un libro lo bastante largo para mí.»", "C. S. Lewis"),
            "2023": ("«Ven, tomemos un poco de té y sigamos hablando de cosas felices.»", "Chaim Potok"),
        },
    },
    "de": {
        "name": "Deutsch",
        "html_lang": "de",
        "book_title": "Fast schon Teezeit",
        "book_subtitle": "Denn ist es nicht immer Zeit für Tee?!",
        "front_kicker": "Ein Gesammelter Ratgeber für den Nachmittagstee",
        "half_title_sub": "Ein Nachmittagstee-Ratgeber • 2019–2023",
        "author_byline": "Von Ellen",
        "collected_span": "Gesammelte Rezepte, Rezensionen & Teetraditionen • 2019–2023",
        "press_name": "Very Nearly Teatime Press",
        "epigraph_quote": "„Es gibt wenige Stunden im Leben, die angenehmer sind als die Stunde, die der Zeremonie des Nachmittagstees gewidmet ist.“",
        "epigraph_author": "— Henry James, Bildnis einer Dame",
        "copyright_title": "Fast schon Teezeit: Gesammelte Rezepte, Rezensionen & Teetraditionen (2019–2023)",
        "copyright_line": "Copyright © 2019–2023 Ellen (verynearlyteatime.com). Alle Rechte vorbehalten.",
        "copyright_origin": "Ursprünglich online veröffentlicht auf verynearlyteatime.com zwischen Juni 2019 und Dezember 2023.",
        "copyright_colophon": "Gesetzt in Playfair Display, Lora und Montserrat. Formatiert für den Amazon-KDP-Druck im Format 8\" × 10\" (gespiegelter Bundsteg 0,875\").",
        "toc_title": "Inhaltsverzeichnis",
        "archive_kicker": "Das Ratgeber-Archiv",
        "collected_posts_fmt": "{n} Gesammelte Beiträge",
        "default_category": "Teezeit",
        "ingredients": "Zutaten",
        "directions": "Zubereitung",
        "ellens_note": "Ellens Tipp",
        "about_author_kicker": "Über die Autorin",
        "cover_edition_badge": "DIE VOLLSTÄNDIGE SAMMELAUSGABE • 2019–2023",
        "cover_back_headline": "Eine Hommage an den Nachmittagstee",
        "cover_back_blurb": (
            "Von blättrigen hausgemachten Scones und feinen Teesandwiches bis hin zu charmanten "
            "Teestuben-Rezensionen und saisonalen Tischdekorationen vereint Fast schon Teezeit fünf "
            "Jahre von Ellens beliebten Rezepten, Geschichten und Teetraditionen in einem liebevollen Ratgeber."
        ),
        "cover_bio_heading": "Über Ellen",
        "cover_bio_text": (
            "Ellen ist die Autorin, Bäckerin und Nachmittagstee-Liebhaberin hinter verynearlyteatime.com "
            "und teilt seit 2019 gelingsichere Rezepte, Porzellan-Inspirationen und fröhliche Teerituale."
        ),
        "months_full": [
            "Januar", "Februar", "März", "April", "Mai", "Juni",
            "Juli", "August", "September", "Oktober", "November", "Dezember",
        ],
        "months_short": [
            "Jan.", "Feb.", "März", "Apr.", "Mai", "Juni",
            "Juli", "Aug.", "Sep.", "Okt.", "Nov.", "Dez.",
        ],
        "year_quotes": {
            "2019": ("„Jede Tasse Tee ist eine imaginäre Reise.“", "Catherine Douzel"),
            "2020": ("„Tee ist Stille, und unser Durst nach Tee ist nie weit von unserer Sehnsucht nach Schönheit entfernt.“", "James Norwood Pratt"),
            "2021": ("„Wo es Tee gibt, gibt es Hoffnung.“", "Arthur Wing Pinero"),
            "2022": ("„Eine Tasse Tee kann nie groß genug und ein Buch nie lang genug für mich sein.“", "C. S. Lewis"),
            "2023": ("„Komm, lass uns Tee trinken und weiter über schöne Dinge sprechen.“", "Chaim Potok"),
        },
    },
}


def parse_lang_arg(extra_args_fn=None):
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--lang",
        default="en",
        choices=SUPPORTED_LANGS,
        help="Target language: en (English), es (Spanish), or de (German). Default: en",
    )
    if extra_args_fn:
        extra_args_fn(parser)
    return parser.parse_args()


def get_locale(lang):
    lang = (lang or "en").lower()
    if lang not in LOCALE:
        raise ValueError(f"Unsupported language '{lang}'. Choose from: {', '.join(SUPPORTED_LANGS)}")
    return LOCALE[lang]


def lang_suffix(lang):
    return "" if lang == "en" else f"_{lang.upper()}"


def get_data_paths(base_dir, lang):
    data_dir = os.path.join(base_dir, "data")
    if lang == "en":
        return (
            os.path.join(data_dir, "posts.json"),
            os.path.join(data_dir, "pages.json"),
        )
    posts_p = os.path.join(data_dir, f"posts_{lang}.json")
    pages_p = os.path.join(data_dir, f"pages_{lang}.json")
    if not os.path.exists(posts_p) or not os.path.exists(pages_p):
        raise FileNotFoundError(
            f"Translated data for '{lang}' not found. Run:\n"
            f"  python3 scripts/translate_content.py --lang {lang}"
        )
    return posts_p, pages_p


def format_date_localized(iso_str, lang="en", short=False):
    dt = datetime.fromisoformat(iso_str[:19])
    loc = get_locale(lang)
    months = loc["months_short"] if short else loc["months_full"]
    m_name = months[dt.month - 1]
    if lang == "es":
        return f"{dt.day} {m_name}" if short else f"{dt.day} de {m_name} de {dt.year}"
    if lang == "de":
        return f"{dt.day}. {m_name}" if short else f"{dt.day}. {m_name} {dt.year}"
    return f"{m_name} {dt.day}" if short else f"{m_name} {dt.day}, {dt.year}"
