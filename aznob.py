#!/usr/bin/env python3
"""
Aznob (Jarvis / Медуза) — единый локальный AI-ассистент.
v3.0 — MIT License
"""
import os, sys, json, re, time, shutil, platform, sqlite3, subprocess, threading
import urllib.request, urllib.parse, urllib.error
from pathlib import Path

AZNOB = "Aznob"
ALIAS = "Jarvis"
ABBR = "AZN"
FULL_NAME = "Aznob AI Assistant"
VERSION = "3.0.0"

ROOT = Path.home() / ".aznob"
ROOT.mkdir(exist_ok=True)
DB = ROOT / "brain.db"
PAPER = ROOT / "paper.json"
IDENT = ROOT / "identity.json"

MODELS = {"big": "llama3.1:8b", "mid": "qwen2.5:3b", "tiny": "qwen2.5:0.5b"}
SKILLS = {}

def probe():
    h = {"os": platform.system(), "arch": platform.machine(),
         "cpu": os.cpu_count() or 1, "ram_gb": 0,
         "gpu": bool(shutil.which("nvidia-smi")),
         "termux": "TERMUX_VERSION" in os.environ,
         "ollama": bool(shutil.which("ollama"))}
    try:
        if h["os"] == "Linux":
            for line in open("/proc/meminfo"):
                if line.startswith("MemTotal"):
                    h["ram_gb"] = round(int(line.split()[1]) / 1048576, 1)
                    break
    except Exception:
        pass
    return h

def pick_engine(h):
    if not h["ollama"]: return "heuristic"
    if h["gpu"] and h["ram_gb"] >= 16: return "big"
    if h["ram_gb"] >= 8: return "mid"
    return "tiny"
  class Memory:
    def __init__(self, db=DB):
        self.db = db
        c = sqlite3.connect(db)
        c.execute("""CREATE TABLE IF NOT EXISTS mem(
            id INTEGER PRIMARY KEY, ts REAL, k TEXT, v TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS log(
            id INTEGER PRIMARY KEY, ts REAL, u TEXT, a TEXT)""")
        c.commit(); c.close()
    def _c(self): return sqlite3.connect(self.db)
    def remember(self, k, v):
        c = self._c()
        c.execute("INSERT INTO mem(ts,k,v) VALUES(?,?,?)", (time.time(), k, v))
        c.commit(); c.close()
    def recall(self, k, n=5):
        c = self._c()
        r = c.execute("SELECT v FROM mem WHERE k LIKE ? ORDER BY id DESC LIMIT ?",
                      (f"%{k}%", n)).fetchall()
        c.close(); return [x[0] for x in r]
    def log(self, u, a):
        c = self._c()
        c.execute("INSERT INTO log(ts,u,a) VALUES(?,?,?)", (time.time(), u, a))
        c.commit(); c.close()
    def minimize(self, days=7):
        c = self._c()
        c.execute("DELETE FROM log WHERE ts < ?", (time.time() - days*86400,))
        c.commit(); c.close()

def skill(name, desc):
    def deco(fn):
        SKILLS[name] = {"fn": fn, "desc": desc}
        return fn
    return deco

def run(name, **kw):
    if name not in SKILLS: return f"нет навыка {name}"
    try: return SKILLS[name]["fn"](**kw)
    except Exception as e: return f"ошибка {name}: {e}"

def catalog():
    return "\n".join(f"- {n}: {s['desc']}" for n, s in SKILLS.items())

@skill("get_time", "Текущее время и дата")
def _t(): return time.strftime("%H:%M, %d.%m.%Y")

@skill("shell", "Разрешённая shell-команда (cmd)")
def _sh(cmd):
    allowed = ("ls","pwd","whoami","date","uptime","df","uname")
    if not cmd.strip().startswith(allowed):
        return f"запрещено. Разрешено: {allowed}"
    return subprocess.getoutput(cmd)[:2000]

@skill("read_file", "Прочитать файл (path)")
def _rf(path):
    p = Path(path).expanduser()
    return p.read_text(errors="ignore")[:4000] if p.exists() else "нет файла"
@skill("list_dir", "Список файлов (path)")
def _ls(path="."):
    p = Path(path).expanduser()
    return "\n".join(x.name for x in p.iterdir())[:2000] if p.exists() else "нет папки"

@skill("write_file", "Записать в файл (path, text)")
def _wf(path, text):
    Path(path).expanduser().write_text(text)
    return f"записано в {path}"

@skill("remember", "Запомнить факт (k, v)")
def _rem(k, v): Memory().remember(k, v); return "запомнил"

@skill("recall", "Найти в памяти (k)")
def _rec(k): return "\n".join(Memory().recall(k)) or "пусто"

