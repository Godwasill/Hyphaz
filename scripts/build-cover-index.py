"""Write the Hyphaz cover index into an existing directory containing the site."""
import argparse
import json
import re
import subprocess
from pathlib import Path

COVER = re.compile(r"([a-z0-9][a-z0-9_-]{0,99})\.mp4")


def added_at(repo, relative):
    """Use the latest addition (not a later re-encode) for feed ordering."""
    git = subprocess.run(
        ["git", "log", "-1", "--diff-filter=A", "--format=%ct", "--", relative],
        cwd=repo, capture_output=True, text=True, check=False,
    )
    value = git.stdout.strip()
    return int(value) if git.returncode == 0 and value.isdecimal() else 0


def build(site, repo):
    entries = {}
    for file in sorted((site / "assets/covers").glob("*.mp4")):
        if not file.is_file() or file.is_symlink() or not file.stat().st_size:
            continue
        match = COVER.fullmatch(file.name)
        if not match:
            continue
        stem = match[1]
        suffix = next((s for s in ("-wide", "-tall") if stem.endswith(s)), "")
        slug = stem[:-len(suffix)] if suffix else stem
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,89}", slug):
            continue
        entry = entries.setdefault(slug, {"id": slug, "addedAt": 0})
        path = file.relative_to(site).as_posix()
        entry[suffix[1:] if suffix else "single"] = path
        stamp = added_at(repo, path)
        if stamp and (not entry["addedAt"] or stamp < entry["addedAt"]):
            entry["addedAt"] = stamp
    projects = sorted(entries.values(), key=lambda entry: (-entry["addedAt"], entry["id"]))
    (site / "cover-index.json").write_text(
        json.dumps({"version": 1, "projects": projects}, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return len(projects)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, default=Path("."))
    parser.add_argument("--repo", type=Path, default=Path("."))
    args = parser.parse_args()
    print(f"Indexed {build(args.site, args.repo)} Hyphaz covers")
