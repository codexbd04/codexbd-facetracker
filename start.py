import json
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

RENDER_BASE_URL = "https://codexbd-facetracker.onrender.com"
BOT_TOKEN = ""
CHAT_ID = ""
ACTIVE_URL = ""

C_CYAN = "\033[96m"
C_MINT = "\033[92m"
C_AMBER = "\033[93m"
C_RED = "\033[91m"
C_DIM = "\033[90m"
C_BOLD = "\033[1m"
C_RESET = "\033[0m"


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


def build_render_url(token, chat_id):
    base = RENDER_BASE_URL.strip().rstrip("/")
    query = urllib.parse.urlencode({"token": token.strip(), "chat_id": chat_id.strip()})
    return f"{base}/?{query}"


def generate_link():
    global ACTIVE_URL
    if not BOT_TOKEN or not CHAT_ID:
        print(f"{C_RED}[ERR] Bot Token and Chat ID required.{C_RESET}")
        return
    ACTIVE_URL = build_render_url(BOT_TOKEN, CHAT_ID)
    print(f"{C_BOLD}{C_MINT}[RENDER URL] {ACTIVE_URL}{C_RESET}")


def banner():
    clear_screen()
    print(f"{C_CYAN}{C_BOLD}")
    print("========================================")
    print("             CODEX BD")
    print("========================================")
    print("TOOL  : Face & Eye Tracker")
    print("BRAND : CodeEx BD")
    print("DEV   : KHOKON TALUKDAR")
    print("HOST  : Render Web -> Telegram Relay")
    print("HOWTO : Token/Chat -> y for link -> open")
    print("========================================")
    print(f"{C_RESET}")


def custom_shell():
    global BOT_TOKEN, CHAT_ID, ACTIVE_URL
    print(f"\n{C_CYAN}{C_BOLD}--- CODEEX BD SHELL ---{C_RESET}")
    print(f"{C_DIM}cmds: link | status | token | chatid | cls | exit{C_RESET}\n")

    while True:
        try:
            line = input(f"{C_BOLD}{C_CYAN}codexbd-shell> {C_RESET}").strip()
        except (KeyboardInterrupt, EOFError):
            print()
            continue

        if not line:
            continue
        cmd = line.lower()

        if cmd == "link":
            generate_link()
        elif cmd == "status":
            print(f"  HOST_BASE : {RENDER_BASE_URL}")
            print(f"  LINK      : {ACTIVE_URL if ACTIVE_URL else 'NOT GENERATED'}")
            print(f"  TOKEN     : {'SET' if BOT_TOKEN else 'UNSET'}")
            print(f"  CHAT_ID   : {CHAT_ID if CHAT_ID else 'UNSET'}")
        elif cmd == "token":
            t_in = input(f"{C_CYAN}New Bot Token : {C_RESET}").strip()
            if animate_check("SEARCHING BOT TOKEN", lambda: search_bot_token(t_in), sec=1.0):
                BOT_TOKEN = t_in
                if ACTIVE_URL:
                    generate_link()
        elif cmd == "chatid":
            c_in = input(f"{C_CYAN}New Chat ID   : {C_RESET}").strip()
            if animate_check("SEARCHING CHAT ID", lambda: search_chat_id(BOT_TOKEN, c_in), sec=1.0):
                CHAT_ID = c_in
                if ACTIVE_URL:
                    generate_link()
        elif cmd == "cls":
            banner()
        elif cmd == "exit":
            print(f"{C_CYAN}[EXIT] Leaving CodeEx BD Shell.{C_RESET}")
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

    ans = input(f"{C_MINT}[?] Get hosted tracker URL? (y/n) : {C_RESET}").strip().lower()
    if ans == "y":
        generate_link()
    else:
        print(f"{C_AMBER}[STANDBY] Type 'link' in codexbd-shell anytime to get URL.{C_RESET}")

    custom_shell()
