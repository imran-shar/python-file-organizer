# File Organizer / Folder Cleaner — Day 13

Sort a messy folder into subfolders by file type — Images, Documents,
Audio, Video, Archives, Code, Others — and remove folders left empty.
Standard library only, no installs, no network.

**Safe by default:** running it without `--apply` is a dry run — it only
shows what *would* move. Nothing moves until you pass `--apply`, and
every applied run writes a log so `--undo` can put files back.

## How to run

```bash
# Dry run: see what would move (nothing changes)
python file_organizer.py ~/Downloads

# Actually organize the folder
python file_organizer.py ~/Downloads --apply

# Also organize files inside subfolders, and clean empty folders
python file_organizer.py ~/Downloads --apply --recursive --clean-empty

# Undo the last applied organize in that folder
python file_organizer.py ~/Downloads --undo
```

Before:

```
Downloads/
  photo.jpg  report.pdf  song.mp3  backup.zip  notes.txt
```

After `--apply`:

```
Downloads/
  Images/photo.jpg  Documents/report.pdf  Documents/notes.txt
  Audio/song.mp3  Archives/backup.zip
```

Name clashes are handled: if `Images/photo.jpg` already exists, the
new file becomes `Images/photo_1.jpg` instead of overwriting anything.
Hidden files are never moved.

## Run the tests

```bash
python -m unittest test_file_organizer -v
```

Tests use throwaway temp folders only — stdlib only, no network.

## What you learn

- Sorting files with `os` / `pathlib` and moving them with `shutil`
- Safe-by-default CLIs: dry run first, `--apply` to commit
- Handling name collisions instead of overwriting
- Finding and removing empty folders with `os.walk`
- Writing a small undo log (JSON) so an action can be reversed
