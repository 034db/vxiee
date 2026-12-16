"""Page Optimisation : vraies optimisations Windows, sans toucher aux jeux (aucune injection)."""
import json, os, re, shutil, subprocess, tempfile, threading, time
import psutil
from PySide6.QtCore import Qt, QObject, Signal, QRectF, QPointF
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QLinearGradient, QFont
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QAbstractButton, QProgressBar, QPlainTextEdit, QScrollArea, QFrame)
import core
import theme as th
from theme import T, Card, Toggle, Badge, label, button, header, a

NT = os.name == "nt"
HIGH_PERF = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"
STATE = core.DATA_DIR / "optimizer_state.json"

GAMES = {
    "Valorant":     dict(letter="V", col=("#ff4655", "#b91c3c"), exe="VALORANT-Win64-Shipping.exe", kind="riot"),
    "Fortnite":     dict(letter="F", col=("#7c6cff", "#38bdf8"), exe="FortniteClient-Win64-Shipping.exe", kind="uri", uri="com.epicgames.launcher://apps/Fortnite?action=launch&silent=true"),
    "CS2":          dict(letter="2", col=("#f59e0b", "#ef4444"), exe="cs2.exe", kind="uri", uri="steam://rungameid/730"),
    "Apex Legends": dict(letter="A", col=("#ef4444", "#7f1d1d"), exe="r5apex.exe", kind="uri", uri="steam://rungameid/1172470"),
    "Brawlhalla":   dict(letter="B", col=("#22d3ee", "#6366f1"), exe="Brawlhalla.exe", kind="uri", uri="steam://rungameid/291550"),
}
# jamais proposés à la fermeture
PROTECTED = {"explorer.exe", "svchost.exe", "csrss.exe", "winlogon.exe", "dwm.exe", "system", "services.exe", "lsass.exe", "searchhost.exe",
             "taskmgr.exe", "vgc.exe", "vgtray.exe", "msmpeng.exe", "securityhealthsystray.exe", "vxieeloader.exe", "python.exe", "pythonw.exe",
             "riotclientservices.exe", "valorant-win64-shipping.exe", "steam.exe", "epicgameslauncher.exe", "nvidia overlay.exe", "nvcontainer.exe",
             "ctfmon.exe", "sihost.exe", "runtimebroker.exe", "startmenuexperiencehost.exe", "shellexperiencehost.exe", "audiodg.exe", "fontdrvhost.exe"}


def _run(cmd):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=40, errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return r.returncode, (r.stdout + r.stderr).strip()
    except Exception as e:
        return 1, str(e)


