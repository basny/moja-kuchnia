#!/usr/bin/env python3
"""
build.py - generator statycznej strony HTML z przepisow Markdown.
Uzycie: python build.py
Wyjscie: katalog docs/ z index.html i stronami przepisow.
"""

import re
import html
import json
import unicodedata
from urllib.parse import quote
from pathlib import Path

try:
    import yaml
except ImportError:
    import subprocess, sys
    subprocess.check_call([sys.executable, "-m", "pip", "install", "PyYAML", "--break-system-packages", "-q"])
    import yaml

try:
    import markdown
except ImportError:
    import subprocess, sys
    subprocess.check_call([sys.executable, "-m", "pip", "install", "markdown", "--break-system-packages", "-q"])
    import markdown

# ── konfiguracja ─────────────────────────────────────────────────────────────
BASE_DIR   = Path(__file__).parent
DOCS_DIR   = BASE_DIR / "docs"
CATEGORIES = ["dania", "drinki", "kanapki", "słodkie"]
SITE_TITLE = "Moja kuchnia"
SKIP_TAGS  = {"kuchnia", "przepis"}

CATEGORY_LABELS = {
    "dania":   "Dania",
    "drinki":  "Drinki",
    "kanapki": "Kanapki",
    "słodkie": "Słodkie",
}
CATEGORY_EMOJI = {
    "dania":   "🍽️",
    "drinki":  "🍹",
    "kanapki": "🥪",
    "słodkie": "🍰",
}
CATEGORY_LABEL_EMOJI = {
    "dania":   "🍽️ Dania",
    "drinki":  "🍹 Drinki",
    "kanapki": "🥪 Kanapki",
    "słodkie": "🍰 Słodkie",
}

# Wczytaj CSS z pliku zewnętrznego (docs_style.css obok build.py)
_css_path = BASE_DIR / "docs_style.css"
CSS = _css_path.read_text(encoding="utf-8") if _css_path.exists() else ""

GOOGLE_FONTS = (
    '<link rel="preconnect" href="https://fonts.googleapis.com">'
    '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
    '<link href="https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght'
    '@0,9..144,300..900;1,9..144,300..900&family=DM+Sans:opsz,wght@9..40,300..800'
    '&family=DM+Mono:wght@300;400;500&display=swap" rel="stylesheet">'
)

FILTER_JS = """
(function(){
  var grid=document.getElementById('grid');
  var empty=document.getElementById('empty');
  var search=document.getElementById('search');
  if(!grid)return;
  var activeFilters=new Set(['all']);
  function apply(){
    var q=search?search.value.toLowerCase().trim():'';
    // proste ucinanie koncowki (Ciasta -> ciast, Desery -> deser), zeby linki [[...]] trafialy w tagi
    if(q.length>4)q=q.slice(0,-1);
    var visible=0;
    grid.querySelectorAll('.card').forEach(function(card){
      var cat=card.dataset.cat;
      var tags=JSON.parse(card.dataset.tags||'[]');
      var title=(card.dataset.title||'').toLowerCase();
      var catOk=true;
      if(!activeFilters.has('all')){
        catOk=[...activeFilters].every(function(f){
          if(f.startsWith('tag:'))return tags.includes(f.slice(4));
          return cat===f;
        });
      }
      var searchOk=!q||title.includes(q)||tags.some(function(t){return t.toLowerCase().includes(q);});
      var show=catOk&&searchOk;
      card.style.display=show?'':'none';
      if(show)visible++;
    });
    if(empty)empty.style.display=visible===0?'block':'none';
  }
  document.querySelectorAll('.filter-btn').forEach(function(btn){
    btn.addEventListener('click',function(){
      var f=btn.dataset.filter;
      if(f==='all'){activeFilters=new Set(['all']);}
      else{
        activeFilters.delete('all');
        if(activeFilters.has(f))activeFilters.delete(f);
        else activeFilters.add(f);
        if(activeFilters.size===0)activeFilters.add('all');
      }
      document.querySelectorAll('.filter-btn').forEach(function(b){
        b.classList.toggle('active',activeFilters.has(b.dataset.filter));
      });
      apply();
    });
  });
  if(search){
    search.addEventListener('input',apply);
    var q=new URLSearchParams(window.location.search).get('q');
    if(q){search.value=q;apply();}
  }
})();
"""


def ascii_slug(text):
    """Polskie znaki -> ASCII, reszta na myslniki (bezpieczne adresy URL)."""
    text = text.lower().replace("ł", "l")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def plural_przepis(n):
    if n == 1:
        return "przepis"
    if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        return "przepisy"
    return "przepisów"


