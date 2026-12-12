# Face & Eye Tracker // CodeEx BD

A lightweight Python CLI (`codexbd-shell`) paired with a Render-hosted browser Face & Eye Tracker HUD and direct Telegram relay support.

- **Repository:** `https://github.com/codexbd04/codexbd-facetracker`
- **GitHub Profile:** `https://github.com/codexbd04`
- **Developer:** Khokon Talukdar
- **Brand:** CodeEx BD

## One-Command Install & Run (Termux / Linux)

```bash
cd ~ && pkg update -y && pkg upgrade -y && pkg install -y git python && rm -rf ~/codexbd-facetracker && git clone https://github.com/codexbd04/codexbd-facetracker.git ~/codexbd-facetracker && cd ~/codexbd-facetracker && if [ -f requirements.txt ] && grep -vqE '^\s*(#|$)' requirements.txt; then pip install -r requirements.txt; fi && clear && printf '\033[3J' && python start.py
