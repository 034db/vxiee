"""Design system : couleurs, icônes SVG, widgets réutilisables."""
import math, random
from collections import deque
from PySide6.QtCore import Qt, QPointF, QRectF, QTimer, QPropertyAnimation, QEasingCurve, QByteArray, QSize, Property
from PySide6.QtGui import QColor, QPainter, QPen, QLinearGradient, QPixmap, QIcon, QFont, QPainterPath, QRadialGradient
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QWidget, QFrame, QVBoxLayout, QHBoxLayout, QLabel, QAbstractButton, QPushButton, QGraphicsOpacityEffect, QGraphicsDropShadowEffect


class T:
    bg = "#04090c"; panel = "#060e12"; card = "#0a151b"; card2 = "#0f1e26"; border = "#15323c"
    text = "#e9fbf8"; muted = "#6f9ca5"; ok = "#34d399"; bad = "#f87171"; warn = "#fbbf24"
    accent = "#00f5d4"; accent2 = "#00bbf9"


ACCENTS = {"Turquoise": ("#00f5d4", "#00bbf9"), "Violet": ("#8b7cff", "#38bdf8"),
           "Vert": ("#4ade80", "#22d3ee"), "Rouge": ("#f43f5e", "#fb923c")}


def set_accent(name):
    T.accent, T.accent2 = ACCENTS.get(name, ACCENTS["Turquoise"])


def rgba(c, alpha):
    q = QColor(c); return f"rgba({q.red()},{q.green()},{q.blue()},{int(alpha * 255)})"


def a(c, alpha): q = QColor(c); q.setAlphaF(alpha); return q


ICONS = {
    "dashboard": '<rect x="3" y="3" width="7" height="9" rx="1.8"/><rect x="14" y="3" width="7" height="5" rx="1.8"/><rect x="14" y="12" width="7" height="9" rx="1.8"/><rect x="3" y="16" width="7" height="5" rx="1.8"/>',
    "network": '<path d="M3 12h4l3-8 4 16 3-8h4"/>',
    "tools": '<path d="M5 8l4 4-4 4M12 17h7"/>',
    "mouse": '<rect x="6" y="2" width="12" height="20" rx="6"/><path d="M12 6v4"/>',
    "keyboard": '<rect x="2" y="6" width="20" height="12" rx="2.5"/><path d="M6 10h.01M10 10h.01M14 10h.01M18 10h.01M7 14h10"/>',
    "crosshair": '<circle cx="12" cy="12" r="8"/><path d="M12 2v5M12 17v5M2 12h5M17 12h5"/>',
    "target": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r=".8"/>',
    "shield": '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/>',
    "settings": '<path d="M4 6h9M19 6h1M4 12h3M13 12h7M4 18h11M21 18h-1"/><circle cx="16" cy="6" r="2.2"/><circle cx="10" cy="12" r="2.2"/><circle cx="18" cy="18" r="2.2"/>',
    "cpu": '<rect x="5" y="5" width="14" height="14" rx="2.5"/><rect x="9" y="9" width="6" height="6" rx="1"/><path d="M9 2v3M15 2v3M9 19v3M15 19v3M2 9h3M2 15h3M19 9h3M19 15h3"/>',
    "ram": '<rect x="2" y="7" width="20" height="10" rx="2"/><path d="M6 17v3M10 17v3M14 17v3M18 17v3M6 11h2M11 11h2M16 11h2"/>',
    "disk": '<ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6"/>',
    "close": '<path d="M6 6l12 12M18 6L6 18"/>', "min": '<path d="M5 12h14"/>',
    "user": '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4.4 3.6-7 8-7s8 2.6 8 7"/>',
    "lock": '<rect x="4" y="11" width="16" height="10" rx="2.5"/><path d="M8 11V7a4 4 0 018 0v4"/>',
    "key": '<circle cx="8" cy="15" r="4"/><path d="M11 12l9-9M16 7l3 3"/>',
    "trash": '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/>',
    "dns": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3.5 3 14.5 0 18M12 3c-3 3.5-3 14.5 0 18"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5h.01"/>',
    "bolt": '<path d="M13 2L4 14h7l-1 8 9-12h-7z"/>',
    "power": '<path d="M12 3v9"/><path d="M6.4 6.6a8 8 0 1 0 11.2 0"/>',
    "palette": '<circle cx="12" cy="12" r="9"/><circle cx="8" cy="10" r="1"/><circle cx="12" cy="7.5" r="1"/><circle cx="16" cy="10" r="1"/>',
}


