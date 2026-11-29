"""Gemma (Google AI Studio) adapter: one image, the JSON prompt, turned into P(yes).

P(yes) = confidence if "triggered" is true, else 1 - confidence. An answer that isn't valid JSON gives
p_yes = None ("invalid"); it is cached like any other answer, since temperature 0 would repeat it.
"""

from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path


def parse(text: str) -> float | None:
    match = re.search(r"\{.*\}", text or "", re.DOTALL)
    try:
        data = json.loads(match.group(0)) if match else {}
        triggered = data["triggered"]
        if not isinstance(triggered, bool):
            raise ValueError
        conf = float(data["confidence"])
        if not 0.0 <= conf <= 1.0:
            raise ValueError
    except (KeyError, ValueError, TypeError, json.JSONDecodeError):
        return None
    return conf if triggered else 1.0 - conf


def call(image: Path, prompt: str, model_id: str) -> dict:
    from google import genai
    from google.genai import types

    # A 60 s timeout turns a hung call into an error, which is retried on the next run.
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"], http_options=types.HttpOptions(timeout=60_000))
    t0 = time.perf_counter()
    res = client.models.generate_content(
        model=model_id,
        contents=[types.Part.from_bytes(data=Path(image).read_bytes(), mime_type="image/jpeg"), prompt],
        config=types.GenerateContentConfig(temperature=0),
    )
    lat = time.perf_counter() - t0
    text = res.text or ""
    usage = res.usage_metadata
    return {"p_yes": parse(text), "latency_s": lat, "in_tokens": getattr(usage, "prompt_token_count", None),
            "out_tokens": getattr(usage, "candidates_token_count", None), "model": model_id, "raw": text}
