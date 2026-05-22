#!/usr/bin/env python3
import argparse
import json
import subprocess
import time
from collections import Counter, deque
from datetime import datetime
from pathlib import Path
from typing import Deque, Optional
from urllib.parse import quote_plus, urlparse

import serial


ROOT = Path(__file__).resolve().parent
DEFAULT_PORT = "/dev/cu.usbmodem1101"
LOG_DIR = ROOT / "pbl_black_box_logs"
MACRO_CONFIG_PATH = ROOT / "pbl_macro_keys.json"
BROWSERS = {"Google Chrome", "Safari", "Brave Browser", "Microsoft Edge"}


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def now_short() -> str:
    return datetime.now().strftime("%H:%M")


def clean(value: object, limit: int = 110) -> str:
    return " ".join(str(value).split())[:limit]


def run_text(cmd: list[str], timeout: float = 2.0) -> str:
    try:
        return subprocess.check_output(cmd, stderr=subprocess.DEVNULL, text=True, timeout=timeout).strip()
    except Exception:
        return ""


def osascript(script: str) -> str:
    return run_text(["osascript", "-e", script], timeout=3.0)


def load_macro_config() -> list[dict]:
    defaults = [
        {"label": "YES", "type": "keystroke", "value": "y"},
        {"label": "NO", "type": "keystroke", "value": "n"},
        {"label": "ENTER", "type": "key_code", "value": 36},
        {"label": "ESC", "type": "key_code", "value": 53},
        {"label": "SAVE", "type": "keystroke", "value": "s", "modifiers": ["command"]},
        {"label": "NEXT", "type": "key_code", "value": 48},
    ]
    if not MACRO_CONFIG_PATH.exists():
        MACRO_CONFIG_PATH.write_text(json.dumps({"buttons": defaults}, indent=2) + "\n", encoding="utf-8")
        return defaults
    try:
        data = json.loads(MACRO_CONFIG_PATH.read_text(encoding="utf-8"))
        buttons = data.get("buttons", [])
        return (buttons + defaults)[:6]
    except Exception:
        return defaults


def modifier_expr(modifiers: list[str]) -> str:
    mapping = {
        "command": "command down",
        "cmd": "command down",
        "shift": "shift down",
        "option": "option down",
        "alt": "option down",
        "control": "control down",
        "ctrl": "control down",
    }
    values = [mapping[m.lower()] for m in modifiers if m.lower() in mapping]
    if not values:
        return ""
    return " using {" + ", ".join(values) + "}"


def run_macro_action(button: dict) -> bool:
    action_type = str(button.get("type", "keystroke"))
    if action_type == "keystroke":
        value = str(button.get("value", ""))
        if not value:
            return False
        script = f'''
        tell application "System Events"
          keystroke {json.dumps(value)}{modifier_expr(button.get("modifiers", []))}
        end tell
        '''
        return osascript(script) == ""
    if action_type == "key_code":
        value = int(button.get("value", 0))
        script = f'''
        tell application "System Events"
          key code {value}{modifier_expr(button.get("modifiers", []))}
        end tell
        '''
        return osascript(script) == ""
    if action_type == "open_url":
        open_url(str(button.get("value", "")))
        return True
    if action_type == "shell":
        command = button.get("value", [])
        if isinstance(command, str):
            command = ["/bin/zsh", "-lc", command]
        subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    return False


def active_app() -> str:
    return osascript('tell application "System Events" to get name of first application process whose frontmost is true')


def browser_context(app: str) -> tuple[str, str]:
    if app == "Google Chrome":
        return (
            osascript('tell application "Google Chrome" to get title of active tab of front window'),
            osascript('tell application "Google Chrome" to get URL of active tab of front window'),
        )
    if app == "Safari":
        return (
            osascript('tell application "Safari" to get name of current tab of front window'),
            osascript('tell application "Safari" to get URL of current tab of front window'),
        )
    if app == "Brave Browser":
        return (
            osascript('tell application "Brave Browser" to get title of active tab of front window'),
            osascript('tell application "Brave Browser" to get URL of active tab of front window'),
        )
    if app == "Microsoft Edge":
        return (
            osascript('tell application "Microsoft Edge" to get title of active tab of front window'),
            osascript('tell application "Microsoft Edge" to get URL of active tab of front window'),
        )
    return "", ""


