"""Paths, the .env loader and configs/prompts.yaml."""

from __future__ import annotations

import os
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CONFIGS = ROOT / "configs"
CACHE = ROOT / "runs" / "answer_cache.jsonl"
FRAME_SIZE = (512, 384)  # plain resize, as in Weeks 2-4
FRAME_CHOICES = (1, 2, 4)


def load_env() -> None:
    """Read ROOT/.env into the environment (never printed). Existing variables win."""
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip("'\""))


def model_settings(model: str) -> dict:
    cfg = yaml.safe_load((CONFIGS / "prompts.yaml").read_text())
    if model not in cfg:
        raise SystemExit(f"unknown model {model!r}; configs/prompts.yaml has: {', '.join(cfg)}")
    return cfg[model]


def build_prompt(settings: dict, question: str, n_frames: int) -> str:
    """Fill {lead_in} and {question} only; other braces are left alone."""
    lead_in = settings["lead_in"][n_frames]
    return settings["template"].replace("{lead_in}", lead_in).replace("{question}", question.strip())
