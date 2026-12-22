"""Desktop file tools use synthetic local fixtures only."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from queue import Queue
from threading import Event

import desktop


def tool(name, **args):
    return {"tool_calls": [{"id": "fixture", "function": {
        "name": name, "arguments": json.dumps(args)}}]}


class DesktopFileTests(unittest.TestCase):
    def test_scoped_file_tools_and_approval(self):
        with TemporaryDirectory() as fixture:
            root = Path(fixture)
            garden = root / "garden"
            garden.mkdir()
            notes = garden / "fern.txt"
            notes.write_text("fern grows in shade", encoding="utf-8")
            outside = root / "outside.txt"
            outside.write_text("private", encoding="utf-8")
            (garden / "planters").mkdir()
            decisions = iter([False, True])
            previews = []

            def approve(action, preview):
                previews.append((action, preview))
                return next(decisions)

            controller = desktop.FolderController(garden, approve)
            self.assertIn("fern grows", controller.execute("read_file", {"path": "fern.txt"})["content"])
            found = controller.execute("find_paths", {"path": ".", "query": "plant"})
            self.assertEqual(found["entries"], [{"path": "planters", "kind": "folder"}])
            self.assertEqual(len(controller.execute("list_directory", {"path": "."})["entries"]), 2)
            self.assertIn("error", controller.execute("read_file", {"path": "../outside.txt"}))
            self.assertIn("error", controller.execute("read_file", {"path": str(outside)}))
            self.assertIn("error", controller.execute("web_search", {"query": "fern"}))
            args = {"path": "fern.txt", "content": "fern needs water"}
            self.assertTrue(controller.execute("write_file", args)["denied"])
            self.assertEqual(notes.read_text(encoding="utf-8"), "fern grows in shade")
            result = controller.execute("write_file", args)
            self.assertTrue(result["changed"])
            self.assertEqual(notes.read_text(encoding="utf-8"), "fern needs water")
            self.assertEqual(Path(result["backup"]).read_text(encoding="utf-8"), "fern grows in shade")
            self.assertEqual(len(previews), 2)
            self.assertIn(str(notes), previews[0][1])
            self.assertIn("-fern grows in shade", previews[0][1])
            self.assertIn("+fern needs water", previews[0][1])

    def test_file_turn_is_local_and_not_saved(self):
        with TemporaryDirectory() as fixture:
            garden = Path(fixture)
            (garden / "fern.txt").write_text("Fern marker 531", encoding="utf-8")
            calls = []
            replies = iter([{"content": "ordinary advice"}, tool("read_file", path="fern.txt"),
                            {"content": "Fern marker 531"}, {"content": "ordinary advice again"}])

            def request(messages, **options):
                calls.append((list(messages), options))
                return next(replies)

            chat = desktop.Chat(request)
            self.assertEqual(chat.ask("Plan a garden"), "ordinary advice")
            chat.select_folder(garden, lambda *_: False)
            self.assertEqual(chat.ask("Read fern.txt", use_files=True), "Fern marker 531")
            self.assertEqual(len(chat.history), 1)
            self.assertTrue(calls[1][1]["tools_enabled"])
            self.assertNotIn("Plan a garden", json.dumps(calls[1][0]))
            self.assertIn("Fern marker 531", json.dumps(calls[2][0]))
            self.assertNotIn("web_search", json.dumps(calls[1][1]["tool_specs"]))
            chat.select_folder(None, lambda *_: False)
            chat.ask("What next?")
            self.assertFalse(calls[-1][1]["tools_enabled"])
            self.assertNotIn("Fern marker 531", json.dumps(calls[-1][0]))

    def test_ordinary_chat_preserves_history_after_folder_grant(self):
        with TemporaryDirectory() as fixture:
            calls = []
            def request(messages, **options):
                calls.append((messages, options))
                return {"content": "A fern."}
            chat = desktop.Chat(request)
            chat.ask("Plant a fern")
            chat.select_folder(Path(fixture), lambda *_: False)
            chat.ask("What should I plant next?")
            self.assertFalse(calls[-1][1]["tools_enabled"])
            self.assertIn("Plant a fern", json.dumps(calls[-1][0]))
            chat.clear()
            self.assertIsNone(chat.folder)

    def test_closing_worker_denies_pending_approval(self):
        worker = desktop.Worker.__new__(desktop.Worker)
        worker.stop = Event()
        worker.stop.set()
        worker.approval_results = Queue()
        worker.approval_results.put(True)
        worker.outbox = Queue()
        self.assertFalse(worker.approve_edit("WRITE FILE", "fern.txt"))

    def test_protected_root_and_symlink_rejected(self):
        with TemporaryDirectory() as fixture:
            root = Path(fixture)
            chat_storage = root / "private"
            chat_storage.mkdir()
            with self.assertRaises(ValueError):
                desktop.FolderController(root, lambda *_: False, [chat_storage])
            garden = root / "garden"
            garden.mkdir()
            try:
                (garden / "link").symlink_to(chat_storage, target_is_directory=True)
            except OSError:
                self.skipTest("Symlink creation unavailable")
            controller = desktop.FolderController(garden, lambda *_: False)
            self.assertIn("error", controller.execute("list_directory", {"path": "link"}))


if __name__ == "__main__":
    unittest.main()
