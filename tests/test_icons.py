"""icons.py: snippet uretimi, cache, guvenlik filtresi (ag mock'lu)."""

import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import icons  # noqa: E402

BODY = '<path fill="none" stroke="currentColor" stroke-width="2" d="M1 1h22"/>'


@pytest.fixture(autouse=True)
def tmp_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(icons, "CACHE", tmp_path / "cache")


def client(body=BODY, calls=None):
    def handler(req):
        if calls is not None:
            calls.append(str(req.url))
        if req.url.path.endswith("/search"):
            return httpx.Response(200, json={"icons": ["lucide:pencil", "lucide:pen"]})
        return httpx.Response(
            200, json={"width": 24, "height": 24, "icons": {"pencil": {"body": body}}}
        )

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_snippet_is_centred_coloured_and_scaled():
    out = icons.snippet(
        "lucide:pencil", size=240, color="#FF0000", stroke_width=2.5, client=client()
    )
    assert "translate(136 136) scale(10)" in out
    assert "currentColor" not in out and 'stroke="#FF0000"' in out
    assert 'stroke-width="2.5"' in out and "(ISC)" in out


def test_second_fetch_uses_cache():
    calls = []
    c = client(calls=calls)
    icons.fetch("lucide:pencil", c)
    icons.fetch("lucide:pencil", c)
    assert len(calls) == 1


def test_unsafe_body_is_rejected():
    with pytest.raises(icons.IconError, match="guvenli"):
        icons.fetch("lucide:pencil", client('<path onload="x()" d="M0 0"/>'))


@pytest.mark.parametrize("bad", ["pencil", "evil:pencil", "lucide:../x"])
def test_bad_names_rejected(bad):
    with pytest.raises(icons.IconError):
        icons.fetch(bad, client())


def test_search():
    assert icons.search("pencil", client=client()) == ["lucide:pencil", "lucide:pen"]


def test_cx_cy_are_the_glyph_centre():
    out = icons.snippet("lucide:pencil", size=200, cx=156, cy=356, client=client())
    assert "translate(56 256) scale(8.333)" in out
