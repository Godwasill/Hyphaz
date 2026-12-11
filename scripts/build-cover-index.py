"""Write the Hyphaz cover index into an existing directory containing the site."""
import argparse
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import urlsplit
import sys

COVER = re.compile(r"([a-z0-9][a-z0-9_-]{0,99})\.mp4", re.ASCII)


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
            print(f"Warning: ignored unsupported cover filename {file.name}", file=sys.stderr)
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
    for slug, entry in entries.items():
        meta = site / "assets/covers" / (slug + ".json")
        if not meta.is_file() or meta.is_symlink():
            continue
        try:
            if meta.stat().st_size > 32768:
                raise ValueError("metadata too large")
            data = json.loads(meta.read_text(encoding="utf-8-sig"))
            if not isinstance(data, dict) or data.get("id", slug) != slug:
                raise ValueError("id must match filename")
            clean = {}
            for key, limit in (("title", 80), ("description", 240), ("about", 4000), ("status", 50)):
                value = data.get(key)
                if isinstance(value, str) and value.strip():
                    clean[key] = value.strip()[:limit]
            if isinstance(data.get("categories"), list):
                clean["categories"] = [x for x in ("art", "utility") if x in data["categories"]]
            url = data.get("demo", data.get("url"))
            if isinstance(url, str) and len(url) <= 2048 and not any(c.isspace() or ord(c) < 32 for c in url):
                parsed = urlsplit(url)
                if parsed.scheme == "https" and parsed.hostname and not parsed.username and not parsed.password and "\\" not in url:
                    clean["demo"] = url
                    clean["embed"] = data.get("embed") is True
            if data.get("desktopOnly") is True:
                clean["desktopOnly"] = True
            entry["meta"] = clean
        except (OSError, ValueError, TypeError) as exc:
            print(f"Warning: {meta.name}: {exc}", file=sys.stderr)
    if not entries:
        print("Warning: no supported MP4 files in assets/covers/", file=sys.stderr)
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
