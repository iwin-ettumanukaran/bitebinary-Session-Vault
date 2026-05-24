#!/usr/bin/env python3
"""
bite binary // session vault
Architects of Machine Consciousness.

Recover and archive Claude Cowork session logs from local storage.
github.com/bitebinary
"""

import os, sys, json, glob, zipfile, io, datetime
import http.server, urllib.parse

BASE_DIR = os.path.expanduser("~/Library/Application Support/Claude/local-agent-mode-sessions")
PORT = 7777
HOST = "127.0.0.1"

def discover_sessions():
    sessions = []
    for json_path in sorted(glob.glob(os.path.join(BASE_DIR, "*", "*", "local_*.json"))):
        try:
            with open(json_path, "r") as f: data = json.load(f)
            name = data.get("summary") or data.get("title") or data.get("firstMessage", "")[:80] or "Untitled Session"
            session_id = os.path.basename(json_path).replace(".json", "")
            folder = os.path.join(os.path.dirname(json_path), session_id)
            audit_path = os.path.join(folder, "audit.jsonl")
            has_audit = os.path.isfile(audit_path)
            mod_time = os.path.getmtime(json_path)
            mod_date = datetime.datetime.fromtimestamp(mod_time).strftime("%Y-%m-%d %H:%M")
            msg_count, first_ts, last_ts = 0, "", ""
            if has_audit:
                with open(audit_path, "r") as af:
                    lines = af.readlines()
                    msg_count = len(lines)
                    if lines:
                        try: first_ts = json.loads(lines[0]).get("_audit_timestamp","") or json.loads(lines[0]).get("timestamp","")
                        except: pass
                        try: last_ts = json.loads(lines[-1]).get("_audit_timestamp","") or json.loads(lines[-1]).get("timestamp","")
                        except: pass
            sessions.append({"id":session_id,"name":name,"json_path":json_path,"audit_path":audit_path if has_audit else None,"has_audit":has_audit,"modified":mod_date,"mod_timestamp":mod_time,"msg_count":msg_count,"first_ts":first_ts[:19] if first_ts else "","last_ts":last_ts[:19] if last_ts else ""})
        except: continue
    sessions.sort(key=lambda s: s["mod_timestamp"], reverse=True)
    return sessions

def extract_log(audit_path):
    out = []
    with open(audit_path, "r") as f:
        for line in f:
            try:
                d = json.loads(line)
                ts = d.get("_audit_timestamp","") or d.get("timestamp","")
                role = d.get("type","")
                content = d.get("message",{}).get("content","")
                if isinstance(content, list):
                    for c in content:
                        if isinstance(c, dict) and c.get("type") == "text":
                            out.append(f'[{ts}] [{role.upper()}]\n{c["text"]}\n{"-"*80}')
                        elif isinstance(c, dict) and c.get("type") == "tool_use":
                            out.append(f'[{ts}] [{role.upper()}] [TOOL: {c.get("name","?")}]\n{json.dumps(c.get("input",{}), indent=2)[:500]}\n{"-"*80}')
                elif isinstance(content, str) and content:
                    out.append(f"[{ts}] [{role.upper()}]\n{content}\n{'-'*80}")
            except: continue
    return "\n".join(out)

def build_zip_all(sessions):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for s in sessions:
            if s["has_audit"]:
                safe = s["name"].replace("/","-").replace("\\","-").replace(":","-").replace('"',"").replace("?","").replace("*","").strip() or s["id"]
                zf.writestr(f"{safe}.txt", extract_log(s["audit_path"]))
    buf.seek(0)
    return buf.read()

class VaultHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt, *a): pass
    def do_GET(self):
        p = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(p.query)
        if p.path in ("/","/index.html"): self.serve_ui()
        elif p.path == "/api/sessions": self.serve_sessions()
        elif p.path == "/api/download": self.serve_download(q.get("id",[None])[0])
        elif p.path == "/api/preview": self.serve_preview(q.get("id",[None])[0])
        elif p.path == "/api/timemachine": self.serve_timemachine()
        else: self.send_error(404)

    def serve_sessions(self):
        self.send_json([{"id":s["id"],"name":s["name"],"modified":s["modified"],"msg_count":s["msg_count"],"has_audit":s["has_audit"],"first_ts":s["first_ts"],"last_ts":s["last_ts"]} for s in discover_sessions()])

    def serve_download(self, sid):
        if not sid: return self.send_error(400)
        m = next((s for s in discover_sessions() if s["id"]==sid), None)
        if not m or not m["has_audit"]: return self.send_error(404)
        log = extract_log(m["audit_path"]).encode("utf-8")
        fn = m["name"].replace("/","-").replace(" ","_").strip() + "_Log.txt"
        self.send_response(200)
        self.send_header("Content-Type","text/plain; charset=utf-8")
        self.send_header("Content-Disposition",f'attachment; filename="{fn}"')
        self.end_headers()
        self.wfile.write(log)

    def serve_preview(self, sid):
        if not sid: return self.send_error(400)
        m = next((s for s in discover_sessions() if s["id"]==sid), None)
        if not m or not m["has_audit"]: return self.send_error(404)
        prev, count = [], 0
        with open(m["audit_path"],"r") as f:
            for line in f:
                if count >= 50: break
                try:
                    d = json.loads(line)
                    ts = d.get("_audit_timestamp","") or d.get("timestamp","")
                    role = d.get("type","")
                    content = d.get("message",{}).get("content","")
                    text=""
                    if isinstance(content, list):
                        for c in content:
                            if isinstance(c,dict) and c.get("type")=="text": text=c["text"]; break
                    elif isinstance(content,str): text=content
                    if text: prev.append({"ts":ts[:19],"role":role,"text":text[:500]+("..." if len(text)>500 else "")}); count+=1
                except: continue
        self.send_json(prev)

    def serve_timemachine(self):
        zd = build_zip_all(discover_sessions())
        fn = f'BiteBinary_TimeMachine_{datetime.datetime.now().strftime("%Y%m%d_%H%M%S")}.zip'
        self.send_response(200)
        self.send_header("Content-Type","application/zip")
        self.send_header("Content-Disposition",f'attachment; filename="{fn}"')
        self.send_header("Content-Length",str(len(zd)))
        self.end_headers()
        self.wfile.write(zd)

    def serve_ui(self):
        self.send_response(200)
        self.send_header("Content-Type","text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(UI_HTML.encode("utf-8"))

    def send_json(self, data):
        b = json.dumps(data).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(b)))
        self.end_headers()
        self.wfile.write(b)

