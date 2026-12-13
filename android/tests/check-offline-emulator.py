"""Exercise the bundled ARM64 APK in Google's ARM-translating Android emulator."""
import re
import struct
import subprocess
import time
import xml.etree.ElementTree as ET


def adb(*args):
    return subprocess.check_output(["adb", *args], text=True, timeout=45).strip()


def screen():
    adb("shell", "uiautomator", "dump", "/sdcard/frankesso-test.xml")
    return list(ET.fromstring(adb("shell", "cat", "/sdcard/frankesso-test.xml")).iter("node"))


def wait_for(check, seconds):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        nodes = screen()
        result = check(nodes)
        if result is not None:
            return result
        time.sleep(1)
    raise RuntimeError("Expected app state was not reached. Screen: " +
                       repr([n.get("text") for n in nodes if n.get("text")]))


def find(nodes, predicate):
    return next((n for n in nodes if predicate(n)), None)


def tap(n):
    x1, y1, x2, y2 = map(int, re.findall(r"\d+", n.get("bounds")))
    adb("shell", "input", "tap", str((x1 + x2) // 2), str((y1 + y2) // 2))


wait_for(lambda nodes: find(nodes, lambda n: n.get("text") == "Ready."), 150)
print("Fresh bundled model prepared and opened in Android while offline.", flush=True)
controls = screen()
clear_control = find(controls, lambda n: n.get("content-desc") == "Delete chat")
send_control = find(controls, lambda n: n.get("content-desc") == "Send")
assert clear_control is None and send_control is not None
assert not send_control.get("text")
history_control = find(controls, lambda n: n.get("content-desc") == "Saved chats")
new_control = find(controls, lambda n: n.get("content-desc") == "New chat")
assert history_control is None and new_control is not None
assert not new_control.get("text")
assert new_control.get("enabled") == "true"
def bounds(node):
    return list(map(int, re.findall(r"\d+", node.get("bounds"))))
composer_control = find(controls, lambda n: n.get("class") == "android.widget.EditText")
assert composer_control is not None
new_bounds = bounds(new_control)
send_bounds = list(map(int, re.findall(r"\d+", send_control.get("bounds"))))
composer_bounds = list(map(int, re.findall(r"\d+", composer_control.get("bounds"))))
assert composer_bounds[2] <= send_bounds[0]                # Send sits to the right of the input.
assert composer_bounds[1::2] == send_bounds[1::2]            # Send matches the field height.
status_control = find(controls, lambda n: n.get("text") == "Ready.")
assert status_control is not None
status_bounds = list(map(int, re.findall(r"\d+", status_control.get("bounds"))))
title_control = find(controls, lambda n: n.get("text") == "Frankesso")
assert title_control is not None
title_bounds = list(map(int, re.findall(r"\d+", title_control.get("bounds"))))
assert status_bounds[0] == title_bounds[0] and title_bounds[3] <= status_bounds[1]
assert title_bounds[2] <= new_bounds[0]
assert new_bounds[2] == send_bounds[2]
assert new_bounds[2] - new_bounds[0] == send_bounds[2] - send_bounds[0]
assert new_bounds[3] - new_bounds[1] == send_bounds[3] - send_bounds[1]
assert send_bounds[2] - send_bounds[0] == send_bounds[3] - send_bounds[1], "Send must be square."
assert new_bounds[2] - new_bounds[0] == new_bounds[3] - new_bounds[1], "New chat must be square."
assert new_bounds[3] < composer_bounds[1]


def capture_pixels():
    raw = subprocess.check_output(["adb", "exec-out", "screencap"], timeout=15)
    width, height, pixel_format = struct.unpack_from("<III", raw)
    if pixel_format not in (1, 2) or len(raw) < width * height * 4 + 12:
        raise RuntimeError("Expected RGBA/RGBX emulator screenshot.")
    pixels = raw[-width * height * 4:]

    def rgb(x, y):
        offset = (y * width + x) * 4
        return tuple(pixels[offset:offset + 3])

    return rgb


def glyph_points(node, color, rgb):
    x1, y1, x2, y2 = bounds(node)
    return {(x, y) for y in range(y1, y2) for x in range(x1, x2) if rgb(x, y) == color}


def normalized(points):
    x0 = min(x for x, _ in points)
    y0 = min(y for _, y in points)
    return {(x - x0, y - y0) for x, y in points}


def assert_system_palette(expected):
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        nodes = screen()
        title_node = find(nodes, lambda n: n.get("text") == "Frankesso")
        input_node = find(nodes, lambda n: n.get("class") == "android.widget.EditText")
        if title_node is None or input_node is None:
            continue
        head = list(map(int, re.findall(r"\d+", title_node.get("bounds"))))
        field = list(map(int, re.findall(r"\d+", input_node.get("bounds"))))
        rgb = capture_pixels()

        shell = rgb(max(0, field[0] // 2), (head[1] + head[3]) // 2)
        interior = rgb(field[0] + 3 * (field[2] - field[0]) // 4, (field[1] + field[3]) // 2)
        top_edge = rgb((field[0] + field[2]) // 2, field[1])
        dark_edge_ok = expected != (10, 9, 9) or top_edge == expected
        actions = [find(nodes, lambda n: n.get("content-desc") == label)
                   for label in ("New chat", "Send")]

        def action_glyph(node):
            if node is None or node.get("enabled") != "true":
                return None
            x1, y1, x2, y2 = bounds(node)
            if rgb(x1 + (x2 - x1) // 4, (y1 + y2) // 2) != (56, 53, 50):
                return None
            if rgb((x1 + x2) // 2, y1) != (56, 53, 50):
                return None
            cream = glyph_points(node, (250, 242, 228), rgb)
            if not cream:
                return None
            xs, ys = zip(*cream)
            w, h = max(xs) - min(xs) + 1, max(ys) - min(ys) + 1
            assert abs(min(xs) + max(xs) - x1 - x2) <= 3, "Action glyph not centered horizontally"
            assert abs(min(ys) + max(ys) - y1 - y2) <= 3, "Action glyph not centered vertically"
            return w, h

        glyphs = [action_glyph(node) for node in actions]
        matching_actions = all(glyphs) and all(abs(a - b) <= 2 for a, b in zip(*glyphs))
        if shell == (0, 0, 0) and interior == expected and dark_edge_ok and matching_actions:
            new = bounds(actions[0])
            logo_points = [(x, y) for y in range(new[1], new[3]) for x in range(field[0], head[0])
                           if rgb(x, y) != (0, 0, 0)]
            assert logo_points, "The bunny mark is missing."
            lx, ly = zip(*logo_points)
            logo_height = max(ly) - min(ly) + 1
            logo_width = max(lx) - min(lx) + 1
            assert 0 <= new[3] - new[1] - logo_height <= 4, "Bunny and buttons must match in height."
            assert .67 <= logo_width / logo_height <= .78, "The bunny's aspect ratio changed."
            return normalized(glyph_points(actions[1], (250, 242, 228), rgb))
        time.sleep(0.5)
    raise RuntimeError(f"Expected black shell, composer fill {expected}, and matching charcoal actions.")


assert all(n.get("content-desc") != "Settings" and n.get("text") != "Settings" for n in screen())


def ask(query):
    tap(wait_for(lambda nodes: find(nodes, lambda n: n.get("class") == "android.widget.EditText"), 15))
    adb("shell", "input", "text", query.replace(" ", "%s"))
    tap(wait_for(lambda nodes: find(nodes, lambda n: n.get("content-desc") == "Send" and n.get("enabled") == "true"), 15))


ask("test")
signal = "Signal received from the other side. Something knocked back. ☕"
reply_node = wait_for(lambda nodes: find(nodes, lambda n: n.get("text", "") == signal
                                        and n.get("content-desc") == f"Frankesso: {signal}"), 15)
user_node = wait_for(lambda nodes: find(nodes, lambda n: n.get("text", "") == "test"
                                        and n.get("content-desc") == "You: test"), 15)
def assert_bubble_placement(nodes, user, reply):
    viewport = next(n for n in nodes if n.get("class") == "android.widget.ScrollView")
    left, _, right, _ = bounds(viewport)
    ux1, uy1, ux2, uy2 = bounds(user)
    ax1, ay1, ax2, ay2 = bounds(reply)
    assert left <= ax1 < ux1 < ux2 <= right, "User and assistant bubbles switched sides."
    assert ax2 < right and uy2 <= ay1 < ay2, "The assistant bubble should follow the user bubble."
    assert ux2 - ux1 < (right - left) / 2, "A short message should not stretch across the transcript."
    assert uy1 < uy2, "The user bubble must be visible."


assert_bubble_placement(screen(), user_node, reply_node)
adb("shell", "cmd", "uimode", "night", "yes")
assert_system_palette((10, 9, 9))
wait_for(lambda nodes: find(nodes, lambda n: signal in n.get("text", "")), 15)
adb("shell", "cmd", "uimode", "night", "no")
enabled_arrow = assert_system_palette((250, 242, 228))
wait_for(lambda nodes: find(nodes, lambda n: signal in n.get("text", "")), 15)
def tap_action(name):
    tap(wait_for(lambda nodes: find(nodes, lambda n:
        n.get("content-desc") == name and n.get("enabled") == "true"), 15))


def tap_text(label):
    tap(wait_for(lambda nodes: find(nodes, lambda n: n.get("text") == label), 15))


def restart():
    package = "app.frankesso.android.qwen15b"
    adb("shell", "am", "force-stop", package)
    adb("shell", "am", "start", "-W", "-n", package + "/app.frankesso.android.MainActivity")
    wait_for(lambda nodes: find(nodes, lambda n: n.get("text") == "Ready."), 150)


def chat_bubbles(nodes):
    return [n for n in nodes if n.get("content-desc", "").startswith(("You: ", "Frankesso: "))]


restart()
restored = wait_for(lambda nodes: nodes if find(nodes, lambda n: n.get("text") == signal) else None, 15)
assert [n.get("text") for n in chat_bubbles(restored)] == ["test", signal]
assert_bubble_placement(restored, *chat_bubbles(restored))
ask("What time is it?")
wait_for(lambda nodes: find(nodes, lambda n: n.get("text", "").startswith("The device time is ")), 15)
tap_action("New chat")
tap_text("Cancel")
wait_for(lambda nodes: find(nodes, lambda n: n.get("text") == signal), 15)
tap_action("New chat")
tap_text("New chat")
wait_for(lambda nodes: True if all(signal not in n.get("text", "") for n in nodes) else None, 15)
assert not find(screen(), lambda n: n.get("content-desc") in ("Saved chats", "Delete chat"))
restart()
assert not chat_bubbles(screen()), "Confirmed New chat must remain empty after process restart."
print("New chat cancellation keeps the old text; confirmation erases it across relaunch.", flush=True)
long_question = "List ten ideas for a small herb garden."
ask(long_question)
started = time.monotonic()


def busy_arrow(nodes):
    if not any(n.get("text") in ("Thinking…", "Typing…") for n in nodes):
        return None
    assert not find(nodes, lambda n: n.get("content-desc") == "Stop"), "Unexpected Stop control."
    send = find(nodes, lambda n: n.get("content-desc") == "Send")
    assert send is not None and send.get("enabled") == "false", "Send must remain visible and disabled."
    new_chat = find(nodes, lambda n: n.get("content-desc") == "New chat")
    assert new_chat is not None and new_chat.get("enabled") == "false", "New chat must be disabled while replying."
    disabled_points = glyph_points(send, (104, 100, 92), capture_pixels())
    if not disabled_points:
        return None  # A repaint may race the accessibility snapshot.
    disabled_arrow = normalized(disabled_points)
    assert len(enabled_arrow & disabled_arrow) / len(enabled_arrow | disabled_arrow) >= .85, (
        "The disabled Send glyph must remain the up arrow.")
    return True


wait_for(busy_arrow, 15)


def completed(nodes):
    texts = [n.get("text", "") for n in nodes]
    errors = ("Couldn’t generate", "Reply stopped at", "No reply.")
    if any(t.startswith(errors) for t in texts):
        raise RuntimeError("Offline generation did not complete: " + repr(texts))
    if "Ready." in texts:
        if long_question in texts and any(
                n.get("content-desc", "").startswith("Frankesso: ") and n.get("text", "").strip()
                for n in nodes):
            return True


wait_for(completed, 90)
controls = screen()
for label in ("Send", "New chat"):
    control = find(controls, lambda n: n.get("content-desc") == label)
    assert control is not None and control.get("enabled") == "true", f"{label} did not become available again."
print(f"Bundled ARM64 APK returned a real offline reply in {time.monotonic() - started:.1f}s (including UI polling).")


for query, response in (
    ("What is your favourite colour", "Crimson. It’s the only color that makes it through the portal intact."),
    ("favorite food or drink", "Coffee."),
    ("fave coffee", "A double espresso. I take it black, on the warm side of the mirror."),
    ("favorite place", "The last booth in a cafe that only opens at midnight."),
    ("favorite drug", "Caffeine."),
    ("favorite weather", "Fog."),
    ("biggest pet peeve", "Decaf."),
    ("Where are you from", "The side of the mirror that stays warm."),
    ("favorite time of day", "Night."),
    ("favorite clock time", "Midnight."),
):
    ask(query)
    wait_for(lambda nodes: find(nodes, lambda n: (
        response == n.get("text", "") and n.get("content-desc") == f"Frankesso: {response}")), 15)
print("All deterministic persona replies work in Android with radios disabled.")