def wikilinks(body):
    """[[Nazwa]] z Obsidiana -> link do wyszukiwarki na stronie glownej."""
    return re.sub(
        r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]",
        lambda m: f"[{m.group(2) or m.group(1)}](index.html?q={quote(m.group(1).strip())})",
        body,
    )


def cat_css(cat):
    # kazda para: polska litera -> ascii
    pairs = [("ś","s"),("ó","o"),("ą","a"),("ę","e"),("ź","z"),("ń","n"),("ż","z"),("ć","c"),("ł","l")]
    result = cat
    for pl, en in pairs:
        result = result.replace(pl, en)
    return "cat-" + result


def parse_recipe(path, category):
    text = path.read_text(encoding="utf-8")
    frontmatter, body = {}, text
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) >= 3:
            try:
                frontmatter = yaml.safe_load(parts[1]) or {}
            except yaml.YAMLError:
                frontmatter = {}
            body = parts[2].strip()
    md = markdown.Markdown(extensions=["tables", "nl2br"])
    html_body = md.convert(wikilinks(body))
    slug = ascii_slug(path.stem)
    tags = frontmatter.get("tags", [])
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.strip("[]").split(",")]
    tags = [html.escape(str(t).strip()) for t in tags]
    return {
        "title":    html.escape(str(frontmatter.get("title", path.stem))),
        "category": category,
        "tags":     tags,
        "czas":     str(frontmatter.get("czas", "") or ""),
        "porcje":   str(frontmatter.get("porcje", "") or ""),
        "kcal":     str(frontmatter.get("kcal", "") or ""),
        "bialko":   str(frontmatter.get("białko", "") or ""),
        "body":     html_body,
        "filename": f"{ascii_slug(category)}-{slug}.html",
    }


def collect_recipes():
    recipes = []
    for cat in CATEGORIES:
        cat_dir = BASE_DIR / cat
        if not cat_dir.exists():
            continue
        for md_file in sorted(cat_dir.glob("*.md")):
            if md_file.name.upper().startswith("SZABLON"):
                continue
            recipes.append(parse_recipe(md_file, cat))
    return recipes


def html_head(title):
    return (
        '<!DOCTYPE html>\n<html lang="pl">\n<head>\n'
        '<meta charset="UTF-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f'<title>{title}</title>\n'
        f'{GOOGLE_FONTS}\n'
        f'<style>{CSS}</style>\n'
        '</head>'
    )


def build_index(recipes):
    tag_counts = {}
    for r in recipes:
        for t in r["tags"]:
            if t and t not in SKIP_TAGS:
                tag_counts[t] = tag_counts.get(t, 0) + 1
    top_tags = sorted(tag_counts, key=lambda t: -tag_counts[t])[:14]

    cards = []
    for r in recipes:
        cat   = r["category"]
        css   = cat_css(cat)
        emoji = CATEGORY_EMOJI.get(cat, "🍽️")
        label = CATEGORY_LABELS.get(cat, cat)
        badge_time = (f'<span class="badge-time">&#x23F1; {r["czas"]}</span>'
                      if r["czas"] else "")
        meta_parts = []
        if r["kcal"]:
            meta_parts.append(f'<span class="badge kcal">&#x1F525; {r["kcal"]}</span>')
        if r["bialko"]:
            meta_parts.append(f'<span class="badge bialko">&#x1F4AA; {r["bialko"]}</span>')
        if r["porcje"]:
            meta_parts.append(f'<span class="badge">&#x1F464; {r["porcje"]}</span>')
        meta = "".join(meta_parts)
        tags_html = "".join(
            f'<span class="tag">{t}</span>'
            for t in r["tags"] if t and t not in SKIP_TAGS
        )
        data_tags = html.escape(json.dumps(r["tags"], ensure_ascii=False))
        cards.append(
            f'<a class="card {css}" href="{r["filename"]}"'
            f' data-cat="{cat}" data-tags="{data_tags}"'
            f' data-title="{r["title"].lower()}">'
            f'<div class="card-image"><span class="emoji">{emoji}</span>{badge_time}</div>'
            f'<div class="card-body">'
            f'<div class="card-cat">{label}</div>'
            f'<h2>{r["title"]}</h2>'
            f'<div class="card-meta">{meta}</div>'
            f'<div class="card-tags">{tags_html}</div>'
            f'</div></a>'
        )

    cat_btns = ['<button class="filter-btn active" data-filter="all">Wszystkie</button>']
    for cat in CATEGORIES:
        if any(r["category"] == cat for r in recipes):
            cat_btns.append(
                f'<button class="filter-btn" data-filter="{cat}">'
                f'{CATEGORY_LABEL_EMOJI.get(cat, cat)}</button>'
            )
    tag_btns = [
        f'<button class="filter-btn" data-filter="tag:{t}">{t}</button>'
        for t in top_tags
    ]

    n = len(recipes)
    lines = [
        html_head(SITE_TITLE),
        "<body>",
        "<header>",
        f'  <h1><a href="index.html">{SITE_TITLE}</a></h1>',
        '  <input id="search" type="search" placeholder="Szukaj przepisu…" autocomplete="off">',
        "</header>",
        '<div class="container">',
        '  <section class="hero">',
        f'    <div class="eyebrow">&#x2605; MOJA BIBLIOTEKA &middot; {n} {plural_przepis(n).upper()}</div>',
        '    <h2>Co dziś <em>gotujesz</em>?</h2>',
        '    <p>Sprawdzone przepisy z mojej kuchni. Wybierz kategorię, filtruj po tagach albo wpisz coś w wyszukiwarce.</p>',
        '  </section>',
        '  <div class="filters">',
        "    " + "\n    ".join(cat_btns),
        '  </div>',
        '  <div class="filters-tags">',
        "    " + "\n    ".join(tag_btns),
        '  </div>',
        '  <div class="grid" id="grid">',
        "\n".join(cards),
        '  </div>',
        '  <div class="empty" id="empty" style="display:none">Brak przepisów pasujących do filtrów.</div>',
        '</div>',
        f'<footer>{n} {plural_przepis(n)} &middot; zbudowano <span>statycznie</span> z plików Markdown</footer>',
        f'<script>{FILTER_JS}</script>',
        "</body>",
        "</html>",
    ]
    return "\n".join(lines)


