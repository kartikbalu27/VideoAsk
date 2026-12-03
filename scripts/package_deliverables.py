"""Build the Week 5 deliverables folder (and a .zip of it) from the committed repo.

    python scripts/package_deliverables.py --part 1 "<dest folder>"     # Part 1 only, sent now
    python scripts/package_deliverables.py --part all "<dest folder>"   # both parts, sent at the end

The folder holds:
  Week 5 Summary.md          docs/SUMMARY.md (for --part 1, only the Part 1 half)
  List of Gaps (Week 5).md   docs/GAPS.md
  Results/                   reports/ (part1.md and part2.md, the Part 2 gate, failure strips, CSVs)
  Demos/<name>/              the tool's output on one clip (rebuilt from the cache, no model calls) + clip.mp4
  video-ask-repo.zip         `git archive HEAD`: committed files only, so .env, .venv/, out/ and the clips are left out

It refuses to run with uncommitted changes (the repo zip must match what the documents describe), and checks that
no file contains a local folder path (which would include the user's name) or a .env file.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from video_ask.ask import run  # noqa: E402
from video_ask.labels import DATA, questions  # noqa: E402

# (folder name, clip, question, model): a plain fall, the small distant worker with no vest, and Gemma on exit.
DEMOS = [("demo_fall_jev", "d4_fall_forward", "fall", "jev"),
         ("demo_vest_jev", "m3_distant_no_vest", "vest", "jev"),
         ("demo_exit_gemma", "x2_pallet_removed", "exit", "gemma")]
GAPS_NAME = "List of Gaps (Week 5).md"


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def summary(part: str) -> str:
    text = (ROOT / "docs" / "SUMMARY.md").read_text()
    if part == "1":
        text = text.split("\n## Part 2", 1)[0].rstrip() + "\n"
        text = text.replace("# Week 5: what worked and what didn't", "# Week 5, Part 1: what worked and what didn't", 1)
    # Links inside the repo -> files in this folder.
    text = text.replace("[`reports/part1.md`](../reports/part1.md)", "[the results report](Results/part1.md)")
    text = text.replace("[`reports/part2.md`](../reports/part2.md)", "[the Part 2 results](Results/part2.md)")
    text = text.replace("[`GAPS.md`](GAPS.md)", f"[the list of gaps](<{GAPS_NAME}>)")
    if "](../" in text or "](GAPS.md)" in text:
        raise SystemExit("docs/SUMMARY.md has a repo link the package doesn't rewrite; add it to summary()")
    return text


def demo(dest: Path, clip: str, q: str, model: str) -> None:
    run(DATA / clip / "clip.mp4", questions()[q]["text"], dest, model=model, max_requests=0, quiet=True)
    shutil.copy2(DATA / clip / "clip.mp4", dest / "clip.mp4")
    (dest / "command.txt").write_text(
        f'video-ask --video clip.mp4 --question "{questions()[q]["text"]}" --model {model}\n')


def check(dest: Path) -> list[str]:
    home = str(Path.home())
    bad = []
    for p in dest.rglob("*"):
        if p.suffix in {".md", ".json", ".csv", ".txt"} and home in p.read_text(errors="ignore"):
            bad.append(f"local path in {p.relative_to(dest)}")
    with zipfile.ZipFile(dest / "video-ask-repo.zip") as z:
        for name in z.namelist():
            if Path(name).name == ".env":
                bad.append(f".env in the repo zip: {name}")
            elif not name.endswith((".jpg", ".png", ".pt", "/")) and home.encode() in z.read(name):
                bad.append(f"local path in the repo zip: {name}")
    return bad


def main() -> int:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--part", choices=("1", "all"), required=True)
    a.add_argument("dest", type=Path)
    a.add_argument("--trial", action="store_true", help="allow uncommitted changes (for testing the script only)")
    args = a.parse_args()
    dest = args.dest.expanduser().resolve()
    if git("status", "--porcelain").strip() and not args.trial:
        print("Uncommitted changes: commit first, so the repo zip matches the documents.")
        return 1
    if dest.exists():
        print(f"{dest} already exists; remove it or pick another name.")
        return 1
    dest.mkdir(parents=True)
    (dest / "Week 5 Summary.md").write_text(summary(args.part))
    shutil.copy2(ROOT / "docs" / "GAPS.md", dest / GAPS_NAME)
    shutil.copytree(ROOT / "reports", dest / "Results")
    for name, clip, q, model in DEMOS:
        demo(dest / "Demos" / name, clip, q, model)
    subprocess.run(["git", "archive", "--prefix=video-ask/", "-o", str(dest / "video-ask-repo.zip"), "HEAD"],
                   cwd=ROOT, check=True)
    bad = check(dest)
    if bad:
        print("NOT PACKAGED:\n  " + "\n  ".join(bad))
        return 1
    archive = shutil.make_archive(str(dest), "zip", dest.parent, dest.name)
    commit = git("rev-parse", "--short", "HEAD").strip()
    print(f"Packaged commit {commit} -> {dest}\nand {archive}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
