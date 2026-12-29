"""Read-only online/offline sync gate. Run at the worktree root after fetching."""
import argparse
import json
import os
from pathlib import Path
import subprocess

LIMIT = 100
HTML_LIMIT = 100 * 1024
HTML_EXT = {".html", ".htm", ".xhtml", ".shtml"}
# Text-based assets (SVG, glTF, OBJ, etc.) still follow the local asset rule.
NON_TEXT_EXT = set("""
png jpg jpeg jfif gif webp avif ico bmp tif tiff psd kra ase aseprite
mp3 mp4 mov avi mkv webm wav ogg flac aac m4a mid midi fbx glb blend bmax vox
dds ktx ktx2 hdr exr zip 7z rar tar gz bz2 xz tgz jar apk exe dll so dylib bin
wasm pak unitypackage woff woff2 ttf otf pdf ppt pptx xls xlsx doc docx
sqlite sqlite3 parquet npy npz pyc class
""".split())
ASSET_EXT = set("""
png jpg jpeg jfif gif svg webp avif ico bmp tif tiff psd ai eps kra ase aseprite
mp3 mp4 mov avi mkv webm wav ogg flac aac m4a mid midi
fbx glb gltf obj blend stl dae x bmax vox dds ktx ktx2 hdr exr texture prefab unity anim mat
zip 7z rar tar gz bz2 xz tgz jar apk exe dll so dylib bin wasm pak unitypackage
woff woff2 ttf otf pdf ppt pptx xls xlsx doc docx
""".split())


def git(*args):
    return subprocess.check_output(["git", "--no-optional-locks", *args])


def paths(raw):
    return {os.fsdecode(p) for p in raw.split(b"\0") if p}


def numstat(raw):
    # --no-renames gives one NUL-terminated record per path.
    rows = [r.split(b"\t", 2) for r in raw.split(b"\0") if r]
    return {os.fsdecode(p) for _, _, p in rows}, {os.fsdecode(p) for a, b, p in rows if a == b == b"-"}


def assets_by_name(names):
    return {p for p in names if Path(p).suffix.lower()[1:] in ASSET_EXT
            or {"assets", "media", "textures", "sprites", "models", "fonts", "audio"} & set(p.lower().split("/")[:-1])}


def blob_versions(raw):
    # Raw -z --no-renames records have one header and one literal path.
    fields = raw.rstrip(b"\0").split(b"\0") if raw else []
    if len(fields) % 2:
        raise ValueError("Incomplete Git raw diff record")
    for header, path in zip(fields[::2], fields[1::2]):
        old_mode, new_mode, old_id, new_id, _ = header.lstrip(b":").split()
        for mode, oid in ((old_mode, old_id), (new_mode, new_id)):
            if mode.startswith(b"100") and oid.strip(b"0"):
                yield os.fsdecode(path), oid


def html_additions(hist, span, untracked):
    flags = ["--raw", "--no-abbrev", "--find-renames", "--diff-filter=A", "-z"]
    staged = set(blob_versions(git("diff", "--cached", *flags)))
    working = untracked | {p for p, _ in staged}
    working.update(paths(git("diff", "--find-renames", "--diff-filter=A", "--name-only", "-z")))
    historical = set(blob_versions(git(*hist, *flags, span)))
    # A conflicted add/add has no stage 1 (common ancestor).
    conflict_stages = {}
    for row in git("ls-files", "-u", "-z").split(b"\0"):
        if row:
            meta, path = row.split(b"\t", 1)
            mode, oid, stage = meta.split()
            conflict_stages.setdefault(os.fsdecode(path), {})[stage] = (mode, oid)
    for path, stages in conflict_stages.items():
        if b"1" not in stages:
            working.add(path)
            staged.update((path, oid) for mode, oid in stages.values() if mode.startswith(b"100"))
    return staged | historical, working


