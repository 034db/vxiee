import json, os, platform, re, shutil, socket, subprocess, sys, tempfile, threading, time
from collections import deque
import psutil
from PySide6.QtCore import Qt, QTimer, QRect, QRectF, Signal, QObject, QSize
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QFont, QLinearGradient, QPixmap
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLineEdit, QLabel, QPushButton,
                               QStackedWidget, QPlainTextEdit, QTableWidget, QTableWidgetItem, QTabWidget, QComboBox,
                               QAbstractButton, QScrollArea, QFrame, QProgressBar)
import core
import theme as th
from theme import T, Card, Shell, Badge, Spark, Particles, label, button, header, icon, a, fade_in, glow
from optimizer import OptimizePage
from startup import StartupPage

NT = os.name == "nt"

SETTINGS = core.DATA_DIR / "settings.json"


def load_settings():
    try: return json.loads(SETTINGS.read_text("utf-8"))
    except Exception: return {}


def save_settings(d):
    core.DATA_DIR.mkdir(parents=True, exist_ok=True); SETTINGS.write_text(json.dumps(d), "utf-8")


# ---------------------------------------------------------------- ping en direct
class PingMonitor(QObject):
    sample = Signal(object)   # ms ou None (perte)

    def __init__(self, host="1.1.1.1"):
        super().__init__(); self.host = host; self.stop = threading.Event()
        threading.Thread(target=self.loop, daemon=True).start()

    def loop(self):
        while not self.stop.is_set():
            t = time.perf_counter()
            try:
                socket.create_connection((self.host, 443), timeout=1.2).close(); v = (time.perf_counter() - t) * 1000
            except Exception: v = None
            self.sample.emit(v); self.stop.wait(max(0.05, 1 - (time.perf_counter() - t)))


# ---------------------------------------------------------------- mesures réelles du PC
def cpu_name():
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
        return " ".join(winreg.QueryValueEx(k, "ProcessorNameString")[0].split())
    except Exception:
        return platform.processor() or platform.machine() or "Inconnu"


def gpu_names():
    if not NT: return "Non disponible"
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-CimInstance Win32_VideoController | ForEach-Object Name"],
                           capture_output=True, text=True, timeout=12, errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        names = [x.strip() for x in r.stdout.splitlines() if x.strip()]
        return " + ".join(names[:2]) or "Inconnue"
    except Exception:
        return "Inconnue"


def windows_name():
    if not NT: return platform.platform(terse=True)
    try: build = int(platform.version().split(".")[-1])
    except Exception: build = 0
    return f"Windows {'11' if build >= 22000 else '10'} (build {build})" if build else "Windows"


def fmt_speed(kbs):
    return f"{kbs / 1024:.1f} Mo/s" if kbs >= 1024 else f"{kbs:.0f} Ko/s"


def fmt_uptime(sec):
    d, r = divmod(int(sec), 86400); h, r = divmod(r, 3600)
    return f"{d} j {h} h" if d else f"{h} h {r // 60} min"