def icon(name, color="#ffffff", size=20, sw=1.8):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" '
           f'stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</svg>')
    r = QSvgRenderer(QByteArray(svg.encode())); px = QPixmap(size * 2, size * 2); px.fill(Qt.transparent)
    p = QPainter(px); r.render(p); p.end(); px.setDevicePixelRatio(2); return QIcon(px)


def qss():
    return f"""
* {{ font-family:'Segoe UI','Inter','Helvetica Neue',sans-serif; font-size:13px; color:{T.text}; outline:0; }}
QWidget {{ background:transparent; }}
QLabel {{ background:transparent; }}
QLabel#h1 {{ font-size:24px; font-weight:700; }}
QLabel#sub {{ color:{T.muted}; }}
QLabel#muted {{ color:{T.muted}; font-size:12px; }}
QLabel#kpi {{ font-size:26px; font-weight:700; }}
QLabel#sec {{ color:{T.muted}; font-size:11px; font-weight:700; letter-spacing:1px; }}
QFrame#card {{ background:{T.card}; border:1px solid {T.border}; border-radius:16px; }}
QFrame#card QLabel {{ background:transparent; }}
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QKeySequenceEdit {{
  background:{T.panel}; border:1px solid {T.border}; border-radius:10px; padding:9px 12px; selection-background-color:{T.accent}; }}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus, QKeySequenceEdit:focus {{ border:1px solid {T.accent}; }}
QComboBox QAbstractItemView {{ background:{T.card2}; border:1px solid {T.border}; selection-background-color:{T.accent}; padding:4px; }}
QPushButton {{ background:{T.card2}; border:1px solid {T.border}; border-radius:10px; padding:9px 16px; font-weight:600; }}
QPushButton:hover {{ border:1px solid {T.accent}; background:#143040; }}
QPushButton:pressed {{ background:{T.panel}; }}
QPushButton:disabled {{ color:{T.muted}; }}
QPushButton[variant="primary"] {{ border:none; color:#02161a; font-weight:800;
  background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {T.accent},stop:1 {T.accent2}); }}
QPushButton[variant="primary"]:hover {{ background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {T.accent2},stop:1 {T.accent}); }}
QPushButton[variant="ghost"] {{ background:transparent; border:none; color:{T.muted}; padding:4px 8px; }}
QPushButton[variant="ghost"]:hover {{ color:{T.accent}; background:transparent; }}
QPushButton[variant="danger"] {{ color:{T.bad}; }}
QPushButton[variant="danger"]:hover {{ border:1px solid {T.bad}; }}
QPushButton[variant="win"] {{ background:transparent; border:none; border-radius:8px; padding:0; }}
QPushButton[variant="win"]:hover {{ background:#ffffff18; border:none; }}
QPushButton[variant="winclose"] {{ background:transparent; border:none; border-radius:8px; padding:0; }}
QPushButton[variant="winclose"]:hover {{ background:#e11d48; border:none; }}
QTableWidget {{ background:{T.card}; border:1px solid {T.border}; border-radius:12px; gridline-color:{T.border}; }}
QTableWidget::item {{ padding:6px; }}
QTableWidget::item:selected {{ background:{rgba(T.accent, .25)}; }}
QHeaderView::section {{ background:{T.card2}; color:{T.muted}; border:none; border-bottom:1px solid {T.border}; padding:9px; font-weight:600; }}
QTabWidget::pane {{ border:none; }}
QTabBar::tab {{ background:transparent; color:{T.muted}; padding:9px 16px; margin-right:4px; border-bottom:2px solid transparent; font-weight:600; }}
QTabBar::tab:selected {{ color:white; border-bottom:2px solid {T.accent}; }}
QTabBar::tab:hover {{ color:white; }}
QPlainTextEdit {{ background:{T.panel}; border:1px solid {T.border}; border-radius:12px; padding:8px;
  font-family:Consolas,'Cascadia Mono',monospace; font-size:12px; color:#a8dcd5; }}
QScrollBar:vertical {{ background:transparent; width:10px; margin:2px; }}
QScrollBar::handle:vertical {{ background:#1c4350; border-radius:4px; min-height:30px; }}
QScrollBar::handle:vertical:hover {{ background:{T.accent}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height:0; width:0; }}
QScrollBar:horizontal {{ background:transparent; height:10px; margin:2px; }}
QScrollBar::handle:horizontal {{ background:#1c4350; border-radius:4px; }}
QToolTip {{ background:{T.card2}; color:white; border:1px solid {T.border}; padding:5px; }}
"""


class Card(QFrame):
    def __init__(self, pad=18):
        super().__init__(); self.setObjectName("card")
        self.lay = QVBoxLayout(self); self.lay.setContentsMargins(pad, pad, pad, pad); self.lay.setSpacing(10)


