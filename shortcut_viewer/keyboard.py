"""The keyboard drawing: one keycap per key, labelled with what it does on the current layer."""
from PyQt5.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QBrush, QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QPolygonF
from PyQt5.QtWidgets import QSizePolicy, QWidget

from .bindings import ACTION, CANVAS, MACOS, Bindings
from .layout import ALT, CTRL, HEIGHT, KEYS, META, SHIFT, WIDTH

# Text colour per modifier, after the Krita 2.8 cheat sheet; combinations blend these.
_MOD_COLOURS = {SHIFT: (245, 196, 0), CTRL: (70, 160, 255), ALT: (255, 90, 90), META: (90, 210, 110)}
_BASE_TEXT = QColor(230, 230, 230)
_KEY_FILL = QColor(28, 28, 28)
_KEY_EDGE = QColor(70, 70, 70)
_LEGEND = QColor(150, 150, 150)
_ACTIVE_FILL = QColor(52, 82, 130)
_HOVER_EDGE = QColor(255, 255, 255)
_PINNED_EDGE = QColor(255, 213, 74)
_CONFLICT_EDGE = QColor(255, 77, 77)
_MACOS_HATCH = QColor(255, 255, 255, 45)
_MACOS_TEXT = QColor(160, 160, 160)

_GAP = 0.07       # space between keycaps, in key units
_ICON_BELOW = 44  # below this key size in px, draw the action icon instead of its name


def wrap_text(metrics, text, width, max_lines):
    """Word-wrap into at most `max_lines` lines; a line that doesn't fit ends in '…'."""
    words, lines = text.split(), []
    while words and len(lines) < max_lines:
        line = words.pop(0)
        while words and metrics.horizontalAdvance(line + " " + words[0]) <= width:
            line += " " + words.pop(0)
        lines.append(line)
    if words and lines:
        lines[-1] += " " + " ".join(words)
    return [metrics.elidedText(line, Qt.ElideRight, width) for line in lines]


