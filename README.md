# code-to-image-skill

LLM'lere **kod yazarak resim üretme** becerisi kazandıran bir agent skill'i. Model piksel üretmez. Görüntüyü tarif eden kodu (SVG, HTML/CSS, Canvas, matplotlib, Mermaid…) yazar, render eder, çıktıya bakar ve düzeltir.

An agent skill that teaches LLMs to **create images by writing code**: pick a format, plan the layout, write SVG/HTML/Canvas/matplotlib, render to PNG, inspect with vision, fix.

## İçerik / Contents

```
SKILL.md              # Skill talimatlari (frontmatter + is akisi)
scripts/render.py     # SVG / HTML / Mermaid / Graphviz -> PNG + [LINT] (bos alan, delik, ikon kompozisyonu, kontrast)
scripts/canvas_kit.js # Canvas sahne kiti: hazir paletler (kit.preset), dag/col/kulube/gunes...; hatali arguman -> [KIT] + satir no
scripts/critic.py     # OpenRouter vision elestirmeni: PNG -> {score, issues[line, fix]} (kod yazan model vision'siz olabilir)
scripts/icons.py      # Lucide / Tabler / Phosphor ikonlari (Iconify API, cache) -> gomulu <g> parcasi
references/           # sahne, ikon, palet, diyagram, grafik, infografik kurallari
eval/harness.py       # herhangi bir OpenRouter modeliyle skill'i olc (lint + elestirmen dongusu)
tests/                # python -m pytest tests -q
```

## Kullanım / Usage

**Claude (Claude Code, claude.ai):** Bu klasörü skill olarak ekle (ör. `~/.claude/skills/code-to-image/`).

**Diğer modeller (GPT, Gemini, DeepSeek, yerel modeller):** `SKILL.md` içeriğini system prompt'a koy. Render için kod çalıştırma gerekir; model görsel göremiyorsa `scripts/critic.py` (OpenRouter vision, `OPENROUTER_API_KEY`) görsel değerlendirmeyi metin olarak verir.

**Other models:** paste `SKILL.md` into the system prompt. The render loop needs code execution; text-only models get visual feedback from `scripts/critic.py` (OpenRouter vision).

### Render

```bash
pip install cairosvg playwright && playwright install chromium
python scripts/render.py logo.svg          # -> logo.png
python scripts/render.py mockup.html --width 1440 --height 900 --no-full-page
```

Mermaid için `mmdc` (`npm i -g @mermaid-js/mermaid-cli`), Graphviz için `dot` gerekir.

## Sınırlar / Limits

Diyagram, ikon, UI, grafik ve tipografide güçlüdür. Fotogerçekçilik, yüzler ve karmaşık dokularda zayıftır.

## Lisans / License

MIT

---

**Ürün sahibi / Product Owner:** Umut Çelik  
[X (Twitter)](https://x.com/umutc6230) | [GitHub](https://github.com/umutc6230)
