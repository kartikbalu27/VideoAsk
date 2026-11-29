"""Answer cache: one JSON line per answer, keyed by model id + image hash + full prompt.

Re-running anything already asked costs nothing. Failed calls are not cached, so a re-run retries them.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


def key(model_id: str, image: Path, prompt: str) -> str:
    img = hashlib.sha256(Path(image).read_bytes()).hexdigest()
    return hashlib.sha256(f"{model_id}|{img}|{prompt}".encode()).hexdigest()


class Cache:
    def __init__(self, path: Path):
        self.path = path
        self.rows: dict[str, dict] = {}
        if path.exists():
            for line in path.read_text().splitlines():
                if line.strip():
                    row = json.loads(line)
                    self.rows[row["key"]] = row["answer"]

    def get(self, k: str) -> dict | None:
        return self.rows.get(k)

    def put(self, k: str, answer: dict) -> None:
        self.rows[k] = answer
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a") as f:
            f.write(json.dumps({"key": k, "answer": answer}) + "\n")