class Monitor(QObject):
    """Lit CPU, RAM, réseau, disque, GPU (NVIDIA) et gros consommateurs, dans un thread à part."""
    data = Signal(object)
    info = Signal(object)

    def __init__(self):
        super().__init__(); self.stop = threading.Event()

    def start(self):
        threading.Thread(target=self.loop, daemon=True).start(); threading.Thread(target=self.static, daemon=True).start()

    def static(self):
        self.info.emit({"cpu": cpu_name(), "cores": f"{psutil.cpu_count(logical=False) or '?'} cœurs · {psutil.cpu_count()} threads",
                        "os": windows_name(), "gpu": gpu_names()})

    def top_apps(self):
        g = {}
        for p in psutil.process_iter(["name", "memory_info"]):
            try:
                m = p.info["memory_info"]; n = p.info["name"]
                if m and n: g[n] = g.get(n, 0) + m.rss
            except Exception: pass
        return [(n, v // 2**20) for n, v in sorted(g.items(), key=lambda x: -x[1])[:5]]

    def gpu_load(self):
        try:
            r = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,temperature.gpu", "--format=csv,noheader,nounits"],
                               capture_output=True, text=True, timeout=4, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            u, t = [x.strip() for x in r.stdout.splitlines()[0].split(",")]
            return int(u), int(t)
        except Exception:
            return None

    def loop(self):
        psutil.cpu_percent(None); io = psutil.net_io_counters(); t0 = time.time(); n = 0
        smi = shutil.which("nvidia-smi"); drive = (os.environ.get("SystemDrive", "C:") + "\\") if NT else "/"
        while not self.stop.wait(1.0):
            now = time.time(); cur = psutil.net_io_counters(); dt = max(now - t0, .001)
            vm = psutil.virtual_memory()
            d = {"cpu": psutil.cpu_percent(None), "ram": vm.percent, "ram_used": vm.used, "ram_total": vm.total,
                 "down": (cur.bytes_recv - io.bytes_recv) / 1024 / dt, "up": (cur.bytes_sent - io.bytes_sent) / 1024 / dt,
                 "uptime": time.time() - psutil.boot_time()}
            io, t0 = cur, now
            try:
                if n % 10 == 0: u = psutil.disk_usage(drive); d["disk"] = (u.used, u.total, u.percent)
                if n % 5 == 0: d["apps"] = self.top_apps()
                if smi and n % 2 == 0: d["gpu"] = self.gpu_load()
            except Exception: pass
            n += 1; self.data.emit(d)


# ---------------------------------------------------------------- composants
class Nav(QAbstractButton):
    def __init__(self, ic, text):
        super().__init__(); self.text_ = text; self.setCheckable(True); self.setFixedHeight(40)
        self.setCursor(Qt.PointingHandCursor); self.setAttribute(Qt.WA_Hover)
        self.i_on, self.i_off = icon(ic, T.accent2, 20), icon(ic, T.muted, 20)

    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); r = QRectF(self.rect()).adjusted(8, 2, -8, -2)
        if self.isChecked():
            p.setPen(Qt.NoPen); p.setBrush(a(T.accent, .16)); p.drawRoundedRect(r, 10, 10)
            p.setBrush(QColor(T.accent)); p.drawRoundedRect(QRectF(0, 10, 4, 20), 2, 2)
        elif self.underMouse():
            p.setPen(Qt.NoPen); p.setBrush(a("#ffffff", .05)); p.drawRoundedRect(r, 10, 10)
        (self.i_on if self.isChecked() else self.i_off).paint(p, QRect(22, 10, 20, 20))
        f = QFont("Segoe UI", 10); f.setBold(self.isChecked()); p.setFont(f)
        p.setPen(QColor("white" if self.isChecked() else T.muted)); p.drawText(54, 0, 160, 40, Qt.AlignVCenter, self.text_)


class Tile(Card):
    def __init__(self, ic, title, vmax=None, spike=None):
        super().__init__(16); top = QHBoxLayout(); self.ic = QLabel(); self.ic.setPixmap(icon(ic, T.accent2, 20).pixmap(20, 20))
        top.addWidget(self.ic); top.addWidget(label(title, "muted")); top.addStretch(); self.lay.addLayout(top)
        self.val = label("-", "kpi"); self.lay.addWidget(self.val); self.sp = Spark(60, vmax=vmax); self.lay.addWidget(self.sp)

    def set(self, text, v): self.val.setText(text); self.sp.push(v)


class Banner(Card):
    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); r = QRectF(self.rect()).adjusted(.5, .5, -.5, -.5)
        g = QLinearGradient(0, 0, r.width(), r.height()); g.setColorAt(0, a(T.accent, .38)); g.setColorAt(1, a(T.accent2, .12))
        path = QPainterPath(); path.addRoundedRect(r, 14, 14); p.fillPath(path, g)
        p.setPen(QPen(a(T.accent, .5), 1)); p.drawPath(path)