def layer_colour(mods):
    colours = [c for m, c in _MOD_COLOURS.items() if mods & m]
    if not colours:
        return _BASE_TEXT
    return QColor(*(sum(c[i] for c in colours) // len(colours) for i in range(3)))


class KeyboardWidget(QWidget):
    changed = pyqtSignal()  # layer, hovered or pinned key changed

    def __init__(self, parent=None):
        super().__init__(parent)
        self.bindings = Bindings()
        self.held = 0      # modifiers physically held
        self.latched = 0   # modifiers locked on by clicking their keycap
        self.fn = False    # fn locked on (Qt cannot see the physical fn key)
        self.hovered = None
        self.pinned = None
        self.setMouseTracking(True)
        sp = QSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        sp.setHeightForWidth(True)
        self.setSizePolicy(sp)
        self.setMinimumWidth(240)

    # --- state ---------------------------------------------------------------------------------

    def layer(self):
        return self.held | self.latched

    def focus_key(self):
        """The pinned or hovered key, if it is one that can have bindings."""
        key = self.pinned or self.hovered
        return key if key is not None and key.qt is not None else None

    def set_bindings(self, bindings):
        self.bindings = bindings
        self.update()
        self.changed.emit()

    def set_held(self, mods):
        if mods != self.held:
            self.held = mods
            self.update()
            self.changed.emit()

    def bindings_on(self, key):
        qt = key.fn if self.fn and key.fn else key.qt
        return self.bindings.at(qt, self.layer()) if qt is not None else []

    # --- geometry ------------------------------------------------------------------------------

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return int(width * HEIGHT / WIDTH) + 2

    def _unit(self):
        return min(self.width() / WIDTH, self.height() / HEIGHT)

    def _to_px(self, key, unit):
        """The keycap's face in pixels; for the ISO Return only its top row, where the text goes."""
        r = QRectF(key.rect)
        if key.poly is not None:
            r.setHeight(1.0)
        return QRectF(r.x() * unit + _GAP * unit / 2, r.y() * unit + _GAP * unit / 2,
                      r.width() * unit - _GAP * unit, r.height() * unit - _GAP * unit)

    def _path(self, key, unit):
        path = QPainterPath()
        if key.poly is not None:
            # ISO Return: an L shape, inset like the other keys.
            g = _GAP / 2
            r = key.rect
            x0, x1, xm = r.left() + g, r.right() - g, key.poly.at(3).x() + g
            y0, ym, y1 = r.top() + g, r.top() + 1 - g, r.bottom() - g
            points = [(x0, y0), (x1, y0), (x1, y1), (xm, y1), (xm, ym), (x0, ym)]
            path.addPolygon(QPolygonF([QPointF(x * unit, y * unit) for x, y in points]))
            path.closeSubpath()
        else:
            radius = unit * 0.09
            path.addRoundedRect(self._to_px(key, unit), radius, radius)
        return path

    def key_at(self, pos):
        unit = self._unit()
        if unit <= 0:
            return None
        point = QPointF(pos.x() / unit, pos.y() / unit)
        return next((k for k in KEYS if k.contains(point)), None)

    # --- painting ------------------------------------------------------------------------------

    def paintEvent(self, event):
        unit = self._unit()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        legend_font = QFont(self.font())
        legend_font.setPixelSize(max(7, int(unit * 0.2)))
        text_font = QFont(self.font())
        text_font.setPixelSize(max(7, int(unit * 0.17)))
        layer = self.layer()
        colour = layer_colour(layer)
        for key in KEYS:
            self._paint_key(painter, key, unit, layer, colour, legend_font, text_font)

    def _paint_key(self, painter, key, unit, layer, colour, legend_font, text_font):
        path = self._path(key, unit)
        active = (key.mod and layer & key.mod) or (key.fn_toggle and self.fn)
        painter.fillPath(path, _ACTIVE_FILL if active else _KEY_FILL)

        found = self.bindings_on(key)
        actions = [b for b in found if b.kind == ACTION]
        if any(b.kind == MACOS for b in found):
            painter.fillPath(path, QBrush(_MACOS_HATCH, Qt.BDiagPattern))

        edge, width = _KEY_EDGE, 1.0
        if len(actions) > 1:
            edge, width = _CONFLICT_EDGE, 2.0
        if key is self.hovered:
            edge, width = _HOVER_EDGE, 2.0
        if key is self.pinned:
            edge, width = _PINNED_EDGE, 2.0
        painter.strokePath(path, QPen(edge, width))

        box = self._to_px(key, unit)
        pad = unit * 0.08
        inner = box.adjusted(pad, pad * 0.6, -pad, -pad * 0.6)
        painter.setFont(legend_font)
        painter.setPen(_LEGEND)
        legend = key.label
        if self.fn and key.fn:
            legend = "fn " + key.label
        painter.drawText(inner, Qt.AlignLeft | Qt.AlignTop, legend)
        if not found:
            return

        body = inner.adjusted(0, legend_font.pixelSize() + pad * 0.5, 0, 0)
        if unit < _ICON_BELOW:
            # Too small for text: the action's icon, or a dot (hover the key for names).
            icon = next((b.icon for b in actions if b.icon is not None and not b.icon.isNull()), None)
            side = min(body.width(), body.height())
            if icon is not None:
                icon.paint(painter, QRectF(body.center().x() - side / 2, body.top(), side, side).toRect())
            else:
                dot = side * 0.35
                painter.setPen(Qt.NoPen)
                painter.setBrush(_MACOS_TEXT if not actions and found[0].kind == MACOS else colour)
                painter.drawEllipse(QPointF(body.center().x(), body.top() + side / 2), dot, dot)
            return

        y = body.top()
        for b in found:
            font = QFont(text_font)
            font.setItalic(b.kind == CANVAS)
            metrics = QFontMetricsF(font)
            room = int((body.bottom() - y) // metrics.height())
            if room < 1:
                break
            painter.setFont(font)
            painter.setPen(_MACOS_TEXT if b.kind == MACOS else colour)
            for line in wrap_text(metrics, b.label(), body.width(), room):
                painter.drawText(QPointF(body.left(), y + metrics.ascent()), line)
                y += metrics.height()

    # --- interaction ---------------------------------------------------------------------------

    def mouseMoveEvent(self, event):
        key = self.key_at(event.pos())
        if key is not self.hovered:
            self.hovered = key
            self.update()
            self.changed.emit()

    def leaveEvent(self, event):
        if self.hovered is not None:
            self.hovered = None
            self.update()
            self.changed.emit()

    def mousePressEvent(self, event):
        key = self.key_at(event.pos())
        if key is None or event.button() != Qt.LeftButton:
            return
        if key.mod:
            self.latched ^= key.mod
        elif key.fn_toggle:
            self.fn = not self.fn
        elif key.qt is not None:
            self.pinned = None if key is self.pinned else key
        self.update()
        self.changed.emit()
