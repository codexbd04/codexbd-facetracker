import json
import secrets
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

RENDER_BASE_URL = "https://codexbd-facetracker.onrender.com"
BOT_TOKEN = ""
CHAT_ID = ""
ACTIVE_URL = ""
ACTIVE_SID = ""
TOOL_STOPPED = False
LAST_UPDATE_ID = 0
POLL_RUNNING = True
LAST_PING_TIME = 0.0
BROWSER_ACTIVE = False
PRINT_LOCK = threading.Lock()

C_CYAN = "\033[96m"
C_MINT = "\033[92m"
C_AMBER = "\033[93m"
C_RED = "\033[91m"
C_DIM = "\033[90m"
C_BOLD = "\033[1m"
C_RESET = "\033[0m"


def termux_log(msg):
    with PRINT_LOCK:
        sys.stdout.write(f"\r\033[2K{msg}\n{C_BOLD}{C_CYAN}codexbd-shell> {C_RESET}")
        sys.stdout.flush()


def clear_screen():
    try:
        subprocess.run(["clear"], check=False)
    except Exception:
        pass
    sys.stdout.write("\033[3J\033[2J\033[H")
    sys.stdout.flush()


def animate_check(label, fn, sec=1.0):
    glyphs = ["[■□□□□]", "[■■□□□]", "[■■■□□]", "[■■■■□]", "[■■■■■]"]
    spin = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]
    t0 = time.time()
    idx = 0
    while time.time() - t0 < sec:
        g = glyphs[min(len(glyphs) - 1, int(((time.time() - t0) / sec) * len(glyphs)))]
        sys.stdout.write(f"\r{C_CYAN}{spin[idx % len(spin)]} {label} {g}{C_RESET}")
        sys.stdout.flush()
        idx += 1
        time.sleep(0.08)
    try:
        ok, info = fn()
    except Exception as e:
        ok, info = False, str(e)
    sys.stdout.write("\r\033[2K")
    if ok:
        print(f"{C_MINT}[VERIFIED] {label} -> {info}{C_RESET}")
    else:
        print(f"{C_RED}[INVALID]  {label} -> {info}{C_RESET}")
    return ok


def search_bot_token(token):
    if not token or ":" not in token or len(token) < 20:
        return False, "BAD TOKEN FORMAT"
    try:
        url = f"https://api.telegram.org/bot{token}/getMe"
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if data.get("ok"):
            bot_name = data.get("result", {}).get("username", "BOT")
            return True, f"@{bot_name}"
        return False, "TOKEN REJECTED"
    except urllib.error.HTTPError as e:
        if e.code == 401:
            return False, "UNAUTHORIZED TOKEN"
        return False, f"HTTP {e.code}"
    except Exception:
        return False, "NETWORK SEARCH FAILED"


def search_chat_id(token, chat_id):
    cid = chat_id.strip()
    if not cid or not cid.lstrip("-").isdigit():
        return False, "BAD CHAT ID FORMAT"
    try:
        url = f"https://api.telegram.org/bot{token}/getChat?chat_id={urllib.parse.quote(cid)}"
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if data.get("ok"):
            res = data.get("result", {})
            title = res.get("username") or res.get("first_name") or res.get("title") or cid
            return True, f"{cid} ({title})"
        return False, "CHAT NOT FOUND"
    except urllib.error.HTTPError as e:
        if e.code in (400, 403):
            return False, "CHAT UNREACHABLE"
        return False, f"HTTP {e.code}"
    except Exception:
        return False, "NETWORK SEARCH FAILED"


def send_tg_message(token, chat_id, text):
    if not token or not chat_id:
        return
    try:
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        payload = urllib.parse.urlencode({"chat_id": chat_id, "text": text}).encode("utf-8")
        req = urllib.request.Request(url, data=payload, method="POST")
        with urllib.request.urlopen(req, timeout=6):
            pass
    except Exception:
        pass


def new_sid():
    return secrets.token_hex(4).upper()


def build_render_url(token, chat_id):
    global ACTIVE_SID, TOOL_STOPPED
    TOOL_STOPPED = False
    if not ACTIVE_SID:
        ACTIVE_SID = new_sid()
    base = RENDER_BASE_URL.strip().rstrip("/")
    query = urllib.parse.urlencode({
        "token": token.strip(),
        "chat_id": chat_id.strip(),
        "sid": ACTIVE_SID,
    })
    return f"{base}/?{query}"