class Bus(QObject):
    out = Signal(str)


def run_cmd(cmd):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60, errors="replace",
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return (r.stdout + r.stderr).strip()
    except Exception as e:
        return f"Erreur : {e}"


# ---------------------------------------------------------------- fenêtre principale
class Main(Shell):
    def __init__(self, info, start="dash"):
        super().__init__("Vxiee Loader", 1120, 720)
        self.info = info; self.user = info["user"]; self.admin = info["role"] == "admin"
        root = QHBoxLayout(self.body); root.setContentsMargins(0, 0, 0, 0); root.setSpacing(0)
        side = QFrame(); side.setFixedWidth(232)
        side.setStyleSheet(f"QFrame#side{{background:{T.panel};border-right:1px solid {T.border};border-bottom-left-radius:15px;}}"); side.setObjectName("side")
        sl = QVBoxLayout(side); sl.setContentsMargins(0, 18, 0, 14); sl.setSpacing(2)
        logo = QHBoxLayout(); logo.setContentsMargins(20, 0, 0, 8)
        lg = QLabel(); lg.setPixmap(icon("crosshair", "#02161a", 20).pixmap(20, 20)); lg.setFixedSize(34, 34); lg.setAlignment(Qt.AlignCenter)
        lg.setStyleSheet(f"background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {T.accent},stop:1 {T.accent2});border-radius:10px;")
        logo.addWidget(lg); t = QVBoxLayout(); t.setSpacing(0)
        t.addWidget(label("<b style='font-size:15px'>Vxiee Loader</b>")); t.addWidget(label("LOADER · v2.0", "muted")); logo.addLayout(t); logo.addStretch()
        sl.addLayout(logo)
        self.stack = QStackedWidget(); self.pages = {}; self.navs = {}
        self.ping = PingMonitor(); self.pings = deque(maxlen=90); self.mon = Monitor()
        sections = [("MENU", [("dash", "Dashboard", "dashboard", self.p_dash), ("opt", "Optimisation", "bolt", OptimizePage),
                          ("start", "Démarrage", "power", StartupPage), ("net", "Network", "network", self.p_net)]),
                    ("SYSTÈME", ([("admin", "Admin", "shield", self.p_admin)] if self.admin else []) + [("set", "Settings", "settings", self.p_settings)])]
        for sec, items in sections:
            sl.addSpacing(10); sec_l = label(sec, "sec"); sec_l.setContentsMargins(24, 0, 0, 4); sl.addWidget(sec_l)
            for key, name, ic, fn in items:
                n = Nav(ic, name); n.clicked.connect(lambda _=0, k=key: self.go(k)); sl.addWidget(n); self.navs[key] = n
                page = fn(); self.pages[key] = page; self.stack.addWidget(page)
        sl.addStretch()
        me = Card(12); me.setStyleSheet(f"QFrame#card{{background:{T.card};border:1px solid {T.border};border-radius:12px;margin:0 12px;}}")
        row = QHBoxLayout(); av = QLabel(self.user[:1].upper()); av.setFixedSize(34, 34); av.setAlignment(Qt.AlignCenter)
        av.setStyleSheet(f"background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {T.accent},stop:1 {T.accent2});border-radius:17px;font-weight:700;")
        row.addWidget(av); c = QVBoxLayout(); c.setSpacing(0); c.addWidget(label(f"<b>{self.user}</b>"))
        c.addWidget(label(f"<span style='color:{T.ok}'>●</span> Online", "muted")); row.addLayout(c); row.addStretch()
        row.addWidget(Badge("ADMIN" if self.admin else "PRO", T.warn if self.admin else None)); me.lay.addLayout(row); sl.addWidget(me)
        root.addWidget(side); content = QWidget(); cl = QVBoxLayout(content); cl.setContentsMargins(0, 0, 0, 0); cl.addWidget(self.stack); root.addWidget(content, 1)
        self.ping.sample.connect(self.on_ping); self.mon.data.connect(self.on_mon); self.mon.info.connect(self.on_info)
        self.mon.start(); self.go(start)

    def closeEvent(self, e): self.ping.stop.set(); self.mon.stop.set(); super().closeEvent(e)

    def go(self, key):
        for k, n in self.navs.items(): n.setChecked(k == key)
        w = self.pages[key]; self.stack.setCurrentWidget(w); fade_in(w)

    def wrap(self, title, sub):
        w = QWidget(); l = QVBoxLayout(w); l.setContentsMargins(30, 24, 30, 24); l.setSpacing(14); l.addWidget(header(title, sub)); return w, l

    def exp(self): return "à vie" if not self.info["expires"] else self.info["expires"]

    # ---- Dashboard
    def p_dash(self):
        w = QWidget(); l = QVBoxLayout(w); l.setContentsMargins(30, 24, 30, 24); l.setSpacing(14)
        top = QHBoxLayout(); top.addWidget(header("Dashboard", "Ton PC en direct")); top.addStretch(); top.addWidget(Badge("EN DIRECT", T.ok), 0, Qt.AlignTop); l.addLayout(top)
        ban = Banner(20); r = QHBoxLayout(); c = QVBoxLayout(); c.setSpacing(2)
        c.addWidget(label(f"<span style='font-size:19px;font-weight:700'>Bienvenue, {self.user}</span>"))
        c.addWidget(label("Optimise ton PC avant de lancer ta partie.", "sub")); r.addLayout(c); r.addStretch()
        b1 = button("Optimiser mon PC", "primary", "bolt"); b1.setFixedHeight(42); b1.clicked.connect(lambda: self.go("opt"))
        b2 = button("Démarrage Windows", "", "power"); b2.setFixedHeight(42); b2.clicked.connect(lambda: self.go("start"))
        r.addWidget(b2); r.addWidget(b1); ban.lay.addLayout(r); l.addWidget(ban)
        g = QHBoxLayout(); g.setSpacing(12)
        self.t_cpu = Tile("cpu", "PROCESSEUR", vmax=100); self.t_ram = Tile("ram", "MÉMOIRE RAM", vmax=100)
        self.t_net = Tile("network", "RÉSEAU (↓ réception)"); self.t_ping = Tile("dns", "PING", vmax=150)
        for t in (self.t_cpu, self.t_ram, self.t_net, self.t_ping): g.addWidget(t)
        l.addLayout(g)
        low = QHBoxLayout(); low.setSpacing(12)
        c1 = Card(); c1.lay.addWidget(label("MON PC", "sec")); grid = QGridLayout(); grid.setHorizontalSpacing(16); grid.setVerticalSpacing(7); self.dv = {}
        rows = [("cpu", "Processeur"), ("cores", "Cœurs"), ("gpu", "Carte graphique"), ("mem", "Mémoire"), ("disk", "Disque système"), ("os", "Système"), ("up", "Allumé depuis")]
        for i, (k, name) in enumerate(rows):
            grid.addWidget(label(name, "muted"), i, 0, Qt.AlignTop); v = label("…"); v.setWordWrap(True); grid.addWidget(v, i, 1); self.dv[k] = v
        grid.setColumnStretch(1, 1); c1.lay.addLayout(grid)
        self.disk_bar = self.mkbar(); c1.lay.addWidget(self.disk_bar); c1.lay.addStretch(); low.addWidget(c1, 1)
        c2 = Card(); c2.lay.addWidget(label("PLUS GROS CONSOMMATEURS DE RAM", "sec")); self.top_rows = []
        for _ in range(5):
            row = QVBoxLayout(); row.setSpacing(3); h = QHBoxLayout(); n = label("-"); m = label("", "muted"); h.addWidget(n); h.addStretch(); h.addWidget(m)
            bar = self.mkbar(); row.addLayout(h); row.addWidget(bar); c2.lay.addLayout(row); self.top_rows.append((n, m, bar))
        c2.lay.addStretch(); low.addWidget(c2, 1); l.addLayout(low, 1)
        self.gpu_extra = ""; return w

    def mkbar(self, h=6):
        b = QProgressBar(); b.setRange(0, 100); b.setTextVisible(False); b.setFixedHeight(h)
        b.setStyleSheet(f"QProgressBar{{background:{T.panel};border:none;border-radius:{h // 2}px;}}"
                        f"QProgressBar::chunk{{border-radius:{h // 2}px;background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {T.accent},stop:1 {T.accent2});}}")
        return b

    def on_info(self, i):
        self.dv["cpu"].setText(i["cpu"]); self.dv["cores"].setText(i["cores"]); self.dv["os"].setText(i["os"])
        self.gpu_name = i["gpu"]; self.dv["gpu"].setText(i["gpu"])

    def on_mon(self, d):
        self.t_cpu.set(f"{d['cpu']:.0f} %", d["cpu"]); self.t_ram.set(f"{d['ram']:.0f} %", d["ram"])
        self.t_net.set(fmt_speed(d["down"]), d["down"]); self.dv["mem"].setText(f"{d['ram_used'] / 2**30:.1f} / {d['ram_total'] / 2**30:.1f} Go")
        self.t_net.val.setToolTip(f"Envoi : {fmt_speed(d['up'])}"); self.dv["up"].setText(fmt_uptime(d["uptime"]))
        if "disk" in d:
            used, total, pct = d["disk"]; self.dv["disk"].setText(f"{(total - used) / 2**30:.0f} Go libres sur {total / 2**30:.0f} Go ({pct:.0f} % utilisé)"); self.disk_bar.setValue(int(pct))
        if d.get("gpu"):
            self.dv["gpu"].setText(f"{getattr(self, 'gpu_name', '')} · {d['gpu'][0]} % · {d['gpu'][1]} °C")
        if "apps" in d:
            big = max([m for _n, m in d["apps"]] + [1])
            for (n, m, bar), item in zip(self.top_rows, d["apps"] + [None] * 5):
                if item: n.setText(item[0]); m.setText(f"{item[1]} Mo"); bar.setValue(int(100 * item[1] / big)); [x.show() for x in (n, m, bar)]
                else: [x.hide() for x in (n, m, bar)]

    # ---- Network
    def p_net(self):
        w, l = self.wrap("Network", "Ping en direct, pertes de paquets et pics de latence")
        r = QHBoxLayout(); self.host = QComboBox(); self.host.setEditable(True); self.host.addItems(["1.1.1.1", "8.8.8.8", "9.9.9.9", "google.com"])
        self.host.setMinimumWidth(220); self.host.activated.connect(self.set_host); self.host.lineEdit().returnPressed.connect(self.set_host)
        r.addWidget(label("Serveur testé", "sub")); r.addWidget(self.host); r.addStretch(); self.status = Badge("EN COURS", T.ok); r.addWidget(self.status); l.addLayout(r)
        g = QHBoxLayout(); g.setSpacing(12); self.k = {}
        for key, name in [("now", "PING ACTUEL"), ("avg", "MOYENNE"), ("jit", "JITTER"), ("loss", "PERTE")]:
            c = Card(14); c.lay.addWidget(label(name, "muted")); self.k[key] = label("-", "kpi"); c.lay.addWidget(self.k[key]); g.addWidget(c)
        l.addLayout(g); cc = Card(); self.big = Spark(90, big=True, spike=100); cc.lay.addWidget(self.big); l.addWidget(cc, 1)
        l.addWidget(label("<b>Historique des pics</b> <span style='color:#8a8fa8'>(ping &gt; 100 ms ou paquet perdu)</span>"))
        self.spikes = QPlainTextEdit(readOnly=True); self.spikes.setMaximumHeight(110); l.addWidget(self.spikes); return w

    def set_host(self, *_):
        h = self.host.currentText().strip()
        if re.fullmatch(r"[A-Za-z0-9.\-]{1,100}", h): self.ping.host = h; self.pings.clear(); self.big.d.clear(); self.spikes.appendPlainText(f"[{time.strftime('%H:%M:%S')}] Serveur : {h}")

    def on_ping(self, v):
        self.pings.append(v); self.big.push(v); ok = [x for x in self.pings if x is not None]
        self.t_ping.set("perdu" if v is None else f"{v:.0f} ms", v)
        self.k["now"].setText("perdu" if v is None else f"{v:.0f} ms")
        if ok:
            self.k["avg"].setText(f"{sum(ok) / len(ok):.0f} ms")
            self.k["jit"].setText(f"{sum(abs(x - y) for x, y in zip(ok[1:], ok)) / max(1, len(ok) - 1):.1f} ms")
        loss = 100 * (len(self.pings) - len(ok)) / len(self.pings); self.k["loss"].setText(f"{loss:.0f}%")
        self.k["loss"].setStyleSheet(f"color:{T.bad if loss else T.text}")
        if v is None or v > 100: self.spikes.appendPlainText(f"[{time.strftime('%H:%M:%S')}] " + ("paquet perdu" if v is None else f"pic {v:.0f} ms"))

    # ---- Admin
    def p_admin(self):
        w, l = self.wrap("Admin", "Comptes enregistrés sur ce PC")
        rows = core.list_accounts(); g = QHBoxLayout(); g.setSpacing(12)
        for name, v in [("COMPTES", len(rows)), ("ADMINS", sum(r["role"] == "admin" for r in rows)), ("CLÉS EXPIRÉES", sum("(" in r["expires"] for r in rows))]:
            c = Card(14); c.lay.addWidget(label(name, "muted")); c.lay.addWidget(label(str(v), "kpi")); g.addWidget(c)
        l.addLayout(g)
        tb = QTableWidget(len(rows), 6); tb.setHorizontalHeaderLabels(["Pseudo", "Rôle", "ID clé", "Expire", "Créé", "Dernière connexion"])
        for r, acc in enumerate(rows):
            for c, k in enumerate(["user", "role", "key_id", "expires", "created", "last_login"]): tb.setItem(r, c, QTableWidgetItem(str(acc[k])))
        tb.horizontalHeader().setStretchLastSection(True); tb.setEditTriggers(QTableWidget.NoEditTriggers); tb.verticalHeader().hide(); tb.setShowGrid(False)
        tb.setSelectionBehavior(QTableWidget.SelectRows); l.addWidget(tb, 1)
        l.addWidget(label("Les comptes sont stockés sur chaque PC : cette liste montre ceux créés sur cet ordinateur.", "muted")); return w

    # ---- Settings
    def p_settings(self):
        w, l = self.wrap("Settings", "Licence, personnalisation et à propos")
        tabs = QTabWidget(); l.addWidget(tabs, 1)
        lic = QWidget(); ll = QVBoxLayout(lic); ll.setContentsMargins(0, 12, 0, 0); ll.setSpacing(12)
        c = Card(); r = QHBoxLayout(); ic = QLabel(); ic.setPixmap(icon("shield", T.accent2, 26).pixmap(26, 26)); r.addWidget(ic)
        cc = QVBoxLayout(); cc.setSpacing(0); cc.addWidget(label(f"<b>{'Admin Plan' if self.admin else 'Pro Plan'}</b>")); cc.addWidget(label(f"Expire : {self.exp()}", "sub"))
        r.addLayout(cc); r.addStretch(); r.addWidget(Badge("ACTIVE", T.ok)); c.lay.addLayout(r); ll.addWidget(c)
        c = Card(); c.lay.addWidget(label("LICENSE KEY", "sec")); r = QHBoxLayout()
        r.addWidget(label(f"<span style='font-family:Consolas;font-size:14px'>{core.mask_key(self.info['key'])}</span>")); r.addWidget(Badge("ACTIVE", T.ok)); r.addStretch()
        d = button("Deactivate", "danger"); d.clicked.connect(self.logout); r.addWidget(d); c.lay.addLayout(r); ll.addWidget(c)
        c = Card(); c.lay.addWidget(label("CHANGER DE CLÉ (ex. clé admin)", "sec")); r = QHBoxLayout(); self.newkey = QLineEdit(); self.newkey.setPlaceholderText("VX-…")
        r.addWidget(self.newkey, 1); b = button("Activer", "primary"); b.clicked.connect(self.do_change); r.addWidget(b); c.lay.addLayout(r)
        self.kmsg = label(""); c.lay.addWidget(self.kmsg); ll.addWidget(c); ll.addStretch(); tabs.addTab(lic, "License")
        pz = QWidget(); pl = QVBoxLayout(pz); pl.setContentsMargins(0, 12, 0, 0); c = Card(); c.lay.addWidget(label("COULEUR D'ACCENT", "sec")); r = QHBoxLayout()
        cur = load_settings().get("accent_v2", "Turquoise")
        for n, (c1, c2) in th.ACCENTS.items():
            b = QPushButton(n); b.setCursor(Qt.PointingHandCursor); b.setFixedHeight(40)
            b.setStyleSheet(f"QPushButton{{border:2px solid {c1 if n == cur else T.border};border-left:18px solid {c1};}}"); b.clicked.connect(lambda _=0, n=n: self.set_accent(n)); r.addWidget(b)
        c.lay.addLayout(r); pl.addWidget(c); pl.addStretch(); tabs.addTab(pz, "Personnalisation")
        ab = QWidget(); al = QVBoxLayout(ab); al.setContentsMargins(0, 12, 0, 0); c = Card()
        c.lay.addWidget(label("<b>Vxiee Loader 2.0</b>")); c.lay.addWidget(label("Dashboard du PC en direct, optimisation pour le jeu, gestion du démarrage de Windows et ping en direct.<br><br>"
                         "Toutes tes données restent sur ce PC. Rien n'est envoyé ni collecté.", "sub")); al.addWidget(c); al.addStretch(); tabs.addTab(ab, "About")
        return w

    def set_accent(self, n):
        s = load_settings(); s["accent_v2"] = n; save_settings(s); th.set_accent(n)
        QApplication.instance().setStyleSheet(th.qss()); self.reopen("set")

    def reopen(self, page):
        self.ping.stop.set(); self.m2 = Main(self.info, page); self.m2.show(); self.close()

    def do_change(self):
        try: self.info = core.change_key(self.user, self.newkey.text())
        except core.LicenseError as e: self.kmsg.setText(f"<span style='color:{T.bad}'>{e}</span>"); return
        self.reopen("set")

    def logout(self): self.ping.stop.set(); self.l = Login(); self.l.show(); self.close()


