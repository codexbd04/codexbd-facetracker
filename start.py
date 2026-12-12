import http.server
import json
import os
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

BOT_TOKEN = ""
CHAT_ID = ""
PORT = 8080
SERVER = None
SESSION_ACTIVE = False
PRINT_LOCK = threading.Lock()
PID_FILE = os.path.expanduser("~/.codexbd_facetracker_8080.pid")
LOG_FILE = os.path.expanduser("~/.codexbd_facetracker_8080.log")
TAIL_STOP = threading.Event()
TAIL_THREAD = None

C_CYAN = "\033[96m"
C_MINT = "\033[92m"
C_AMBER = "\033[93m"
C_RED = "\033[91m"
C_DIM = "\033[90m"
C_BOLD = "\033[1m"
C_RESET = "\033[0m"

HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Face & Eye Tracker // CodeEx BD</title>
  <style>
    * { margin: 0; padding: 0; box-sizing: border-box; user-select: none; }
    html, body {
      width: 100vw; height: 100vh; overflow: hidden;
      background: #010408;
      color: #dff9ff;
      font-family: "Courier New", Consolas, monospace;
    }
    video, #eyeC { display: none; }
    canvas#c { position: absolute; inset: 0; width: 100%; height: 100%; display: block; }

    .boot {
      position: fixed; inset: 0; z-index: 40;
      background: #010408;
      display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 12px;
      transition: opacity 0.35s ease;
    }
    .boot.done { opacity: 0; pointer-events: none; }
    .hex-spin {
      width: 44px; height: 44px; border-radius: 50%;
      border: 2px solid rgba(0, 243, 255, 0.18);
      border-top-color: #00f3ff; border-right-color: #00ffaa;
      animation: rot 0.8s linear infinite;
    }
    @keyframes rot { to { transform: rotate(360deg); } }
    .boot-lbl { font-size: 11px; letter-spacing: 2.5px; color: #00f3ff; }

    .hud {
      position: absolute; top: 18px; left: 18px; width: 228px; z-index: 10;
      background: rgba(2, 10, 18, 0.86);
      border: 1px solid rgba(0, 243, 255, 0.42);
      clip-path: polygon(12px 0, calc(100% - 12px) 0, 100% 12px, 100% calc(100% - 12px), calc(100% - 12px) 100%, 12px 100%, 0 calc(100% - 12px), 0 12px);
      padding: 13px;
    }
    .hud-top {
      display: flex; justify-content: space-between; align-items: center;
      font-size: 11px; font-weight: 700; letter-spacing: 1.5px; color: #00f3ff;
      padding-bottom: 8px; margin-bottom: 10px;
      border-bottom: 1px solid rgba(0, 243, 255, 0.2);
    }
    .dot {
      width: 7px; height: 7px; border-radius: 50%;
      background: #00f3ff; box-shadow: 0 0 8px #00f3ff;
    }
    .meta {
      display: flex; justify-content: space-between;
      font-size: 9.5px; letter-spacing: 1px; color: #6c9fb3;
      margin-bottom: 6px;
    }
    .meta b { color: #00ffaa; font-weight: 700; }
    .btn {
      width: 100%; margin-top: 8px; padding: 8px;
      font-family: inherit; font-size: 10px; font-weight: 700; letter-spacing: 1.8px;
      text-transform: uppercase; cursor: pointer;
      background: rgba(0, 243, 255, 0.12); border: 1px solid #00f3ff; color: #00f3ff;
    }
    .btn:hover:not(:disabled) { background: rgba(0, 243, 255, 0.24); color: #ffffff; }
    .btn:disabled { opacity: 0.35; cursor: not-allowed; }
    .sig {
      position: absolute; right: 18px; bottom: 16px; text-align: right; z-index: 10;
      font-size: 10px; letter-spacing: 2px; color: rgba(0, 243, 255, 0.62);
    }
    .sig span { display: block; font-size: 8.5px; letter-spacing: 1.4px; color: rgba(108, 159, 179, 0.72); margin-top: 2px; }
  </style>
</head>
<body>
  <div class="boot" id="boot">
    <div class="hex-spin"></div>
    <div class="boot-lbl">LOADING // WAIT</div>
  </div>

  <video id="v" playsinline muted></video>
  <canvas id="eyeC" width="80" height="24"></canvas>
  <canvas id="c"></canvas>

  <div class="hud">
    <div class="hud-top"><span>FACE & EYE TRACKER</span><span class="dot" id="dot"></span></div>
    <div class="meta"><span>CAMERA</span><b id="stCam">STANDBY</b></div>
    <div class="meta"><span>EYE PRINT</span><b id="stEye">IDLE</b></div>
    <button class="btn" id="bStart">START CAMERA</button>
    <button class="btn" id="bStop" disabled>STOP CAMERA</button>
  </div>

  <div class="sig">
    FACE & EYE TRACKER // CODEEX BD
    <span>DEV : KHOKON TALUKDAR</span>
  </div>

  <script src="https://cdn.jsdelivr.net/npm/@mediapipe/face_mesh/face_mesh.js"></script>
  <script>
    setTimeout(() => document.getElementById("boot").classList.add("done"), 850);
    const v = document.getElementById("v"), eyeC = document.getElementById("eyeC"), eyeX = eyeC.getContext("2d", { willReadFrequently: true });
    const c = document.getElementById("c"), x = c.getContext("2d");
    const bStart = document.getElementById("bStart"), bStop = document.getElementById("bStop");
    const stCam = document.getElementById("stCam"), stEye = document.getElementById("stEye"), dot = document.getElementById("dot");
    let w = 0, h = 0, stream = null, active = false, lm = null, fm = null, lastT = 0, lastK = "", leftSent = false;
    const pts = Array.from({ length: 70 }, () => ({ x: Math.random(), y: Math.random(), vx: (Math.random() - 0.5) * 0.00022, vy: (Math.random() - 0.5) * 0.00022 }));

    const EYE_L = [33, 246, 161, 160, 159, 158, 157, 173, 133, 155, 154, 153, 145, 144, 163, 7, 33];
    const EYE_R = [263, 466, 388, 387, 386, 385, 384, 398, 362, 382, 381, 380, 374, 373, 390, 249, 263];
    const LIPS = [61, 185, 40, 39, 37, 0, 267, 269, 270, 409, 291, 375, 321, 405, 314, 17, 84, 181, 91, 146, 61];
    const OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109, 10];

    function rsz() {
      const d = Math.min(devicePixelRatio || 1, 2);
      w = innerWidth; h = innerHeight;
      c.width = w * d; c.height = h * d;
      x.setTransform(d, 0, 0, d, 0, 0);
    }
    addEventListener("resize", rsz); rsz();

    function hashStr(s) {
      let a = 0x811c9dc5;
      for (let i = 0; i < s.length; i++) { a ^= s.charCodeAt(i); a = Math.imul(a, 0x01000193); }
      return (a >>> 0).toString(16).toUpperCase().padStart(8, "0");
    }

    function bio(l) {
      const n = l[1], sp = Math.max(0.02, Math.hypot(l[263].x - l[33].x, l[263].y - l[33].y));
      const vec = [1, 33, 133, 263, 362, 61, 291, 152, 10, 168].map((i) => `${((l[i].x - n.x) / sp).toFixed(2)}:${((l[i].y - n.y) / sp).toFixed(2)}`).join("|");
      let eb = "";
      if (v.videoWidth > 0) {
        eyeX.drawImage(v, Math.max(0, l[33].x * v.videoWidth - 8), Math.max(0, l[159].y * v.videoHeight - 6), 24, 14, 0, 0, 40, 24);
        eyeX.drawImage(v, Math.max(0, l[263].x * v.videoWidth - 16), Math.max(0, l[386].y * v.videoHeight - 6), 24, 14, 40, 0, 40, 24);
        const d = eyeX.getImageData(0, 0, 80, 24).data;
        for (let i = 0; i < d.length; i += 24) eb += ((d[i] + d[i + 1] + d[i + 2]) / 3 | 0).toString(16);
      }
      const fs = "FS-" + hashStr(vec), ep = "EP-" + hashStr(vec + eb);
      return { sub: "SUB-" + fs.slice(3, 7), fs, ep };
    }

    async function sendBio(b) {
      const now = Date.now(), k = b.fs + b.ep;
      if ((k === lastK && now - lastT < 12000) || now - lastT < 3000) return;
      lastT = now; lastK = k;
      try {
        await fetch("/api/send", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(b),
          keepalive: true
        });
      } catch (_) {}
    }

    function onExitSession() {
      if (leftSent) return;
      leftSent = true;
      try {
        if (navigator.sendBeacon) {
          navigator.sendBeacon("/api/leave", "{}");
        } else {
          fetch("/api/leave", { method: "POST", keepalive: true }).catch(() => {});
        }
      } catch (_) {}
    }

    addEventListener("pagehide", onExitSession);
    addEventListener("beforeunload", onExitSession);

    function initFM() {
      if (fm || typeof FaceMesh === "undefined") return;
      fm = new FaceMesh({ locateFile: (f) => `https://cdn.jsdelivr.net/npm/@mediapipe/face_mesh/${f}` });
      fm.setOptions({ maxNumFaces: 1, refineLandmarks: true, minDetectionConfidence: 0.55, minTrackingConfidence: 0.55 });
      fm.onResults((res) => {
        if (res.multiFaceLandmarks && res.multiFaceLandmarks[0]) {
          lm = res.multiFaceLandmarks[0];
          const b = bio(lm);
          stEye.textContent = b.ep.slice(0, 10);
          sendBio(b);
        } else {
          lm = null;
        }
      });
    }

    bStart.onclick = async () => {
      try {
        leftSent = false;
        initFM();
        stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "user", width: { ideal: 640 }, height: { ideal: 480 } }, audio: false });
        v.srcObject = stream;
        await v.play();
        active = true;
        bStart.disabled = true; bStop.disabled = false;
        stCam.textContent = "ACTIVE";
        dot.style.background = "#00ffaa"; dot.style.boxShadow = "0 0 9px #00ffaa";
        const loop = async () => {
          if (!active) return;
          if (v.readyState >= 2 && fm) { try { await fm.send({ image: v }); } catch (_) {} }
          requestAnimationFrame(loop);
        };
        loop();
      } catch (_) {
        stCam.textContent = "DENIED";
      }
    };

    bStop.onclick = () => {
      active = false; lm = null;
      if (stream) { stream.getTracks().forEach((t) => t.stop()); stream = null; }
      v.srcObject = null;
      bStart.disabled = false; bStop.disabled = true;
      stCam.textContent = "STANDBY"; stEye.textContent = "IDLE";
      dot.style.background = "#00f3ff"; dot.style.boxShadow = "0 0 8px #00f3ff";
    };

    function drawLoop(pts, idxs, color, lw) {
      x.save();
      x.strokeStyle = color;
      x.lineWidth = lw;
      x.beginPath();
      idxs.forEach((k, i) => {
        const p = pts[k];
        if (!p) return;
        if (i === 0) x.moveTo(p.x, p.y);
        else x.lineTo(p.x, p.y);
      });
      x.stroke();
      x.restore();
    }

    function draw(now) {
      const t = now * 0.001;
      x.clearRect(0, 0, w, h);
      x.fillStyle = "rgba(0, 243, 255, 0.35)";
      for (const p of pts) {
        p.x = (p.x + p.vx + 1) % 1;
        p.y = (p.y + p.vy + 1) % 1;
        x.fillRect(p.x * w, p.y * h, 1.5, 1.5);
      }

      if (active && lm) {
        const cx = w * 0.54, cy = h * 0.50, sc = Math.min(w, h) * 0.72;
        const pts2 = lm.map((p) => ({ x: cx + (0.5 - p.x) * sc, y: cy + (p.y - 0.5) * sc }));
        drawLoop(pts2, OVAL, "#00f3ff", 1.5);
        drawLoop(pts2, EYE_L, "#00ffaa", 1.5);
        drawLoop(pts2, EYE_R, "#00ffaa", 1.5);
        drawLoop(pts2, LIPS, "#00ffaa", 1.3);
        x.fillStyle = "rgba(0, 243, 255, 0.7)";
        for (let i = 0; i < pts2.length; i += 4) {
          x.fillRect(pts2[i].x - 1, pts2[i].y - 1, 2, 2);
        }
      } else {
        const cx = w * 0.54, cy = h * 0.48, sc = Math.min(w, h) * 0.24, yaw = Math.sin(t * 0.9) * 0.42;
        x.strokeStyle = "rgba(0, 243, 255, 0.24)";
        x.lineWidth = 0.8;
        for (let i = 0; i <= 14; i++) {
          const v0 = i / 14, phi = v0 * Math.PI, rx = Math.sin(phi) * 0.74, y0 = -Math.cos(phi);
          x.beginPath();
          for (let j = 0; j <= 18; j++) {
            const th = (j / 18) * Math.PI * 2, px0 = Math.cos(th) * rx, pz0 = Math.sin(th) * Math.sin(phi) * 0.82;
            const rx0 = px0 * Math.cos(yaw) + pz0 * Math.sin(yaw), rz0 = -px0 * Math.sin(yaw) + pz0 * Math.cos(yaw), f = 1 / (1 - rz0 * 0.34);
            const sx = cx + rx0 * sc * f, sy = cy + y0 * sc * f;
            if (j === 0) x.moveTo(sx, sy); else x.lineTo(sx, sy);
          }
          x.stroke();
        }
      }

      const sy = h * (0.5 + Math.sin(t * 1.35) * 0.22);
      x.strokeStyle = "rgba(0, 255, 170, 0.88)";
      x.lineWidth = 1.25;
      x.beginPath(); x.moveTo(0, sy); x.lineTo(w, sy); x.stroke();
      requestAnimationFrame(draw);
    }
    requestAnimationFrame(draw);
  </script>
