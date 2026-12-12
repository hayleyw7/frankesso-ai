"""Apple Silicon entry point for the shared offline desktop chat."""
import ctypes
import platform
from pathlib import Path
from queue import Empty
import sys
from time import monotonic

import agent
import desktop
from local_only import install_socket_guard


def bundle_runtime(executable):
    location = Path(executable).absolute()
    if (location.parent.name, location.parent.parent.name) != ("MacOS", "Contents"):
        raise RuntimeError("Open Frankesso.app from the complete Mac package.")
    return location.parent.parent / "Resources" / "FrankessoRuntime"


def macos_app_theme():
    """Read the effective AppKit appearance of the current application."""
    try:
        ctypes.CDLL("/System/Library/Frameworks/AppKit.framework/AppKit")
        objc = ctypes.CDLL("/usr/lib/libobjc.A.dylib")
        objc.objc_getClass.argtypes = [ctypes.c_char_p]
        objc.objc_getClass.restype = ctypes.c_void_p
        objc.sel_registerName.argtypes = [ctypes.c_char_p]
        objc.sel_registerName.restype = ctypes.c_void_p
        send = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p,
                               ctypes.c_void_p)(("objc_msgSend", objc))

        def call(receiver, selector):
            return send(receiver, objc.sel_registerName(selector))

        app = call(objc.objc_getClass(b"NSApplication"), b"sharedApplication")
        appearance = call(app, b"effectiveAppearance")
        name = call(appearance, b"name")
        utf8 = call(name, b"UTF8String")
        return "dark" if utf8 and b"Dark" in ctypes.string_at(utf8) else "light"
    except (AttributeError, OSError):
        return "light"


def check_offline():
    import socket
    # A denied audit event occurs before any DNS query or connection can leave.
    for address in ("example.invalid", "192.0.2.1"):
        try:
            socket.create_connection((address, 443), timeout=1)
        except PermissionError:
            continue
        raise RuntimeError("The offline network guard did not reject an external address.")


def smoke(package_root, tk, ttk):
    """Exercise the bundled desktop worker with a fresh profile in package CI."""
    root = tk.Tk()
    try:
        for mode in ("light", "dark"):
            desktop.apply_chat_theme(root, ttk, mode, tk)
            logo = tk.PhotoImage(file=str(desktop.theme_brand_asset(mode)))
            if not logo.width():
                raise RuntimeError("Missing launcher art.")
        # Exercise the selectable message bubbles on the bundled Mac Tk.
        transcript = tk.Text(root, wrap="word", font=("Helvetica Neue", 11), state="disabled")
        transcript.pack(fill="both", expand=True)
        desktop.configure_transcript_tags(transcript, "light", 430)
        desktop.transcript_insert(transcript, "Hello\n", "chat_user")
        desktop.transcript_insert(transcript, "\n")
        desktop.transcript_insert(transcript, "Hi there\n", "chat_assistant")
        for mode in ("light", "dark"):
            transcript.configure(**desktop.chat_text_colors(mode))
            desktop.configure_transcript_tags(transcript, mode, 430)
            if transcript.tag_cget("chat_user", "justify") != "right" or (
                transcript.tag_cget("chat_assistant", "justify") != "left"
            ):
                raise RuntimeError("Chat bubbles are not on opposite sides.")
            user_fill = transcript.tag_cget("chat_user", "background")
            assistant_fill = transcript.tag_cget("chat_assistant", "background")
            if len({user_fill, assistant_fill, transcript.cget("background")}) != 3:
                raise RuntimeError("Chat bubbles do not have distinct fills.")
        if "chat_user" not in transcript.tag_names("1.0") or (
            "chat_assistant" not in transcript.tag_names("3.0")
        ):
            raise RuntimeError("Chat messages lost their role styling.")
        if transcript.get("1.0", "end-1c") != "Hello\n\nHi there\n":
            raise RuntimeError("The transcript text changed with the appearance.")
        # Use the shared image-only ttk controls with the Mac Tk build.
        toolbar = ttk.Frame(root, style="Frankesso.TFrame")
        toolbar.pack(fill="x")
        invoked = []
        send = desktop.action_button(root, toolbar, ttk, tk, "send", lambda: invoked.append("send"))
        send.pack(side="right")
        new = ttk.Button(toolbar, text="New chat", style=desktop.SECONDARY_BUTTON_STYLE)
        new.pack(side="right")
        clear = desktop.action_button(root, toolbar, ttk, tk, "clear", lambda: invoked.append("clear"))
        clear.pack(side="left")
        for mode in ("light", "dark"):
            desktop.apply_chat_theme(root, ttk, mode, tk)
            root.update_idletasks()
            if not clear.winfo_x() < new.winfo_x() < send.winfo_x():
                raise RuntimeError("Clear and Send do not flank the composer toolbar.")
            for button, label in ((clear, "Clear"), (send, "Send")):
                if button.cget("text") != label or button.cget("compound") != "image" or not button.cget("image"):
                    raise RuntimeError(f"{label} is missing its icon or retained name.")
        clear.invoke()
        send.invoke()
        desktop.configure_action_button(root, send, "stop", lambda: invoked.append("stop"))
        send.invoke()
        if send.cget("text") != "Stop" or invoked != ["clear", "send", "stop"]:
            raise RuntimeError("Icon controls did not retain their callbacks.")
        root.update_idletasks()
    finally:
        root.destroy()
    check_offline()
    worker = desktop.Worker(installed=True, package_root=package_root)
    try:
        deadline = monotonic() + 270
        asked = False
        while monotonic() < deadline:
            try:
                event, content = worker.outbox.get(timeout=1)
            except Empty:
                continue
            if event in {"error", "fatal"}:
                raise RuntimeError(content)
            if event == "ready" and not asked:
                worker.inbox.put("What is the capital of Japan? Answer in one word.")
                asked = True
            if event == "reply":
                if "tokyo" not in content.casefold():
                    raise RuntimeError(f"Unexpected model reply: {content}")
                print(f"Bundled offline model answered: {content}", flush=True)
                return
        raise RuntimeError("The local model did not answer within the test deadline.")
    finally:
        worker.close()
        worker.thread.join(timeout=15)


def main():
    if sys.platform != "darwin" or platform.machine() != "arm64":
        raise RuntimeError("This Mac package requires Apple Silicon.")
    install_socket_guard(agent.PORT)
    import tkinter as tk
    from tkinter import ttk
    runtime = bundle_runtime(sys.executable)
    if sys.argv[1:] == ["--smoke"]:
        smoke(runtime, tk, ttk)
    else:
        desktop.launch(tk, ttk, installed=True, package_root=runtime,
                       read_theme=macos_app_theme, font_family="Helvetica Neue")


if __name__ == "__main__":
    main()
