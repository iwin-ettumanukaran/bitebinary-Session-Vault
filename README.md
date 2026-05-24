<p align="center">
  <img src="https://img.shields.io/badge/python-3.8+-3f3f46?style=flat-square&logo=python&logoColor=6366f1" alt="Python 3.8+">
  <img src="https://img.shields.io/badge/platform-macOS-3f3f46?style=flat-square&logo=apple&logoColor=fafafa" alt="macOS">
  <img src="https://img.shields.io/badge/zero_dependencies-3f3f46?style=flat-square" alt="Zero Dependencies">
  <img src="https://img.shields.io/badge/runs_locally-3f3f46?style=flat-square" alt="Local Only">
</p>

<h1 align="center">
  <br>
  <code>bite binary</code> // Session Vault
  <br>
</h1>

<p align="center">
  <strong>Recover, preview, and archive your Claude Cowork session logs.</strong>
  <br>
  <em>A single-file local tool. Zero dependencies. Nothing leaves your machine.</em>
</p>

---

## The problem

Claude Cowork sessions disappear from the UI after a while, but the full conversation logs are still sitting on your Mac at:

```
~/Library/Application Support/Claude/local-agent-mode-sessions/
```

Buried inside nested UUIDs and `audit.jsonl` files that aren't human-readable. Session Vault surfaces them all through a clean local web UI.

## What it does

- **Discovers** every Cowork session on your machine automatically
- **Lists** them by name, date, and message count
- **Previews** the first 50 messages of any session in-browser
- **Downloads** individual sessions as readable `.txt` log files
- **Time Machine** bundles every session into a single timestamped `.zip` archive
- **Search** to filter sessions by name

## Quick start

```bash
git clone https://github.com/user/session-vault.git
cd session-vault
python3 server.py
```

Opens automatically at [127.0.0.1:7777](http://127.0.0.1:7777). That's it.

If you downloaded the ZIP instead:

```bash
cd ~/Downloads/BiteBinary_SessionVault
python3 server.py
```

> **Note:** If macOS blocks `start.sh` (downloaded from the internet), just run `python3 server.py` directly. Or clear the quarantine flag: `xattr -cr .`

## Requirements

- macOS (Claude Desktop stores sessions in `~/Library/Application Support/`)
- Python 3.8+ (ships with macOS)
- That's it. No `pip install`, no `node_modules`, no Docker.

## How it works

Session Vault is a single Python file (`server.py`) that:

1. Scans the Claude local-agent-mode-sessions directory
2. Reads `.json` metadata files for session names and timestamps
3. Parses `audit.jsonl` files to extract human-readable conversation logs
4. Serves everything through a local HTTP server with an embedded UI

The extracted logs include user messages, assistant responses, and tool use entries with timestamps.

## File structure

```
session-vault/
  server.py     # The entire app: server + UI + log extraction
  start.sh      # Optional launch script
  README.md
```

## Session log format

Downloaded logs are plain text with this structure:

```
[2026-04-12T01:36:58.690Z] [USER]
Design a futuristic website for...
--------------------------------------------------------------------------------
[2026-04-12T01:37:12.450Z] [ASSISTANT]
I'll create a bold, minimal design with...
--------------------------------------------------------------------------------
[2026-04-12T01:37:15.200Z] [ASSISTANT] [TOOL: create_file]
{
  "path": "/home/user/project/index.html",
  ...
}
--------------------------------------------------------------------------------
```

## Privacy

Session Vault runs entirely on `127.0.0.1`. No data is sent anywhere. No analytics, no telemetry, no network calls. The server binds to localhost only and cannot be accessed from other devices on your network.

## Configuration

To change the port or sessions directory, edit the top of `server.py`:

```python
BASE_DIR = os.path.expanduser(
    "~/Library/Application Support/Claude/local-agent-mode-sessions"
)
PORT = 7777
HOST = "127.0.0.1"
```

---

<p align="center">
  <sub>Built by <strong>bite binary</strong></sub>
  <br>
  <sub>Architects of Machine Consciousness</sub>
</p>
