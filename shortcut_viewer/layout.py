"""Apple Magic Keyboard (ISO, no numpad) with U.S. input-source legends.

Geometry is in key units: 1.0 = one letter key. The keyboard is 14.5 units wide.
"""
import sys

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QPolygonF

MAC = sys.platform == "darwin"

SHIFT = int(Qt.ShiftModifier)
CTRL = int(Qt.ControlModifier)  # the Command key on macOS
ALT = int(Qt.AltModifier)       # Option on macOS
META = int(Qt.MetaModifier)     # the Control key on macOS
MOD_MASK = SHIFT | CTRL | ALT | META

WIDTH = 14.5
HEIGHT = 5.6
F_ROW_HEIGHT = 0.6

if MAC:
    _MOD_NAMES = [(META, "⌃"), (ALT, "⌥"), (SHIFT, "⇧"), (CTRL, "⌘")]
    _MOD_SEP = ""
else:
    _MOD_NAMES = [(CTRL, "Ctrl"), (ALT, "Alt"), (SHIFT, "Shift"), (META, "Meta")]
    _MOD_SEP = "+"


def mods_text(mods):
    """Modifier glyphs in platform order, e.g. '⌥⇧⌘' on macOS or 'Ctrl+Shift' elsewhere."""
    return _MOD_SEP.join(name for mask, name in _MOD_NAMES if mods & mask)


class Key:
    """One keycap. `qt` is the Qt key it types, `fn` the key it types with fn held,
    `mod` the modifier it is (if any), `fn_toggle` marks the fn key itself."""

    def __init__(self, qt, label, x, y, w=1.0, h=1.0):
        self.qt, self.label = qt, label
        self.rect = QRectF(x, y, w, h)
        self.fn = None
        self.mod = 0
        self.fn_toggle = False
        self.poly = None  # set for the L-shaped ISO Return key

    def contains(self, point):
        if self.poly is not None:
            return self.poly.containsPoint(point, Qt.OddEvenFill)
        return self.rect.contains(point)


def _row(y, h, spec, x=0.0):
    keys = []
    for item in spec:
        qt, label = item[0], item[1]
        w = item[2] if len(item) > 2 else 1.0
        keys.append(Key(qt, label, x, y, w, h))
        x += w
    return keys


def _letters(chars):
    return [(getattr(Qt, "Key_" + c), c) for c in chars]


def _build():
    r1, r2, r3, r4, r5 = (F_ROW_HEIGHT + i for i in range(5))
    keys = []
    keys += _row(0, F_ROW_HEIGHT, [(Qt.Key_Escape, "esc", 1.5)]
                 + [(getattr(Qt, "Key_F%d" % i), "F%d" % i) for i in range(1, 13)]
                 + [(None, "")])  # Touch ID
    keys += _row(r1, 1, [(Qt.Key_section, "§")] + _letters("1234567890")
                 + [(Qt.Key_Minus, "-"), (Qt.Key_Equal, "="), (Qt.Key_Backspace, "delete", 1.5)])
    keys += _row(r2, 1, [(Qt.Key_Tab, "tab", 1.5)] + _letters("QWERTYUIOP")
                 + [(Qt.Key_BracketLeft, "["), (Qt.Key_BracketRight, "]")])
    keys += _row(r3, 1, [(Qt.Key_CapsLock, "caps lock", 1.75)] + _letters("ASDFGHJKL")
                 + [(Qt.Key_Semicolon, ";"), (Qt.Key_Apostrophe, "'"), (Qt.Key_Backslash, "\\")])
    keys += _row(r4, 1, [(Qt.Key_Shift, "shift", 1.25), (Qt.Key_QuoteLeft, "`")]
                 + _letters("ZXCVBNM")
                 + [(Qt.Key_Comma, ","), (Qt.Key_Period, "."), (Qt.Key_Slash, "/"),
                    (Qt.Key_Shift, "shift", 2.25)])
    keys += _row(r5, 1, [(None, "fn"), (Qt.Key_Meta, "control"), (Qt.Key_Alt, "option"),
                         (Qt.Key_Control, "command", 1.25), (Qt.Key_Space, "space", 5.0),
                         (Qt.Key_Control, "command", 1.25), (Qt.Key_Alt, "option"),
                         (Qt.Key_Left, "←")])
    keys.append(Key(Qt.Key_Up, "↑", 12.5, r5, 1, 0.5))
    keys.append(Key(Qt.Key_Down, "↓", 12.5, r5 + 0.5, 1, 0.5))
    keys.append(Key(Qt.Key_Right, "→", 13.5, r5))

    ret = Key(Qt.Key_Return, "return", 13.5, r2, 1.0, 2.0)
    ret.poly = QPolygonF([QPointF(13.5, r2), QPointF(14.5, r2), QPointF(14.5, r4),
                          QPointF(13.75, r4), QPointF(13.75, r3), QPointF(13.5, r3)])
    keys.append(ret)

    # Which Qt modifier each modifier keycap produces: Qt swaps Command and Control on macOS.
    mod_of = {Qt.Key_Shift: SHIFT, Qt.Key_Alt: ALT,
              Qt.Key_Control: CTRL if MAC else META,  # command keycap
              Qt.Key_Meta: META if MAC else CTRL}     # control keycap
    fn_keys = {Qt.Key_Backspace: Qt.Key_Delete, Qt.Key_Return: Qt.Key_Enter,
               Qt.Key_Left: Qt.Key_Home, Qt.Key_Right: Qt.Key_End,
               Qt.Key_Up: Qt.Key_PageUp, Qt.Key_Down: Qt.Key_PageDown}
    for k in keys:
        if k.qt in mod_of:
            k.mod, k.qt = mod_of[k.qt], None
        k.fn = fn_keys.get(k.qt)
        k.fn_toggle = k.label == "fn"
    return keys


KEYS = _build()

# Every Qt key a binding can be drawn on (directly or with fn held).
PLACEABLE = {k.qt for k in KEYS if k.qt is not None} | {k.fn for k in KEYS if k.fn is not None}

# Shifted characters of the U.S. input source, folded onto the key that types them.
SHIFTED = {
    Qt.Key_Exclam: Qt.Key_1, Qt.Key_At: Qt.Key_2, Qt.Key_NumberSign: Qt.Key_3,
    Qt.Key_Dollar: Qt.Key_4, Qt.Key_Percent: Qt.Key_5, Qt.Key_AsciiCircum: Qt.Key_6,
    Qt.Key_Ampersand: Qt.Key_7, Qt.Key_Asterisk: Qt.Key_8, Qt.Key_ParenLeft: Qt.Key_9,
    Qt.Key_ParenRight: Qt.Key_0, Qt.Key_Underscore: Qt.Key_Minus, Qt.Key_Plus: Qt.Key_Equal,
    Qt.Key_BraceLeft: Qt.Key_BracketLeft, Qt.Key_BraceRight: Qt.Key_BracketRight,
    Qt.Key_Bar: Qt.Key_Backslash, Qt.Key_Colon: Qt.Key_Semicolon,
    Qt.Key_QuoteDbl: Qt.Key_Apostrophe, Qt.Key_Less: Qt.Key_Comma,
    Qt.Key_Greater: Qt.Key_Period, Qt.Key_Question: Qt.Key_Slash,
    Qt.Key_AsciiTilde: Qt.Key_QuoteLeft, Qt.Key_plusminus: Qt.Key_section,
    Qt.Key_Backtab: Qt.Key_Tab,
}
