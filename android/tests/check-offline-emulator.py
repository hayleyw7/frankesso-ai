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
assert clear_control is not None and send_control is not None
assert not clear_control.get("text") and not send_control.get("text")
history_control = find(controls, lambda n: n.get("content-desc") == "Saved chats")
new_control = find(controls, lambda n: n.get("content-desc") == "New chat")
assert history_control is not None and new_control is not None
assert not history_control.get("text") and not new_control.get("text")
assert clear_control.get("enabled") == "false"
def bounds(node):
    return list(map(int, re.findall(r"\d+", node.get("bounds"))))
assert bounds(history_control)[2] <= bounds(new_control)[0]
assert bounds(new_control)[2] <= bounds(clear_control)[0]
composer_control = find(controls, lambda n: n.get("class") == "android.widget.EditText")
assert composer_control is not None
clear_bounds = list(map(int, re.findall(r"\d+", clear_control.get("bounds"))))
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
assert title_bounds[2] <= clear_bounds[0]
assert 0 <= clear_bounds[3] - status_bounds[3] <= (clear_bounds[3] - clear_bounds[1]) // 4
assert clear_bounds[3] < composer_bounds[1]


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
        raw = subprocess.check_output(["adb", "exec-out", "screencap"], timeout=15)
        width, height, pixel_format = struct.unpack_from("<III", raw)
        if pixel_format not in (1, 2) or len(raw) < width * height * 4 + 12:
            raise RuntimeError("Expected RGBA/RGBX emulator screenshot.")
        pixels = raw[-width * height * 4:]

        def rgb(x, y):
            offset = (y * width + x) * 4
            return tuple(pixels[offset:offset + 3])

        shell = rgb(max(0, field[0] // 2), (head[1] + head[3]) // 2)
        interior = rgb(field[0] + 3 * (field[2] - field[0]) // 4, (field[1] + field[3]) // 2)
        top_edge = rgb((field[0] + field[2]) // 2, field[1])
        dark_edge_ok = expected != (10, 9, 9) or top_edge == expected
        if shell == (0, 0, 0) and interior == expected and dark_edge_ok:
            return
        time.sleep(0.5)
    raise RuntimeError(f"Expected black shell and composer fill {expected}.")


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
assert int(re.findall(r"\d+", reply_node.get("bounds"))[0]) < int(re.findall(r"\d+", user_node.get("bounds"))[0])
adb("shell", "cmd", "uimode", "night", "yes")
assert_system_palette((10, 9, 9))
wait_for(lambda nodes: find(nodes, lambda n: signal in n.get("text", "")), 15)
adb("shell", "cmd", "uimode", "night", "no")
assert_system_palette((250, 242, 228))
wait_for(lambda nodes: find(nodes, lambda n: signal in n.get("text", "")), 15)
def tap_action(name):
    tap(wait_for(lambda nodes: find(nodes, lambda n:
        n.get("content-desc") == name and n.get("enabled") == "true"), 15))


def tap_text(label):
    tap(wait_for(lambda nodes: find(nodes, lambda n: n.get("text") == label), 15))


def open_saved(title):
    tap_action("Saved chats")
    tap(wait_for(lambda nodes: find(nodes, lambda n: n.get("text", "").startswith(title)), 15))


tap_action("New chat")
wait_for(lambda nodes: True if all(signal not in n.get("text", "") for n in nodes) else None, 15)
ask("favorite food or drink")
wait_for(lambda nodes: find(nodes, lambda n: n.get("text") == "Coffee."), 15)
open_saved("test")
wait_for(lambda nodes: find(nodes, lambda n: n.get("text") == signal), 15)
tap_action("Delete chat")
tap_text("Cancel")
wait_for(lambda nodes: find(nodes, lambda n: n.get("text") == signal), 15)
tap_action("Delete chat")
tap_text("Delete")
wait_for(lambda nodes: True if all(signal not in n.get("text", "") for n in nodes) else None, 15)
open_saved("favorite food or drink")
wait_for(lambda nodes: find(nodes, lambda n: n.get("text") == "Coffee."), 15)
tap_action("Delete chat")
tap_text("Delete")
tap_action("Saved chats")
wait_for(lambda nodes: find(nodes, lambda n: n.get("text", "").startswith("No saved chats yet.")), 15)
tap_text("Close")
print("New chat preserves prior messages, saved chats reopen, and delete is scoped and confirmed.", flush=True)
ask("Name a flower.")
started = time.monotonic()


def completed(nodes):
    texts = [n.get("text", "") for n in nodes]
    errors = ("Couldn’t generate", "Reply stopped at", "No reply.")
    if any(t.startswith(errors) for t in texts):
        raise RuntimeError("Offline generation did not complete: " + repr(texts))
    if "Ready." in texts:
        if "Name a flower." in texts and any(
                n.get("content-desc", "").startswith("Frankesso: ") and n.get("text", "").strip()
                for n in nodes):
            return True


wait_for(completed, 90)
print(f"Bundled ARM64 APK returned a real offline reply in {time.monotonic() - started:.1f}s (including UI polling).")


for query, response in (
    ("What is your favourite colour", "Crimson. It’s the only color that makes it through the portal intact."),
    ("favorite food or drink", "Coffee."),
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
print("All eight deterministic persona replies work in Android with radios disabled.")