def glow(w, blur=24, alpha=.5, color=None):
    """Halo néon autour d'un widget."""
    e = QGraphicsDropShadowEffect(w); e.setBlurRadius(blur); e.setOffset(0, 0); e.setColor(a(color or T.accent, alpha)); w.setGraphicsEffect(e)


def label(text, name=""):
    l = QLabel(text)
    if name: l.setObjectName(name)
    return l


def button(text, variant="", ic=None):
    b = QPushButton(text)
    if variant: b.setProperty("variant", variant)
    if ic: b.setIcon(icon(ic, "#02161a" if variant == "primary" else T.muted, 18))
    if variant == "primary": glow(b, 22, .45)
    b.setCursor(Qt.PointingHandCursor); return b


def header(title, sub=""):
    w = QWidget(); l = QVBoxLayout(w); l.setContentsMargins(0, 0, 0, 4); l.setSpacing(2)
    l.addWidget(label(title, "h1")); l.addWidget(label(sub, "sub")); return w


class Badge(QLabel):
    def __init__(self, text, color=None):
        super().__init__(text); self.col = color; self.setAlignment(Qt.AlignCenter); self.setFixedHeight(22)
        self.refresh()

    def refresh(self):
        c = self.col or T.accent
        self.setStyleSheet(f"background:{rgba(c, .15)};color:{c};border-radius:11px;padding:0 10px;font-size:11px;font-weight:700;")


class Toggle(QAbstractButton):
    def __init__(self, checked=False):
        super().__init__(); self.setCheckable(True); self.setChecked(checked); self.setFixedSize(42, 24)
        self._x = 1.0 if checked else 0.0; self.setCursor(Qt.PointingHandCursor)
        self.anim = QPropertyAnimation(self, b"pos_", self, duration=140); self.toggled.connect(self._go)

    def _go(self, c): self.anim.stop(); self.anim.setEndValue(1.0 if c else 0.0); self.anim.start()
    def get(self): return self._x
    def set(self, v): self._x = v; self.update()
    pos_ = Property(float, get, set)

    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        g = QLinearGradient(0, 0, self.width(), 0)
        g.setColorAt(0, QColor(T.border).lighter(125)); g.setColorAt(1, QColor(T.border).lighter(125))
        if self._x > 0:
            g = QLinearGradient(0, 0, self.width(), 0); g.setColorAt(0, QColor(T.accent)); g.setColorAt(1, QColor(T.accent2))
        p.setPen(Qt.NoPen); p.setBrush(g); p.drawRoundedRect(self.rect(), 12, 12)
        p.setBrush(QColor("white")); p.drawEllipse(QPointF(12 + 18 * self._x, 12), 9, 9)


class Spark(QWidget):
    """Courbe en direct avec dégradé. big=True : axes + grille."""
    def __init__(self, n=60, big=False, vmax=None, spike=None):
        super().__init__(); self.d = deque(maxlen=n); self.big = big; self.vmax = vmax; self.spike = spike
        self.setMinimumHeight(220 if big else 40)

    def push(self, v): self.d.append(v); self.update()

    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); w, h = self.width(), self.height()
        vals = [v for v in self.d if v is not None]
        top = self.vmax or max([10] + [v * 1.25 for v in vals]); L = 38 if self.big else 0; B = 18 if self.big else 2
        if self.big:
            p.setPen(QPen(QColor(T.border), 1)); p.setFont(QFont("Segoe UI", 8))
            for i in range(5):
                y = 4 + (h - B - 4) * i / 4; p.drawLine(L, int(y), w, int(y))
                p.setPen(QColor(T.muted)); p.drawText(0, int(y) - 7, L - 6, 14, Qt.AlignRight | Qt.AlignVCenter, f"{top * (1 - i / 4):.0f}")
                p.setPen(QPen(QColor(T.border), 1))
        n = self.d.maxlen; pts = []
        for i, v in enumerate(self.d):
            x = L + (w - L) * (i + n - len(self.d)) / (n - 1)
            pts.append((x, None if v is None else 4 + (h - B - 4) * (1 - min(v, top) / top), v))
        path = QPainterPath(); started = False; last = None
        for x, y, v in pts:
            if y is None: started = False; continue
            if not started: path.moveTo(x, y); started = True
            else: path.lineTo(x, y)
            last = (x, y)
        if last:
            area = QPainterPath(path); area.lineTo(last[0], h - B)
            first = next(x for x, y, _v in pts if y is not None); area.lineTo(first, h - B); area.closeSubpath()
            g = QLinearGradient(0, 0, 0, h); g.setColorAt(0, a(T.accent, .35)); g.setColorAt(1, a(T.accent, 0))
            p.fillPath(area, g)
            p.setPen(QPen(QColor(T.accent2 if self.big else T.accent), 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)); p.setBrush(Qt.NoBrush); p.drawPath(path)
            p.setPen(Qt.NoPen); p.setBrush(QColor("white")); p.drawEllipse(QPointF(*last), 3.2, 3.2)
        for x, y, v in pts:   # pertes de paquets
            if v is None and self.big: p.setPen(QPen(QColor(T.bad), 2)); p.drawLine(int(x), 4, int(x), h - B)
            elif self.spike and v is not None and v > self.spike and self.big:
                p.setPen(Qt.NoPen); p.setBrush(QColor(T.warn)); p.drawEllipse(QPointF(x, y), 3.5, 3.5)