def browser_tabs(app: str) -> list[tuple[str, str]]:
    app_expr = {
        "Google Chrome": ("Google Chrome", "title"),
        "Brave Browser": ("Brave Browser", "title"),
        "Microsoft Edge": ("Microsoft Edge", "title"),
        "Safari": ("Safari", "name"),
    }.get(app)
    if not app_expr:
        return []
    app_name, title_prop = app_expr
    script = f'''
    tell application "{app_name}"
      set out to ""
      repeat with w in windows
        repeat with t in tabs of w
          set out to out & {title_prop} of t & " ||| " & URL of t & linefeed
        end repeat
      end repeat
      return out
    end tell
    '''
    rows: list[tuple[str, str]] = []
    for line in osascript(script).splitlines():
        if " ||| " in line:
            title, url = line.split(" ||| ", 1)
            rows.append((title.strip(), url.strip()))
    return rows


def site_from_url(url: str) -> str:
    host = urlparse(url).netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    return host or "unknown"


def open_url(url: str) -> None:
    subprocess.Popen(["open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def focus_youtube_tab() -> bool:
    chrome_script = '''
    tell application "Google Chrome"
      if not (exists front window) then return "no-window"
      repeat with wi from 1 to count of windows
        repeat with ti from 1 to count of tabs of window wi
          if (URL of tab ti of window wi contains "youtube.com") then
            set index of window wi to 1
            set active tab index of window wi to ti
            activate
            return "ok"
          end if
        end repeat
      end repeat
      return "no-youtube"
    end tell
    '''
    if osascript(chrome_script) == "ok":
        return True
    safari_script = '''
    tell application "Safari"
      if not (exists front window) then return "no-window"
      repeat with wi from 1 to count of windows
        repeat with ti from 1 to count of tabs of window wi
          if (URL of tab ti of window wi contains "youtube.com") then
            set index of window wi to 1
            set current tab of window wi to tab ti of window wi
            activate
            return "ok"
          end if
        end repeat
      end repeat
      return "no-youtube"
    end tell
    '''
    return osascript(safari_script) == "ok"


def youtube_keystroke(cmd: str) -> bool:
    if not focus_youtube_tab():
        return False
    key_script = {
        "yt_play": 'keystroke "k"',
        "yt_back": 'keystroke "j"',
        "yt_forward": 'keystroke "l"',
        "yt_mute": 'keystroke "m"',
        "yt_full": 'keystroke "f"',
        "yt_next": 'keystroke "n" using shift down',
        "yt_prev": 'keystroke "p" using shift down',
        "yt_captions": 'keystroke "c"',
        "yt_vol_down": 'key code 125',
        "yt_vol_up": 'key code 126',
        "yt_speed": 'keystroke "." using shift down',
    }[cmd]
    script = f'''
    tell application "System Events"
      {key_script}
    end tell
    '''
    return osascript(script) == ""


def browser_javascript(js: str) -> bool:
    js_literal = json.dumps(js)
    if not focus_youtube_tab():
        return False
    script = f'''
    tell application "Google Chrome"
      if not (exists front window) then return "no-window"
      execute active tab of front window javascript {js_literal}
      activate
      return "ok"
    end tell
    '''
    return osascript(script) == "ok"


YOUTUBE_JS = {
    "yt_play": "const v=document.querySelector('video'); if(v){v.paused?v.play():v.pause();}",
    "yt_back": "const v=document.querySelector('video'); if(v){v.currentTime=Math.max(0,v.currentTime-10);}",
    "yt_forward": "const v=document.querySelector('video'); if(v){v.currentTime=Math.min(v.duration||1e9,v.currentTime+10);}",
    "yt_mute": "const v=document.querySelector('video'); if(v){v.muted=!v.muted;}",
    "yt_vol_down": "const v=document.querySelector('video'); if(v){v.volume=Math.max(0,v.volume-0.1);}",
    "yt_vol_up": "const v=document.querySelector('video'); if(v){v.volume=Math.min(1,v.volume+0.1);}",
    "yt_full": "const v=document.querySelector('video'); if(v){(document.fullscreenElement?document.exitFullscreen():v.requestFullscreen()).catch(()=>{});}",
    "yt_next": "document.querySelector('.ytp-next-button')?.click();",
    "yt_prev": "document.querySelector('.ytp-prev-button')?.click();",
    "yt_captions": "document.querySelector('.ytp-subtitles-button')?.click();",
    "yt_speed": "const v=document.querySelector('video'); if(v){const r=[0.75,1,1.25,1.5,2]; v.playbackRate=r[(r.findIndex(x=>x>v.playbackRate)+r.length)%r.length];}",
}


def send(ser: Optional[serial.Serial], prefix: str, value: object) -> None:
    if not ser:
        return
    try:
        ser.write(f"{prefix}:{clean(value, 92)}\n".encode())
        ser.flush()
    except Exception:
        pass


class BrowserLedger:
    def __init__(self, port: str, baud: int):
        LOG_DIR.mkdir(exist_ok=True)
        self.log_path = LOG_DIR / f"browser-{datetime.now().strftime('%Y-%m-%d')}.jsonl"
        self.summary_path = LOG_DIR / f"browser-summary-{datetime.now().strftime('%Y-%m-%d')}.txt"
        self.codex_inbox_path = LOG_DIR / f"codex-inbox-{datetime.now().strftime('%Y-%m-%d')}.md"
        self.port = port
        self.baud = baud
        self.ser: Optional[serial.Serial] = None
        self.paused = False
        self.private = False
        self.mode = "Browser Ledger"
        self.current = "Waiting for browser"
        self.task = "No active tab"
        self.events: Deque[dict] = deque(maxlen=400)
        self.current_key: Optional[tuple[str, str, str]] = None
        self.current_started = time.time()
        self.site_seconds: Counter[str] = Counter()
        self.last_tabs: dict[str, set[str]] = {}
        self.last_tabs_scan = 0.0
        self.serial_buffer = ""
        self.macro_buttons = load_macro_config()

    def connect(self) -> None:
        try:
            self.ser = serial.Serial(self.port, self.baud, timeout=0.1)
            self.ser.dtr = False
            self.ser.rts = False
            time.sleep(0.8)
            self.push_screen()
        except Exception as exc:
            print(f"Serial unavailable: {exc}", flush=True)
            self.ser = None

    def push_screen(self) -> None:
        send(self.ser, "PBL_MODE", ("Private" if self.private else "Paused") if (self.private or self.paused) else self.mode)
        send(self.ser, "PBL_NOW", self.current)
        send(self.ser, "PBL_TASK", self.task)
        send(self.ser, "PBL_PAUSED", 1 if self.paused else 0)
        send(self.ser, "PBL_PRIVATE", 1 if self.private else 0)

    def log(self, kind: str, detail: str, **extra: object) -> None:
        if self.paused or self.private:
            return
        event = {"ts": now_iso(), "kind": kind, "detail": clean(detail, 180), **extra}
        self.events.appendleft(event)
        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=True) + "\n")
        send(self.ser, "PBL_EVENT", f"{now_short()} {kind}: {detail}")
        print(f"{event['ts']} {kind}: {detail}", flush=True)

    def log_codex_command(self, text: str) -> None:
        text = clean(text, 300)
        if not text:
            return
        event = {"ts": now_iso(), "kind": "codex_command", "detail": text}
        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=True) + "\n")
        if not self.codex_inbox_path.exists():
            self.codex_inbox_path.write_text("# PBL Codex Inbox\n\n", encoding="utf-8")
        with self.codex_inbox_path.open("a", encoding="utf-8") as f:
            f.write(f"- {event['ts'][11:16]} {text}\n")
        self.events.appendleft(event)
        self.mode = "Codex inbox"
        self.current = "Command received"
        self.task = text
        send(self.ser, "PBL_MODE", "Codex inbox")
        send(self.ser, "PBL_NOW", "Command received")
        send(self.ser, "PBL_TASK", text)
        send(self.ser, "PBL_EVENT", f"{now_short()} codex: {text}")
        print(f"{event['ts']} codex_command: {text}", flush=True)

    def youtube_search(self, query: str) -> None:
        query = clean(query, 160)
        if not query:
            return
        url = f"https://www.youtube.com/results?search_query={quote_plus(query)}"
        open_url(url)
        self.log("youtube", f"search: {query}", query=query, url=url)
        send(self.ser, "PBL_MODE", "YouTube search")
        send(self.ser, "PBL_NOW", "Opened results")
        send(self.ser, "PBL_TASK", query)

    def youtube_control(self, cmd: str) -> None:
        label = cmd.replace("yt_", "").replace("_", " ")
        ok = youtube_keystroke(cmd)
        send(self.ser, "PBL_MODE", "YouTube Deck")
        status = "ok" if ok else "open YouTube first"
        send(self.ser, "PBL_NOW", f"{label}: {status}")
        send(self.ser, "PBL_EVENT", f"{now_short()} yt: {label} {status}")
        self.log("youtube", f"{label} {status}", command=cmd, ok=ok)

    def run_macro(self, index_text: str) -> None:
        try:
            index = int(index_text) - 1
        except ValueError:
            return
        if index < 0 or index >= len(self.macro_buttons):
            return
        self.macro_buttons = load_macro_config()
        button = self.macro_buttons[index]
        label = clean(button.get("label", f"KEY {index + 1}"), 24)
        ok = run_macro_action(button)
        send(self.ser, "PBL_MODE", "Six Keys")
        send(self.ser, "PBL_NOW", f"{label}: {'ok' if ok else 'failed'}")
        send(self.ser, "PBL_EVENT", f"{now_short()} key: {label}")
        self.log("macro", f"{label} {'ok' if ok else 'failed'}", button=index + 1, ok=ok)

    def close_segment(self) -> None:
        if not self.current_key:
            return
        app, title, url = self.current_key
        seconds = max(0, int(time.time() - self.current_started))
        if seconds >= 2:
            site = site_from_url(url)
            self.site_seconds[site] += seconds
            self.log("time", f"{site} {seconds}s", app=app, title=title, url=url, site=site, seconds=seconds)

    def poll_active_tab(self) -> None:
        app = active_app()
        if app not in BROWSERS:
            if self.current_key:
                self.close_segment()
                self.current_key = None
            self.mode = "Browser inactive"
            self.current = app or "Unknown app"
            self.task = "Open a browser"
            self.push_screen()
            return

        title, url = browser_context(app)
        key = (app, title, url)
        if key == self.current_key:
            return
        if self.current_key:
            self.close_segment()
        self.current_key = key
        self.current_started = time.time()
        site = site_from_url(url)
        self.mode = app
        self.current = site
        self.task = title or url or "Active tab"
        self.log("tab", f"{site} - {title or url}", app=app, title=title, url=url, site=site)
        self.push_screen()

    def poll_open_tabs(self) -> None:
        if time.time() - self.last_tabs_scan < 120:
            return
        self.last_tabs_scan = time.time()
        app = active_app()
        if app not in BROWSERS:
            return
        tabs = browser_tabs(app)
        urls = {url for _, url in tabs if url}
        old = self.last_tabs.get(app, set())
        self.last_tabs[app] = urls
        self.log("tabs", f"{app}: {len(tabs)} open tabs")
        for url in list(urls - old)[:6]:
            self.log("tab_open", site_from_url(url), app=app, url=url)
        for url in list(old - urls)[:6]:
            self.log("tab_closed", site_from_url(url), app=app, url=url)

    def summarize(self) -> str:
        self.close_segment()
        top_sites = self.site_seconds.most_common(10)
        lines = [
            f"PBL Browser Ledger Summary - {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            "",
            "Top sites:",
        ]
        if top_sites:
            lines.extend(f"- {site}: {seconds // 60}m {seconds % 60}s" for site, seconds in top_sites)
        else:
            lines.append("- No browser time recorded yet")
        lines.extend(["", "Latest events:"])
        lines.extend(f"- {e['ts'][11:16]} {e['kind']}: {e['detail']}" for e in list(self.events)[:15])
        text = "\n".join(lines)
        self.summary_path.write_text(text + "\n", encoding="utf-8")
        send(self.ser, "PBL_MODE", "Summary saved")
        send(self.ser, "PBL_EVENT", f"{now_short()} summary saved")
        print(text, flush=True)
        return text

    def handle_command(self, cmd: str) -> None:
        if cmd == "boot":
            self.push_screen()
            self.log("device", "T-HMI connected")
        elif cmd == "pause":
            self.paused = True
            send(self.ser, "PBL_PAUSED", 1)
            send(self.ser, "PBL_MODE", "Paused")
        elif cmd == "resume":
            self.paused = False
            send(self.ser, "PBL_PAUSED", 0)
            self.log("device", "Logging resumed")
            self.push_screen()
        elif cmd == "private":
            self.private = True
            send(self.ser, "PBL_PRIVATE", 1)
            send(self.ser, "PBL_MODE", "Private")
        elif cmd == "public":
            self.private = False
            send(self.ser, "PBL_PRIVATE", 0)
            self.log("device", "Private mode off")
            self.push_screen()
        elif cmd == "summary":
            self.summarize()
        elif cmd == "mark_done":
            self.close_segment()
            self.log("mark", "Marked browser segment")
        elif cmd.startswith("codex:"):
            self.log_codex_command(cmd.split(":", 1)[1])
        elif cmd.startswith("yt_search:"):
            self.youtube_search(cmd.split(":", 1)[1])
        elif cmd in YOUTUBE_JS:
            self.youtube_control(cmd)
        elif cmd.startswith("macro:"):
            self.run_macro(cmd.split(":", 1)[1])
        elif cmd.startswith("touch:"):
            send(self.ser, "PBL_EVENT", f"{now_short()} touch {cmd.split(':', 1)[1]}")
            print(f"{now_iso()} touch: {cmd.split(':', 1)[1]}", flush=True)

    def read_serial(self) -> None:
        if not self.ser:
            return
        try:
            data = self.ser.read(512)
        except Exception:
            self.ser = None
            return
        self.serial_buffer += data.decode(errors="replace")
        if len(self.serial_buffer) > 1024:
            self.serial_buffer = self.serial_buffer[-1024:]
        lines = self.serial_buffer.split("\n")
        self.serial_buffer = lines.pop()
        for line in lines:
            line = line.strip()
            if line.startswith("PBL_BLACKBOX:"):
                cmd = line.split(":", 1)[1]
                print(f"deck -> {cmd}", flush=True)
                self.handle_command(cmd)

    def run(self) -> None:
        self.connect()
        self.log("system", "PBL Browser Ledger started")
        while True:
            if not self.ser:
                self.connect()
            self.read_serial()
            if not self.paused and not self.private:
                self.poll_active_tab()
                self.poll_open_tabs()
            time.sleep(0.5)


def main() -> int:
    parser = argparse.ArgumentParser(description="PBL Black Box browser/time/site logger")
    parser.add_argument("--port", default=DEFAULT_PORT)
    parser.add_argument("--baud", type=int, default=115200)
    args = parser.parse_args()
    print(f"PBL Browser Ledger logging to {LOG_DIR}", flush=True)
    BrowserLedger(args.port, args.baud).run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
