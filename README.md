# code-to-image-skill

LLM'lere **kod yazarak resim üretme** becerisi kazandıran bir agent skill'i. Model piksel üretmez. Görüntüyü tarif eden kodu (SVG, HTML/CSS, Canvas, matplotlib, Mermaid…) yazar, render eder, çıktıya bakar ve düzeltir.

An agent skill that teaches LLMs to **create images by writing code**: pick a format, plan the layout, write SVG/HTML/Canvas/matplotlib, render to PNG, inspect with vision, fix.

## İçerik / Contents

```
SKILL.md          # Skill talimatları (frontmatter + iş akışı)
scripts/render.py # SVG / HTML / Mermaid / Graphviz -> PNG + [LINT] (boş alan, ikon kompozisyonu, kontrast)
scripts/canvas_kit.js # Canvas sahne yardımcıları; hatalı argümanı [KIT] mesajıyla raporlar
tests/            # python -m pytest tests -q  (render + lint self-test)
```

## Kullanım / Usage

**Claude (Claude Code, claude.ai):** Bu klasörü skill olarak ekle (ör. `~/.claude/skills/code-to-image/`).

**Diğer modeller (GPT, Gemini, DeepSeek, yerel modeller):** `SKILL.md` içeriğini system prompt'a koy. Render ve kontrol adımı için modelin kod çalıştırabilmesi ve görsel girdi alabilmesi gerekir.

**Other models:** paste `SKILL.md` into the system prompt. The render–inspect loop needs code execution and vision input.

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