def review_files(hist, span, pending, opaque, untracked):
    added_versions, added_working = html_additions(hist, span, untracked)
    versions = set()
    raw_flags = ["--raw", "--no-abbrev", "--no-renames", "-z"]
    for args in (["diff", *raw_flags], ["diff", "--cached", *raw_flags],
                 [*hist, *raw_flags, span]):
        versions.update(blob_versions(git(*args)))
    # An in-progress merge has up to three index versions for one path.
    for row in git("ls-files", "-u", "-z").split(b"\0"):
        if row:
            meta, path = row.split(b"\t", 1)
            mode, oid, _ = meta.split()
            if mode.startswith(b"100"):
                versions.add((os.fsdecode(path), oid))

    found = {}
    def inspect(path, size, binary, added):
        suffix = Path(path).suffix.lower()
        if binary or suffix[1:] in NON_TEXT_EXT:
            reason = "non_text"
        elif added and suffix in HTML_EXT and size > HTML_LIMIT:
            reason = "large_html"
        else:
            return
        key = path, reason
        found[key] = max(found.get(key, 0), size)

    # Inspect each changed blob once, including versions later replaced or deleted.
    # Read the prefix for classification and drain the rest in bounded chunks.
    metadata = {}
    with subprocess.Popen(["git", "cat-file", "--batch"], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as proc:
        for path, oid in sorted(versions):
            if oid not in metadata:
                proc.stdin.write(oid + b"\n")
                proc.stdin.flush()
                header = proc.stdout.readline().split()
                if len(header) != 3 or header[:2] != [oid, b"blob"]:
                    raise ValueError(f"Cannot inspect Git object {oid!r}")
                size = int(header[2])
                prefix = proc.stdout.read(min(size, 8192))
                remaining = size - len(prefix)
                while remaining:
                    chunk = proc.stdout.read(min(remaining, 1024 * 1024))
                    if not chunk:
                        raise EOFError("Incomplete Git blob")
                    remaining -= len(chunk)
                if proc.stdout.read(1) != b"\n":
                    raise ValueError("Invalid Git blob response")
                metadata[oid] = pointer_size(prefix, size), is_non_text(prefix)
            size, binary = metadata[oid]
            inspect(path, size, path in opaque or binary, (path, oid) in added_versions)
    for path in pending:
        file = Path(path)
        if file.is_symlink() or not file.is_file():
            continue
        with file.open("rb") as stream:
            prefix = stream.read(8192)
        size = pointer_size(prefix, file.stat().st_size)
        inspect(path, size, path in opaque or is_non_text(prefix), path in added_working)
    return [dict(path=p, reason=r, bytes=s) for (p, r), s in sorted(found.items())]


def is_non_text(data):
    return (data.startswith(b"version https://git-lfs.github.com/spec/v1")
            or any(c < 32 and c not in b"\t\n\r\f\b\x1b" for c in data))


def pointer_size(data, default):
    if data.startswith(b"version https://git-lfs.github.com/spec/v1"):
        for line in data.splitlines():
            if line.startswith(b"size ") and line[5:].isdigit():
                return int(line[5:])
    return default


def check(tip):
    if git("rev-parse", "--show-prefix").strip():
        raise ValueError("Run at the worktree root")
    remote = git("rev-parse", "--verify", "--end-of-options", tip + "^{commit}").decode().strip()
    span = f"HEAD...{remote}"
    ahead, behind = map(int, git("rev-list", "--left-right", "--count", span).split())
    local = paths(git("ls-files", "--others", "--exclude-standard", "-z"))
    pending = set(local)
    binary = set()
    for flags in [[], ["--cached"]]:
        changed, opaque = numstat(git("diff", *flags, "--numstat", "--no-ext-diff", "--no-textconv", "--no-renames", "-z"))
        pending.update(changed)
        binary.update(opaque)
    pending.update(paths(git("diff", "--name-only", "--diff-filter=U", "-z")))
    # History, not just tip-to-tip diff: include paths changed and later reverted.
    hist = ["log", "--format=", "--diff-merges=first-parent", "--no-renames", "-z"]
    changed = pending | paths(git(*hist, "--name-only", span))
    added, opaque = numstat(git(*hist, "--numstat", "--no-ext-diff", "--no-textconv",
                                 "--diff-filter=A", f"{remote}..HEAD"))
    candidates = pending | added
    assets = assets_by_name(candidates) | binary | opaque
    if candidates:
        attrs = subprocess.run(["git", "check-attr", "--stdin", "-z", "filter", "diff"],
                               input=b"".join(os.fsencode(p) + b"\0" for p in candidates),
                               stdout=subprocess.PIPE, check=True).stdout.split(b"\0")[:-1]
        assets.update(os.fsdecode(p) for p, a, v in zip(attrs[::3], attrs[1::3], attrs[2::3])
                      if (a, v) in {(b"filter", b"lfs"), (b"diff", b"unset")})
    _, history_binary = numstat(git(*hist, "--numstat", "--no-ext-diff", "--no-textconv", span))
    files = review_files(hist, span, pending, binary | history_binary, local)
    reasons = []
    if ahead + behind >= LIMIT or len(changed) >= LIMIT:
        reasons.append("large_batch")
    if assets:
        reasons.append("assets")
    if files:
        reasons.append("file_review")
    return dict(decision="agent_review" if reasons else "proceed", reasons=reasons,
                ahead=ahead, behind=behind, changed_paths=len(changed), assets=sorted(assets),
                review_files=files)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fetched_tip")
    result = check(parser.parse_args().fetched_tip)
    print(json.dumps(result, ensure_ascii=True))
    raise SystemExit(2 if result["reasons"] else 0)