@skill("web_search", "Поиск в интернете (q)")
def _ws(q, n=3):
    try:
        from duckduckgo_search import DDGS
        with DDGS() as d: r = list(d.text(q, max_results=n))
        return "\n".join(f"{x['title']}: {x['body'][:200]}" for x in r)
    except Exception as e: return f"ошибка: {e}"

@skill("crypto_price", "Цена криптопары Binance (s='BTCUSDT')")
def _cp(s="BTCUSDT"):
    try:
        r = urllib.request.urlopen(
            f"https://api.binance.com/api/v3/ticker/price?symbol={s}", timeout=5)
        return json.loads(r.read()).get("price", "нет")
    except Exception as e: return f"ошибка: {e}"

def _pl(cash=10.0):
    return json.loads(PAPER.read_text()) if PAPER.exists() else {"cash": cash, "pos": {}}
def _ps(d): PAPER.write_text(json.dumps(d, indent=2))

@skill("paper_buy", "Купить виртуально (s, usd)")
def _pb(s, usd):
    d = _pl()
    if usd > d["cash"]: return f"недостаточно: {d['cash']:.2f}"
    p = float(_cp(s)); qty = usd / p
    d["pos"][s] = d["pos"].get(s, 0) + qty; d["cash"] -= usd; _ps(d)
    return f"куплено {qty:.8f} {s} по {p}, кэш {d['cash']:.2f}"

@skill("paper_sell", "Продать виртуально (s, qty)")
def _sell(s, qty):
    d = _pl()
    if d["pos"].get(s, 0) < qty: return "недостаточно"
    p = float(_cp(s)); d["pos"][s] -= qty; d["cash"] += qty * p; _ps(d)
    return f"продано {qty} {s} по {p}, кэш {d['cash']:.2f}"

@skill("paper_status", "Виртуальный портфель")
def _pst(): return json.dumps(_pl(), indent=2)

def identity_verify():
    if not IDENT.exists():
        IDENT.write_text(json.dumps({
            "name": AZNOB, "alias": ALIAS, "abbr": ABBR,
            "full_name": FULL_NAME, "version": VERSION,
            "created": time.time()
        }, indent=2))
        try: os.chmod(IDENT, 0o444)
        except Exception: pass
        return f"✅ Aznob identity инициализирована (v{VERSION})"
    saved = json.loads(IDENT.read_text())
    if saved.get("name") != "Aznob":
        return f"⛔ ТАМПЕР: имя изменено на '{saved.get('name')}'"
    return f"✅ Aznob identity подтверждена (v{VERSION})"
def verify():
    print(f"=== Aznob verify === {platform.system()} / {platform.machine()} ===")
    h = probe()
    eng = pick_engine(h)
    print(f"OS: {h['os']} | RAM: {h['ram_gb']}GB | GPU: {h['gpu']} | "
          f"Termux: {h['termux']} | Ollama: {h['ollama']}")
    print(f"Движок: {eng} ({MODELS.get(eng, 'heuristic')})")
    print(f"Навыков: {len(SKILLS)}")
    for n, s in sorted(SKILLS.items()):
        print(f"  • {n}: {s['desc']}")

def main():
    args = sys.argv[1:]
    if "--verify" in args:
        print(identity_verify()); print(); verify(); return
    h = probe(); eng = pick_engine(h)
    mem = Memory()
    print("═" * 60)
    print(f"  AZNOB · AI ASSISTANT · alias: Jarvis · v{VERSION}")
    print("  Единый локальный AI-ассистент. Бесплатно. MIT.")
    print("═" * 60)
    print(identity_verify())
    print(f"Движок: {eng} ({MODELS.get(eng, 'heuristic')}) | Навыков: {len(SKILLS)}")
    print("Команды: /verify /skills /diag /min /help")
    print()
    while True:
        try:
            u = input("Ты: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nпока.")
            break
        if not u: continue
        if u == "/verify": verify(); continue
        if u == "/skills": print(catalog()); continue
        if u == "/diag":
            print(json.dumps({"hw": h, "engine": eng}, indent=2, ensure_ascii=False)); continue
        if u == "/min": mem.minimize(); print("память очищена"); continue
        if u == "/help":
            print("Команды: /verify /skills /diag /min /help")
            continue
        # — простые команды —
        low = u.lower()
        if "время" in low:
            print(f"Aznob: {run('get_time')}"); continue
        if "цена" in low and ("btc" in low or "крипт" in low):
            print(f"Aznob: {run('crypto_price', s='BTCUSDT')}"); continue
        if "поиск" in low or "найди" in low:
            print(f"Aznob: {run('web_search', q=u)}"); continue
        print("Aznob: Ядро без LLM. Установи Ollama для полного режима.")

if __name__ == "__main__":
    main()