def generate_link():
    global ACTIVE_URL
    if not BOT_TOKEN or not CHAT_ID:
        print(f"{C_RED}[ERR] Bot Token and Chat ID required.{C_RESET}")
        return
    ACTIVE_URL = build_render_url(BOT_TOKEN, CHAT_ID)
    print(f"{C_BOLD}{C_MINT}[SESSION ID] {ACTIVE_SID}{C_RESET}")
    print(f"{C_BOLD}{C_MINT}[RENDER URL] {ACTIVE_URL}{C_RESET}")


def stop_session(reason="STOPPED"):
    global ACTIVE_SID, ACTIVE_URL, TOOL_STOPPED, BROWSER_ACTIVE
    old_sid = ACTIVE_SID
    TOOL_STOPPED = True
    BROWSER_ACTIVE = False
    ACTIVE_URL = ""
    if BOT_TOKEN and CHAT_ID:
        send_tg_message(
            BOT_TOKEN,
            CHAT_ID,
            f"[TOOL_STOPPED]\nSID    : {old_sid or 'ALL'}\nREASON : {reason}"
        )
    ACTIVE_SID = ""
    print(f"{C_AMBER}[STOPPED] Session stopped ({reason}). Link is now inactive.{C_RESET}")


def handle_incoming_message(text):
    global LAST_PING_TIME, BROWSER_ACTIVE
    if not text:
        return

    if "[TOOL_STOPPED]" in text:
        return

    if "[PING]" in text:
        LAST_PING_TIME = time.time()
        if not BROWSER_ACTIVE:
            BROWSER_ACTIVE = True
            sid_val = ACTIVE_SID
            for ln in text.splitlines():
                if "SID" in ln and ":" in ln:
                    sid_val = ln.split(":", 1)[1].strip()
            termux_log(f"{C_CYAN}[BROWSER ACTIVE] Tracker opened in browser (SID: {sid_val or 'N/A'}){C_RESET}")
        return

    if "[BROWSER_CLOSED]" in text:
        BROWSER_ACTIVE = False
        sid_val = ""
        for ln in text.splitlines():
            if "SID" in ln and ":" in ln:
                sid_val = ln.split(":", 1)[1].strip()
        termux_log(f"{C_AMBER}[BROWSER CLOSED] User closed browser (SID: {sid_val or 'N/A'}){C_RESET}")
        return

    if "Face Sig" in text or "Eye Print" in text or "Subject" in text:
        summary = []
        for ln in text.splitlines():
            clean = ln.strip()
            if clean and not clean.startswith("FACE & EYE TRACKER") and not clean.lower().startswith("dev"):
                summary.append(clean)
        termux_log(f"{C_MINT}[TELEGRAM DATA] Data sent to Telegram -> {' | '.join(summary)}{C_RESET}")
    else:
        termux_log(f"{C_CYAN}[TELEGRAM] {text.replace(chr(10), ' | ')}{C_RESET}")


def tg_poller():
    global LAST_UPDATE_ID, BROWSER_ACTIVE
    while POLL_RUNNING:
        if BOT_TOKEN:
            try:
                q = urllib.parse.urlencode({"offset": LAST_UPDATE_ID + 1, "timeout": 8})
                url = f"https://api.telegram.org/bot{BOT_TOKEN}/getUpdates?{q}"
                req = urllib.request.Request(url, method="GET")
                with urllib.request.urlopen(req, timeout=12) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                if data.get("ok"):
                    for upd in data.get("result", []):
                        uid = upd.get("update_id", 0)
                        if uid > LAST_UPDATE_ID:
                            LAST_UPDATE_ID = uid
                        msg = upd.get("message") or upd.get("edited_message") or {}
                        txt = msg.get("text")
                        if txt:
                            handle_incoming_message(txt)
            except Exception:
                time.sleep(2)

        if BROWSER_ACTIVE and LAST_PING_TIME > 0 and (time.time() - LAST_PING_TIME > 12):
            BROWSER_ACTIVE = False
            termux_log(f"{C_AMBER}[BROWSER CLOSED] User closed browser (heartbeat lost){C_RESET}")

        time.sleep(0.5)


