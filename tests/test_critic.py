"""critic.py: istek bicimi, yanit parse, hata siniflama, anahtar sizmamasi (ag mock'lu)."""

import json
import sys
from pathlib import Path

import httpx
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import critic  # noqa: E402

KEY = "sk-or-v1-" + "a" * 60 + "b1c2"
VERDICT = {"score": 6, "verdict": "fix", "summary": "a scene", "missing": [], "issues": []}


@pytest.fixture
def png(tmp_path):
    p = tmp_path / "x.png"
    Image.new("RGB", (2000, 1000), "#123456").save(p)
    return p


def client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def ok_response(content, finish="stop"):
    return httpx.Response(
        200,
        json={
            "choices": [{"message": {"content": content}, "finish_reason": finish}],
            "usage": {"cost": 0.00042},
        },
    )


def test_request_shape_and_parse(png):
    seen = {}

    def handler(req):
        seen["body"] = json.loads(req.content)
        seen["auth"] = req.headers["authorization"]
        return ok_response(json.dumps(VERDICT))

    out = critic.critique(png, "a lake", "line1\nline2", "scene", "m/x", client(handler), KEY)
    body = seen["body"]
    assert out["score"] == 6 and out["cost_usd"] == 0.00042 and out["model"] == "m/x"
    assert body["response_format"]["type"] == "json_schema"
    assert body["provider"]["require_parameters"] is True
    assert body["provider"]["data_collection"] == "deny"
    parts = body["messages"][1]["content"]
    assert "   2 | line2" in parts[0]["text"]
    assert parts[1]["image_url"]["url"].startswith("data:image/png;base64,")
    assert seen["auth"] == f"Bearer {KEY}"


def test_json_wrapped_in_text_is_recovered(png):
    out = critic.critique(
        png, "x", client=client(lambda r: ok_response("ok: " + json.dumps(VERDICT))), key=KEY
    )
    assert out["verdict"] == "fix"


def test_length_finish_warns(png, capsys):
    critic.critique(
        png, "x", client=client(lambda r: ok_response(json.dumps(VERDICT), "length")), key=KEY
    )
    assert "finish_reason=length" in capsys.readouterr().err


@pytest.mark.parametrize(
    "status,needle", [(401, "401"), (402, "kredi"), (429, "Hiz siniri"), (503, "Saglayici")]
)
def test_http_errors_are_classified_and_key_is_masked(png, status, needle):
    def handler(req):
        return httpx.Response(status, text=f"bad key {KEY}")

    with pytest.raises(critic.CriticError) as exc:
        critic.critique(png, "x", client=client(handler), key=KEY)
    msg = str(exc.value)
    assert needle in msg
    assert KEY not in msg and "b1c2" in msg


def test_missing_key(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    with pytest.raises(critic.CriticError, match="tanimli degil"):
        critic.api_key()


def test_quoted_env_key_is_stripped(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", f'"{KEY}"\n')
    assert critic.api_key() == KEY


def _compare_client(answers):
    """answers: winners the model returns for the AB call then the BA call."""
    it = iter(answers)

    def handler(req):
        body = json.loads(req.content)
        assert body["response_format"]["json_schema"]["name"] == "compare"
        assert len([p for p in body["messages"][1]["content"] if p["type"] == "image_url"]) == 2
        return httpx.Response(
            200,
            json={
                "choices": [
                    {"message": {"content": json.dumps({"winner": next(it), "reason": "x"})}}
                ],
                "usage": {"cost": 0.001},
            },
        )

    return client(handler)


def test_compare_consistent_winner(png):
    # AB call says A, swapped BA call says B (= the same first image) -> A wins
    out = critic.compare(png, png, "x", client=_compare_client(["A", "B"]), key=KEY)
    assert out["winner"] == "A" and out["cost_usd"] == pytest.approx(0.002)


def test_compare_position_bias_is_a_tie(png):
    # the model always picks whatever is shown first -> no real preference
    out = critic.compare(png, png, "x", client=_compare_client(["A", "A"]), key=KEY)
    assert out["winner"] == "tie"


def test_blockout_rubric_exists():
    assert "COMPOSITION only" in critic.KIND_RULES["blockout"]
    assert "blockout" not in critic.KIND_RULES["auto"].lower()
