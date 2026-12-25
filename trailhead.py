#!/usr/bin/env python3
"""PathToFluent Trailhead - one page from which the other tools are started.

Run:  python3 trailhead.py
It opens a page in your browser with a card for each tool. Open starts a tool
if it is stopped and brings up its page; Stop ends it; Quit all ends the lot.
The two Anki add-ons get a card each, with their version and an Open Anki button.
For an icon in the Dock, see build_app.py.

Standard library only. Listens on this computer only.

Copyright (C) 2026 PathToFluent
This program is free software: you can redistribute it and/or modify it under
the terms of the GNU Affero General Public License as published by the Free
Software Foundation, either version 3 of the License, or (at your option) any
later version. It comes with no warranty. See LICENSE.
"""
import argparse, collections, json, os, re, secrets, signal, socket, subprocess
import sys, threading, time, urllib.error, urllib.request, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

APP = "PathToFluent Trailhead"   # as the page and Terminal show it
PING = "Trailhead"             # how one Trailhead knows another; do not change
__version__ = "0.4.0"
DEFAULT_PORT = 8780
START_WAIT = 15.0          # seconds a tool is given to answer (rule 8)
BACKGROUND_WAIT = 10.0     # seconds a background Trailhead is given to answer
LOG_FILE = os.path.join(os.path.expanduser("~"), ".pathtofluent", "trailhead.log")
SETTINGS_FILE = os.path.join(os.path.expanduser("~"), ".pathtofluent", "trailhead-settings.json")
HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_ADDONS_DIR = os.path.join(os.path.expanduser("~"), "Library", "Application Support", "Anki2", "addons21")

# The tools that are pages, in the order of their cards (rule 3).
TOOLS = [
    {"key": "trailblazer", "name": "Trailblazer", "script": "trailblazer.py", "port": 8777,
     "blurb": "Builds sentence cards with audio and a picture from a video and its subtitles."},
    {"key": "beeline", "name": "Beeline", "script": "beeline.py", "port": 8779,
     "blurb": "Condenses an episode to its spoken lines, as audio for listening."},
    {"key": "logbook", "name": "Logbook", "script": "logbook.py", "port": 8778,
     "blurb": "Logs study time against shows, courses and books, with totals and milestones."},
]

# The tools that live inside Anki (rules 14 to 16).
ADDONS = [
    {"key": "waypoint", "name": "Waypoint", "package": "pathtofluent_waypoint",
     "blurb": "Anki add-on. Sorts new sentence cards so the next one has exactly one unknown word."},
    {"key": "checkpoint", "name": "Checkpoint", "package": "pathtofluent_checkpoint",
     "blurb": "Anki add-on. One Complete button for chapter and lesson cards."},
]


# ---------------------------------------------------------------- logic

def read_settings(path):
    """The settings file as a dict; {} if it is missing or unreadable."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def resolve_tools(settings, base_dir, tools=TOOLS):
    """The tool list with each tool's folder and port filled in.
    Defaults: the folder beside Trailhead's own, named after the tool, and the
    tool's usual port. The settings file may give another folder or port."""
    over = settings.get("tools") if isinstance(settings.get("tools"), dict) else {}
    out = []
    for t in tools:
        o = over.get(t["key"]) if isinstance(over.get(t["key"]), dict) else {}
        folder = o.get("folder") or os.path.join(base_dir, t["key"])
        port = o.get("port")
        if not isinstance(port, int) or isinstance(port, bool) or not 0 < port < 65536:
            port = t["port"]
        r = dict(t)
        r["folder"] = os.path.abspath(os.path.expanduser(str(folder)))
        r["port"] = port
        r["path"] = os.path.join(r["folder"], t["script"])
        out.append(r)
    return out


# Matches  __version__ = "0.3.0"   and   APP, VERSION = "Name", "1.7.1"
_VERSION_RE = re.compile(
    r"""^(?:\w+\s*,\s*)?(?:__version__|VERSION)\s*=\s*(?:["'][^"']*["']\s*,\s*)?["']([^"']+)["']\s*$""", re.M)


def version_in(text):
    """The version a tool's script declares, or ""."""
    m = _VERSION_RE.search(text or "")
    return m.group(1) if m else ""


