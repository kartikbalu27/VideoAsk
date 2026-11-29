"""Jev (TypeSafe) adapter: one image, one question, P(yes). Same call as Week 4."""

from __future__ import annotations

import time
from pathlib import Path

HEADERS = {"TypeSafe-Danger-Zone-Images": "true"}  # needed on every image request


def call(image: Path, prompt: str, model_id: str) -> dict:
    from typesafe_sdk import Image, Noul, TypeSafeClient

    with TypeSafeClient() as client:  # reads TYPESAFE_API_KEY from the environment
        t0 = time.perf_counter()
        res = client.system_one(state={"frame": Image(image)}, questions={"q": Noul(instructions=prompt)},
                                model=model_id, extra_headers=HEADERS)
        lat = time.perf_counter() - t0
    return {"p_yes": float(res.nouls["q"].noul), "latency_s": lat, "in_tokens": res.usage.input_tokens,
            "out_tokens": getattr(res.usage, "output_tokens", None), "model": res.model, "raw": None}
