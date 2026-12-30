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
from urllib.parse import quote, urlparse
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
CATEGORIES = ["dania", "drinki", "kanapki", "sosy", "słodkie"]
SITE_TITLE = "Moja kuchnia"
SKIP_TAGS  = {"kuchnia", "przepis"}

CATEGORY_LABELS = {
    "dania":   "Dania",
    "drinki":  "Drinki",
    "kanapki": "Kanapki",
    "sosy":    "Sosy i dipy",
    "słodkie": "Słodkie",
}
# Wczytaj CSS z pliku zewnętrznego (docs_style.css obok build.py)
_css_path = BASE_DIR / "docs_style.css"
CSS = _css_path.read_text(encoding="utf-8") if _css_path.exists() else ""

GOOGLE_FONTS = (
    '<link rel="preconnect" href="https://fonts.googleapis.com">'
    '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
    '<link href="https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,100..900'
    '&family=Literata:ital,opsz,wght@0,7..72,400..700;1,7..72,400..700&display=swap" rel="stylesheet">'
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
    grid.querySelectorAll('.row').forEach(function(card){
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
  document.querySelectorAll('.filters button').forEach(function(btn){
    btn.addEventListener('click',function(){
      var f=btn.dataset.filter;
      if(f==='all'){activeFilters=new Set(['all']);}
      else{
        activeFilters.delete('all');
        if(activeFilters.has(f))activeFilters.delete(f);
        else activeFilters.add(f);
        if(activeFilters.size===0)activeFilters.add('all');
      }
      document.querySelectorAll('.filters button').forEach(function(b){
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
    sections = split_sections(body)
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
        "zrodlo":   str(frontmatter.get("zrodlo", "") or frontmatter.get("źródło", "") or ""),
        "sections": sections,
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


def md_to_html(text):
    # Obsidian pozwala na liste zaraz pod akapitem; Python-Markdown wymaga pustej linii
    text = re.sub(r"(?m)^((?![ \t]*(?:[-*+]|\d+\.)[ \t]).*\S.*)\n(?=[ \t]*(?:[-*+]|\d+\.)[ \t])", r"\1\n\n", text)
    text = re.sub(r"~~(.+?)~~", r"<del>\1</del>", text)
    out = markdown.Markdown(extensions=["tables", "nl2br"]).convert(wikilinks(text))
    out = EMOJI_RE.sub("", out)
    # liczba i jednostka w jednej linii ("200 g", "45 min", "190 °C")
    out = re.sub(r"(\d) (?=(?:g|kg|dag|ml|l|min|h|cm|mm|kcal|szt\.?|°C)\b|°C)", "\\1&nbsp;", out)
    # "**Pieczenie:** ..." na poczatku kroku -> wyrozniony wstep
    out = re.sub(r"<li><strong>([^<]{1,40}:)</strong>", r'<li><strong class="lead">\1</strong>', out)
    return out


EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D]+ ?")


def clean_heading(text):
    """Usuwa emoji i ozdobniki z poczatku naglowka ('🧾 Składniki' -> 'Składniki')."""
    return re.sub(r"^[^\w(]+", "", text).strip()


def split_sections(body):
    """Dzieli przepis na sekcje rozdzielone '---'. Kazda: tytul, rodzaj, html."""
    sections = []
    for chunk in re.split(r"(?m)^\s*---\s*$", body):
        chunk = chunk.strip()
        if not chunk:
            continue
        title, rest = "", chunk
        m = re.search(r"^#{1,2}\s+(.+)$", chunk, re.M)
        if m and m.start() > 0:
            # tekst przed pierwszym naglowkiem (np. wstep nad skladnikami) -> osobna sekcja
            intro = chunk[:m.start()].strip()
            sections.append({"title": "", "kind": "other", "html": md_to_html(intro), "raw": intro})
            chunk = chunk[m.start():]
            m = re.match(r"^#{1,2}\s+(.+)$", chunk, re.M)
        if m and m.start() == 0:
            title = clean_heading(m.group(1))
            rest = chunk[m.end():].strip()
        low = title.lower()
        if low.startswith("składniki"):
            kind = "ingredients"
        elif low.startswith("powiązane"):
            kind = "related"
        else:
            kind = "method" if low.startswith("przygotowanie") else "other"
        sections.append({"title": html.escape(title), "kind": kind, "html": md_to_html(rest), "raw": rest})
    return sections


def html_head(title):
    return (
        '<!DOCTYPE html>\n<html lang="pl">\n<head>\n'
        '<meta charset="UTF-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '<meta name="theme-color" content="#1b3fb4">\n'
        f'<title>{title}</title>\n'
        f'{GOOGLE_FONTS}\n'
        f'<style>{CSS}</style>\n'
        '</head>'
    )


def topbar(on_index):
    if on_index:
        search = '<input id="search" type="search" placeholder="Szukaj…" autocomplete="off" aria-label="Szukaj przepisu">'
    else:
        search = ('<input type="search" placeholder="Szukaj…" aria-label="Szukaj przepisu"'
                  " onkeydown=\"if(event.key==='Enter'){window.location='index.html?q='+encodeURIComponent(this.value)}\">")
    return (f'<nav class="topbar"><a class="home" href="index.html">Moja<span>·</span>kuchnia</a>{search}</nav>')


MONTHS = ["styczeń", "luty", "marzec", "kwiecień", "maj", "czerwiec", "lipiec",
          "sierpień", "wrzesień", "październik", "listopad", "grudzień"]


def build_index(recipes):
    import datetime
    tag_counts = {}
    for r in recipes:
        for t in r["tags"]:
            if t and t not in SKIP_TAGS:
                tag_counts[t] = tag_counts.get(t, 0) + 1
    top_tags = sorted(tag_counts, key=lambda t: -tag_counts[t])[:14]

    rows = []
    for i, r in enumerate(recipes, 1):
        cat = r["category"]
        meta = [f'<b>{CATEGORY_LABELS.get(cat, cat)}</b>']
        if r["porcje"]:
            meta.append(f'{r["porcje"]} porc.' if is_short(r["porcje"]) else r["porcje"])
        if r["kcal"]:
            meta.append(f'{r["kcal"]} kcal')
        if r["bialko"]:
            meta.append(f'{r["bialko"]} białka')
        data_tags = html.escape(json.dumps(r["tags"], ensure_ascii=False))
        rows.append(
            f'<li><a class="row" href="{r["filename"]}" data-cat="{cat}" data-tags="{data_tags}"'
            f' data-title="{r["title"].lower()}">'
            f'<span class="no">{i:02d}</span>'
            f'<h2>{r["title"]}</h2>'
            f'<span class="time">{r["czas"]}</span>'
            f'<span class="row-meta">{" · ".join(meta)}</span>'
            f'</a></li>'
        )

    cat_btns = ['<button class="active" data-filter="all">Wszystko</button>']
    for cat in CATEGORIES:
        if any(r["category"] == cat for r in recipes):
            cat_btns.append(f'<button data-filter="{cat}">{CATEGORY_LABELS.get(cat, cat)}</button>')
    tag_btns = [f'<button data-filter="tag:{t}">{t}</button>' for t in top_tags]

    n = len(recipes)
    today = datetime.date.today()
    lines = [
        html_head(SITE_TITLE),
        "<body>",
        topbar(True),
        '<header class="masthead">',
        f'  <div class="issue label"><span>Zeszyt domowy</span><span>{MONTHS[today.month-1]} {today.year}</span>'
        f'<span>{n} {plural_przepis(n)}</span></div>',
        '  <h1>Moja<br><em>kuchnia</em></h1>',
        '  <p class="lede">Przepisy sprawdzone przy własnej kuchence. Bez historii o babci przed listą składników.</p>',
        '</header>',
        '<div class="pattern" aria-hidden="true"></div>',
        '<div class="filters"><span class="label">Dział</span>' + "".join(cat_btns) + '</div>',
        '<div class="filters tags"><span class="label">Tagi</span>' + "".join(tag_btns) + '</div>',
        '<ol class="index" id="grid">',
        "\n".join(rows),
        '</ol>',
        '<div class="empty" id="empty" style="display:none">Nic tu nie pasuje. Spróbuj innego tagu.</div>',
        f'<footer><span>{n} {plural_przepis(n)}</span><span>Spis treści</span></footer>',
        f'<script>{FILTER_JS}</script>',
        "</body>",
        "</html>",
    ]
    return "\n".join(lines)


RECIPE_JS = """
(function(){
  var key='mk:'+location.pathname;
  var st={};try{st=JSON.parse(localStorage.getItem(key)||'{}');}catch(e){}
  function save(){try{localStorage.setItem(key,JSON.stringify(st));}catch(e){}}
  var ings=[].slice.call(document.querySelectorAll('.ingredients li'));
  ings.forEach(function(li,i){
    if((st.i||[]).indexOf(i)>=0)li.classList.add('done');
    li.addEventListener('click',function(){
      li.classList.toggle('done');
      st.i=ings.map(function(x,j){return x.classList.contains('done')?j:-1;}).filter(function(j){return j>=0;});save();
    });
  });
  var steps=[].slice.call(document.querySelectorAll('.method ol li'));
  function mark(c){steps.forEach(function(li,j){li.classList.toggle('current',j===c);li.classList.toggle('past',c>=0&&j<c);});}
  if(typeof st.s==='number')mark(st.s);
  steps.forEach(function(li,i){li.addEventListener('click',function(){st.s=(st.s===i)?-1:i;mark(st.s);save();});});
  var reset=document.getElementById('reset');
  if(reset)reset.addEventListener('click',function(){st={};save();ings.forEach(function(l){l.classList.remove('done');});mark(-1);});
  var wl=document.getElementById('wake'),lock=null;
  if(wl){
    if(!('wakeLock' in navigator)){wl.hidden=true;}
    wl.addEventListener('click',function(){
      if(lock){lock.release();lock=null;wl.setAttribute('aria-pressed','false');return;}
      navigator.wakeLock.request('screen').then(function(l){lock=l;wl.setAttribute('aria-pressed','true');
        l.addEventListener('release',function(){if(lock===l){lock=null;wl.setAttribute('aria-pressed','false');}});}).catch(function(){});
    });
  }
})();
"""


def section_html(sec, cls):
    title = f'<h2 class="section-title">{sec["title"]}</h2>' if sec["title"] else ""
    return f'<section class="section {cls}">{title}{sec["html"]}</section>'


def link_has_target(target, recipes):
    """Czy wyszukiwarka na stronie glownej cos znajdzie (ta sama logika co FILTER_JS)."""
    q = target.strip().lower()
    if len(q) > 4:
        q = q[:-1]
    return any(q in html.unescape(r["title"]).lower() or any(q in html.unescape(t).lower() for t in r["tags"])
               for r in recipes)


def related_html(sec, recipes):
    links = re.findall(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]", sec["raw"])
    if not links:
        return section_html(sec, "related-sec")
    # linki do notatek z Obsidiana, ktorych nie ma na stronie, dawaly pusta liste
    links = [(t, l) for t, l in links if link_has_target(t, recipes)]
    if not links:
        return ""
    items = "".join(
        f'<a href="index.html?q={quote(target.strip())}">{html.escape(label or target)}</a>'
        for target, label in links
    )
    return f'<section class="section"><h2 class="section-title">{sec["title"]}</h2><div class="related">{items}</div></section>'


def is_short(value):
    """Krotka wartosc (np. '40 min', '6', '10-12') miesci sie w duzej cyfrze."""
    return len(value) <= 7


def stat_html(value, label, unit=""):
    """Kafelek w naglowku przepisu. Dlugie opisy ('25 min + noc...') ida mniejszym krojem."""
    value = str(value).strip()
    if unit and re.fullmatch(rf"~?[\d,.–-]+\s*{unit}", value):
        num = f'{html.escape(value[:-len(unit)].strip())}<small>{unit}</small>'
    elif is_short(value):
        num = html.escape(value)
    else:
        return f'<div class="stat stat-long"><span class="num">{html.escape(value)}</span><span class="lbl">{label}</span></div>'
    return f'<div class="stat"><span class="num">{num}</span><span class="lbl">{label}</span></div>'


def build_recipe_page(recipe, recipes=()):
    cat   = recipe["category"]
    label = CATEGORY_LABELS.get(cat, cat)
    stats = []
    if recipe["czas"]:
        stats.append(stat_html(recipe["czas"], "czas", unit="min"))
    if recipe["porcje"]:
        stats.append(stat_html(recipe["porcje"], "porcje"))
    if recipe["kcal"]:
        stats.append(stat_html("~" + str(recipe["kcal"]).replace("~", ""), "kcal"))
    if recipe["bialko"]:
        stats.append(stat_html("~" + str(recipe["bialko"]).replace("~", ""), "białka", unit="g"))
    stats_html = f'<div class="stats">{"".join(stats)}</div>' if stats else ""

    aside, main, tail, intro, sub_method = [], [], [], [], []
    seen_method = False
    for sec in recipe["sections"]:
        if sec["kind"] == "other" and not sec["title"] and not aside and not main:
            intro.append(sec["html"])
        elif sec["kind"] == "ingredients":
            aside.append(section_html(sec, ""))
        elif sec["kind"] == "related":
            tail.append(related_html(sec, recipes))
        elif (sec["kind"] == "other" and sec["title"] and not seen_method
              and re.match(r"\s*[-*+]\s", sec["raw"])):
            # podprzepis (np. "Karmelizowana cebula"): lista -> skladniki, "**Przygotowanie:**" -> kroki
            parts = re.split(r"(?m)^\*\*Przygotowanie:?\*\*:?[ \t]*$", sec["raw"], maxsplit=1)
            aside.append(f'<section class="section sub"><h3>{sec["title"]}</h3>{md_to_html(parts[0])}</section>')
            if len(parts) > 1 and parts[1].strip():
                sub_method.append(f'<h3>{sec["title"]}</h3>{md_to_html(parts[1])}')
        else:
            if sec["kind"] == "method":
                seen_method = True
                if sub_method:
                    sec = dict(sec, html="".join(sub_method) + sec["html"])
                    sub_method = []
            main.append(section_html(sec, ""))
    if sub_method:
        main.insert(0, f'<section class="section"><h2 class="section-title">Przygotowanie</h2>{"".join(sub_method)}</section>')
    lines = [
        html_head(f'{recipe["title"]} · {SITE_TITLE}'),
        "<body>",
        topbar(False),
        '<header class="recipe-head">',
        '  <a href="index.html" class="back">← Spis treści</a>',
        f'  <div class="eyebrow label">{label}</div>',
        f'  <h1>{recipe["title"]}</h1>',
        f'  {stats_html}',
        f'  <div class="intro">{"".join(intro)}</div>' if intro else "",
        (f'  <a class="source label" href="{html.escape(recipe["zrodlo"])}" rel="noopener">Źródło: '
         f'{html.escape(urlparse(recipe["zrodlo"]).netloc.removeprefix("www."))} ↗</a>') if recipe["zrodlo"].startswith("http") else "",
        '  <div class="tools">'
        '<button class="tool-btn" id="wake" aria-pressed="false">Ekran nie gaśnie</button>'
        '<button class="tool-btn" id="reset">Wyczyść odhaczone</button></div>',
        '</header>',
        '<main class="recipe">',
        f'<aside class="ingredients">{"".join(aside)}</aside>' if aside else "",
        f'<div class="method">{"".join(main + tail)}</div>',
        '</main>',
        f'<footer><a href="index.html">← Spis treści</a><span>{label}</span></footer>',
        f'<script>{RECIPE_JS}</script>',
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
        (DOCS_DIR / r["filename"]).write_text(build_recipe_page(r, recipes), encoding="utf-8")
        print(f"    {r['filename']}")

    print("\nGotowe! Otworz: docs/index.html")


if __name__ == "__main__":
    build()
