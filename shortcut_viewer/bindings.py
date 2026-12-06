"""What each key does: Krita's configured shortcuts and canvas inputs, plus fixed tables
for macOS-reserved shortcuts and tool modifier keys."""
import configparser
import os

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QKeySequence

from .layout import ALT, CTRL, META, MOD_MASK, PLACEABLE, SHIFT, SHIFTED

ACTION, CANVAS, MACOS = "action", "canvas", "macos"


class Binding:
    def __init__(self, text, kind, icon=None, mouse=""):
        self.text, self.kind, self.icon, self.mouse = text, kind, icon, mouse

    def label(self):
        """Short text for a keycap."""
        return "%s (%s)" % (self.text, self.mouse.split()[0]) if self.mouse else self.text


def chord_text(key, mods):
    return QKeySequence(key | mods).toString(QKeySequence.NativeText)


class Bindings:
    def __init__(self):
        self.keys = {}      # qt key -> {modifiers: [Binding]}
        self.mouse = []     # (modifiers, "left button", name): canvas inputs needing no other key
        self.unplaced = []  # (modifiers, shortcut text, name): keys this keyboard doesn't have

    def at(self, key, mods):
        return self.keys.get(key, {}).get(mods, [])

    def add(self, key, mods, binding):
        if key in SHIFTED:
            key, mods = SHIFTED[key], mods | SHIFT
        if key in PLACEABLE:
            self.keys.setdefault(key, {}).setdefault(mods, []).append(binding)
        else:
            self.unplaced.append((mods, chord_text(key, mods), binding.text))

    def add_actions(self, actions):
        seen = set()
        for action in actions:
            name = action.objectName()
            if name in seen or is_inactive_tool_action(action):
                continue
            seen.add(name)
            text = clean_text(action.text()) or name
            for seq in action.shortcuts():
                if seq.isEmpty() or not seq.toString():
                    continue
                combo = int(seq[0])
                key = combo & ~int(Qt.KeyboardModifierMask)
                mods = combo & int(Qt.KeyboardModifierMask)
                label = text + " …" if seq.count() > 1 else text
                if mods & int(Qt.KeypadModifier):  # no numpad on this keyboard
                    self.unplaced.append((mods & MOD_MASK, seq.toString(QKeySequence.NativeText), label))
                    continue
                self.add(key, mods & MOD_MASK, Binding(label, ACTION, action.icon()))

    def add_canvas(self, profile_text):
        for action, index, kind, keys, buttons, wheel in parse_profile(profile_text):
            how = _mouse_text(kind, buttons, wheel)
            if how is None:
                continue
            mods, others = 0, []
            for k in keys:
                if k in _MOD_KEYS:
                    mods |= _MOD_KEYS[k]
                else:
                    others.append(k)
            name = canvas_name(action, index)
            if others:
                self.add(others[-1], mods, Binding(name, CANVAS, mouse=how))
            elif how:
                self.mouse.append((mods, how, name))

    def add_macos(self):
        for key, mods, text in MACOS_RESERVED:
            self.add(key, mods, Binding("macOS: " + text, MACOS))


def is_inactive_tool_action(action):
    """Actions that belong to one tool (the path tool's P = To Path, the text tool's ⌘B = Bold)
    carry a `tool_action` property, and Krita enables them only while that tool is active."""
    return (bool(action.property("tool_action")) and not action.property("always_enabled")
            and not action.isEnabled())


def clean_text(text):
    """Menu text without mnemonics or trailing ellipsis: '&Save As...' -> 'Save As'."""
    text = text.replace("&&", "\0").replace("&", "").replace("\0", "&")
    return text.rstrip(".…").strip()


# --- Canvas input profiles (Settings > Configure Krita > Canvas Input Settings) ---------------

_KEY_COMBO, _MOUSE_BUTTON, _MOUSE_WHEEL = 1, 2, 3
_MOD_KEYS = {int(Qt.Key_Shift): SHIFT, int(Qt.Key_Control): CTRL,
             int(Qt.Key_Alt): ALT, int(Qt.Key_Meta): META}
_BUTTONS = [(1, "left"), (2, "right"), (4, "middle"), (8, "back"), (16, "forward")]
_WHEEL = {1: "wheel up", 2: "wheel down", 3: "wheel left", 4: "wheel right"}