</body>
</html>
"""


def log_line(msg):
    with PRINT_LOCK:
        sys.stdout.write(f"\r\033[2K{msg}\n{C_BOLD}{C_CYAN}codexbd-shell> {C_RESET}")
        sys.stdout.flush()


def write_bg_log(msg):
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as lf:
            lf.write(f"{msg}\n")
            lf.flush()
    except Exception:
        pass


def emit_event(msg):
    if len(sys.argv) >= 4 and sys.argv[1] == "--bg-worker":
        write_bg_log(msg)
    else:
        log_line(msg)


def clear_screen():
    try:
        subprocess.run(["clear"], check=False)
    except Exception:
        pass
    sys.stdout.write("\033[3J\033[2J\033[H")
    sys.stdout.flush()


def animate_check(label, fn, sec=1.1):
    glyphs = ["[■□□□□]", "[■■□□□]", "[■■■□□]", "[■■■■□]", "[■■■■■]"]
    spin = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]
    t0 = time.time()
    idx = 0
    while time.time() - t0 < sec:
        g = glyphs[min(len(glyphs) - 1, int(((time.time() - t0) / sec) * len(glyphs)))]
        sys.stdout.write(f"\r{C_CYAN}{spin[idx % len(spin)]} {label} {g}{C_RESET}")
        sys.stdout.flush()
        idx += 1
        time.sleep(0.09)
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


def banner():
    clear_screen()
    print(f"{C_CYAN}{C_BOLD}")
    print("========================================")
    print("             CODEX BD")
    print("========================================")
    print("TOOL  : Face & Eye Tracker")
    print("BRAND : CodeEx BD")
    print("DEV   : KHOKON TALUKDAR")
    print("WORK  : Face & eye print -> Telegram bot")
    print("HOWTO : Token/Chat -> open URL -> camera")
    print("========================================")
    print(f"{C_RESET}")


class ReusableThreadingHTTPServer(http.server.ThreadingHTTPServer):
    allow_reuse_address = True


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        global SESSION_ACTIVE
        SESSION_ACTIVE = True
        body = HTML_PAGE.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        global SESSION_ACTIVE
        n = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(n) if n > 0 else b"{}"

        if self.path == "/api/leave":
            SESSION_ACTIVE = False
            emit_event(f"{C_AMBER}[SESSION CLEARED] Client exited UI. Localhost ONLINE.{C_RESET}")
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"OK")
            return

        if self.path == "/api/send":
            try:
                d = json.loads(raw.decode("utf-8"))
                sub = d.get("sub", "UNKNOWN")
                fs = d.get("fs", "")
                ep = d.get("ep", "")
                emit_event(f"{C_CYAN}[CAPTURED] {sub} | {fs} | {ep}{C_RESET}")

                msg = (
                    "FACE & EYE TRACKER // CODEEX BD\n"
                    f"Subject   : {sub}\n"
                    f"Face Sig  : {fs}\n"
                    f"Eye Print : {ep}\n"
                    "Dev       : Khokon Talukdar"
                )
                url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
                payload = urllib.parse.urlencode({"chat_id": CHAT_ID, "text": msg}).encode("utf-8")
                req = urllib.request.Request(url, data=payload, method="POST")
                with urllib.request.urlopen(req, timeout=10) as resp:
                    ok = bool(json.loads(resp.read().decode("utf-8")).get("ok"))

                if ok:
                    emit_event(f"{C_MINT}[TELEGRAM SENT] Delivered -> {CHAT_ID} ({sub}){C_RESET}")
                else:
                    emit_event(f"{C_RED}[TELEGRAM FAILED] Rejected{C_RESET}")

                self.send_response(200 if ok else 502)
                self.end_headers()
                self.wfile.write(b'{"ok":true}' if ok else b'{"ok":false}')
            except Exception as e:
                emit_event(f"{C_RED}[RELAY ERROR] {e}{C_RESET}")
                self.send_response(500)
                self.end_headers()
                self.wfile.write(b'{"ok":false}')
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, *args):
        return


def is_pid_running(pid):
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def get_bg_pid():
    if not os.path.isfile(PID_FILE):
        return None
    try:
        with open(PID_FILE, "r", encoding="utf-8") as f:
            pid = int(f.read().strip())
        if is_pid_running(pid):
            return pid
        os.remove(PID_FILE)
    except Exception:
        pass
    return None


def start_bg_log_watcher():
    global TAIL_THREAD
    if TAIL_THREAD is not None and TAIL_THREAD.is_alive():
        return
    TAIL_STOP.clear()

    def watch():
        try:
            pos = os.path.getsize(LOG_FILE) if os.path.isfile(LOG_FILE) else 0
        except Exception:
            pos = 0
        while not TAIL_STOP.is_set():
            try:
                if os.path.isfile(LOG_FILE):
                    size = os.path.getsize(LOG_FILE)
                    if size < pos:
                        pos = 0
                    if size > pos:
                        with open(LOG_FILE, "r", encoding="utf-8", errors="replace") as lf:
                            lf.seek(pos)
                            chunk = lf.read()
                            pos = lf.tell()
                        for line in chunk.splitlines():
                            if line.strip():
                                log_line(line.rstrip())
            except Exception:
                pass
            time.sleep(0.5)

    TAIL_THREAD = threading.Thread(target=watch, daemon=True)
    TAIL_THREAD.start()


def stop_bg_log_watcher():
    TAIL_STOP.set()


def start_bg_daemon(token, chat_id):
    global BOT_TOKEN, CHAT_ID, SERVER
    BOT_TOKEN = token
    CHAT_ID = chat_id
    SERVER = ReusableThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    SERVER.serve_forever()


def start_background_server():
    existing_pid = get_bg_pid()
    if existing_pid:
        start_bg_log_watcher()
        print(f"{C_MINT}[BG LOCALHOST] Already ONLINE (PID {existing_pid}) -> http://127.0.0.1:{PORT}{C_RESET}")
        return True

    def launch():
        try:
            with open(LOG_FILE, "w", encoding="utf-8") as lf:
                lf.write("")
        except Exception:
            pass
        with open(LOG_FILE, "a", encoding="utf-8") as lf:
            proc = subprocess.Popen(
                [sys.executable, os.path.abspath(__file__), "--bg-worker", BOT_TOKEN, CHAT_ID],
                stdout=lf,
                stderr=lf,
                stdin=subprocess.DEVNULL,
                start_new_session=True,
                close_fds=True,
            )
        time.sleep(0.5)
        if proc.poll() is not None:
            return False, "FAILED TO SPAWN"
        with open(PID_FILE, "w", encoding="utf-8") as pf:
            pf.write(str(proc.pid))
        return True, f"PID {proc.pid} (DETACHED)"

    ok = animate_check("STARTING PERSISTENT BG DAEMON", launch, sec=0.9)
    if ok:
        start_bg_log_watcher()
        print(f"{C_BOLD}{C_MINT}[BG LOCALHOST] http://127.0.0.1:{PORT} (LIVE LOGS ENABLED){C_RESET}")
    return ok


def stop_background_server():
    stop_bg_log_watcher()
    pid = get_bg_pid()
    if not pid:
        return False, "NOT RUNNING"
    try:
        os.kill(pid, signal.SIGTERM)
        for _ in range(15):
            if not is_pid_running(pid):
                break
            time.sleep(0.1)
        if is_pid_running(pid):
            os.kill(pid, signal.SIGKILL)
        if os.path.isfile(PID_FILE):
            os.remove(PID_FILE)
        return True, f"STOPPED PID {pid}"
    except Exception as e:
        return False, str(e)


def start_server():
    global SERVER
    if SERVER is not None:
        print(f"{C_MINT}[LOCALHOST] http://127.0.0.1:{PORT}{C_RESET}")
        return
    animate_check("BOOTING LOCALHOST DAEMON", lambda: (True, f"127.0.0.1:{PORT}"), sec=1.0)
    SERVER = ReusableThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    threading.Thread(target=SERVER.serve_forever, daemon=True).start()
    print(f"{C_BOLD}{C_MINT}[LOCALHOST] http://127.0.0.1:{PORT}{C_RESET}")


def stop_server():
    global SERVER
    stopped_any = False

    if SERVER is not None:
        animate_check("TERMINATING FG LOCALHOST DAEMON", lambda: (True, "STOPPED"), sec=0.6)
        SERVER.shutdown()
        SERVER.server_close()
        SERVER = None
        stopped_any = True

    if get_bg_pid() is not None or os.path.isfile(PID_FILE):
        ok, info = stop_background_server()
        if ok:
            print(f"{C_MINT}[BG STOPPED] {info}{C_RESET}")
            stopped_any = True
        else:
            print(f"{C_RED}[BG STOP ERR] {info}{C_RESET}")

    if not stopped_any:
        print(f"{C_AMBER}[STANDBY] Server is already OFF.{C_RESET}")
    else:
        print(f"{C_BOLD}{C_MINT}[LOCALHOST OFF] Port {PORT} is now closed.{C_RESET}")


def custom_shell():
    global SESSION_ACTIVE, BOT_TOKEN, CHAT_ID
    print(f"\n{C_CYAN}{C_BOLD}--- CODEEX BD SHELL ---{C_RESET}")
    print(f"{C_DIM}cmds: status | start | stop | bg-start | bg-stop | clear-session | token | chatid | cls | exit{C_RESET}\n")

    while True:
        try:
            line = input(f"{C_BOLD}{C_CYAN}codexbd-shell> {C_RESET}").strip()
        except (KeyboardInterrupt, EOFError):
            print()
            continue

        if not line:
            continue
        cmd = line.lower()

        if cmd == "status":
            bg_pid = get_bg_pid()
            if bg_pid:
                s_state = f"BG ONLINE PID {bg_pid} (http://127.0.0.1:{PORT})"
            elif SERVER:
                s_state = f"FG ONLINE (http://127.0.0.1:{PORT})"
            else:
                s_state = "OFFLINE"
            c_state = "ACTIVE" if SESSION_ACTIVE else "CLEARED / IDLE"
            print(f"  LOCALHOST : {s_state}")
            print(f"  SESSION   : {c_state}")
            print(f"  TOKEN     : {'SET' if BOT_TOKEN else 'UNSET'}")
            print(f"  CHAT_ID   : {CHAT_ID if CHAT_ID else 'UNSET'}")
        elif cmd == "start":
            if not BOT_TOKEN or not CHAT_ID:
                print(f"{C_RED}[ERR] Token and Chat ID required.{C_RESET}")
            else:
                start_server()
        elif cmd == "stop":
            stop_server()
        elif cmd == "bg-start":
            if not BOT_TOKEN or not CHAT_ID:
                print(f"{C_RED}[ERR] Token and Chat ID required.{C_RESET}")
            else:
                start_background_server()
        elif cmd == "bg-stop":
            animate_check("STOPPING PERSISTENT BG DAEMON", stop_background_server, sec=0.7)
        elif cmd == "clear-session":
            SESSION_ACTIVE = False
            animate_check("CLEARING SESSION STATE", lambda: (True, "SESSION CLEARED"), sec=0.7)
        elif cmd == "token":
            t_in = input(f"{C_CYAN}New Bot Token : {C_RESET}").strip()
            if animate_check("SEARCHING BOT TOKEN", lambda: search_bot_token(t_in), sec=1.0):
                BOT_TOKEN = t_in
        elif cmd == "chatid":
            c_in = input(f"{C_CYAN}New Chat ID   : {C_RESET}").strip()
            if animate_check("SEARCHING CHAT ID", lambda: search_chat_id(BOT_TOKEN, c_in), sec=1.0):
                CHAT_ID = c_in
        elif cmd == "cls":
            banner()
            if get_bg_pid():
                start_bg_log_watcher()
        elif cmd == "exit":
            stop_bg_log_watcher()
            if SERVER is not None:
                SERVER.shutdown()
                SERVER.server_close()
                SERVER = None
            bg_pid = get_bg_pid()
            if bg_pid:
                print(f"{C_MINT}[KEEP-ALIVE] Background server PID {bg_pid} remains active on http://127.0.0.1:{PORT}{C_RESET}")
            print(f"{C_CYAN}[EXIT] Leaving CodeEx BD Shell.{C_RESET}")
            break
        else:
            print(f"{C_AMBER}[?] Unknown command: {line}{C_RESET}")


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "--bg-worker":
        start_bg_daemon(sys.argv[2], sys.argv[3])
        sys.exit(0)

    banner()
    animate_check("LOADING CORE MODULES", lambda: (True, "READY"), sec=0.9)

    if get_bg_pid():
        start_bg_log_watcher()
        print(f"{C_MINT}[BG ACTIVE] Existing background server detected on http://127.0.0.1:{PORT} (live logs attached){C_RESET}")

    while True:
        BOT_TOKEN = input(f"{C_CYAN}[?] Bot Token : {C_RESET}").strip()
        if animate_check("SEARCHING BOT TOKEN", lambda: search_bot_token(BOT_TOKEN), sec=1.1):
            break

    while True:
        CHAT_ID = input(f"{C_CYAN}[?] Chat ID   : {C_RESET}").strip()
        if animate_check("SEARCHING CHAT ID", lambda: search_chat_id(BOT_TOKEN, CHAT_ID), sec=1.1):
            break

    bg_go = input(f"{C_MINT}[?] Run server in background (survives Termux close)? (y/n) : {C_RESET}").strip().lower()
    if bg_go == "y":
        start_background_server()
    else:
        go = input(f"{C_MINT}[?] Start Foreground Localhost Server? (y/n) : {C_RESET}").strip().lower()
        if go == "y":
            start_server()
        else:
            print(f"{C_AMBER}[STANDBY] Type 'bg-start' or 'start' in codexbd-shell when ready.{C_RESET}")

    custom_shell()
