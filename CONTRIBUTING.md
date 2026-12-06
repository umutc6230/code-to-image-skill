# Contributing to code-to-image-skill

Thank you for your interest in improving `code-to-image-skill`.

## Development Setup

```bash
pip install -r requirements.txt
playwright install chromium
```

## Guidelines

1. **No prefabricated objects:** Keep `scripts/canvas_kit.js` strictly effects-only (`haze`, `godRays`, `finish`, seeded PRNG, and guards). Drawing techniques belong in `references/` as guidance, not hidden object helpers.
2. **Branch & commit style:** Use feature/fix branches (`feature/<name>`, `fix/<name>`) and concise imperative commit messages.
3. **Code quality:** Run formatting, linting, and tests before opening a PR:
   ```bash
   ruff format --line-length 100 scripts tests eval
   ruff check scripts tests eval
   python -m pytest tests -q
   ```
4. **Tests required:** Any new `[LINT]` rule, renderer option, or critic behavior should include a corresponding test under `tests/`.