def _mouse_text(kind, buttons, wheel):
    """'' for keyboard-only inputs, a mouse description, or None for inputs not shown."""
    if kind == _KEY_COMBO:
        return ""
    if kind == _MOUSE_BUTTON:
        names = [name for bit, name in _BUTTONS if buttons & bit]
        return "+".join(names) + " button" if names else None
    if kind == _MOUSE_WHEEL:
        return _WHEEL.get(wheel)
    return None  # touch and native gestures


def parse_profile(text):
    """Yield (action, index, type, keys, buttons, wheel) from a Krita .profile file.

    Entries look like `1={0;2;[20];1;0;0}`: shortcut index, type, Qt keys, mouse buttons,
    wheel direction, gesture; all numbers are hexadecimal."""
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.optionxform = str
    try:
        parser.read_string(text)
    except configparser.Error:
        return
    for section in parser.sections():
        if section == "General":
            continue
        for _, value in parser.items(section):
            value = value.strip()
            if not (value.startswith("{") and value.endswith("}")):
                continue
            parts = value[1:-1].split(";")
            try:
                keys = [int(k, 16) for k in parts[2].strip("[]").split(",") if k]
                yield (section, int(parts[0], 16), int(parts[1], 16), keys,
                       int(parts[3], 16), int(parts[4], 16))
            except (IndexError, ValueError):
                continue


def profile_name(text):
    for line in text.splitlines():
        if line.startswith("name="):
            return line[5:].strip()
    return None


def find_profile(name, dirs):
    """Text of the first .profile named `name` in `dirs` (earlier dirs win)."""
    for folder in dirs:
        try:
            files = sorted(f for f in os.listdir(folder) if f.endswith(".profile"))
        except OSError:
            continue
        for f in files:
            try:
                with open(os.path.join(folder, f), encoding="utf-8") as fh:
                    text = fh.read()
            except OSError:
                continue
            if profile_name(text) == name:
                return text
    return None


# Names of each canvas input shortcut index, from Krita's libs/ui/input/*_action.cpp.
_CANVAS_NAMES = {
    "Tool Invocation": ["Use tool", "Confirm", "Cancel", "Line tool", "Ellipse tool",
                        "Rectangle tool", "Move tool", "Fill tool", "Gradient tool",
                        "Measure tool", "Elliptical selection", "Rectangular selection",
                        "Contiguous selection", "Freehand selection", "Use tool, other colour"],
    "Temporary Straight Ruler": ["Straight ruler", "Straight ruler, snap angle"],
    "Alternate Invocation": ["Tool primary alt. mode", "Tool secondary alt. mode",
                             "Sample FG colour (layer)", "Sample BG colour (layer)",
                             "Sample FG colour (image)", "Sample BG colour (image)",
                             "Tool tertiary alt. mode",
                             "Sample FG colour (group)", "Sample BG colour (group)"],
    "Change Primary Setting": ["Change size", "Change size, snap"],
    "Pan Canvas": ["Pan", "Pan left", "Pan right", "Pan up", "Pan down"],
    "Rotate Canvas": ["Rotate", "Rotate in steps", "Rotate left", "Rotate right", "Reset rotation"],
    "Zoom Canvas": ["Zoom", "Zoom in steps", "Zoom in to cursor", "Zoom out from cursor",
                    "Zoom 100%", "Fit to view", "Fit to width", "Zoom at cursor",
                    "Zoom at cursor in steps", "Fit to height", "Zoom in", "Zoom out"],
    "Show Popup Widget": ["Popup palette"],
    "Exposure or Gamma": ["Exposure", "Gamma", "Exposure +0.5", "Exposure −0.5", "Gamma +0.5",
                          "Gamma −0.5", "Exposure +0.2", "Exposure −0.2", "Gamma +0.2",
                          "Gamma −0.2", "Reset exposure and gamma"],
    "Switch Time": ["Next frame", "Previous frame"],
    "Zoom and Rotate Canvas": ["Pan, zoom, rotate", "Pan, zoom, rotate in steps",
                               "Pan, zoom in steps, rotate", "Pan, zoom and rotate in steps",
                               "Zoom, rotate", "Zoom, rotate in steps",
                               "Zoom in steps, rotate", "Zoom and rotate in steps"],
    "Toggle Canvas Only": ["Canvas only"],
}
# Select Layer packs (layer mode << 8 | add-to-selection) into its index.
_SELECT_LAYER = {0x000: "Select top layer", 0x001: "Add top layer to selection",
                 0x100: "Select all layers here", 0x101: "Add all layers here",
                 0x200: "Pick layer from menu", 0x201: "Add layer from menu"}