def script_version(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return version_in(f.read(200000))
    except OSError:
        return ""


def command_is_tool(command, script):
    """True if a process's command line is running this tool's script.
    `command` is the line ps gives; `script` is a file name like logbook.py."""
    if not command or not script:
        return False
    for word in command.split():
        if os.path.basename(word) == script:
            return True
    return False


def card_state(script_exists, port_open, holder_is_tool, starting=False, failed=False):
    """What a card shows. One of: missing, starting, running, blocked, failed, stopped."""
    if starting:
        return "starting"
    if port_open:
        return "running" if holder_is_tool else "blocked"
    if not script_exists:
        return "missing"
    if failed:
        return "failed"
    return "stopped"


def tail_text(lines, limit=12):
    """The last few lines a tool printed, as one string."""
    kept = [str(l).rstrip("\n") for l in lines if str(l).strip()]
    return "\n".join(kept[-limit:])


def _read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def addons_dir(settings):
    """Anki's add-ons folder: the one in settings, or the usual place on a Mac."""
    v = settings.get("anki_addons")
    if isinstance(v, str) and v.strip():
        return os.path.abspath(os.path.expanduser(v.strip()))
    return DEFAULT_ADDONS_DIR


def addon_card(addon, folder):
    """What an add-on's card shows, read from Anki's add-ons folder (rule 14).
    States: installed, off (installed but switched off in Anki), absent, nofolder."""
    c = {"key": addon["key"], "name": addon["name"], "blurb": addon["blurb"], "kind": "addon",
         "version": "", "detail": ""}
    if not os.path.isdir(folder):
        c["state"] = "nofolder"
        c["detail"] = "Anki's add-ons folder was not found. Trailhead looked for %s" % folder
        return c
    home = os.path.join(folder, addon["package"])
    if not os.path.isdir(home):
        c["state"] = "absent"
        return c
    manifest = _read_json(os.path.join(home, "manifest.json"))
    meta = _read_json(os.path.join(home, "meta.json"))
    v = manifest.get("human_version") or meta.get("human_version") or ""
    c["version"] = v if isinstance(v, str) else str(v)
    c["state"] = "off" if meta.get("disabled") is True else "installed"
    return c


def open_anki(run=subprocess.run):
    """Bring Anki to the front, starting it if need be (rule 15). Returns "" or what went wrong."""
    if sys.platform != "darwin":
        return "Open Anki works on a Mac only."
    try:
        r = run(["open", "-a", "Anki"], capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError) as e:
        return "Anki could not be opened: %s" % e
    if r.returncode != 0:
        return "Anki could not be opened. %s" % (r.stderr or "").strip()
    return ""


def settings_view(settings, base_dir, tools=TOOLS):
    """What the settings panel shows: each value in force, its default, and whether it was changed."""
    over = settings.get("tools") if isinstance(settings.get("tools"), dict) else {}
    rows = []
    for t, d in zip(resolve_tools(settings, base_dir, tools), resolve_tools({}, base_dir, tools)):
        rows.append({"key": t["key"], "name": t["name"],
                     "folder": t["folder"] if t["folder"] != d["folder"] else "", "folder_default": d["folder"],
                     "port": t["port"] if t["port"] != d["port"] else "", "port_default": d["port"]})
    a = addons_dir(settings)
    return {"tools": rows, "anki_addons": a if a != DEFAULT_ADDONS_DIR else "",
            "anki_addons_default": DEFAULT_ADDONS_DIR}


def apply_settings(old, new, base_dir, own_port, running=(), tools=TOOLS):
    """The settings file's new contents, from what the panel sent (rules 24 to 27).
    `new` is {"tools": {key: {"folder": str, "port": str or int}}, "anki_addons": str};
    an empty value means the default. Raises ValueError with a message for the owner.
    Only values that differ from the default are kept; keys Trailhead does not know are left alone."""
    if not isinstance(new, dict):
        raise ValueError("Nothing to save.")
    sent = new.get("tools") if isinstance(new.get("tools"), dict) else {}
    defaults = {t["key"]: t for t in resolve_tools({}, base_dir, tools)}
    before = {t["key"]: t for t in resolve_tools(old, base_dir, tools)}
    kept = {}
    for t in tools:
        k, d = t["key"], defaults[t["key"]]
        row = sent.get(k) if isinstance(sent.get(k), dict) else {}
        entry = {}
        folder = str(row.get("folder") or "").strip()
        if folder:
            folder = os.path.abspath(os.path.expanduser(folder))
            if folder != d["folder"]:
                entry["folder"] = folder
        port = str(row.get("port") if row.get("port") is not None else "").strip()
        if port:
            if not port.isdigit() or not 1024 <= int(port) <= 65535:
                raise ValueError("%s: the port must be a number from 1024 to 65535." % t["name"])
            if int(port) != d["port"]:
                entry["port"] = int(port)
        if entry:
            kept[k] = entry
    out = dict(old)
    out.pop("tools", None)
    if kept:
        out["tools"] = kept
    after = {t["key"]: t for t in resolve_tools(out, base_dir, tools)}
    seen = {own_port: "Trailhead"}
    for t in tools:
        a = after[t["key"]]
        if a["port"] in seen:
            raise ValueError("%s and %s cannot both use port %d." % (seen[a["port"]], t["name"], a["port"]))
        seen[a["port"]] = t["name"]
        b = before[t["key"]]
        if t["key"] in running and (a["folder"], a["port"]) != (b["folder"], b["port"]):
            raise ValueError("%s is running. Stop it before changing its folder or port." % t["name"])
    out.pop("anki_addons", None)
    addons = str(new.get("anki_addons") or "").strip()
    if addons:
        addons = os.path.abspath(os.path.expanduser(addons))
        if addons != DEFAULT_ADDONS_DIR:
            out["anki_addons"] = addons
    return out


def write_settings(path, settings):
    """Write the settings file whole, by way of a temporary file beside it."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2, sort_keys=True)
        f.write("\n")
    os.replace(tmp, path)


# Browsers Trailhead can ask to bring a tab forward, and the dialect each speaks.
BROWSERS = [("Google Chrome", "chrome"), ("Brave Browser", "chrome"), ("Microsoft Edge", "chrome"),
            ("Chromium", "chrome"), ("Safari", "safari")]


def focus_script(app, dialect, port):
    """AppleScript that brings forward the tab showing Trailhead's page, if the browser has one.
    It prints "found" or "none". Only the start of each tab's address is looked at."""
    pick = ("set active tab index of w to i" if dialect == "chrome" else "set current tab of w to t")
    return """tell application "%s"
  repeat with w in windows
    set i to 0
    repeat with t in tabs of w
      set i to i + 1
      set u to URL of t
      if u starts with "http://127.0.0.1:%d/" or u starts with "http://localhost:%d/" then
        %s
        set index of w to 1
        activate
        return "found"
      end if
    end repeat
  end repeat
end tell
return "none"
""" % (app, port, port, pick)


def focus_tab(port, run=subprocess.run, browsers=BROWSERS):
    """Bring forward a tab already showing Trailhead's page. True if one was found.
    False means no such tab, no such browser running, or the Mac would not allow the asking."""
    if sys.platform != "darwin":
        return False
    for app, dialect in browsers:
        try:
            if run(["pgrep", "-x", app], capture_output=True, text=True, timeout=5).returncode != 0:
                continue
            r = run(["osascript", "-e", focus_script(app, dialect, port)],
                    capture_output=True, text=True, timeout=45)
        except (OSError, subprocess.SubprocessError):
            continue
        if r.returncode == 0 and (r.stdout or "").strip() == "found":
            return True
    return False


def close_script(app, ports):
    """AppleScript that closes every tab showing a page on one of these ports. It prints how many."""
    tests = " or ".join('u starts with "http://127.0.0.1:%d/" or u starts with "http://localhost:%d/"'
                        ' or u is "http://127.0.0.1:%d" or u is "http://localhost:%d"' % (p, p, p, p)
                        for p in ports)
    return """set n to 0
tell application "%s"
  repeat with wi from (count of windows) to 1 by -1
    set w to window wi
    repeat with ti from (count of tabs of w) to 1 by -1
      set u to URL of tab ti of w
      if %s then
        close tab ti of w
        set n to n + 1
      end if
    end repeat
  end repeat
end tell
return n
""" % (app, tests)


def close_tabs(ports, run=subprocess.run, browsers=BROWSERS):
    """Close the tabs showing pages on these ports (rule 37). Returns how many were closed.
    0 means there were none, or the Mac would not allow the asking."""
    ports = [p for p in ports if isinstance(p, int)]
    if sys.platform != "darwin" or not ports:
        return 0
    closed = 0
    for app, _ in browsers:
        try:
            if run(["pgrep", "-x", app], capture_output=True, text=True, timeout=5).returncode != 0:
                continue
            r = run(["osascript", "-e", close_script(app, ports)], capture_output=True, text=True, timeout=45)
        except (OSError, subprocess.SubprocessError):
            continue
        if r.returncode == 0 and (r.stdout or "").strip().isdigit():
            closed += int(r.stdout.strip())
    return closed


def show_page(url, port, focus=focus_tab, open_new=webbrowser.open):
    """Show Trailhead's page: the tab that is already open if there is one, else a new tab (rule 34)."""
    if focus(port):
        return "found"
    open_new(url)
    return "opened"


def background_command(python, script, argv):
    """The command a background start runs: the same one, without --background."""
    return [python, script] + [a for a in argv if a != "--background"]


def launch_command(python, tool):
    """The command that starts a tool (rule 6)."""
    return [python, tool["path"], "--no-browser", "--port", str(tool["port"])]


# ---------------------------------------------------------------- the machine

def port_open(port, timeout=0.3):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout):
            return True
    except OSError:
        return False


