"""The Shortcut Viewer docker: the keyboard plus text panels for the focused key,
mouse/pen inputs and the active tool's modifier keys."""
import html
import os

from krita import DockWidget, Krita
from PyQt5.QtCore import QCoreApplication, QStandardPaths, Qt, QTimer
from PyQt5.QtWidgets import (QApplication, QDockWidget, QHBoxLayout, QLabel, QScrollArea,
                             QToolButton, QVBoxLayout, QWidget)

from .bindings import MACOS, TOOL_MODIFIERS, Bindings, chord_text, find_profile
from .keyboard import KeyboardWidget, layer_colour
from .layout import MAC, MOD_MASK, mods_text

_POLL_MS = 50
_TOOL_EVERY = 4  # check the active tool every 4th poll


def _esc(text):
    return html.escape(text, quote=False)


def _coloured(text, mods):
    if not mods:
        return _esc(text)
    return "<span style='color:%s'>%s</span>" % (layer_colour(mods).name(), _esc(text))


def profile_dirs():
    """Where canvas input profiles live: the user's resource folder first, then Krita's own."""
    app_dir = QCoreApplication.applicationDirPath()
    dirs = [os.path.join(Krita.instance().getAppDataLocation(), "input"),
            os.path.join(app_dir, "..", "Resources", "krita", "input"),  # macOS app bundle
            os.path.join(app_dir, "..", "share", "krita", "input")]      # Windows, Linux
    dirs += [os.path.join(p, "krita", "input")
             for p in QStandardPaths.standardLocations(QStandardPaths.GenericDataLocation)]
    return dirs


def active_tool():
    """Id of the checked tool button in the toolbox, e.g. 'KisToolTransform'.
    Krita's Python API has no call for the current tool."""
    window = Krita.instance().activeWindow()
    if window is None:
        return None
    box = window.qwindow().findChild(QDockWidget, "ToolBox")
    if box is None:
        return None
    for button in box.findChildren(QToolButton):
        if button.isChecked():
            return button.objectName()
    return None


class ShortcutViewerDocker(DockWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Shortcut Viewer")
        self.keyboard = KeyboardWidget()
        self.header = QLabel()
        reload_button = QToolButton()
        reload_button.setText("Reload")
        reload_button.setToolTip("Read Krita's shortcuts and canvas input profile again")
        reload_button.clicked.connect(self.reload)
        self.details, self.mouse, self.tool = QLabel(), QLabel(), QLabel()
        for label in (self.header, self.details, self.mouse, self.tool):
            label.setWordWrap(True)
            label.setTextFormat(Qt.RichText)
            label.setAlignment(Qt.AlignTop | Qt.AlignLeft)

        top = QHBoxLayout()
        top.addWidget(self.header, 1)
        top.addWidget(reload_button)
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.addLayout(top)
        layout.addWidget(self.keyboard)
        for label in (self.details, self.mouse, self.tool):
            layout.addWidget(label)
        layout.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setWidget(body)
        self.setWidget(scroll)

        self.tool_id = None
        self.ticks = 0
        self.timer = QTimer(self)
        self.timer.setInterval(_POLL_MS)
        self.timer.timeout.connect(self.poll)
        self.keyboard.changed.connect(self.update_text)
        notifier = Krita.instance().notifier()
        notifier.setActive(True)
        notifier.configurationChanged.connect(self.reload)
        notifier.windowCreated.connect(self.reload)

    def canvasChanged(self, canvas):
        pass

    def showEvent(self, event):
        super().showEvent(event)
        self.reload()
        self.timer.start()

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def reload(self):
        app = Krita.instance()
        bindings = Bindings()
        bindings.add_actions(app.actions())
        profile = find_profile(app.readSetting("", "currentInputProfile", "Krita Default"),
                               profile_dirs())
        if profile:
            bindings.add_canvas(profile)
        if MAC:
            bindings.add_macos()
        self.keyboard.set_bindings(bindings)

    def poll(self):
        self.keyboard.set_held(int(QApplication.queryKeyboardModifiers()) & MOD_MASK)
        self.ticks += 1
        if self.ticks % _TOOL_EVERY == 0:
            tool = active_tool()
            if tool != self.tool_id:
                self.tool_id = tool
                self.reload()  # the new tool's own shortcuts are enabled now

    # --- text panels ---------------------------------------------------------------------------

    def update_text(self):
        kb = self.keyboard
        layer = kb.layer()
        name = mods_text(layer) or "No modifier"
        if kb.fn:
            name += " + fn"
        self.header.setText("<b>%s</b> &nbsp;<small>hold or click modifier keys</small>"
                            % _coloured(name, layer))
        key = kb.focus_key()
        self.details.setText(self.key_text(key) if key else self.unplaced_text(layer))
        self.mouse.setText(self.mouse_text(layer))
        self.tool.setText(self.tool_text(layer))

    def key_text(self, key):
        rows = []
        for qt, prefix in ((key.qt, ""), (key.fn, "fn ")):
            if qt is None:
                continue
            layers = self.keyboard.bindings.keys.get(qt, {})
            for mods in sorted(layers, key=lambda m: (bin(m).count("1"), m)):
                for b in layers[mods]:
                    text = b.text + (" (%s)" % b.mouse if b.mouse else "")
                    shown = ("<span style='color:gray'>%s</span>" % _esc(text)
                             if b.kind == MACOS else _coloured(text, mods))
                    rows.append("<tr><td><b>%s</b>&nbsp;&nbsp;</td><td>%s</td></tr>"
                                % (_esc(prefix + chord_text(qt, mods)), shown))
        if not rows:
            return "<b>%s</b>: nothing bound" % _esc(key.label)
        return "<b>%s</b><table>%s</table>" % (_esc(key.label), "".join(rows))

    def unplaced_text(self, layer):
        text = "<small>Hover a key for everything bound to it; click to pin it.</small>"
        items = [(chord, name) for mods, chord, name in self.keyboard.bindings.unplaced
                 if mods == layer]
        if items:
            text += "<br><b>Keys this keyboard doesn't have:</b> " + ", ".join(
                "%s <i>%s</i>" % (_esc(chord), _esc(name)) for chord, name in items)
        return text

    def mouse_text(self, layer):
        prefix = mods_text(layer) + " + " if layer else ""
        items = [(how, name) for mods, how, name in self.keyboard.bindings.mouse if mods == layer]
        if not items:
            return ""
        return "<b>Mouse &amp; pen</b><br>" + "<br>".join(
            "%s: %s" % (_esc(prefix + how), _coloured(name, layer)) for how, name in items)

    def tool_text(self, layer):
        entry = TOOL_MODIFIERS.get(self.tool_id)
        if entry is None:
            return ""
        title, rows = entry
        lines = []
        for mods, text in rows:
            line = "%s %s" % (_esc(mods_text(mods)), _esc(text))
            lines.append("<b>%s</b>" % _coloured(mods_text(mods) + " " + text, mods)
                         if mods == layer else line)
        return "<b>%s tool</b><br>%s" % (_esc(title), "<br>".join(lines))
