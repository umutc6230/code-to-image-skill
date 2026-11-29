import sys
from argparse import Namespace
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))
import harness as h  # noqa: E402


def test_pass_still_gets_visual_review_and_preserves_best(tmp_path, monkeypatch):
    calls = []

    def chat(model, messages, *args):
        calls.append(messages[-1]["content"])
        return "```svg\n<svg/>\n```"

    def render(src, *args):
        Image.new("RGB", (128, 128), "orange").save(src.with_suffix(".png"))
        return True, [], ""

    verdicts = iter([(9, "pass"), (6, "fix")])

    def critique(*args, **kwargs):
        score, verdict = next(verdicts)
        return dict(
            score=score,
            verdict=verdict,
            summary="",
            missing=[],
            issues=[{"region": "middle-right"}],
        )

    monkeypatch.setattr(h, "chat", chat)
    monkeypatch.setattr(h, "render", render)
    monkeypatch.setattr(h.critic, "critique", critique)
    args = Namespace(
        model="test",
        out=tmp_path,
        critic="test",
        self_vision=True,
        rounds=2,
        reasoning_tokens=0,
        blockout=False,
        drafts=1,
    )
    result = h.run_task("clay", h.TASKS["clay"], args, "test")
    assert result["best_round"] == 1
    assert sum(part["type"] == "image_url" for part in calls[1]) == 3
    assert Image.open(tmp_path / "clay_r1.32.png").size == (32, 32)
    assert Image.open(tmp_path / "clay_r1.detail.png").size == (64, 64)
