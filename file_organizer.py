"""File Organizer / Folder Cleaner — Day 13.

Sorts the files in a folder into subfolders by type (Images, Documents,
Audio, Video, Archives, Code, Others) and can remove folders left empty
afterwards. Standard library only — no installs, no network.

Safe by default: running without --apply only shows what WOULD move
(dry run). Nothing is moved, renamed or deleted until you pass --apply.
"""

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

CATEGORIES = {
    "Images": {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".svg", ".ico", ".heic"},
    "Documents": {".pdf", ".doc", ".docx", ".txt", ".md", ".rtf", ".odt", ".xls", ".xlsx", ".csv", ".ppt", ".pptx"},
    "Audio": {".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac"},
    "Video": {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".webm"},
    "Archives": {".zip", ".tar", ".gz", ".rar", ".7z", ".bz2"},
    "Code": {".py", ".js", ".ts", ".html", ".css", ".json", ".java", ".c", ".cpp", ".sh"},
}

LOG_NAME = ".organizer-log.json"


def category_for(filename):
    """Return the category folder name for a file, or 'Others'."""
    ext = Path(filename).suffix.lower()
    for category, extensions in CATEGORIES.items():
        if ext in extensions:
            return category
    return "Others"


def _unique_destination(dest):
    """If dest already exists, add _1, _2, ... before the extension."""
    if not dest.exists():
        return dest
    stem, suffix = dest.stem, dest.suffix
    counter = 1
    while True:
        candidate = dest.with_name(f"{stem}_{counter}{suffix}")
        if not candidate.exists():
            return candidate
        counter += 1


def plan_moves(source, recursive=False):
    """List (source_path, destination_path) pairs for files to organize.

    Skips hidden files, the organizer's own log, files already sitting in
    their correct category folder, and (unless recursive) files in
    subfolders. Returns moves sorted by source path for stable output.
    """
    source = Path(source)
    if not source.is_dir():
        raise ValueError(f"not a folder: {source}")

    category_dirs = set(CATEGORIES) | {"Others"}
    files = []
    if recursive:
        for path in sorted(source.rglob("*")):
            if path.is_file() and not any(part.startswith(".") for part in path.relative_to(source).parts):
                files.append(path)
    else:
        files = sorted(p for p in source.iterdir() if p.is_file() and not p.name.startswith("."))

    moves = []
    for path in files:
        if path.name == LOG_NAME:
            continue
        category = category_for(path.name)
        # Already in the right category folder (recursive mode): skip.
        if recursive and len(path.relative_to(source).parts) > 1:
            if path.relative_to(source).parts[0] == category:
                continue
        dest = _unique_destination(source / category / path.name)
        moves.append((path, dest))
    return moves


def organize(source, apply=False, recursive=False):
    """Plan the moves and, when apply=True, perform them.

    Returns the list of (source, destination) moves. In dry-run mode the
    list is what WOULD happen; nothing on disk changes. When applying,
    a log file (.organizer-log.json) is written so the moves can be
    undone with undo().
    """
    moves = plan_moves(source, recursive=recursive)
    if not apply:
        return moves
    source = Path(source)
    for src, dest in moves:
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dest))
    log = [{"from": str(src), "to": str(dest)} for src, dest in moves]
    (source / LOG_NAME).write_text(json.dumps(log, indent=2), encoding="utf-8")
    return moves


def find_empty_dirs(source):
    """Return empty subfolders under source (deepest first), skipping hidden ones."""
    source = Path(source)
    empty = []
    for dirpath, dirnames, filenames in os.walk(source, topdown=False):
        path = Path(dirpath)
        if path == source or path.name.startswith("."):
            continue
        dirnames[:] = [d for d in dirnames if not d.startswith(".")]
        if not any(path.iterdir()):
            empty.append(path)
    return sorted(empty)


def clean_empty_dirs(source, apply=False):
    """Return empty subfolders; remove them when apply=True.

    Removal loops until nothing is left empty, so a folder that only
    contained an empty folder (e.g. empty2/nested) is removed too.
    """
    empty = find_empty_dirs(source)
    if apply:
        removed = list(empty)
        while True:
            for path in sorted(empty, key=lambda p: len(p.parts), reverse=True):
                path.rmdir()
            remaining = find_empty_dirs(source)
            if not remaining:
                break
            removed.extend(remaining)
            empty = remaining
        return removed
    return empty


def undo(source):
    """Undo the last applied organize() using its log file.

    Returns the list of (destination, restored_source) pairs moved back.
    Raises FileNotFoundError when no log exists.
    """
    source = Path(source)
    log_path = source / LOG_NAME
    if not log_path.exists():
        raise FileNotFoundError(f"no organizer log found in {source} — nothing to undo")
    entries = json.loads(log_path.read_text(encoding="utf-8"))
    restored = []
    for entry in reversed(entries):
        dest, original = Path(entry["to"]), Path(entry["from"])
        if dest.exists():
            shutil.move(str(dest), str(original))
            restored.append((dest, original))
    log_path.unlink()
    # Remove category folders left empty by the undo.
    for category in list(CATEGORIES) + ["Others"]:
        folder = source / category
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()
    return restored


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Organize a messy folder into subfolders by file type."
    )
    parser.add_argument("folder", nargs="?", default=".",
                        help="folder to organize (default: current folder)")
    parser.add_argument("--apply", action="store_true",
                        help="actually move files (without this, dry run only)")
    parser.add_argument("--recursive", action="store_true",
                        help="also organize files inside subfolders")
    parser.add_argument("--clean-empty", action="store_true",
                        help="also remove folders left empty")
    parser.add_argument("--undo", action="store_true",
                        help="undo the last applied organize in this folder")
    args = parser.parse_args(argv)

    source = Path(args.folder)
    if not source.is_dir():
        print(f"Error: not a folder: {source}", file=sys.stderr)
        return 2

    if args.undo:
        try:
            restored = undo(source)
        except FileNotFoundError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        print(f"Restored {len(restored)} file(s).")
        return 0

    moves = organize(source, apply=args.apply, recursive=args.recursive)
    if not moves:
        print("Nothing to organize — folder is already tidy.")
    else:
        for src, dest in moves:
            verb = "Moved" if args.apply else "Would move"
            print(f"{verb}: {src.name} -> {dest.parent.name}/{dest.name}")
        if not args.apply:
            print(f"\n{len(moves)} file(s) listed above. Run with --apply to move them.")

    if args.clean_empty:
        empty = clean_empty_dirs(source, apply=args.apply)
        for path in empty:
            verb = "Removed" if args.apply else "Would remove"
            print(f"{verb} empty folder: {path.name}")
        if empty and not args.apply:
            print("Run with --apply to remove them.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
