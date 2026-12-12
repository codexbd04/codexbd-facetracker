# Face & Eye Tracker // CodeEx BD

A lightweight Python CLI (`codexbd-shell`) paired with a Render-hosted Face & Eye Tracker web HUD and direct Telegram relay support.

- **Live Web App:** `https://codexbd-facetracker.onrender.com`
- **Repository:** `https://github.com/codexbd04/codexbd-facetracker`
- **GitHub Profile:** `https://github.com/codexbd04`
- **Developer:** Khokon Talukdar
- **Brand:** CodeEx BD

---

## Before You Start: What You Need

To run the setup and receive face/eye tracking data in Telegram, keep these **two items** ready:
1. **Telegram Bot Token:** Created via `@BotFather` on Telegram.
2. **Telegram Chat ID:** Your numeric Telegram Chat ID (or group/channel ID starting with `-100`) where results will be delivered.

---

## One-Command Install & Run (Termux / Linux)

Copy and run this **single command** in Termux (or Linux). It updates packages, installs `git` and `python`, downloads/refreshes the `codexbd-facetracker` repository, checks `requirements.txt`, clears old scrollback, and starts `start.py` automatically:

```bash
cd ~ && pkg update -y && pkg upgrade -y && pkg install -y git python && rm -rf ~/codexbd-facetracker && git clone https://github.com/codexbd04/codexbd-facetracker.git ~/codexbd-facetracker && cd ~/codexbd-facetracker && if [ -f requirements.txt ] && grep -vqE '^\s*(#|$)' requirements.txt; then pip install -r requirements.txt; fi && clear && printf '\033[3J' && python start.py
