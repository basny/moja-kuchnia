# 🚀 Jak wystawić przepisy na GitHub Pages

## Krok 1 — Utwórz repozytorium na GitHub

1. Wejdź na [github.com/new](https://github.com/new)
2. Nazwa np. `moja-kuchnia` (może być publiczne lub prywatne)
3. **Nie** inicjalizuj z README — zostaw puste

## Krok 2 — Wgraj folder `kuchnia/` na GitHub

W terminalu (w folderze kuchnia/):

```bash
git init
git add .
git commit -m "Pierwsza wersja przepisów"
git branch -M main
git remote add origin https://github.com/TWOJA-NAZWA/moja-kuchnia.git
git push -u origin main
```

> Zastąp `TWOJA-NAZWA` swoim loginem GitHub.

## Krok 3 — Włącz GitHub Pages

1. Wejdź w repozytorium → **Settings** → **Pages**
2. Source: **Deploy from a branch**
3. Branch: `gh-pages` / folder: `/ (root)`
4. Kliknij **Save**

## Krok 4 — Poczekaj na build

Po pushu GitHub Actions automatycznie uruchomi `build.py` i opublikuje stronę.
Status możesz śledzić w zakładce **Actions** repozytorium.

Strona będzie dostępna pod adresem:
```
https://TWOJA-NAZWA.github.io/moja-kuchnia/
```

---

## Dodawanie nowego przepisu

1. Stwórz plik `.md` w odpowiednim folderze (`dania/`, `kanapki/`, itp.) wg szablonu `SZABLON.md`
2. Wgraj zmiany do GitHub:
   ```bash
   git add .
   git commit -m "Nowy przepis: Nazwa"
   git push
   ```
3. GitHub Actions automatycznie przebuduje stronę (~1 min)

## Lokalny podgląd (bez GitHub)

```bash
python build.py
# a następnie otwórz: docs/index.html
```

---

## Struktura plików

```
kuchnia/
├── build.py                  ← generator strony
├── SZABLON.md                ← wzorzec przepisu
├── INSTRUKCJA-GITHUB.md      ← ten plik
├── .github/
│   └── workflows/
│       └── build.yml         ← automatyczny build
├── dania/
│   └── *.md
├── drinki/
│   └── *.md
├── kanapki/
│   └── *.md
├── sosy/
├── słodkie/
│   └── *.md
└── docs/                     ← wygenerowana strona (auto)
    ├── index.html
    └── *.html
```