def build_recipe_page(recipe):
    cat   = recipe["category"]
    css   = cat_css(cat)
    label = CATEGORY_LABELS.get(cat, cat)
    stats = []
    if recipe["czas"]:
        czas = recipe["czas"].replace(" min", "")
        stats.append(
            f'<div class="stat"><span class="num">{czas}<small>min</small></span>'
            f'<span class="lbl">czas</span></div>'
        )
    if recipe["porcje"]:
        stats.append(
            f'<div class="stat"><span class="num">&times;{recipe["porcje"]}</span>'
            f'<span class="lbl">porcji</span></div>'
        )
    if recipe["kcal"]:
        kcal = str(recipe["kcal"]).replace("~", "")
        stats.append(
            f'<div class="stat"><span class="num">{kcal}</span>'
            f'<span class="lbl">kcal</span></div>'
        )
    if recipe["bialko"]:
        bialko = str(recipe["bialko"]).replace("~", "").replace(" g", "")
        stats.append(
            f'<div class="stat"><span class="num">{bialko}<small>g</small></span>'
            f'<span class="lbl">białka</span></div>'
        )
    meta_row = (
        '<div class="meta-row">' + "".join(stats) + '</div>'
        if stats else ""
    )
    lines = [
        html_head(f'{recipe["title"]} · {SITE_TITLE}'),
        f'<body class="{css}">',
        "<header>",
        f'  <h1><a href="index.html">{SITE_TITLE}</a></h1>',
        '  <input id="search" type="search" placeholder="Szukaj przepisu…"'
        "   onkeydown=\"if(event.key==='Enter'){window.location='index.html?q='+encodeURIComponent(this.value)}\">",
        "</header>",
        f'<section class="recipe-header {css}">',
        '  <div class="inner">',
        '    <a href="index.html" class="back">← wszystkie przepisy</a>',
        f'    <div class="eyebrow">{label}</div>',
        f'    <h1>{recipe["title"]}</h1>',
        f'    {meta_row}',
        '  </div>',
        '</section>',
        '<article class="recipe-body">',
        recipe["body"],
        '</article>',
        '<footer><a href="index.html">← Wróć do listy przepisów</a></footer>',
        "</body>",
        "</html>",
    ]
    return "\n".join(lines)


def build():
    DOCS_DIR.mkdir(exist_ok=True)
    # usun stare pliki html jesli sie da, pominac jezeli brak uprawnien
    for old in DOCS_DIR.glob("*.html"):
        try:
            old.unlink()
        except OSError:
            pass

    recipes = collect_recipes()
    if not recipes:
        print("Nie znaleziono przepisow!")
        return

    (DOCS_DIR / "index.html").write_text(build_index(recipes), encoding="utf-8")
    print(f"OK  index.html ({len(recipes)} przepisow)")

    for r in recipes:
        (DOCS_DIR / r["filename"]).write_text(build_recipe_page(r), encoding="utf-8")
        print(f"    {r['filename']}")

    print("\nGotowe! Otworz: docs/index.html")


if __name__ == "__main__":
    build()
