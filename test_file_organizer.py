"""Tests for the Day 13 File Organizer — stdlib only, no network.

Every test builds its own throwaway folder with tempfile, so nothing
touches the real filesystem outside the test sandbox.
"""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from file_organizer import (
    CATEGORIES,
    category_for,
    clean_empty_dirs,
    find_empty_dirs,
    organize,
    plan_moves,
    undo,
)


def make_files(folder, names):
    folder = Path(folder)
    for name in names:
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x", encoding="utf-8")
    return folder


class TestCategoryFor(unittest.TestCase):
    def test_common_types(self):
        self.assertEqual(category_for("photo.JPG"), "Images")
        self.assertEqual(category_for("report.pdf"), "Documents")
        self.assertEqual(category_for("song.mp3"), "Audio")
        self.assertEqual(category_for("clip.mp4"), "Video")
        self.assertEqual(category_for("backup.zip"), "Archives")
        self.assertEqual(category_for("script.py"), "Code")

    def test_unknown_extension_is_others(self):
        self.assertEqual(category_for("mystery.xyz"), "Others")
        self.assertEqual(category_for("noextension"), "Others")

    def test_extension_case_insensitive(self):
        self.assertEqual(category_for("PIC.PNG"), "Images")
        self.assertEqual(category_for("Doc.PDF"), "Documents")

    def test_every_category_has_extensions(self):
        self.assertTrue(all(CATEGORIES.values()))
        self.assertIn("Others", [category_for("a.unknownext")])


class TestPlanMoves(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.folder = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_plans_by_extension(self):
        make_files(self.folder, ["a.jpg", "b.pdf", "c.mp3"])
        moves = plan_moves(self.folder)
        self.assertEqual({m[1].parent.name for m in moves},
                         {"Images", "Documents", "Audio"})

    def test_dry_run_moves_nothing(self):
        make_files(self.folder, ["a.jpg"])
        moves = plan_moves(self.folder)
        self.assertTrue((self.folder / "a.jpg").exists())
        self.assertFalse((self.folder / "Images").exists())
        self.assertEqual(len(moves), 1)

    def test_skips_hidden_files(self):
        make_files(self.folder, [".hidden.jpg", "visible.jpg"])
        self.assertEqual(len(plan_moves(self.folder)), 1)

    def test_skips_subfolders_when_not_recursive(self):
        make_files(self.folder, ["top.jpg", "sub/nested.jpg"])
        self.assertEqual(len(plan_moves(self.folder)), 1)

    def test_recursive_includes_subfolders(self):
        make_files(self.folder, ["top.jpg", "sub/nested.jpg"])
        self.assertEqual(len(plan_moves(self.folder, recursive=True)), 2)

    def test_skips_files_already_in_right_folder(self):
        make_files(self.folder, ["Images/done.jpg", "loose.jpg"])
        moves = plan_moves(self.folder, recursive=True)
        self.assertEqual([m[0].name for m in moves], ["loose.jpg"])

    def test_collision_gets_numbered_name(self):
        make_files(self.folder, ["Images/a.jpg", "a.jpg"])
        moves = plan_moves(self.folder, recursive=True)
        self.assertEqual(moves[0][1].name, "a_1.jpg")

    def test_not_a_folder_raises(self):
        with self.assertRaises(ValueError):
            plan_moves(self.folder / "missing")


class TestOrganizeApply(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.folder = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_apply_moves_files(self):
        make_files(self.folder, ["a.jpg", "b.pdf"])
        organize(self.folder, apply=True)
        self.assertTrue((self.folder / "Images" / "a.jpg").exists())
        self.assertTrue((self.folder / "Documents" / "b.pdf").exists())
        self.assertFalse((self.folder / "a.jpg").exists())

    def test_apply_writes_undo_log(self):
        make_files(self.folder, ["a.jpg"])
        organize(self.folder, apply=True)
        log = json.loads((self.folder / ".organizer-log.json").read_text())
        self.assertEqual(log[0]["from"], str(self.folder / "a.jpg"))
        self.assertEqual(log[0]["to"], str(self.folder / "Images" / "a.jpg"))

    def test_undo_restores_files(self):
        make_files(self.folder, ["a.jpg", "b.pdf"])
        organize(self.folder, apply=True)
        restored = undo(self.folder)
        self.assertEqual(len(restored), 2)
        self.assertTrue((self.folder / "a.jpg").exists())
        self.assertTrue((self.folder / "b.pdf").exists())
        self.assertFalse((self.folder / "Images").exists())
        self.assertFalse((self.folder / ".organizer-log.json").exists())

    def test_undo_without_log_raises(self):
        with self.assertRaises(FileNotFoundError):
            undo(self.folder)

    def test_empty_folder_is_noop(self):
        self.assertEqual(organize(self.folder, apply=True), [])


class TestCleanEmptyDirs(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.folder = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_finds_and_removes_empty_dirs(self):
        (self.folder / "empty1").mkdir()
        (self.folder / "empty2" / "nested").mkdir(parents=True)
        make_files(self.folder, ["full/file.txt"])
        empty = clean_empty_dirs(self.folder)
        # empty2 only holds the empty 'nested' folder, so it is not
        # itself empty until 'nested' is gone.
        self.assertEqual({p.name for p in empty}, {"empty1", "nested"})
        removed = clean_empty_dirs(self.folder, apply=True)
        self.assertEqual({p.name for p in removed}, {"empty1", "empty2", "nested"})
        self.assertFalse((self.folder / "empty1").exists())
        self.assertFalse((self.folder / "empty2").exists())
        self.assertTrue((self.folder / "full").exists())

    def test_dry_run_removes_nothing(self):
        (self.folder / "empty1").mkdir()
        clean_empty_dirs(self.folder)
        self.assertTrue((self.folder / "empty1").exists())


if __name__ == "__main__":
    unittest.main()