class Particles(QWidget):
    """Constellation animée."""
    def __init__(self, parent=None, n=70):
        super().__init__(parent); self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.p = [[random.random(), random.random(), random.uniform(-.0004, .0004), random.uniform(-.0004, .0004), random.uniform(1, 2.4)] for _ in range(n)]
        self.t = QTimer(self, timeout=self._tick); self.t.start(33)

    def _tick(self):
        for q in self.p:
            q[0] = (q[0] + q[2]) % 1; q[1] = (q[1] + q[3]) % 1
        self.update()

    def paintEvent(self, _):
        g = QPainter(self); g.setRenderHint(QPainter.Antialiasing); W, H = self.width(), self.height()
        pts = [(q[0] * W, q[1] * H, q[4]) for q in self.p]
        for i, (x, y, r) in enumerate(pts):
            for x2, y2, _r in pts[i + 1:]:
                d = math.hypot(x - x2, y - y2)
                if d < 120: g.setPen(QPen(a(T.accent, .22 * (1 - d / 120)), 1)); g.drawLine(QPointF(x, y), QPointF(x2, y2))
            g.setPen(Qt.NoPen); g.setBrush(a("#ffffff", .5)); g.drawEllipse(QPointF(x, y), r, r)


class TitleBar(QWidget):
    def __init__(self, title, on_min=True):
        super().__init__(); self.setFixedHeight(42); l = QHBoxLayout(self); l.setContentsMargins(16, 0, 8, 0)
        dot = QLabel(); dot.setFixedSize(10, 10); self.dot = dot; l.addWidget(dot)
        l.addWidget(label(f"<b>{title}</b>")); l.addStretch()
        for name, v, f in ([("min", "win", lambda: self.window().showMinimized())] if on_min else []) + [("close", "winclose", lambda: self.window().close())]:
            b = QPushButton(); b.setProperty("variant", v); b.setFixedSize(32, 28); b.setIcon(icon(name, T.muted, 16)); b.clicked.connect(f); l.addWidget(b)
        self.refresh()

    def refresh(self): self.dot.setStyleSheet(f"background:{T.accent};border-radius:5px;")

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.window().windowHandle(): self.window().windowHandle().startSystemMove()


class Shell(QWidget):
    """Fenêtre sans bordure, coins arrondis, barre de titre custom."""
    def __init__(self, title, w, h, minbtn=True):
        super().__init__(); self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window); self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle(title); self.resize(w, h)
        out = QVBoxLayout(self); out.setContentsMargins(1, 1, 1, 1); out.setSpacing(0)
        self.bar = TitleBar(title, minbtn); out.addWidget(self.bar); self.body = QWidget(); out.addWidget(self.body, 1)

    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath(); path.addRoundedRect(QRectF(self.rect()).adjusted(.5, .5, -.5, -.5), 16, 16)
        p.fillPath(path, QColor(T.bg))
        p.setClipPath(path)
        for cx, cy, rad, al in ((0, 0, 520, .13), (self.width(), self.height(), 460, .07)):
            g = QRadialGradient(cx, cy, rad); g.setColorAt(0, a(T.accent, al)); g.setColorAt(1, a(T.accent, 0)); p.fillPath(path, g)
        p.setClipping(False); p.setPen(QPen(QColor(a(T.accent, .35)), 1)); p.drawPath(path)


def fade_in(w, ms=220):
    eff = QGraphicsOpacityEffect(w); w.setGraphicsEffect(eff)
    an = QPropertyAnimation(eff, b"opacity", w, duration=ms, startValue=0.0, endValue=1.0, easingCurve=QEasingCurve.OutCubic)
    an.finished.connect(lambda: w.setGraphicsEffect(None)); an.start(); w._fade = an