UI_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>bite binary // session vault</title>
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'><rect width='32' height='32' rx='6' fill='%2309090b'/><rect x='7' y='6' width='8' height='20' rx='4' fill='%23fafafa'/><circle cx='11' cy='11' r='3' fill='%236366f1'/><rect x='17' y='6' width='8' height='20' rx='4' fill='%2318181b' stroke='%233f3f46' stroke-width='0.5'/><circle cx='21' cy='21' r='3' fill='%2371717a'/></svg>">
<style>
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=Space+Grotesk:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600;700&display=swap');

  :root {
    --bg: #09090b;
    --surface: #111113;
    --surface-2: #18181b;
    --surface-3: #1c1c1f;
    --surface-hover: #151517;
    --border: #27272a;
    --border-hover: #3f3f46;
    --border-active: #6366f1;
    --text: #fafafa;
    --text-muted: #a1a1aa;
    --text-dim: #71717a;
    --accent: #6366f1;
    --accent-light: #818cf8;
    --accent-glow: rgba(99, 102, 241, 0.15);
    --accent-glow-strong: rgba(99, 102, 241, 0.25);
    --green: #22c55e;
    --green-dim: rgba(34, 197, 94, 0.08);
    --red: #f43f5e;
    --radius: 12px;
    --radius-sm: 8px;
    --radius-lg: 16px;
  }

  * { margin: 0; padding: 0; box-sizing: border-box; }

  body {
    font-family: 'Inter', -apple-system, sans-serif;
    background: var(--bg);
    color: var(--text);
    min-height: 100vh;
    overflow-x: hidden;
    -webkit-font-smoothing: antialiased;
  }

  /* ── Binary Rain ────────────────────────── */
  .binary-rain {
    position: fixed; top: 0; left: 0;
    width: 100%; height: 100%;
    pointer-events: none; z-index: 0;
    overflow: hidden; opacity: 0.03;
  }
  .binary-col {
    position: absolute; top: -100%;
    font-family: 'JetBrains Mono', monospace;
    font-size: 12px; color: var(--accent);
    line-height: 1.4;
    animation: rain linear infinite;
    white-space: pre;
  }
  @keyframes rain {
    0% { transform: translateY(-100%); }
    100% { transform: translateY(calc(100vh + 100%)); }
  }

  body::before {
    content: ''; position: fixed;
    top: -30%; left: -30%; width: 160%; height: 160%;
    background:
      radial-gradient(ellipse at 20% 15%, rgba(99,102,241,0.05) 0%, transparent 50%),
      radial-gradient(ellipse at 80% 85%, rgba(6,182,212,0.03) 0%, transparent 45%);
    pointer-events: none; z-index: 0;
  }

  .app {
    position: relative; z-index: 1;
    max-width: 1100px; margin: 0 auto;
    padding: 48px 28px;
  }

  /* ── Brand Header ───────────────────────── */
  .brand-header {
    display: flex; align-items: center;
    justify-content: space-between;
    margin-bottom: 48px; padding-bottom: 32px;
    border-bottom: 1px solid var(--border);
  }
  .brand-left { display: flex; align-items: center; }

  /* ── Logo: exact match to logo-construction.html ── */
  .logo { display: inline-flex; align-items: center; gap: 10px; }
  .logo-mark { display: flex; align-items: center; gap: 8px; }
  .toggle-wrap { position: relative; }
  .toggle-pill {
    position: relative;
    transition: all .35s cubic-bezier(.4,0,.2,1);
  }
  .toggle-pill.on { background: #fafafa; }
  .toggle-pill.off { background: #18181b; border: 1.5px solid #3f3f46; }
  .toggle-dot {
    border-radius: 50%; position: absolute;
    left: 50%; transform: translateX(-50%);
  }
  .toggle-pill.on .toggle-dot { background: #6366f1; }
  .toggle-pill.off .toggle-dot { background: #71717a; }
  /* Nav size: 20x40 for header context */
  .toggle-pill { width: 20px; height: 40px; border-radius: 10px; }
  .toggle-dot { width: 12px; height: 12px; }
  .toggle-dot.top { top: 4px; }
  .toggle-dot.bottom { bottom: 4px; }
  .logo-text { display: flex; line-height: 1; }
  .logo-text .bite {
    font-family: 'Space Grotesk', sans-serif;
    font-weight: 700; font-size: 16px;
    color: #fafafa; letter-spacing: -0.5px;
  }
  .logo-text .binary {
    font-family: 'Space Grotesk', sans-serif;
    font-weight: 400; font-size: 16px;
    color: #6366f1; letter-spacing: -0.5px;
  }
  /* Footer size: 20x40 */
  .sz-foot .toggle-pill { width: 20px; height: 40px; border-radius: 10px; }
  .sz-foot .toggle-dot { width: 12px; height: 12px; }
  .sz-foot .toggle-dot.top { top: 4px; }
  .sz-foot .toggle-dot.bottom { bottom: 4px; }
  .sz-foot .logo-text .bite,
  .sz-foot .logo-text .binary { font-size: 14px; }

  .brand-tagline {
    text-align: right;
    font-family: 'JetBrains Mono', monospace;
    font-size: 9px; font-weight: 400;
    letter-spacing: 2px; text-transform: uppercase;
    color: var(--text-dim); line-height: 1.8;
  }

  /* ── Section Labels ─────────────────────── */
  .section-label {
    font-family: 'JetBrains Mono', monospace;
    font-size: 10px; font-weight: 600;
    letter-spacing: 3px; text-transform: uppercase;
    color: var(--accent-light); margin-bottom: 16px;
    display: flex; align-items: center; gap: 12px;
  }
  .section-label::after {
    content: ''; flex: 1; height: 1px;
    background: linear-gradient(90deg, var(--border), transparent);
  }

  /* ── Action Bar ─────────────────────────── */
  .action-bar { display: flex; gap: 10px; margin-bottom: 24px; flex-wrap: wrap; }
  .search-box { flex: 1; min-width: 220px; position: relative; }
  .search-box input {
    width: 100%; padding: 12px 16px 12px 42px;
    background: var(--surface); border: 1px solid var(--border);
    border-radius: var(--radius); color: var(--text);
    font-family: 'Inter', sans-serif; font-size: 14px;
    outline: none; transition: all 0.2s ease;
  }
  .search-box input:focus {
    border-color: var(--accent);
    box-shadow: 0 0 0 3px var(--accent-glow);
    background: var(--surface-2);
  }
  .search-box input::placeholder { color: var(--text-dim); }
  .search-icon {
    position: absolute; left: 14px; top: 50%;
    transform: translateY(-50%); color: var(--text-dim);
    width: 16px; height: 16px; transition: color 0.2s;
    pointer-events: none;
  }
  .search-box input:focus ~ .search-icon { color: var(--accent); }

  /* ── Buttons ────────────────────────────── */
  .btn {
    padding: 12px 18px; border-radius: var(--radius);
    font-family: 'JetBrains Mono', monospace;
    font-size: 11px; font-weight: 600;
    border: 1px solid var(--border); cursor: pointer;
    display: inline-flex; align-items: center; gap: 8px;
    transition: all 0.2s ease; white-space: nowrap;
    text-transform: uppercase; letter-spacing: 1px;
  }
  .btn-primary { background: var(--accent); border-color: var(--accent); color: white; }
  .btn-primary:hover {
    background: var(--accent-light);
    box-shadow: 0 4px 20px var(--accent-glow-strong);
    transform: translateY(-1px);
  }
  .btn-primary:disabled { opacity: 0.3; cursor: not-allowed; transform: none; box-shadow: none; }
  .btn-ghost { background: var(--surface); color: var(--text-muted); }
  .btn-ghost:hover { background: var(--surface-2); border-color: var(--border-hover); color: var(--text); }
  .btn-ghost:disabled { opacity: 0.3; cursor: not-allowed; }
  .btn-timemachine { background: var(--surface); border-color: var(--border); color: var(--accent-light); }
  .btn-timemachine:hover {
    border-color: var(--accent); background: var(--accent-glow);
    box-shadow: 0 4px 20px var(--accent-glow); transform: translateY(-1px);
  }

  /* ── Stats ──────────────────────────────── */
  .stats {
    display: flex; margin-bottom: 24px;
    background: var(--surface); border: 1px solid var(--border);
    border-radius: var(--radius); overflow: hidden;
  }
  .stat-item {
    flex: 1; padding: 16px 20px;
    display: flex; flex-direction: column;
    align-items: center; gap: 4px;
    border-right: 1px solid var(--border);
  }
  .stat-item:last-child { border-right: none; }
  .stat-value {
    font-family: 'Space Grotesk', sans-serif;
    font-size: 24px; font-weight: 700; color: var(--text);
  }
  .stat-label {
    font-family: 'JetBrains Mono', monospace;
    font-size: 9px; font-weight: 500;
    letter-spacing: 2px; text-transform: uppercase; color: var(--text-dim);
  }

  /* ── Session List ───────────────────────── */
  .session-list { display: flex; flex-direction: column; gap: 4px; }
  .session-card {
    background: var(--surface); border: 1px solid var(--border);
    border-radius: var(--radius-sm); padding: 16px 20px;
    cursor: pointer; transition: all 0.2s ease;
    display: grid; grid-template-columns: 1fr auto;
    gap: 16px; align-items: center; position: relative;
  }
  .session-card::before {
    content: ''; position: absolute; left: 0; top: 0;
    width: 2px; height: 100%; background: transparent;
    border-radius: 2px 0 0 2px; transition: background 0.2s;
  }
  .session-card:hover {
    border-color: var(--border-hover); background: var(--surface-hover);
  }
  .session-card:hover::before { background: var(--accent); }
  .session-card.selected {
    border-color: var(--border-active); background: var(--accent-glow);
  }
  .session-card.selected::before { background: var(--accent); }

  .session-info h3 {
    font-family: 'Inter', sans-serif;
    font-size: 14px; font-weight: 600; margin-bottom: 6px;
    display: flex; align-items: center; gap: 10px;
    line-height: 1.3;
  }
  .status-dot {
    width: 5px; height: 5px; border-radius: 50%;
    background: var(--green); flex-shrink: 0;
    box-shadow: 0 0 6px rgba(34,197,94,0.4);
  }
  .status-dot.inactive { background: var(--text-dim); box-shadow: none; }
  .session-meta { display: flex; gap: 16px; flex-wrap: wrap; }
  .session-meta span {
    font-family: 'JetBrains Mono', monospace;
    font-size: 10px; color: var(--text-dim); letter-spacing: 0.3px;
  }
  .session-actions { display: flex; gap: 6px; }
  .btn-sm { padding: 8px 12px; font-size: 10px; border-radius: var(--radius-sm); letter-spacing: 0.5px; }

  /* ── Preview ────────────────────────────── */
  .preview-panel {
    margin-top: 20px; background: var(--surface);
    border: 1px solid var(--border); border-radius: var(--radius-lg);
    overflow: hidden; display: none;
  }
  .preview-panel.active { display: block; }
  .preview-header {
    padding: 16px 24px; border-bottom: 1px solid var(--border);
    display: flex; justify-content: space-between;
    align-items: center; background: var(--surface-2);
  }
  .preview-header h3 {
    font-family: 'Space Grotesk', sans-serif;
    font-size: 14px; font-weight: 600; color: var(--text);
  }
  .preview-body { max-height: 520px; overflow-y: auto; padding: 20px 24px; }
  .preview-msg {
    margin-bottom: 16px; padding-bottom: 16px;
    border-bottom: 1px solid rgba(39,39,42,0.6);
  }
  .preview-msg:last-child { border-bottom: none; }
  .msg-header { display: flex; gap: 10px; align-items: center; margin-bottom: 6px; }
  .role-badge {
    font-family: 'JetBrains Mono', monospace;
    font-size: 9px; font-weight: 600; text-transform: uppercase;
    letter-spacing: 1.5px; padding: 3px 10px; border-radius: 4px;
  }
  .role-badge.user { background: var(--accent-glow); color: var(--accent-light); border: 1px solid rgba(99,102,241,0.2); }
  .role-badge.assistant { background: var(--green-dim); color: var(--green); border: 1px solid rgba(34,197,94,0.15); }
  .role-badge.other { background: var(--surface-3); color: var(--text-dim); border: 1px solid var(--border); }
  .msg-ts { font-family: 'JetBrains Mono', monospace; font-size: 10px; color: var(--text-dim); }
  .msg-text {
    font-family: 'Inter', sans-serif;
    font-size: 13px; line-height: 1.7; color: var(--text-muted);
    white-space: pre-wrap; word-break: break-word;
  }

  /* ── States ─────────────────────────────── */
  .loading { text-align: center; padding: 80px 20px; color: var(--text-dim); }
  .spinner {
    width: 24px; height: 24px; border: 2px solid var(--border);
    border-top-color: var(--accent); border-radius: 50%;
    animation: spin 0.7s linear infinite; margin: 0 auto 14px;
  }
  @keyframes spin { to { transform: rotate(360deg); } }
  .loading p { font-family: 'JetBrains Mono', monospace; font-size: 11px; letter-spacing: 0.5px; }
  .empty-state { text-align: center; padding: 80px 20px; color: var(--text-dim); }
  .empty-state .icon { font-size: 36px; margin-bottom: 16px; opacity: 0.4; }

  /* ── Footer ─────────────────────────────── */
  .vault-footer {
    margin-top: 56px; padding-top: 20px;
    border-top: 1px solid var(--border);
    display: flex; justify-content: space-between; align-items: center;
  }
  .footer-left {
    font-family: 'JetBrains Mono', monospace;
    font-size: 10px; color: var(--text-dim); letter-spacing: 0.5px;
  }
  .footer-right { font-family: 'Inter', sans-serif; font-size: 11px; color: var(--text-dim); }
  .footer-right span { color: var(--accent-light); font-weight: 600; }

  ::-webkit-scrollbar { width: 5px; }
  ::-webkit-scrollbar-track { background: transparent; }
  ::-webkit-scrollbar-thumb { background: var(--border); border-radius: 3px; }
  ::-webkit-scrollbar-thumb:hover { background: var(--border-hover); }

  .toast {
    position: fixed; bottom: 28px; right: 28px;
    background: var(--surface-2); border: 1px solid var(--border);
    border-left: 3px solid var(--accent); border-radius: var(--radius);
    padding: 14px 20px;
    font-family: 'JetBrains Mono', monospace; font-size: 12px;
    color: var(--text); box-shadow: 0 12px 48px rgba(0,0,0,0.5);
    transform: translateY(100px); opacity: 0;
    transition: all 0.3s cubic-bezier(0.16,1,0.3,1); z-index: 999;
  }
  .toast.show { transform: translateY(0); opacity: 1; }

  @media (max-width: 700px) {
    .brand-header { flex-direction: column; align-items: flex-start; gap: 16px; }
    .brand-tagline { text-align: left; }
    .stats { flex-wrap: wrap; }
    .session-card { grid-template-columns: 1fr; }
    .session-actions { justify-content: flex-start; }
  }
</style>
</head>
<body>

<div class="binary-rain" id="binary-rain"></div>

<div class="app">
  <div class="brand-header">
    <div class="brand-left">
      <!-- BB Toggle Logo: pure HTML/CSS per logo-construction.html -->
      <div class="logo">
        <div class="logo-mark">
          <div class="toggle-wrap"><div class="toggle-pill on"><div class="toggle-dot top"></div></div></div>
          <div class="toggle-wrap"><div class="toggle-pill off"><div class="toggle-dot bottom"></div></div></div>
        </div>
        <div class="logo-text"><span class="bite">bite</span><span class="binary">binary</span></div>
      </div>
    </div>
    <div class="brand-tagline">Architects of<br>Machine Consciousness</div>
  </div>

  <div class="section-label">Session Vault</div>

  <div class="action-bar">
    <div class="search-box">
      <input type="text" id="search" placeholder="Search sessions..." oninput="filterSessions()">
      <svg class="search-icon" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><path d="M21 21l-4.35-4.35"/></svg>
    </div>
    <button class="btn btn-ghost" onclick="loadSessions()">&#8635; Refresh</button>
    <button class="btn btn-timemachine" onclick="timeMachine()">&#9716; Time Machine</button>
  </div>

  <div class="stats" id="stats" style="display:none">
    <div class="stat-item"><span class="stat-value" id="stat-total">0</span><span class="stat-label">Sessions</span></div>
    <div class="stat-item"><span class="stat-value" id="stat-active">0</span><span class="stat-label">With Logs</span></div>
    <div class="stat-item"><span class="stat-value" id="stat-msgs">0</span><span class="stat-label">Total Entries</span></div>
  </div>

  <div id="session-list" class="session-list">
    <div class="loading"><div class="spinner"></div><p>Initializing scan...</p></div>
  </div>

  <div class="preview-panel" id="preview-panel">
    <div class="preview-header">
      <h3 id="preview-title">Session Preview</h3>
      <button class="btn btn-ghost btn-sm" onclick="closePreview()">&#10005; Close</button>
    </div>
    <div class="preview-body" id="preview-body"></div>
  </div>

  <div class="vault-footer">
    <div class="footer-left">v1.0.0 // local only // 127.0.0.1:7777</div>
    <div class="footer-right">
      <div class="logo sz-foot">
        <div class="logo-mark">
          <div class="toggle-wrap"><div class="toggle-pill on"><div class="toggle-dot top"></div></div></div>
          <div class="toggle-wrap"><div class="toggle-pill off"><div class="toggle-dot bottom"></div></div></div>
        </div>
        <div class="logo-text"><span class="bite">bite</span><span class="binary">binary</span></div>
      </div>
    </div>
  </div>
</div>

<div class="toast" id="toast"></div>

<script>
(function(){
  const c=document.getElementById('binary-rain');
  const cols=Math.floor(window.innerWidth/30);
  for(let i=0;i<cols;i++){
    const col=document.createElement('div');
    col.className='binary-col';
    col.style.left=(i*30)+'px';
    col.style.animationDuration=(14+Math.random()*20)+'s';
    col.style.animationDelay=(-Math.random()*22)+'s';
    let b='';for(let j=0;j<50;j++)b+=Math.random()>0.5?'1':'0';
    col.textContent=b.split('').join('\n');
    c.appendChild(col);
  }
})();

let allSessions=[],selectedId=null;

async function loadSessions(){
  const l=document.getElementById('session-list');
  l.innerHTML='<div class="loading"><div class="spinner"></div><p>Scanning local sessions...</p></div>';
  try{
    const r=await fetch('/api/sessions');
    allSessions=await r.json();
    renderSessions(allSessions);
    updateStats(allSessions);
  }catch(e){
    l.innerHTML='<div class="empty-state"><div class="icon">&#9888;</div><p>Connection failed. Ensure the vault server is running.</p></div>';
  }
}

function updateStats(s){
  document.getElementById('stats').style.display='flex';
  document.getElementById('stat-total').textContent=s.length;
  document.getElementById('stat-active').textContent=s.filter(x=>x.has_audit).length;
  document.getElementById('stat-msgs').textContent=s.reduce((a,x)=>a+x.msg_count,0).toLocaleString();
}

function renderSessions(ss){
  const l=document.getElementById('session-list');
  if(!ss.length){l.innerHTML='<div class="empty-state"><div class="icon">&#9744;</div><p>No sessions match.</p></div>';return}
  l.innerHTML=ss.map(s=>`
    <div class="session-card ${selectedId===s.id?'selected':''}" onclick="selectSession('${s.id}')">
      <div class="session-info">
        <h3><span class="status-dot ${s.has_audit?'':'inactive'}"></span>${esc(s.name)}</h3>
        <div class="session-meta">
          <span>${s.modified}</span>
          <span>${s.msg_count} entries</span>
          ${s.first_ts?`<span>${s.first_ts.replace('T',' ')}</span>`:''}
        </div>
      </div>
      <div class="session-actions" onclick="event.stopPropagation()">
        <button class="btn btn-ghost btn-sm" onclick="previewSession('${s.id}')" ${!s.has_audit?'disabled':''}>Preview</button>
        <button class="btn btn-primary btn-sm" onclick="downloadSession('${s.id}')" ${!s.has_audit?'disabled':''}>Download</button>
      </div>
    </div>`).join('');
}

function filterSessions(){
  const q=document.getElementById('search').value.toLowerCase();
  renderSessions(allSessions.filter(s=>s.name.toLowerCase().includes(q)));
}
function selectSession(id){selectedId=selectedId===id?null:id;filterSessions()}
function downloadSession(id){
  const s=allSessions.find(x=>x.id===id);
  showToast('Extracting '+(s?s.name:'session')+'...');
  window.location.href='/api/download?id='+encodeURIComponent(id);
}

async function previewSession(id){
  const panel=document.getElementById('preview-panel');
  const body=document.getElementById('preview-body');
  const title=document.getElementById('preview-title');
  const s=allSessions.find(x=>x.id===id);
  panel.classList.add('active');
  title.textContent=s?s.name:'Preview';
  body.innerHTML='<div class="loading"><div class="spinner"></div><p>Decoding session...</p></div>';
  try{
    const r=await fetch('/api/preview?id='+encodeURIComponent(id));
    const msgs=await r.json();
    if(!msgs.length){body.innerHTML='<p style="color:var(--text-dim)">No readable messages.</p>';return}
    body.innerHTML=msgs.map(m=>{
      let rc=m.role==='user'?'user':m.role==='assistant'?'assistant':'other';
      return '<div class="preview-msg"><div class="msg-header"><span class="role-badge '+rc+'">'+esc(m.role)+'</span><span class="msg-ts">'+m.ts+'</span></div><div class="msg-text">'+esc(m.text)+'</div></div>';
    }).join('');
    panel.scrollIntoView({behavior:'smooth',block:'start'});
  }catch(e){body.innerHTML='<p style="color:var(--red)">Decode failed.</p>'}
}
function closePreview(){document.getElementById('preview-panel').classList.remove('active')}

function timeMachine(){
  showToast('Bundling all sessions into archive...');
  window.location.href='/api/timemachine';
  setTimeout(function(){showToast('Archive download initiated.')},3000);
}

function showToast(m){
  const t=document.getElementById('toast');
  t.textContent=m;t.classList.add('show');
  setTimeout(function(){t.classList.remove('show')},3500);
}
function esc(s){const d=document.createElement('div');d.textContent=s;return d.innerHTML}

loadSessions();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    if not os.path.isdir(BASE_DIR):
        print(f"\n  \033[91m\u2717\033[0m Sessions directory not found: {BASE_DIR}")
        print("    Make sure Claude Desktop (Cowork) is installed.\n")
        sys.exit(1)
    server = http.server.HTTPServer((HOST, PORT), VaultHandler)
    print(f"""
  \033[38;5;99m\u250c\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2510\033[0m
  \033[38;5;99m\u2502\033[0m                                                  \033[38;5;99m\u2502\033[0m
  \033[38;5;99m\u2502\033[0m   \033[1mbite binary\033[0m // \033[38;5;99mSession Vault\033[0m                    \033[38;5;99m\u2502\033[0m
  \033[38;5;99m\u2502\033[0m   Architects of Machine Consciousness             \033[38;5;99m\u2502\033[0m
  \033[38;5;99m\u2502\033[0m                                                  \033[38;5;99m\u2502\033[0m
  \033[38;5;99m\u2502\033[0m   Running at \033[4mhttp://{HOST}:{PORT}\033[0m                \033[38;5;99m\u2502\033[0m
  \033[38;5;99m\u2502\033[0m   Press Ctrl+C to stop                           \033[38;5;99m\u2502\033[0m
  \033[38;5;99m\u2502\033[0m                                                  \033[38;5;99m\u2502\033[0m
  \033[38;5;99m\u2514\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2518\033[0m
""")
    try:
        import webbrowser; webbrowser.open(f"http://{HOST}:{PORT}")
    except: pass
    try: server.serve_forever()
    except KeyboardInterrupt:
        print("\n  Vault sealed. Sessions are safe.\n"); server.server_close()
