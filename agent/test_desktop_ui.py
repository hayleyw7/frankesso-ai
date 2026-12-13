"""Drive the real Windows desktop widgets with a deterministic local worker."""
import os
from queue import Empty, Queue
import sys
import time
import unittest
from unittest.mock import Mock, patch

import desktop

RUN_TK = sys.platform == "win32" or os.environ.get("FRANKESSO_TEST_TK") == "1"

if RUN_TK:
    import tkinter as tk
    from tkinter import messagebox, ttk


@unittest.skipUnless(RUN_TK, "Requires an interactive Tk runtime")
class DesktopUiTests(unittest.TestCase):
    def test_chat_lifecycle_controls_and_recovery(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        restored = [
            {"role": "user", "content": "My fern lives by the window."},
            {"role": "assistant", "content": "A good spot for a fern."},
        ]
        worker = Mock(inbox=Queue(), outbox=Queue())
        confirm = Mock(side_effect=[False, True, True])
        real_tk = tk.Tk

        def widgets(container):
            for child in container.winfo_children():
                yield child
                yield from widgets(child)

        def step_until(predicate, description):
            deadline = time.monotonic() + 4
            while time.monotonic() < deadline:
                root.update()
                if predicate():
                    return
                time.sleep(.01)
            self.fail(description)

        def inspect_ui():
            nodes = list(widgets(root))
            entry = next(w for w in nodes if w.winfo_name() == "message")
            send = next(w for w in nodes if isinstance(w, ttk.Button) and str(w.cget("text")) == "Send")
            new = next(w for w in nodes if isinstance(w, ttk.Button) and str(w.cget("text")) == "New chat")
            status = next(w for w in nodes if isinstance(w, ttk.Label) and w.cget("textvariable"))

            def status_text():
                return root.getvar(status.cget("textvariable"))

            def messages():
                return [w.get("1.0", "end-1c") for w in widgets(root)
                        if isinstance(w, tk.Text) and w is not entry]

            def event(kind, payload):
                worker.outbox.put((kind, payload))

            self.assertEqual(status_text(), desktop.SUMMONING)
            self.assertTrue(send.instate(["disabled"]))
            self.assertTrue(new.instate(["disabled"]))
            event("restored_chat", restored)
            event("ready", desktop.READY)
            step_until(lambda: status_text() == desktop.READY, "Restored chat did not become ready")
            self.assertEqual(messages(), [row["content"] for row in restored])
            self.assertEqual(root.cget("background").lower(), "#000000")

            for size in ("430x390", "960x680"):
                with self.subTest(window=size):
                    root.geometry(size)
                    root.update()
                    self.assertEqual(send.winfo_width(), send.winfo_height())
                    self.assertEqual(new.winfo_width(), new.winfo_height())
                    self.assertEqual(send.winfo_width(), new.winfo_width())
                    self.assertEqual(send.winfo_rootx(), new.winfo_rootx())

            entry.insert("1.0", "What should I plant?\nSomething for shade.")
            send.invoke()
            self.assertEqual(worker.inbox.get_nowait(), "What should I plant?\nSomething for shade.")
            self.assertEqual(entry.get("1.0", "end-1c"), "")
            self.assertEqual(status_text(), desktop.THINKING)
            self.assertTrue(send.instate(["disabled"]))
            self.assertTrue(new.instate(["disabled"]))
            send.invoke()
            new.invoke()
            with self.assertRaises(Empty):
                worker.inbox.get_nowait()
            confirm.assert_not_called()

            event("progressive_reply", "Try a fern. " * 100)
            step_until(lambda: status_text() == desktop.TYPING, "No typing status")
            self.assertEqual(str(send.cget("text")), "Stop")
            self.assertTrue(send.instate(["!disabled"]))
            self.assertTrue(new.instate(["disabled"]))
            send.invoke()
            self.assertIs(worker.inbox.get_nowait(), False)
            event("ready", desktop.READY)
            step_until(lambda: status_text() == desktop.READY, "Stop did not restore Ready")
            self.assertEqual(str(send.cget("text")), "Send")

            before = messages()
            entry.insert("1.0", "Unsaved draft")
            new.invoke()
            self.assertEqual(messages(), before)
            self.assertEqual(entry.get("1.0", "end-1c"), "Unsaved draft")
            self.assertEqual(confirm.call_args.kwargs["default"], messagebox.CANCEL)
            with self.assertRaises(Empty):
                worker.inbox.get_nowait()

            new.invoke()
            self.assertEqual(worker.inbox.get_nowait(), desktop.NEW_CHAT)
            event("chat_action_error", "")
            step_until(lambda: "conversation was kept" in status_text(), "Missing clear failure status")
            self.assertEqual(messages(), before)
            self.assertTrue(new.instate(["!disabled"]))

            new.invoke()
            self.assertEqual(worker.inbox.get_nowait(), desktop.NEW_CHAT)
            event("new_chat", desktop.READY)
            step_until(lambda: not messages(), "Confirmed New chat did not clear the transcript")
            self.assertEqual(status_text(), desktop.READY)
            self.assertFalse(any(w.cget("text") == "Saved chats"
                                 for w in widgets(root) if isinstance(w, ttk.Button)))

        with (patch.object(tk, "Tk", return_value=root),
              patch.object(real_tk, "mainloop", side_effect=inspect_ui),
              patch.object(messagebox, "askokcancel", confirm),
              patch.object(desktop, "Worker", return_value=worker),
              patch.object(desktop, "REPLY_INTERVAL_MS", 10_000),

              patch.object(desktop, "watch_system_theme"),
              patch.object(desktop, "windows_app_theme", return_value="light")):
            desktop.launch(tk, ttk)
        worker.close.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
