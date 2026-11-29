"""Model adapters. Each module has call(image, prompt, model_id) -> dict with at least p_yes.

p_yes is the model's score for "yes" (0-1). It is not a calibrated probability.
Add a model by adding a module here and a section in configs/prompts.yaml.
"""

from __future__ import annotations

from importlib import import_module
from typing import Callable

MODELS = ("jev", "gemma")


def get(name: str) -> Callable[[object, str, str], dict]:
    if name not in MODELS:
        raise SystemExit(f"unknown model {name!r}; choose from: {', '.join(MODELS)}")
    return import_module(f".{name}", __name__).call
