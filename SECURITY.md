# Security Policy

## Supported Versions

The latest commit on the `main` branch is actively supported.

## Security Practices

- API keys (`OPENROUTER_API_KEY`) are read only from environment variables and masked in error logs.
- `scripts/critic.py` sends requests with OpenRouter `provider.data_collection: "deny"`.
- Rendered HTML/SVG inputs are executed locally in a headless browser via Playwright; avoid rendering untrusted third-party HTML/JS files without reviewing them first.

## Reporting a Vulnerability

If you discover a security issue, please open a private security advisory on GitHub or contact the maintainer directly via [GitHub](https://github.com/umutc6230).