def heavy_apps(limit=12):
    """Applications de l'utilisateur qui consomment le plus de RAM (groupées par nom)."""
    me = os.getpid(); groups = {}
    try: user = psutil.Process().username()
    except Exception: user = None
    for p in psutil.process_iter(["name", "memory_info", "username", "pid"]):
        try:
            n = (p.info["name"] or "").strip()
            if not n or n.lower() in PROTECTED or p.info["pid"] == me or (user and p.info["username"] != user): continue
            g = groups.setdefault(n, [0, 0]); g[0] += p.info["memory_info"].rss; g[1] += 1
        except Exception: pass
    return sorted(((n, v[0] // 2**20, v[1]) for n, v in groups.items() if v[0] // 2**20 >= 120), key=lambda x: -x[1])[:limit]


# ---------- étapes (chacune retourne (ok, message)) ----------
def step_game_mode():
    if not NT: return False, "Mode Jeu : Windows uniquement (ignoré)"
    import winreg
    k = winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\GameBar")
    winreg.SetValueEx(k, "AllowAutoGameMode", 0, winreg.REG_DWORD, 1); winreg.SetValueEx(k, "AutoGameModeEnabled", 0, winreg.REG_DWORD, 1)
    return True, "Mode Jeu de Windows activé"


def step_power():
    if not NT: return False, "Plan d'alimentation : Windows uniquement (ignoré)"
    c, out = _run(["powercfg", "/getactivescheme"]); m = re.search(r"([0-9a-fA-F-]{36})", out)
    if m and m.group(1).lower() != HIGH_PERF:
        STATE.parent.mkdir(parents=True, exist_ok=True); STATE.write_text(json.dumps({"prev_plan": m.group(1)}))
    c, out = _run(["powercfg", "/setactive", HIGH_PERF])
    return c == 0, "Plan « Performances élevées » activé" if c == 0 else "Plan Performances élevées indisponible sur ce PC"


def step_dns():
    if not NT: return False, "Cache DNS : Windows uniquement (ignoré)"
    c, _ = _run(["ipconfig", "/flushdns"]); return c == 0, "Cache DNS vidé"


def step_temp():
    n = freed = 0
    limit = time.time() - 86400   # on ne touche pas aux fichiers de moins de 24 h (programmes en cours)
    for f in os.scandir(tempfile.gettempdir()):
        try:
            if f.stat().st_mtime > limit: continue
            s = f.stat().st_size if f.is_file() else 0; os.remove(f.path) if f.is_file() else shutil.rmtree(f.path); n += 1; freed += s
        except Exception: pass
    return True, f"Fichiers temporaires : {n} éléments supprimés (~{freed // 2**20} Mo)"


def step_close(names):
    if not names: return True, "Aucune application à fermer"
    closed = 0
    for p in psutil.process_iter(["name", "pid"]):
        try:
            if p.info["name"] in names and p.info["name"].lower() not in PROTECTED and p.info["pid"] != os.getpid(): p.terminate(); closed += 1
        except Exception: pass
    return True, f"{closed} processus fermés ({', '.join(sorted(names))})"


def boost_priority(exe):
    for p in psutil.process_iter(["name"]):
        if (p.info["name"] or "").lower() == exe.lower():
            try: p.nice(psutil.HIGH_PRIORITY_CLASS); return True
            except Exception: return False
    return None


def step_priority(exe):
    r = boost_priority(exe) if NT else None
    return (True, "Priorité haute appliquée au jeu") if r else (True, "Jeu pas encore lancé : la priorité sera appliquée au lancement")


def restore():
    msgs = []
    try:
        prev = json.loads(STATE.read_text()).get("prev_plan")
        if prev and NT: c, _ = _run(["powercfg", "/setactive", prev]); msgs.append("Ancien plan d'alimentation rétabli" if c == 0 else "Plan d'alimentation non rétabli")
    except Exception: pass
    return msgs or ["Rien à annuler"]


def launch(game):
    g = GAMES[game]
    if g["kind"] == "riot":
        p = r"C:\Riot Games\Riot Client\RiotClientServices.exe"
        if not (NT and os.path.exists(p)): return False, "Riot Client introuvable : lance Valorant toi-même"
        subprocess.Popen([p, "--launch-product=valorant", "--launch-patchline=live"])
    else:
        if not NT: return False, "Lancement : Windows uniquement"
        os.startfile(g["uri"])
    threading.Thread(target=_watch_priority, args=(g["exe"],), daemon=True).start()
    return True, f"{game} en cours de lancement"


def _watch_priority(exe):
    for _ in range(90):   # attend jusqu'à 3 min que le jeu apparaisse
        if boost_priority(exe): return
        time.sleep(2)


# ---------- UI ----------
class GameCard(QAbstractButton):
    def __init__(self, name):
        super().__init__(); self.name = name; self.g = GAMES[name]; self.setCheckable(True); self.setFixedSize(138, 132)
        self.setCursor(Qt.PointingHandCursor); self.setAttribute(Qt.WA_Hover)

    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        on = self.isChecked()
        p.setPen(QPen(QColor(T.accent) if on else QColor(T.border), 2 if on else 1)); p.setBrush(a(T.accent, .12) if on else QColor(T.card))
        p.drawRoundedRect(r, 16, 16)
        t = QRectF(r.center().x() - 31, r.top() + 14, 62, 62); gr = QLinearGradient(t.topLeft(), t.bottomRight())
        gr.setColorAt(0, QColor(self.g["col"][0])); gr.setColorAt(1, QColor(self.g["col"][1]))
        p.setPen(Qt.NoPen); p.setBrush(gr); p.drawRoundedRect(t, 18, 18)
        p.setPen(QColor("white")); p.setFont(QFont("Segoe UI", 24, QFont.Bold)); p.drawText(t, Qt.AlignCenter, self.g["letter"])
        p.setPen(QColor("white" if on else T.muted)); f = QFont("Segoe UI", 10); f.setBold(on); p.setFont(f)
        p.drawText(QRectF(r.left(), r.top() + 84, r.width(), 36), Qt.AlignCenter, self.name)


class Sig(QObject):
    prog = Signal(int, str); log = Signal(str); done = Signal(bool)


class OptimizePage(QWidget):
    STEPS = [("game", "Mode Jeu de Windows", "Active le mode jeu (priorité aux ressources du jeu)"),
             ("power", "Plan Performances élevées", "L'ancien plan est rétabli avec « Annuler »"),
             ("dns", "Vider le cache DNS", "Peut aider en cas de lag ou de connexion instable"),
             ("temp", "Nettoyer les fichiers temporaires", "Libère de l'espace et allège le disque"),
             ("prio", "Priorité haute pour le jeu", "Appliquée automatiquement dès que le jeu démarre")]

    def __init__(self):
        super().__init__(); self.sig = Sig(); self.game = "Valorant"; self.optimized = False; self.running = False
        self.sig.prog.connect(self.on_prog); self.sig.log.connect(lambda s: self.logbox.appendPlainText(s)); self.sig.done.connect(self.on_done)
        l = QVBoxLayout(self); l.setContentsMargins(30, 24, 30, 24); l.setSpacing(14)
        l.addWidget(header("Optimisation", "Choisis ton jeu, optimise ton PC, puis lance-le"))
        row = QHBoxLayout(); row.setSpacing(12); self.cards = {}
        for n in GAMES:
            c = GameCard(n); c.clicked.connect(lambda _=0, n=n: self.pick(n)); row.addWidget(c); self.cards[n] = c
        row.addStretch(); l.addLayout(row); self.cards[self.game].setChecked(True)
        cols = QHBoxLayout(); cols.setSpacing(12)
        c1 = Card(); c1.lay.addWidget(label("CE QUI SERA FAIT", "sec")); self.tg = {}
        for key, name, desc in self.STEPS:
            r = QHBoxLayout(); col = QVBoxLayout(); col.setSpacing(0); col.addWidget(label(name)); col.addWidget(label(desc, "muted")); r.addLayout(col); r.addStretch()
            t = Toggle(True); r.addWidget(t); self.tg[key] = t; c1.lay.addLayout(r)
        cols.addWidget(c1, 1)
        c2 = Card(); top = QHBoxLayout(); top.addWidget(label("APPLICATIONS À FERMER", "sec")); top.addStretch()
        rf = button("Actualiser", "ghost"); rf.clicked.connect(self.refresh_apps); top.addWidget(rf); c2.lay.addLayout(top)
        c2.lay.addWidget(label("Coche celles que tu veux fermer (elles consomment de la RAM)", "muted"))
        sc = QScrollArea(); sc.setWidgetResizable(True); sc.setFrameShape(QFrame.NoFrame); sc.setMinimumHeight(120)
        self.appbox = QWidget(); self.appl = QVBoxLayout(self.appbox); self.appl.setContentsMargins(0, 0, 0, 0); self.appl.setSpacing(6); sc.setWidget(self.appbox)
        c2.lay.addWidget(sc, 1); cols.addWidget(c2, 1); l.addLayout(cols, 1)
        self.bar = QProgressBar(); self.bar.setFixedHeight(10); self.bar.setTextVisible(False)
        self.bar.setStyleSheet(f"QProgressBar{{background:{T.panel};border:1px solid {T.border};border-radius:5px;}}"
                               f"QProgressBar::chunk{{border-radius:4px;background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {T.accent},stop:1 {T.accent2});}}")
        self.status = label("Prêt.", "sub"); l.addWidget(self.status); l.addWidget(self.bar)
        self.logbox = QPlainTextEdit(readOnly=True); self.logbox.setFixedHeight(84); l.addWidget(self.logbox)
        br = QHBoxLayout(); self.undo = button("Annuler les changements", "danger"); self.undo.clicked.connect(self.do_undo)
        self.go = button("Optimiser", "primary"); self.go.setFixedHeight(44); self.go.setMinimumWidth(200); self.go.clicked.connect(self.start)
        self.play = button("Lancer le jeu", "primary"); self.play.setFixedHeight(44); self.play.setMinimumWidth(180); self.play.hide(); self.play.clicked.connect(self.do_launch)
        br.addWidget(self.undo); br.addStretch(); br.addWidget(self.play); br.addWidget(self.go); l.addLayout(br)
        self.apps = {}; self.refresh_apps(); self.pick(self.game)

    def pick(self, n):
        self.game = n
        for k, c in self.cards.items(): c.setChecked(k == n)
        self.go.setText(f"Optimiser pour {n}"); self.play.setText(f"Lancer {n}"); self.play.setVisible(False); self.optimized = False
        self.bar.setValue(0); self.status.setText("Prêt.")

    def refresh_apps(self):
        while self.appl.count():
            w = self.appl.takeAt(0).widget()
            if w: w.deleteLater()
        self.apps = {}
        for n, mb, cnt in heavy_apps():
            r = QWidget(); h = QHBoxLayout(r); h.setContentsMargins(0, 0, 0, 0); h.addWidget(label(n)); h.addWidget(label(f"{mb} Mo" + (f" · {cnt} processus" if cnt > 1 else ""), "muted"))
            h.addStretch(); t = Toggle(False); h.addWidget(t); self.appl.addWidget(r); self.apps[n] = t
        if not self.apps: self.appl.addWidget(label("Aucune application gourmande détectée.", "muted"))
        self.appl.addStretch()

    def start(self):
        if self.running: return
        self.running = True; self.go.setEnabled(False); self.play.hide(); self.logbox.clear()
        names = [n for n, t in self.apps.items() if t.isChecked()]
        plan = []
        if self.tg["game"].isChecked(): plan.append(("Mode Jeu de Windows", step_game_mode))
        if self.tg["power"].isChecked(): plan.append(("Plan Performances élevées", step_power))
        if self.tg["dns"].isChecked(): plan.append(("Cache DNS", step_dns))
        if self.tg["temp"].isChecked(): plan.append(("Fichiers temporaires", step_temp))
        if names: plan.append(("Fermeture des applications", lambda: step_close(set(names))))
        if self.tg["prio"].isChecked(): plan.append(("Priorité du jeu", lambda: step_priority(GAMES[self.game]["exe"])))
        threading.Thread(target=self.work, args=(plan,), daemon=True).start()

    def work(self, plan):
        n = max(len(plan), 1); self.sig.prog.emit(0, "Préparation…"); time.sleep(.4)
        for i, (name, fn) in enumerate(plan):
            self.sig.prog.emit(int(100 * i / n), f"{name}…")
            try: ok, msg = fn()
            except Exception as e: ok, msg = False, f"{name} : erreur ({e})"
            self.sig.log.emit(("✓ " if ok else "• ") + msg); time.sleep(.55)
        self.sig.prog.emit(100, "Terminé"); self.sig.done.emit(True)

    def on_prog(self, v, t): self.bar.setValue(v); self.status.setText(t)

    def on_done(self, _):
        self.running = False; self.go.setEnabled(True); self.go.setText("Optimiser à nouveau"); self.play.show(); self.optimized = True
        self.status.setText(f"<span style='color:{T.ok}'>Optimisation terminée.</span> Tu peux lancer {self.game}.")
        self.refresh_apps()

    def do_launch(self):
        ok, msg = launch(self.game); self.logbox.appendPlainText(("✓ " if ok else "• ") + msg)

    def do_undo(self):
        for m in restore(): self.logbox.appendPlainText("↩ " + m)
