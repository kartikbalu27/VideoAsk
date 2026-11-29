"""Step 0 probe (2 Jev calls at most): does Jev accept two images in one call?

    python scripts/probe_jev_two_images.py <frame_a.jpg> <frame_b.jpg>

Sends both images as two state entries with one question. Prints whether the call succeeded and P(yes);
never prints the key. The experiments use one tiled image either way; this result is only noted.
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for line in (ROOT / ".env").read_text().splitlines() if (ROOT / ".env").exists() else []:
    if "=" in line and not line.strip().startswith("#"):
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip("'\""))

from typesafe_sdk import Image, Noul, TypeSafeClient  # noqa: E402

a, b = Path(sys.argv[1]), Path(sys.argv[2])
q = "Image frame_1 is earlier and image frame_2 is later. Did the person move to a different place between them?"
try:
    with TypeSafeClient() as client:
        res = client.system_one(state={"frame_1": Image(a), "frame_2": Image(b)}, questions={"q": Noul(instructions=q)},
                                model="jev-1.14.0", extra_headers={"TypeSafe-Danger-Zone-Images": "true"})
    print(f"two images in one call: ACCEPTED. P(yes) = {res.nouls['q'].noul:.3f}; input tokens = {res.usage.input_tokens}; model = {res.model}")
except Exception as e:  # noqa: BLE001
    print(f"two images in one call: REJECTED ({type(e).__name__}: {str(e)[:200]})")
