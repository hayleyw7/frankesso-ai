"""Run against installed files with the bundled Python, never the runner Python."""
import os
import subprocess
from pathlib import Path
import sys
import tkinter as tk
from tkinter import ttk

app = Path(os.environ["SMOKE_APP_ROOT"])
sys.path.insert(0, str(app / "agent"))
import desktop
import chat_state
from local_only import install_socket_guard

install_socket_guard(desktop.agent.PORT)


root = tk.Tk()
root.withdraw()
try:
    icon = tk.PhotoImage(file=str(app / "assets/frankesso-favicon.png"))
    assert icon.width() == 128
    assert icon.get(42, 86) == (182, 65, 71)
    root.iconbitmap(default=str(app / "assets/frankesso.ico"))
    desktop.apply_chat_theme(root, ttk, tk=tk)
    assert root.cget("background").upper() == "#000000"
    style = ttk.Style(root)
    assert style.lookup("Frankesso.Primary.TButton", "background").upper() == "#FAF2E4"
    assert style.lookup("Frankesso.Primary.TButton", "foreground").upper() == "#000000"
    panel = desktop.chat_panel(root, ttk)
    transcript = tk.Text(panel, **desktop.chat_text_colors())
    transcript.insert("1.0", "Synthetic seed notes")
    desktop.apply_chat_theme(root, ttk, "dark", tk)
    transcript.configure(**desktop.chat_text_colors("dark"))
    assert root.cget("background").upper() == "#000000"
    assert style.lookup("Frankesso.Primary.TButton", "background").upper() == "#FAF2E4"
    assert transcript.get("1.0", "end-1c") == "Synthetic seed notes"
    assert style.layout("Frankesso.Chat.TFrame")[0][0] == "Frankesso.RoundedChat"
    assert style.layout("Frankesso.Composer.TFrame")[0][0] == "Frankesso.RoundedComposer"
    # Exercise the actual native ttk controls with the rounded shared surfaces.
    radio = ttk.Button(root, text="Secondary control", style="Frankesso.Secondary.TButton")
    radio.state(["disabled"])
    radio.pack()
    activations = []
    action = desktop.action_button(root, root, ttk, tk, "send", lambda: activations.append("send"))
    action.pack()
    clear = desktop.action_button(root, root, ttk, tk, "clear", lambda: activations.append("clear"))
    clear.pack()
    for control, label in ((action, "Send"), (clear, "Delete chat")):
        assert str(control.cget("text")) == label
        assert str(control.cget("compound")) == "image"
        assert control.cget("image")
    action.invoke()
    clear.state(["disabled"])
    clear.invoke()
    desktop.configure_action_button(root, action, "stop", lambda: activations.append("stop"))
    assert str(action.cget("text")) == "Stop"
    action.invoke()
    assert activations == ["send", "stop"]
    root.update()
    assert radio.winfo_reqheight() >= round(root.winfo_fpixels("1i") * 48 / 96)
    assert radio.winfo_reqheight() == action.winfo_reqheight()
    header_action_height = round(root.winfo_fpixels("1i") * desktop.HEADER_ACTION_SIZE / 96)
    assert clear.winfo_reqheight() == header_action_height
    assert clear.winfo_reqwidth() == header_action_height < action.winfo_reqheight()
    assert action.winfo_reqwidth() < radio.winfo_reqwidth()
    assert str(style.layout(desktop.ACTION_PRIMARY_STYLE)[0][0]) == "Frankesso.RoundedActionPrimary"
    # Capture only this synthetic application window; never the runner desktop.
    for widget in root.winfo_children():
        widget.destroy()
    root.title("Frankesso chat surface smoke")
    root.geometry("450x540+40+40")
    fixture = ttk.Frame(root, style="Frankesso.TFrame", padding=16)
    fixture.pack(fill="both", expand=True)
    logo = tk.PhotoImage(file=str(desktop.theme_brand_asset("dark"))).subsample(4, 4)
    assert logo.transparency_get(0, 0)
    status = tk.StringVar(value="Ready.")
    header, _, title, ready_label = desktop.chat_header(fixture, ttk, logo, status)
    header.grid(row=0, column=0, columnspan=4, sticky="ew", pady=(0, 8))
    top_actions = []
    top_clear = desktop.action_button(root, header, ttk, tk, "clear", lambda: top_actions.append("delete"))
    top_new = desktop.action_button(root, header, ttk, tk, "new", lambda: top_actions.append("new"))
    saved = ttk.Button(header, text="Saved chats", style=desktop.SECONDARY_BUTTON_STYLE)
    desktop.place_header_history(top_new, saved)
    desktop.place_header_clear(top_clear)
    fixture.columnconfigure(0, weight=1)
    fixture.rowconfigure(4, weight=1)
    chat_panel = desktop.chat_panel(fixture, ttk)
    chat_panel.grid(row=4, column=0, columnspan=4, sticky="nsew", pady=6)
    chat_panel.columnconfigure(0, weight=1)
    chat_panel.rowconfigure(0, weight=1)
    transcript = desktop.BubbleTranscript(tk, ttk, chat_panel, "light")
    prompt = "Hi"
    response = "A fern is a great place to start."
    long_prompt = "Describe the layout of a small shady garden. " * 9
    user_bubble = transcript.append("You", prompt)
    assistant_bubble = transcript.append("Frankesso", "A fern")
    transcript.extend(assistant_bubble, " is a great place to start.")
    long_bubble = transcript.append("You", long_prompt)

    composer_panel = desktop.chat_panel(fixture, ttk, input_field=True)
    composer_panel.grid(row=5, column=0, columnspan=3, sticky="nsew", pady=6)
    composer_panel.columnconfigure(0, weight=1)
    composer_field = tk.Text(composer_panel, height=1, width=20, font=transcript.font, **desktop.chat_text_colors())
    desktop.bind_chat_zoom(root, transcript)
    composer_field.grid(row=0, column=0, sticky="ew")
    message_hint = desktop.attach_message_hint(tk, composer_field, "light")
    send_beside_input = desktop.action_button(root, fixture, ttk, tk, "send", lambda: None)
    send_beside_input.grid(row=5, column=3, padx=(desktop.BUTTON_GAP, 0), pady=6, sticky="nse")
    root.deiconify()
    root.lift()
    root.update()
    assert user_bubble.field.get("1.0", "end-1c") == prompt
    assert assistant_bubble.field.get("1.0", "end-1c") == response
    assert long_bubble.field.get("1.0", "end-1c") == long_prompt
    assert user_bubble.canvas.winfo_width() < transcript.viewport.winfo_width() // 3
    assert user_bubble.canvas.winfo_rootx() + user_bubble.canvas.winfo_width() == (
        transcript.stack.winfo_rootx() + transcript.stack.winfo_width())
    bubble_right = user_bubble.canvas.winfo_rootx() + user_bubble.canvas.winfo_width()
    bar_right = transcript.scrollbar.winfo_rootx() + transcript.scrollbar.winfo_width()
    assert transcript.scrollbar.winfo_rootx() - bubble_right >= transcript.scrollbar_gap
    assert chat_panel.winfo_rootx() + chat_panel.winfo_width() - bar_right == desktop.TRANSCRIPT_INSET[2]
    bar_top = transcript.scrollbar.winfo_rooty()
    bar_bottom = bar_top + transcript.scrollbar.winfo_height()
    assert bar_top - chat_panel.winfo_rooty() == desktop.SCROLLBAR_END_INSET
    assert chat_panel.winfo_rooty() + chat_panel.winfo_height() - bar_bottom == desktop.SCROLLBAR_END_INSET
    assert transcript.viewport.winfo_rooty() > bar_top
    bar = transcript.scrollbar
    middle = bar.winfo_width() // 2
    elements = {bar.identify(middle, y) for y in range(bar.winfo_height())}
    assert any(element.endswith(".thumb") for element in elements)
    assert not any("arrow" in element or "grip" in element for element in elements)
    pixel_width = round(root.winfo_fpixels("1i") * desktop.SCROLLBAR_WIDTH / 96)
    assert abs(bar.winfo_width() - pixel_width) <= 1
    assert assistant_bubble.canvas.winfo_rootx() == transcript.stack.winfo_rootx()
    assert long_bubble.canvas.winfo_width() <= int(transcript.viewport.winfo_width() * .72)
    assert long_bubble.canvas.winfo_height() > user_bubble.canvas.winfo_height()
    assert long_bubble.field.yview()[1] >= .999
    assistant_bubble.field.tag_add("sel", "1.0", "end-1c")
    assert assistant_bubble.field.get("sel.first", "sel.last") == response
    assistant_bubble.field.tag_remove("sel", "1.0", "end")
    assert composer_field.get("1.0", "end-1c") == ""
    assert message_hint.winfo_ismapped()
    composer_field.insert("1.0", "A copied first line\nand a second line.")
    root.update()
    assert not message_hint.winfo_ismapped()
    assert composer_field.get("1.0", "end-1c").endswith("and a second line.")
    composer_field.delete("1.0", "end")
    root.update()
    assert message_hint.winfo_ismapped()
    assert composer_field.get("1.0", "end-1c") == ""
    assert composer_field.winfo_rootx() + composer_field.winfo_width() <= send_beside_input.winfo_rootx()
    assert composer_panel.winfo_rooty() == send_beside_input.winfo_rooty()
    assert composer_panel.winfo_height() == send_beside_input.winfo_height()
    assert ready_label.winfo_rootx() == title.winfo_rootx()
    assert title.winfo_rooty() + title.winfo_height() <= ready_label.winfo_rooty()
    assert ready_label.winfo_rootx() + ready_label.winfo_width() <= top_clear.winfo_rootx()
    assert ready_label.winfo_rooty() < top_clear.winfo_rooty() + top_clear.winfo_height()
    assert str(top_new.cget("text")) == "New chat"
    assert str(top_clear.cget("text")) == "Delete chat"
    assert str(saved.cget("text")) == "Saved chats"
    assert saved.winfo_rootx() + saved.winfo_width() <= top_new.winfo_rootx()
    assert top_new.winfo_rootx() + top_new.winfo_width() == top_clear.winfo_rootx()
    assert top_new.winfo_rooty() == top_clear.winfo_rooty()
    assert top_new.winfo_height() == top_clear.winfo_height() == header_action_height
    for icon in ("new", "clear"):
        glyph = root._frankesso_action_icons[icon]["normal"]
        assert glyph.width() < top_new.winfo_width()
        assert glyph.height() < top_new.winfo_height()
    top_new.invoke()
    top_clear.invoke()
    assert top_actions == ["new", "delete"]
    opened = []
    picker = desktop.show_saved_chats(root, tk, ttk, "light", [("first", "Garden")], opened.append)
    root.update()
    listing = picker.nametowidget("saved_chats")
    assert listing.get(0) == "Garden"
    next(widget for widget in picker.winfo_children() if isinstance(widget, ttk.Button)).invoke()
    assert opened == ["first"]
    assert top_clear.winfo_rooty() + top_clear.winfo_height() == header.winfo_rooty() + header.winfo_height()
    assert top_clear.winfo_rootx() + top_clear.winfo_width() == header.winfo_rootx() + header.winfo_width()
    assert top_clear.winfo_rooty() < composer_panel.winfo_rooty()
    evidence = Path(os.environ.get("RUNNER_TEMP", str(app))) / "frankesso-button-smoke"
    evidence.mkdir(exist_ok=True)
    for mode in ("light", "dark"):
        desktop.apply_chat_theme(root, ttk, mode, tk)
        assert root.cget("background").upper() == "#000000"
        assert style.lookup("Frankesso.TLabel", "foreground").upper() == "#FAF2E4"
        colors = root._frankesso_scrollbar_images
        page, ink = desktop.theme_colors(mode)
        for name, color in (("trough", page), ("thumb", ink)):
            raster = colors[name]
            assert raster.get(raster.width() // 2, raster.height() // 2) == desktop.rgb(color)
        assert style.lookup(desktop.ACTION_PRIMARY_STYLE, "background").upper() == "#383532"
        assert style.lookup(desktop.ACTION_PRIMARY_STYLE, "foreground").upper() == "#FAF2E4"
        transcript.set_theme(mode)
        composer_field.configure(**desktop.chat_text_colors(mode))
        desktop.style_message_hint(message_hint, mode)
        root.update()
        assert message_hint.winfo_ismapped()
        assert message_hint.cget("background") == composer_field.cget("background")
        assert message_hint.cget("foreground") != composer_field.cget("foreground")
        user_fill = user_bubble.field.cget("background")
        assistant_fill = assistant_bubble.field.cget("background")
        assert len({user_fill, assistant_fill, transcript.viewport.cget("background")}) == 3
        assert assistant_bubble.field.get("1.0", "end-1c") == response
        try:
            powershell = Path(os.environ["SystemRoot"]) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
            subprocess.run([str(powershell), "-NoProfile", "-NonInteractive", "-File",
                            str(Path(__file__).with_name("capture-button-smoke.ps1")),
                            str(root.winfo_id()), str(evidence / f"{mode}.png")],
                           check=True, timeout=30)
        except (OSError, subprocess.SubprocessError) as error:
            print(f"Optional window capture skipped for {mode}: {error}", file=sys.stderr)
    assert transcript.font.cget("size") == 12
    assert str(composer_field.cget("font")) == str(long_bubble.field.cget("font")) == str(transcript.font)
    for chord in ("<Control-Key-plus>", "<Control-Key-equal>", "<Control-Key-minus>", "<Control-Key-0>"):
        assert root.bind(chord)
    old_height = long_bubble.canvas.winfo_height()
    transcript.change_font_size(3)
    root.update()
    assert transcript.font.cget("size") == 15
    assert long_bubble.canvas.winfo_height() > old_height
    transcript.change_font_size(-1)
    assert transcript.font.cget("size") == 14
    transcript.change_font_size()
    root.update()
    assert transcript.font.cget("size") == 12
    transcript.clear()
    root.update()
    assert not transcript.bubbles and not transcript.stack.winfo_children()
    root.withdraw()
finally:
    root.destroy()

if os.environ.get("FULL_MODEL_SMOKE") == "1":
    worker = desktop.Worker(installed=True, animate_replies=True)
    try:
        # No user input, previous model, environment path, or model import.
        events = [worker.outbox.get(timeout=60), worker.outbox.get(timeout=60)]
        assert events == [("status", "Verifying the bundled model…"),
                          ("status", "Starting the local model…")], events
        kind, message = worker.outbox.get(timeout=265)
        if kind != "ready":
            if worker.server and worker.server.startup_log:
                print(worker.server.startup_log, file=sys.stderr)
            raise AssertionError(message)
        assert worker.server.model_path == app / "models" / "Qwen3-4B-Q4_K_M.gguf"
        worker.inbox.put("Name one common plant. One word only.")
        try:
            kind, reply = worker.outbox.get(timeout=195)
            assert kind == "progressive_reply", reply
            assert "".join(desktop.reveal_chunks(reply)) == reply
            worker.inbox.put(True)
            assert worker.outbox.get(timeout=20)[0] == "ready"
        except Exception:
            if worker.server and worker.server.log_path.exists():
                print(worker.server.log_tail(16000), file=sys.stderr)
            raise
        assert reply.strip() and reply != "No response from the local model."
        assert worker.server.process.poll() is None

        def ask(text, progressive=False):
            worker.inbox.put(text)
            event, message = worker.outbox.get(timeout=20)
            assert event == ("progressive_reply" if progressive else "reply"), message
            if progressive:
                assert "".join(desktop.reveal_chunks(message)) == message
                worker.inbox.put(True)
                assert worker.outbox.get(timeout=20)[0] == "ready"
            return message

        assert ask("What’s your favourite colour?") == "Crimson. It’s the only color that makes it through the portal intact."
        assert ask("favorite food or drink?") == "Coffee."
        assert ask("What is your favourite drug?") == "Caffeine."
        assert ask("Favorite weather?") == "Fog."
        assert ask("What's your pet peeve?") == "Decaf."
        assert ask("Where are you from?") == "The side of the mirror that stays warm."
        assert ask("Favorite time of day?") == "Night."
        assert ask("What exact time is your favorite?") == "Midnight."
        assert ask(" TEST ", progressive=True) == "Signal received from the other side. Something knocked back. ☕"
        note_text = "Label the clay fern pots with teal ink."
        note_id = ask("Remember this: " + note_text).split()[-1]
        assert note_text in ask("/memories")
        def chat_action(request, expected):
            worker.inbox.put(request)
            event, payload = worker.outbox.get(timeout=20)
            assert event == expected, (event, payload)
            return payload

        chat_id = chat_action(desktop.LIST_CHATS, "saved_chats")[0][0]
        chat_action(desktop.NEW_CHAT, "new_chat")
        transcript = chat_action((desktop.OPEN_CHAT, chat_id), "opened_chat")
        assert any("Name one common plant." in row["content"] for row in transcript)
        assert any("Signal received" in row["content"] for row in transcript)
        assert note_id in ask("/memories")
        # A fresh object reads persisted chat data without the active UX state.
        saved = desktop.Chat(state=chat_state.ChatState(
            chat_state.state_root(), desktop.agent.Controller._check_components))
        assert "Name one common plant." in saved.ask("/open " + chat_id)
        chat_action(desktop.NEW_CHAT, "new_chat")
        ask("test", progressive=True)
        other_id = next(saved_id for saved_id, _ in chat_action(desktop.LIST_CHATS, "saved_chats")
                        if saved_id != chat_id)
        transcript = chat_action((desktop.OPEN_CHAT, chat_id), "opened_chat")
        assert any("Name one common plant." in row["content"] for row in transcript)
        chat_action(desktop.CLEAR_CHAT, "cleared")
        assert set(dict(chat_action(desktop.LIST_CHATS, "saved_chats"))) == {other_id}
        assert note_id in ask("/memories")
        assert ask("Forget " + note_id) == "Note removed. Saved chats are unchanged."
        assert ask("/memories") == "No saved notes."
        assert saved.ask("/delete " + other_id) == "Chat deleted."
    finally:
        worker.close()
        worker.thread.join(30)
    assert not worker.thread.is_alive()
    assert worker.server.process.poll() is not None