def banner():
    clear_screen()
    print(f"{C_CYAN}{C_BOLD}")
    print("========================================")
    print("             CODEX BD")
    print("========================================")
    print("TOOL  : Face & Eye Tracker")
    print("BRAND : CodeEx BD")
    print("DEV   : KHOKON TALUKDAR")
    print("HOST  : Render Web <-> Telegram Relay")
    print("HOWTO : Token/Chat -> y for link -> open")
    print("========================================")
    print(f"{C_RESET}")


def custom_shell():
    global BOT_TOKEN, CHAT_ID, ACTIVE_URL, ACTIVE_SID, POLL_RUNNING
    print(f"\n{C_CYAN}{C_BOLD}--- CODEEX BD SHELL ---{C_RESET}")
    print(f"{C_DIM}cmds: link | stop | status | token | chatid | cls | exit{C_RESET}\n")

    while True:
        try:
            line = input(f"{C_BOLD}{C_CYAN}codexbd-shell> {C_RESET}").strip()
        except (KeyboardInterrupt, EOFError):
            stop_session("INTERRUPTED")
            POLL_RUNNING = False
            print(f"\n{C_CYAN}[EXIT] Leaving CodeEx BD Shell. Link disabled.{C_RESET}")
            break

        if not line:
            continue
        cmd = line.lower()

        if cmd == "link":
            generate_link()
        elif cmd == "stop":
            stop_session("MANUAL STOP")
        elif cmd == "status":
            print(f"  HOST_BASE  : {RENDER_BASE_URL}")
            print(f"  SESSION_ID : {ACTIVE_SID if ACTIVE_SID else 'STOPPED / NONE'}")
            print(f"  LINK       : {ACTIVE_URL if ACTIVE_URL else 'INACTIVE'}")
            print(f"  TOKEN      : {'SET' if BOT_TOKEN else 'UNSET'}")
            print(f"  CHAT_ID    : {CHAT_ID if CHAT_ID else 'UNSET'}")
        elif cmd == "token":
            t_in = input(f"{C_CYAN}New Bot Token : {C_RESET}").strip()
            if animate_check("SEARCHING BOT TOKEN", lambda: search_bot_token(t_in), sec=1.0):
                BOT_TOKEN = t_in
                ACTIVE_SID = new_sid()
                ACTIVE_URL = ""
                print(f"{C_AMBER}[INFO] Token updated. Type 'link' for a new session link.{C_RESET}")
        elif cmd == "chatid":
            c_in = input(f"{C_CYAN}New Chat ID   : {C_RESET}").strip()
            if animate_check("SEARCHING CHAT ID", lambda: search_chat_id(BOT_TOKEN, c_in), sec=1.0):
                CHAT_ID = c_in
                ACTIVE_SID = new_sid()
                ACTIVE_URL = ""
                print(f"{C_AMBER}[INFO] Chat ID updated. Type 'link' for a new session link.{C_RESET}")
        elif cmd == "cls":
            banner()
        elif cmd == "exit":
            stop_session("EXITED TOOL")
            POLL_RUNNING = False
            print(f"{C_CYAN}[EXIT] Leaving CodeEx BD Shell. Link disabled.{C_RESET}")
            break
        else:
            print(f"{C_AMBER}[?] Unknown command: {line}{C_RESET}")


if __name__ == "__main__":
    banner()
    animate_check("LOADING CORE MODULES", lambda: (True, "READY"), sec=0.8)

    while True:
        BOT_TOKEN = input(f"{C_CYAN}[?] Bot Token : {C_RESET}").strip()
        if animate_check("SEARCHING BOT TOKEN", lambda: search_bot_token(BOT_TOKEN), sec=1.0):
            break

    while True:
        CHAT_ID = input(f"{C_CYAN}[?] Chat ID   : {C_RESET}").strip()
        if animate_check("SEARCHING CHAT ID", lambda: search_chat_id(BOT_TOKEN, CHAT_ID), sec=1.0):
            break

    t = threading.Thread(target=tg_poller, daemon=True)
    t.start()

    ans = input(f"{C_MINT}[?] Get hosted tracker URL? (y/n) : {C_RESET}").strip().lower()
    if ans == "y":
        generate_link()
    else:
        print(f"{C_AMBER}[STANDBY] Type 'link' in codexbd-shell anytime to get URL.{C_RESET}")

    custom_shell()
