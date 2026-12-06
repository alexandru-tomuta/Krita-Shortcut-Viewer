"""Run with the Python bundled in Krita (it has PyQt5); see README."""
import os
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PyQt5.QtCore import Qt  # noqa: E402
from PyQt5.QtGui import QKeySequence  # noqa: E402
from PyQt5.QtWidgets import QAction, QApplication  # noqa: E402

from shortcut_viewer.bindings import Bindings  # noqa: E402
from shortcut_viewer.keyboard import wrap_text  # noqa: E402
from shortcut_viewer.layout import CTRL, SHIFT  # noqa: E402

APP = QApplication.instance() or QApplication([])

PROFILE = """[General]
name=Test
version=6

[Pan Canvas]
0={0;5;[];0;0;2}
1={0;2;[20];1;0;0}
2={0;2;[];4;0;0}

[Select Layer]
0={1;2;[1000020,52];1;0;0}

[Alternate Invocation]
5={4;2;[1000021];1;0;0}

[Zoom Canvas]
12={4;1;[31];0;0;0}
4={3;3;[];0;2;0}
"""


def action(name, *sequences):
    a = QAction(name)
    a.setObjectName(name)
    a.setShortcuts([QKeySequence(s) for s in sequences])
    return a


class BindingsTest(unittest.TestCase):
    def test_actions_land_on_their_key_and_modifiers(self):
        b = Bindings()
        redo = action("&Redo", "Ctrl+Shift+Z")
        b.add_actions([redo, redo,  # listed twice, shown once
                       action("Zoom In...", "Ctrl++"),
                       action("Clear", "Del"),
                       action("New Layer", "Ins"),
                       action("Keypad", QKeySequence(int(Qt.KeypadModifier) | Qt.Key_5))])

        self.assertEqual([x.text for x in b.at(Qt.Key_Z, CTRL | SHIFT)], ["Redo"])
        # "+" is typed with Shift on the "=" key.
        self.assertEqual([x.text for x in b.at(Qt.Key_Equal, CTRL | SHIFT)], ["Zoom In"])
        # Forward delete is fn+delete on this keyboard, so it is placed, not unplaced.
        self.assertEqual([x.text for x in b.at(Qt.Key_Delete, 0)], ["Clear"])
        self.assertEqual(sorted(name for _, _, name in b.unplaced), ["Keypad", "New Layer"])

    def test_tool_actions_only_while_their_tool_is_active(self):
        to_path, bold = action("To Path", "P"), action("Bold", "Ctrl+B")
        for a in (to_path, bold):
            a.setProperty("tool_action", True)
        to_path.setEnabled(False)  # its tool is not active
        b = Bindings()
        b.add_actions([to_path, bold, action("Color Sampler", "P")])

        self.assertEqual([x.text for x in b.at(Qt.Key_P, 0)], ["Color Sampler"])
        self.assertEqual([x.text for x in b.at(Qt.Key_B, CTRL)], ["Bold"])

    def test_canvas_profile(self):
        b = Bindings()
        b.add_canvas(PROFILE)

        pan = b.at(Qt.Key_Space, 0)
        self.assertEqual([(x.text, x.mouse) for x in pan], [("Pan", "left button")])
        self.assertEqual([x.text for x in b.at(Qt.Key_R, SHIFT)], ["Add top layer to selection"])
        self.assertEqual([x.text for x in b.at(Qt.Key_1, 0)], ["Zoom 100%"])
        self.assertCountEqual(b.mouse, [(CTRL, "left button", "Sample FG colour (image)"),
                                        (0, "middle button", "Pan"),
                                        (0, "wheel down", "Zoom out from cursor")])


class _OneUnitPerChar:
    def horizontalAdvance(self, text):
        return len(text)

    def elidedText(self, text, mode, width):
        return text if len(text) <= width else text[:int(width) - 1] + "…"


class WrapTest(unittest.TestCase):
    def test_wraps_on_words_and_elides_what_does_not_fit(self):
        m = _OneUnitPerChar()
        self.assertEqual(wrap_text(m, "Fill Tool", 12, 3), ["Fill Tool"])
        self.assertEqual(wrap_text(m, "Set Foreground and Background", 12, 2), ["Set", "Foreground …"])
        self.assertEqual(wrap_text(m, "Rectangular Selection", 8, 1), ["Rectang…"])


if __name__ == "__main__":
    unittest.main()