# ---------------------------------------------------------------- login
class Login(Shell):
    def __init__(self):
        super().__init__("Vxiee Loader", 780, 560, minbtn=True)
        self.register_mode = False; self.busy = False
        self.bg = Particles(self.body); self.bg.lower()
        lay = QVBoxLayout(self.body); lay.setAlignment(Qt.AlignCenter)
        card = Card(30); card.setFixedWidth(390); card.lay.setSpacing(12)
        card.setStyleSheet(f"QFrame#card{{background:{th.rgba(T.card, .92)};border:1px solid {T.border};border-radius:18px;}}")
        lg = QLabel(); lg.setPixmap(icon("crosshair", "#02161a", 28).pixmap(28, 28)); lg.setFixedSize(54, 54); lg.setAlignment(Qt.AlignCenter)
        lg.setStyleSheet(f"background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {T.accent},stop:1 {T.accent2});border-radius:16px;")
        card.lay.addWidget(lg, 0, Qt.AlignHCenter)
        self.title = label("Account Login", "h1"); self.title.setAlignment(Qt.AlignCenter); card.lay.addWidget(self.title)
        self.sub = label("Connecte-toi pour accéder à tes outils", "sub"); self.sub.setAlignment(Qt.AlignCenter); card.lay.addWidget(self.sub); card.lay.addSpacing(6)
        self.user = QLineEdit(); self.user.setPlaceholderText("Username"); self.user.addAction(icon("user", T.muted, 18), QLineEdit.LeadingPosition)
        self.pw = QLineEdit(); self.pw.setPlaceholderText("Password"); self.pw.setEchoMode(QLineEdit.Password); self.pw.addAction(icon("lock", T.muted, 18), QLineEdit.LeadingPosition)
        self.key = QLineEdit(); self.key.setPlaceholderText("License key (VX-…)"); self.key.addAction(icon("key", T.muted, 18), QLineEdit.LeadingPosition); self.key.hide()
        for x in (self.user, self.pw, self.key): card.lay.addWidget(x); x.returnPressed.connect(self.submit)
        self.hw = label(f"Ton code PC : {core.get_hwid()}", "muted"); self.hw.setAlignment(Qt.AlignCenter); self.hw.hide(); card.lay.addWidget(self.hw)
        self.btn = button("Login", "primary"); self.btn.setFixedHeight(42); self.btn.clicked.connect(self.submit); card.lay.addWidget(self.btn)
        self.msg = label(""); self.msg.setAlignment(Qt.AlignCenter); card.lay.addWidget(self.msg)
        r = QHBoxLayout(); r.addStretch(); self.ask = label("Don't have an account?", "sub"); self.sw = button("Register", "ghost"); self.sw.setStyleSheet(f"color:{T.accent2};font-weight:700;")
        self.sw.clicked.connect(self.toggle); r.addWidget(self.ask); r.addWidget(self.sw); r.addStretch(); card.lay.addLayout(r)
        lay.addWidget(card); self.dots = QTimer(self, timeout=self._dots); self.n = 0

    def resizeEvent(self, e):
        super().resizeEvent(e); self.bg.setGeometry(self.body.geometry())

    def toggle(self):
        self.register_mode = not self.register_mode; r = self.register_mode
        self.key.setVisible(r); self.hw.setVisible(r); self.msg.setText("")
        self.title.setText("Create Account" if r else "Account Login"); self.sub.setText("Crée ton compte avec ta clé de licence" if r else "Connecte-toi pour accéder à tes outils")
        self.btn.setText("Register" if r else "Login"); self.ask.setText("Already have an account?" if r else "Don't have an account?"); self.sw.setText("Login" if r else "Register")

    def _dots(self): self.n = (self.n + 1) % 4; self.btn.setText("Requesting User Login" + "." * self.n)

    def submit(self):
        if self.busy: return
        self.busy = True; self.btn.setEnabled(False); self.msg.setText(""); self.dots.start(280); self._dots(); QTimer.singleShot(900, self._work)

    def _work(self):
        self.dots.stop()
        try:
            info = core.register(self.user.text(), self.pw.text(), self.key.text()) if self.register_mode else core.login(self.user.text(), self.pw.text())
        except core.LicenseError as e:
            self.busy = False; self.btn.setEnabled(True); self.btn.setText("Register" if self.register_mode else "Login")
            self.msg.setText(f"<span style='color:{T.bad}'>{e}</span>"); return
        self.btn.setText("Login Successful!"); self.btn.setStyleSheet(f"background:{T.ok};color:#05261a;border:none;")
        QTimer.singleShot(900, lambda: self._open(info))

    def _open(self, info): self.m = Main(info); self.m.show(); self.close()


def main():
    app = QApplication(sys.argv); th.set_accent(load_settings().get("accent_v2", "Turquoise")); app.setStyleSheet(th.qss())
    w = Login(); w.show(); sys.exit(app.exec())


if __name__ == "__main__": main()