def port_holder(port):
    """(pid, command line) of the process listening on a port, or (None, "")."""
    try:
        out = subprocess.run(["lsof", "-nP", "-iTCP:%d" % port, "-sTCP:LISTEN", "-t"],
                             capture_output=True, text=True, timeout=5).stdout
        pids = [int(x) for x in out.split() if x.isdigit()]
        if not pids:
            return None, ""
        cmd = subprocess.run(["ps", "-o", "command=", "-p", str(pids[0])],
                             capture_output=True, text=True, timeout=5).stdout.strip()
        return pids[0], cmd
    except (OSError, ValueError, subprocess.SubprocessError):
        return None, ""


class Runner:
    """Starts and stops the tools, and says what state each is in."""

    def __init__(self, tools, python=None, start_wait=START_WAIT):
        self.tools = {t["key"]: t for t in tools}
        self.order = [t["key"] for t in tools]
        self.python = python or sys.executable
        self.start_wait = start_wait
        self.procs = {}      # key -> Popen we started
        self.output = {}     # key -> deque of printed lines
        self.failed = {}     # key -> text shown on the card
        self.starting = set()
        self.lock = threading.Lock()
        self.locks = {k: threading.Lock() for k in self.order}

    def retool(self, tools):
        """Take new folders and ports. The caller has checked that no running tool changed."""
        with self.lock:
            self.tools = {t["key"]: t for t in tools}

    def running_keys(self):
        return [c["key"] for c in self.cards() if c["state"] in ("running", "starting")]

    # -- looking
    def _ours(self, key):
        p = self.procs.get(key)
        return p is not None and p.poll() is None

    def _look(self, tool):
        """(port open?, holder is this tool?, pid)"""
        if not port_open(tool["port"]):
            return False, False, None
        pid, cmd = port_holder(tool["port"])
        return True, command_is_tool(cmd, tool["script"]), pid

    def card(self, key):
        t = self.tools[key]
        exists = os.path.isfile(t["path"])
        is_open, is_tool, _ = self._look(t)
        with self.lock:
            starting = key in self.starting
            failed = self.failed.get(key, "")
        state = card_state(exists, is_open, is_tool, starting, bool(failed))
        if state == "running" and failed:
            with self.lock:
                self.failed.pop(key, None)
        c = {"key": key, "name": t["name"], "blurb": t["blurb"], "state": state, "kind": "page",
             "version": script_version(t["path"]) if exists else "",
             "url": "http://127.0.0.1:%d/" % t["port"], "port": t["port"], "detail": ""}
        if state == "running":
            c["by"] = "trailhead" if self._ours(key) else "other"
        elif state == "missing":
            c["detail"] = "Not found. Trailhead looked for %s" % t["path"]
        elif state == "blocked":
            c["detail"] = ("Port %d is in use by something that is not %s. "
                           "Trailhead will not start or stop anything on it." % (t["port"], t["name"]))
        elif state == "failed":
            c["detail"] = failed
        return c

    def cards(self):
        return [self.card(k) for k in self.order]

    # -- starting
    def _pump(self, key, proc):
        buf = self.output[key]
        try:
            for line in proc.stdout:
                buf.append(line)
        except (OSError, ValueError):
            pass
        finally:
            try:
                proc.stdout.close()
            except (OSError, ValueError):
                pass

    def start(self, key):
        """Start a tool and wait until it answers. Returns its card."""
        t = self.tools[key]
        with self.locks[key]:
            state = self.card(key)["state"]
            if state in ("running", "blocked", "missing"):
                return self.card(key)
            with self.lock:
                self.starting.add(key)
                self.failed.pop(key, None)
            try:
                self._start(key, t)
            finally:
                with self.lock:
                    self.starting.discard(key)
        return self.card(key)

    def _start(self, key, t):
        env = dict(os.environ, PYTHONUNBUFFERED="1")
        self.output[key] = collections.deque(maxlen=40)
        try:
            proc = subprocess.Popen(launch_command(self.python, t), cwd=t["folder"], env=env,
                                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, text=True, errors="replace",
                                    start_new_session=True)
        except OSError as e:
            self._fail(key, "%s could not be started: %s" % (t["name"], e))
            return
        self.procs[key] = proc
        threading.Thread(target=self._pump, args=(key, proc), daemon=True).start()
        deadline = time.monotonic() + self.start_wait
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                time.sleep(0.2)   # let the last lines arrive
                self._fail(key, "%s failed to start." % t["name"])
                return
            is_open, is_tool, pid = self._look(t)
            if is_open and is_tool:
                return
            time.sleep(0.25)
        self._end(proc)
        self._fail(key, "%s did not answer on port %d within %d seconds, so it was stopped."
                   % (t["name"], t["port"], round(self.start_wait)))

    def _fail(self, key, message):
        text = tail_text(self.output.get(key, ()))
        with self.lock:
            self.failed[key] = message + ("\n\n" + text if text else "")

    # -- stopping
    @staticmethod
    def _end(proc):
        """End a process we started: ask politely, then insist."""
        for sig, wait in ((signal.SIGINT, 3), (signal.SIGTERM, 2), (signal.SIGKILL, 2)):
            if proc.poll() is not None:
                break
            try:
                proc.send_signal(sig)
                proc.wait(timeout=wait)
            except subprocess.TimeoutExpired:
                continue
            except OSError:
                break
        if proc.poll() is not None and proc.stdout:
            try:
                proc.stdout.close()
            except OSError:
                pass

    def stop(self, key):
        """Stop a tool if rules 10 and 11 allow it. Returns its card."""
        t = self.tools[key]
        with self.locks[key]:
            if self._ours(key):
                self._end(self.procs[key])
            else:
                is_open, is_tool, pid = self._look(t)
                if is_open and is_tool and pid:
                    for sig in (signal.SIGINT, signal.SIGTERM):
                        try:
                            os.kill(pid, sig)
                        except OSError:
                            break
                        if self._gone(t["port"], 3):
                            break
        return self.card(key)

    @staticmethod
    def _gone(port, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if not port_open(port, 0.2):
                return True
            time.sleep(0.15)
        return not port_open(port, 0.2)

    def stop_all(self):
        """Stop every running tool that may be stopped (rule 17). Returns the ports of those that stopped."""
        ports = []
        for key in self.order:
            if self.card(key)["state"] == "running":
                if self.stop(key)["state"] != "running":
                    ports.append(self.tools[key]["port"])
        return ports

    def end_ours(self):
        """End only what Trailhead started (rule 19)."""
        for key in self.order:
            if self._ours(key):
                self._end(self.procs[key])


# ---------------------------------------------------------------- the page

TOKEN = secrets.token_urlsafe(16)
RUNNER = None
OPEN_BROWSER = True
SETTINGS_PATH = SETTINGS_FILE
OWN_PORT = DEFAULT_PORT
TO_CLOSE = []            # ports whose tabs are closed once Trailhead has stopped serving (rule 37)
BASE_DIR = os.path.dirname(HERE)

PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>PathToFluent Trailhead</title>
<style>
:root{--bg:#f4f4f1;--card:#fff;--ink:#1d1d1f;--mute:#6b6b70;--line:#e2e2dd;--acc:#2f6f5e;--acc2:#e7f1ee;--bad:#b3261e}
@media(prefers-color-scheme:dark){:root{--bg:#161617;--card:#212123;--ink:#ececec;--mute:#9a9aa0;--line:#333336;--acc:#6fc3ab;--acc2:#23332f;--bad:#ff8a80}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 -apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
header{display:flex;align-items:center;gap:12px;padding:18px 28px;max-width:1000px;margin:0 auto}header h1{font-size:20px;margin:0;letter-spacing:-.01em}
header span{color:var(--mute);font-size:13px;flex:1}
main{max-width:1000px;margin:0 auto;padding:0 20px 80px;display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:18px}
section{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:20px 22px;display:flex;flex-direction:column;gap:8px;min-width:0}
section h2{margin:0;font-size:17px;display:flex;align-items:baseline;gap:8px}section h2 small{font-weight:400;font-size:12px;color:var(--mute)}
.blurb{color:var(--mute);font-size:13px;margin:0;flex:1}
.state{font-size:13px;display:flex;align-items:center;gap:7px}.dot{width:9px;height:9px;border-radius:50%;background:var(--line);flex:none}
.running .dot{background:var(--acc)}.installed .dot{background:var(--acc)}.failed .dot,.blocked .dot,.missing .dot,.nofolder .dot{background:var(--bad)}
.starting .dot{background:var(--acc);animation:p 1s infinite alternate}@keyframes p{to{opacity:.25}}
.detail{font-size:12px;color:var(--mute);white-space:pre-wrap;overflow-wrap:anywhere;margin:0;max-height:180px;overflow:auto}
.failed .detail{font-family:ui-monospace,Menlo,monospace}
.row{display:flex;gap:10px;margin-top:6px}
button,a.btn{font:inherit;border-radius:8px;border:1px solid var(--line);background:var(--card);color:inherit;padding:8px 16px;cursor:pointer;text-decoration:none;display:inline-block}
button:hover,a.btn:hover{border-color:var(--acc)}.primary{background:var(--acc)!important;border-color:var(--acc)!important;color:var(--card)!important;font-weight:600}
button.bad:hover{border-color:var(--bad);color:var(--bad)}button:disabled{opacity:.5;cursor:default}
#gone{padding:40px}
#set{max-width:1000px;margin:0 auto 80px;padding:0 20px}#set section{gap:12px}#set h2{font-size:16px}
#set .t{display:grid;grid-template-columns:110px 1fr 110px;gap:10px;align-items:center}#set .t.wide{grid-template-columns:110px 1fr}
#set label{font-size:13px;color:var(--mute)}#set .head{font-size:12px;color:var(--mute)}
input{font:inherit;color:inherit;background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:8px 10px;width:100%;min-width:0}
input:focus{outline:2px solid var(--acc);outline-offset:-1px}
#msg{font-size:13px;color:var(--mute);align-self:center}#msg.bad{color:var(--bad)}
main{padding-bottom:24px!important}
</style></head><body>
<header><h1>PathToFluent Trailhead</h1><span id="ver"></span><button id="gear">Settings</button><button id="quit" class="bad">Quit all</button></header>
<main id="cards"></main>
<div id="set" hidden><section>
<h2>Settings</h2>
<p class="blurb">Leave a box empty to use what is shown in grey. A tool must be stopped before its folder or port is changed.</p>
<div class="t head"><span></span><span>Folder</span><span>Port</span></div>
<div id="rows"></div>
<div class="t wide"><label for="addons">Anki add-ons</label><input id="addons" spellcheck="false"></div>
<div class="row"><button id="save" class="primary">Save</button><span id="msg"></span></div>
</section></div>
<script>
const T="__TOKEN__",$=s=>document.querySelector(s);
const WORDS={running:"Running",stopped:"Stopped",starting:"Starting\u2026",failed:"Failed to start",blocked:"Port in use",missing:"Not found",
  installed:"Installed in Anki",off:"Installed, but switched off in Anki",absent:"Not installed",nofolder:"Add-ons folder not found"};
let cards=[],busy=new Set(),stopped=false,drawn="";
function el(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e}
async function api(path,body){
  const o={headers:{"X-Token":T}};
  if(body){o.method="POST";o.headers["Content-Type"]="application/json";o.body=JSON.stringify(body)}
  const r=await fetch(path,o),j=await r.json();
  if(r.status===403)fresh();
  if(!r.ok)throw new Error(j.error||r.status);return j}
// A tab left open from an earlier run holds an old key. Load the page again to get the new one,
// but not more than once in ten seconds.
function fresh(){const k="trailhead-fresh",now=Date.now();
  if(now-(+sessionStorage.getItem(k)||0)<10000)return;sessionStorage.setItem(k,now);location.reload()}
async function back(){try{const r=await fetch("/api/ping");if(r.ok)location.reload()}catch(e){}}
function draw(){
  const now=JSON.stringify([cards,[...busy]]);if(now===drawn)return;drawn=now;
  const m=$("#cards");m.replaceChildren();
  for(const c of cards){
    const st=busy.has(c.key)&&c.state!=="running"?"starting":c.state;
    const s=el("section",st);s.dataset.key=c.key;
    const h=el("h2",null,c.name);if(c.version)h.append(el("small",null,c.version));s.append(h);
    s.append(el("p","blurb",c.blurb));
    const line=el("div","state");line.append(el("span","dot"),el("span",null,WORDS[st]||st));s.append(line);
    if(c.detail&&st!=="starting")s.append(el("p","detail",c.detail));
    const row=el("div","row");
    if(c.kind==="addon"){
      const b=el("button",null,"Open Anki");b.onclick=anki;row.append(b);
    }else if(st==="running"){
      const a=el("a","btn primary","Open");a.href=c.url;a.target="_blank";a.rel="noopener";row.append(a);
      const b=el("button","bad","Stop");b.onclick=()=>stop(c);b.disabled=busy.has(c.key);row.append(b);
    }else if(st==="stopped"||st==="failed"){
      const b=el("button","primary","Open");b.onclick=()=>open_(c);row.append(b);
    }else if(st==="starting"){
      const b=el("button","primary","Open");b.disabled=true;row.append(b);
    }
    if(row.children.length)s.append(row);
    m.append(s);
  }
}
async function refresh(){if(stopped)return;try{const s=await api("/api/state");cards=s.tools;$("#ver").textContent=s.version;draw()}catch(e){}}
async function open_(c){
  busy.add(c.key);draw();
  try{const r=await api("/api/open",{key:c.key});
    if(r.card.state==="running"&&!r.opened)window.open(r.card.url,"_blank","noopener");
  }catch(e){alert(e.message)}
  busy.delete(c.key);refresh()}
async function stop(c){
  if(!confirm("Stop "+c.name+"?\n\nIts tab is closed too. Trailhead cannot see whether it is in the middle of a job. If it is, that job is lost."))return;
  busy.add(c.key);draw();
  try{await api("/api/stop",{key:c.key})}catch(e){alert(e.message)}
  busy.delete(c.key);refresh()}
async function anki(){try{await api("/api/anki",{x:1})}catch(e){alert(e.message)}}
function say(text,bad){const m=$("#msg");m.textContent=text;m.className=bad?"bad":""}
function fill(s){
  const rows=$("#rows");rows.replaceChildren();
  for(const t of s.tools){
    const r=el("div","t");r.dataset.key=t.key;r.style.marginBottom="10px";
    const f=el("input"),p=el("input");f.value=t.folder;f.placeholder=t.folder_default;f.spellcheck=false;f.name="folder";
    p.value=t.port;p.placeholder=t.port_default;p.inputMode="numeric";p.name="port";
    f.setAttribute("aria-label",t.name+" folder");p.setAttribute("aria-label",t.name+" port");
    r.append(el("label",null,t.name),f,p);rows.append(r);
  }
  $("#addons").value=s.anki_addons;$("#addons").placeholder=s.anki_addons_default;
}
$("#gear").onclick=async()=>{
  const box=$("#set");if(!box.hidden){box.hidden=true;return}
  try{fill(await api("/api/settings"));say("");box.hidden=false;box.scrollIntoView({behavior:"smooth"})}catch(e){alert(e.message)}};
$("#save").onclick=async()=>{
  const tools={};for(const r of document.querySelectorAll("#rows .t"))
    tools[r.dataset.key]={folder:r.querySelector("[name=folder]").value,port:r.querySelector("[name=port]").value};
  try{fill(await api("/api/settings",{tools,anki_addons:$("#addons").value}));say("Saved.");refresh()}
  catch(e){say(e.message,true)}};
$("#quit").onclick=async()=>{
  const on=cards.filter(c=>c.kind==="page"&&c.state==="running").map(c=>c.name);
  const what=on.length?"This stops "+on.join(", ")+" and Trailhead, and closes their tabs.\n\nTrailhead cannot see whether a tool is in the middle of a job. If one is, that job is lost.":"No tools are running. This stops Trailhead and closes this tab.";
  if(!confirm("Quit all?\n\n"+what))return;
  stopped=true;$("#quit").disabled=true;
  await api("/api/quit",{x:1}).catch(()=>{});
  document.body.replaceChildren(el("p",null,"Trailhead has stopped. You can close this tab, or leave it: it comes back when Trailhead starts again. Anki, if open, is left as it is."));document.body.firstChild.id="gone";
  window.close();   // works when the browser allows it; Trailhead also asks the browser from outside
  setTimeout(()=>setInterval(back,2000),4000)};
refresh();setInterval(refresh,3000);
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    server_version = "Trailhead"

    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json"):
        if not isinstance(body, (bytes, str)):
            body = json.dumps(body)
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _local(self):
        return (self.headers.get("Host") or "").split(":")[0] in ("127.0.0.1", "localhost")

    def _ok(self):
        return self._local() and secrets.compare_digest(self.headers.get("X-Token") or "", TOKEN)

    def do_GET(self):
        u = urlparse(self.path)
        if not self._local():
            return self._send(403, {"error": "Forbidden"})
        if u.path == "/":
            return self._send(200, PAGE.replace("__TOKEN__", TOKEN), "text/html; charset=utf-8")
        if u.path == "/api/ping":      # lets a second Trailhead find the first (rule 2)
            return self._send(200, {"app": PING, "version": __version__})
        if not self._ok():
            return self._send(403, {"error": "Forbidden"})
        if u.path == "/api/state":
            folder = addons_dir(read_settings(SETTINGS_PATH))
            return self._send(200, {"version": __version__,
                                    "tools": RUNNER.cards() + [addon_card(a, folder) for a in ADDONS]})
        if u.path == "/api/settings":
            return self._send(200, settings_view(read_settings(SETTINGS_PATH), BASE_DIR))
        self._send(404, {"error": "Not found"})

    def do_POST(self):
        u = urlparse(self.path)
        if not self._ok():
            return self._send(403, {"error": "Forbidden"})
        try:
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n) or b"{}") if n else {}
            if u.path == "/api/quit":
                TO_CLOSE.extend(RUNNER.stop_all() + [OWN_PORT])
                self._send(200, {"ok": True})
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return
            if u.path == "/api/anki":
                problem = open_anki()
                return self._send(400 if problem else 200, {"error": problem} if problem else {"ok": True})
            if u.path == "/api/settings":
                try:
                    new = apply_settings(read_settings(SETTINGS_PATH), body, BASE_DIR, OWN_PORT,
                                         RUNNER.running_keys())
                    write_settings(SETTINGS_PATH, new)
                except ValueError as e:
                    return self._send(400, {"error": str(e)})
                except OSError as e:
                    return self._send(400, {"error": "The settings could not be saved: %s" % e})
                RUNNER.retool(resolve_tools(new, BASE_DIR))
                return self._send(200, settings_view(new, BASE_DIR))
            key = body.get("key") if isinstance(body, dict) else None
            if key not in RUNNER.tools:
                return self._send(400, {"error": "No such tool"})
            if u.path == "/api/open":
                card = RUNNER.start(key)
                opened = False
                if card["state"] == "running" and OPEN_BROWSER:
                    opened = bool(webbrowser.open(card["url"]))
                return self._send(200, {"card": card, "opened": opened})
            if u.path == "/api/stop":
                card = RUNNER.stop(key)
                if card["state"] != "running" and OPEN_BROWSER:
                    threading.Thread(target=close_tabs, args=([card["port"]],), daemon=True).start()
                return self._send(200, {"card": card})
            self._send(404, {"error": "Not found"})
        except Exception as e:
            self._send(400, {"error": str(e) or e.__class__.__name__})


def already_running(port):
    """True if a Trailhead is answering on this port."""
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/api/ping" % port, timeout=1.5) as r:
            return json.loads(r.read()).get("app") == PING
    except (OSError, ValueError, urllib.error.URLError):
        return False


def alert(message):
    """Tell the owner something when there is no Terminal window to print in."""
    print(message, file=sys.stderr)
    if sys.platform != "darwin":
        return
    try:
        subprocess.run(["osascript", "-e", "on run a", "-e",
                        'display alert "%s" message (item 1 of a)' % APP, "-e", "end run", message],
                       capture_output=True, timeout=120)
    except (OSError, subprocess.SubprocessError):
        pass


def start_in_background(port, argv, log_path=LOG_FILE, wait=BACKGROUND_WAIT, tell=alert,
                        python=None, script=None):
    """Start Trailhead with no Terminal window and return once it answers (rule 20).
    What it prints goes to the log file, written afresh each time. Returns 0, or 1 after
    telling the owner what went wrong."""
    cmd = background_command(python or sys.executable, script or os.path.abspath(__file__), argv)
    try:
        os.makedirs(os.path.dirname(log_path) or ".", exist_ok=True)
        log = open(log_path, "w", encoding="utf-8")
    except OSError as e:
        tell("Trailhead could not write its log, %s: %s" % (log_path, e))
        return 1
    try:
        with log:
            proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                    env=dict(os.environ, PYTHONUNBUFFERED="1"), start_new_session=True)
    except OSError as e:
        tell("Trailhead could not be started: %s" % e)
        return 1
    end = time.monotonic() + wait
    while time.monotonic() < end:
        if already_running(port):
            return 0
        if proc.poll() is not None:
            break
        time.sleep(0.2)
    if proc.poll() is None:
        try:
            proc.terminate()
            proc.wait(timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            pass
    try:
        with open(log_path, encoding="utf-8", errors="replace") as f:
            said = tail_text(f.readlines(), 6)
    except OSError:
        said = ""
    tell("Trailhead did not start." + ("\n\n" + said if said else ""))
    return 1


def main():
    global RUNNER, OPEN_BROWSER, SETTINGS_PATH, OWN_PORT
    ap = argparse.ArgumentParser(description="PathToFluent Trailhead %s - one page for all the tools" % __version__)
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--no-browser", action="store_true", help="do not open any page")
    ap.add_argument("--settings", metavar="FILE", default=SETTINGS_FILE, help="use another settings file")
    ap.add_argument("--background", action="store_true",
                    help="start with no Terminal window; this is how the Dock app starts it")
    ap.add_argument("--version", action="version", version=__version__)
    args = ap.parse_args()
    OPEN_BROWSER = not args.no_browser
    url = "http://127.0.0.1:%d/" % args.port

    if already_running(args.port):
        print("%s is already running at %s" % (APP, url))
        if OPEN_BROWSER:
            show_page(url, args.port)
        return 0
    if args.background:
        return start_in_background(args.port, sys.argv[1:])
    try:
        httpd = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    except OSError:
        sys.exit("%s: port %d is in use by something else. Try --port with another number." % (APP, args.port))

    SETTINGS_PATH = os.path.abspath(os.path.expanduser(args.settings))
    OWN_PORT = httpd.server_address[1]
    RUNNER = Runner(resolve_tools(read_settings(SETTINGS_PATH), BASE_DIR))

    def leave(signum, frame):
        raise KeyboardInterrupt
    for s in (signal.SIGTERM, signal.SIGHUP):
        try:
            signal.signal(s, leave)
        except (ValueError, OSError):
            pass

    print("%s %s is running at %s" % (APP, __version__, url))
    if sys.stdout.isatty():
        print("Leave this window open while you use it. Press Ctrl+C to quit.")
    if OPEN_BROWSER:
        threading.Timer(0.4, show_page, args=(url, args.port)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        RUNNER.end_ours()
    if TO_CLOSE and OPEN_BROWSER:
        close_tabs(TO_CLOSE)
    print("\n%s stopped." % APP)
    return 0


if __name__ == "__main__":
    sys.exit(main())
