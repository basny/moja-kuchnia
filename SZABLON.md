---
title: [Nazwa przepisu]
type: przepis
tags: [kuchnia, przepis, kategoria1, kategoria2]
czas: X min
porcje: X
kcal: ~XXX
białko: ~X g
---

# 🧾 Składniki

### Główne
- składnik 1
- składnik 2

### [Opcjonalna sekcja składników]
- składnik...

---

## 👨‍🍳 Przygotowanie

### [Krok / etap 1]
- krok...

### [Krok / etap 2]
1. krok...
2. krok...

---

## 📊 Wartości odżywcze (szacunek, 1 porcja)

| Składnik | Kcal | Białko | Tłuszcz | Węgle |
|---|---|---|---|---|
| składnik 1 | ~XXX | ~X g | ~X g | ~X g |
| **RAZEM** | **~XXX** | **~X g** | **~X g** | **~X g** |

---

## ⚖️ Wskazówki

- wskazówka 1
- wskazówka 2

---

## 🔗 Powiązane
- [[Kategoria1]]
- [[Kategoria2]]

---

## Notatki do szablonu

**Sekcje obowiązkowe:**
- Frontmatter YAML (title, type, tags, czas, porcje)
- `# 🧾 Składniki` — zawsze H1 z emoji
- `## 👨‍🍳 Przygotowanie` — zawsze H2 z emoji
- `## ⚖️ Wskazówki` — zawsze H2 z emoji ⚖️ (nie 💡)
- `## 🔗 Powiązane` — zawsze H2 z emoji

**Sekcje opcjonalne:**
- `kcal:` i `białko:` w frontmatter — przy przepisach dietetycznych
- `## 📊 Wartości odżywcze` — tabela makro, przy przepisach dietetycznych
- Dodatkowe sekcje składników (np. `## 🥣 Sos`, `## 🧈 Karmelizowana cebula`)
- `## 🔧 Składanie` — przy kanapkach/warstwowych daniach

**Zasady formatowania:**
- Każda sekcja oddzielona poziomą linią `---`
- Składniki pogrupowane w `### Główne` i opcjonalne podsekcje `###`
- Emoji w każdym nagłówku H2 i H1
- Brak redundantnego nagłówka H1 z tytułem po frontmatter (tytuł jest już w YAML)
- Plik kończy się `---`