def canvas_name(action, index):
    if action == "Select Layer":
        return _SELECT_LAYER.get(index, action)
    names = _CANVAS_NAMES.get(action, [])
    return names[index] if 0 <= index < len(names) else "%s %d" % (action, index)


# --- Fixed tables -------------------------------------------------------------------------------

# Default macOS shortcuts that never reach Krita (CTRL is the Command key, META the Control key).
MACOS_RESERVED = [
    (Qt.Key_Space, CTRL, "Spotlight"),
    (Qt.Key_Space, CTRL | ALT, "Finder search"),
    (Qt.Key_Space, META, "previous input source"),
    (Qt.Key_Space, META | ALT, "next input source"),
    (Qt.Key_Space, META | CTRL, "emoji & symbols"),
    (Qt.Key_Tab, CTRL, "app switcher"),
    (Qt.Key_Tab, CTRL | SHIFT, "app switcher"),
    (Qt.Key_QuoteLeft, CTRL, "next window"),
    (Qt.Key_3, CTRL | SHIFT, "screenshot"),
    (Qt.Key_4, CTRL | SHIFT, "screenshot area"),
    (Qt.Key_5, CTRL | SHIFT, "screenshot tools"),
    (Qt.Key_Up, META, "Mission Control"),
    (Qt.Key_Down, META, "app windows"),
    (Qt.Key_Left, META, "Space left"),
    (Qt.Key_Right, META, "Space right"),
    (Qt.Key_Escape, CTRL | ALT, "Force Quit"),
    (Qt.Key_Q, CTRL | META, "lock screen"),
    (Qt.Key_D, CTRL | ALT, "Dock hiding"),
    (Qt.Key_H, CTRL, "hide Krita"),
    (Qt.Key_H, CTRL | ALT, "hide others"),
]

# Modifier keys built into tools (not configurable), from the Krita 5.3 manual.
_SELECT_MODES = [(SHIFT, "before drag: add to selection"), (ALT, "before drag: subtract"),
                 (CTRL, "before drag: replace"), (SHIFT | ALT, "before drag: intersect")]
_SHAPE_DRAG = [(SHIFT, "while dragging: square / circle"),
               (CTRL, "while dragging: grow from centre"),
               (ALT, "while dragging: move"), (CTRL | ALT, "while dragging: rotate")]
TOOL_MODIFIERS = {
    "KisToolSelectRectangular": ("Rectangular Selection", _SELECT_MODES + _SHAPE_DRAG),
    "KisToolSelectElliptical": ("Elliptical Selection", _SELECT_MODES + _SHAPE_DRAG),
    "KisToolSelectPolygonal": ("Polygonal Selection", _SELECT_MODES),
    "KisToolSelectOutline": ("Freehand Selection", _SELECT_MODES),
    "KisToolSelectContiguous": ("Contiguous Selection", _SELECT_MODES),
    "KisToolSelectSimilar": ("Similar Color Selection", _SELECT_MODES),
    "KisToolSelectPath": ("Bezier Curve Selection", _SELECT_MODES),
    "KisToolSelectMagnetic": ("Magnetic Selection", _SELECT_MODES),
    "KritaShape/KisToolRectangle": ("Rectangle", _SHAPE_DRAG),
    "KritaShape/KisToolEllipse": ("Ellipse", _SHAPE_DRAG),
    "KisToolTransform": ("Transform", [
        (SHIFT, "keep aspect ratio"),
        (CTRL, "free corner drag: perspective"),
        (ALT, "moving the pivot: keep it inside the bounds"),
        (CTRL | ALT, "before drag: rotate the bounds")]),
    "KritaTransform/KisToolMove": ("Move", [(SHIFT, "after clicking: horizontal / vertical only")]),
    "KritaShape/KisToolLine": ("Line", [(SHIFT, "while dragging: snap angle to 15°"),
                                        (ALT, "while dragging: move the line")]),
}
