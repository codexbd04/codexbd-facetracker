# Face & Eye Tracker // CodeEx BD

A lightweight Python localhost server and interactive CLI shell (`codexbd-shell`) with a browser-based face and eye tracking interface and Telegram relay support.

**Developer:** Khokon Talukdar  
**Brand:** CodeEx BD

## Features

- **Interactive CLI (`codexbd-shell`):** Manage server state, tokens, chat ID, screen clear, and session state directly from the terminal.
- **Token & Chat Verification:** Validates Telegram Bot Token (`getMe`) and Chat ID (`getChat`) before starting relay operations.
- **Localhost Web HUD:** Serves a self-contained HTML/CSS/JS interface on `http://127.0.0.1:8080`.
- **Session Lifecycle Tracking:** Logs session clearance when a client exits the browser UI.

## Quick Start

```bash
python start.py

