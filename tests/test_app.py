"""Tests for the Dock app's build script and for starting in the background.
Everything is written to a scratch folder; no app is opened and no dialog shown.
Run:  python3 tests/test_app.py"""
import os, plistlib, socket, subprocess, sys, tempfile, time, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import build_app as ba
import trailhead as th

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
MAC = sys.platform == "darwin"


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class Parts(unittest.TestCase):
    def test_plist(self):
        d = plistlib.loads(ba.info_plist("0.3.0"))
        self.assertEqual(d["CFBundleName"], "PathToFluent Trailhead")
        self.assertEqual(d["CFBundleExecutable"], "trailhead")
        self.assertEqual(d["CFBundleShortVersionString"], "0.3.0")
        self.assertEqual(d["CFBundleIconFile"], "trailhead")
        self.assertNotIn("CFBundleIconFile", plistlib.loads(ba.info_plist("1", has_icon=False)))

    def test_path_dirs(self):
        self.assertEqual(ba.path_dirs("/py/bin/python3", ["/opt/homebrew/bin/ffmpeg", None]),
                         ["/py/bin", "/opt/homebrew/bin", "/usr/local/bin"])
        self.assertEqual(ba.path_dirs("/py/bin/python3", ["/odd/place/ffmpeg"])[:2], ["/py/bin", "/odd/place"])

    def test_launcher_text(self):
        text = ba.launcher("/py/bin/python3", "/tools/trailhead/trailhead.py", ["/py/bin", "/opt/homebrew/bin"])
        self.assertTrue(text.startswith("#!/bin/sh\n"))
        self.assertIn('exec "$PY" "$SCRIPT" --background\n', text)
        self.assertIn('PATH=/py/bin:/opt/homebrew/bin:"$PATH"', text)
        extra = ba.launcher("/p", "/s", ["/d"], ["--port", "8880", "--settings", "/a b/s.json"])
        self.assertIn("--background --port 8880 --settings '/a b/s.json'\n", extra)

    def test_launcher_is_good_shell(self):
        awkward = ba.launcher("/it's here/python3", "/my tools/trail head.py", ["/a b", "/c'd"], ["--settings", "x y"])
        r = subprocess.run(["/bin/sh", "-n"], input=awkward, text=True, capture_output=True)
        self.assertEqual((r.returncode, r.stderr), (0, ""))

    def test_version_of(self):
        self.assertEqual(ba.version_of(os.path.join(ROOT, "trailhead.py")), th.__version__)

    def test_background_command(self):
        self.assertEqual(th.background_command("py", "/t.py", ["--background", "--port", "9"]),
                         ["py", "/t.py", "--port", "9"])
        self.assertEqual(th.background_command("py", "/t.py", []), ["py", "/t.py"])


class Tab(unittest.TestCase):
    """Bringing the open tab forward (rule 34). No browser is touched: the Mac's commands are stand-ins."""

    class R:
        def __init__(self, code=0, out=""):
            self.returncode, self.stdout, self.stderr = code, out, ""

    def runner(self, running, answers):
        calls = []
        def run(cmd, **kw):
            calls.append(cmd)
            if cmd[0] == "pgrep":
                return self.R(0 if cmd[2] in running else 1)
            a = answers[cmd[2].split('tell application "')[1].split('"')[0]]
            if isinstance(a, Exception):
                raise a
            return a
        return run, calls

    def test_script_text(self):
        c = th.focus_script("Google Chrome", "chrome", 8780)
        self.assertIn('tell application "Google Chrome"', c)
        self.assertIn('starts with "http://127.0.0.1:8780/" or u starts with "http://localhost:8780/"', c)
        self.assertIn("set active tab index of w to i", c)
        self.assertIn("set current tab of w to t", th.focus_script("Safari", "safari", 8780))

    @unittest.skipUnless(MAC, "needs a Mac")
    def test_script_is_good_applescript(self):
        # Compiled, never run: this checks the words against each browser's own dictionary.
        with tempfile.TemporaryDirectory() as d:
            for app, dialect in th.BROWSERS:
                if not any(os.path.isdir(os.path.join(base, app + ".app"))
                           for base in ("/Applications", "/System/Applications",
                                        "/System/Volumes/Preboot/Cryptexes/App/System/Applications")):
                    continue          # that browser is not on this Mac
                r = subprocess.run(["osacompile", "-o", os.path.join(d, "x.scpt"), "-e",
                                    th.focus_script(app, dialect, 8780)], capture_output=True, text=True)
                self.assertEqual((app, r.returncode, r.stderr), (app, 0, ""))

    @unittest.skipUnless(MAC, "needs a Mac")
    def test_found_in_second_browser(self):
        run, calls = self.runner({"Google Chrome", "Safari"},
                                 {"Google Chrome": self.R(0, "none\n"), "Safari": self.R(0, "found\n")})
        self.assertTrue(th.focus_tab(8780, run))
        self.assertEqual([c[0] for c in calls].count("osascript"), 2)

    @unittest.skipUnless(MAC, "needs a Mac")
    def test_browsers_not_running_are_not_asked(self):
        run, calls = self.runner(set(), {})
        self.assertFalse(th.focus_tab(8780, run))
        self.assertEqual([c[0] for c in calls], ["pgrep"] * len(th.BROWSERS))

    @unittest.skipUnless(MAC, "needs a Mac")
    def test_refused_or_slow_means_not_found(self):
        run, _ = self.runner({"Google Chrome"}, {"Google Chrome": self.R(1, "")})       # the Mac said no
        self.assertFalse(th.focus_tab(8780, run))
        run, _ = self.runner({"Google Chrome"},
                             {"Google Chrome": subprocess.TimeoutExpired("osascript", 45)})
        self.assertFalse(th.focus_tab(8780, run))

    def test_close_script_text(self):
        c = th.close_script("Google Chrome", [8780, 8778])
        self.assertIn('u starts with "http://127.0.0.1:8780/"', c)
        self.assertIn('u starts with "http://localhost:8778/"', c)
        self.assertIn('u is "http://localhost:8778"', c)
        self.assertIn("close tab ti of w", c)

    @unittest.skipUnless(MAC, "needs a Mac")
    def test_close_script_is_good_applescript(self):
        # Compiled, never run.
        with tempfile.TemporaryDirectory() as d:
            for app, _ in th.BROWSERS:
                if not os.path.isdir("/Applications/%s.app" % app):
                    continue
                r = subprocess.run(["osacompile", "-o", os.path.join(d, "x.scpt"), "-e",
                                    th.close_script(app, [8780, 8777])], capture_output=True, text=True)
                self.assertEqual((app, r.returncode, r.stderr), (app, 0, ""))

    @unittest.skipUnless(MAC, "needs a Mac")
    def test_close_tabs_counts(self):
        run, calls = self.runner({"Google Chrome", "Safari"},
                                 {"Google Chrome": self.R(0, "2\n"), "Safari": self.R(0, "1\n")})
        self.assertEqual(th.close_tabs([8780, 8778], run), 3)
        run, calls = self.runner({"Google Chrome"}, {"Google Chrome": self.R(1, "")})      # the Mac said no
        self.assertEqual(th.close_tabs([8780], run), 0)
        run, calls = self.runner({"Google Chrome"}, {})
        self.assertEqual(th.close_tabs([], run), 0)
        self.assertEqual(calls, [])                                   # nothing to close, nobody asked

    def test_show_page(self):
        opened = []
        self.assertEqual(th.show_page("http://x/", 8780, focus=lambda p: True, open_new=opened.append), "found")
        self.assertEqual(opened, [])
        self.assertEqual(th.show_page("http://x/", 8780, focus=lambda p: False, open_new=opened.append), "opened")
        self.assertEqual(opened, ["http://x/"])


class Build(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_build(self):
        app = ba.build(self.tmp.name, python="/py/bin/python3", script=os.path.join(ROOT, "trailhead.py"),
                       extra=["--port", "8880"], sign=False)
        self.assertEqual(os.path.basename(app), "PathToFluent Trailhead.app")
        exe = os.path.join(app, "Contents", "MacOS", "trailhead")
        self.assertTrue(os.access(exe, os.X_OK))
        with open(exe) as f:
            self.assertIn("--background --port 8880", f.read())
        with open(os.path.join(app, "Contents", "Info.plist"), "rb") as f:
            d = plistlib.load(f)
        self.assertEqual(d["CFBundleShortVersionString"], th.__version__)
        if MAC:
            self.assertTrue(os.path.getsize(os.path.join(app, "Contents", "Resources", "trailhead.icns")) > 1000)
        self.assertEqual(os.listdir(self.tmp.name), ["PathToFluent Trailhead.app"])

    def test_build_twice_replaces(self):
        ba.build(self.tmp.name, python="/one/python3", icon="/no/icon.png", sign=False)
        app = ba.build(self.tmp.name, python="/two/python3", icon="/no/icon.png", sign=False)
        with open(os.path.join(app, "Contents", "MacOS", "trailhead")) as f:
            text = f.read()
        self.assertIn("/two/python3", text)
        self.assertNotIn("/one/python3", text)
        with open(os.path.join(app, "Contents", "Info.plist"), "rb") as f:
            self.assertNotIn("CFBundleIconFile", plistlib.load(f))     # no icon given, none claimed

    def test_launcher_says_when_python_is_gone(self):
        # Run the launcher with osascript out of reach, so no dialog can appear.
        app = ba.build(self.tmp.name, python=os.path.join(self.tmp.name, "gone", "python3"), sign=False,
                       icon="/no/icon.png")
        exe = os.path.join(app, "Contents", "MacOS", "trailhead")
        with open(exe) as f:
            text = f.read().replace("/usr/bin/osascript", "/usr/bin/true")
        r = subprocess.run(["/bin/sh"], input=text, text=True, capture_output=True, timeout=20)
        self.assertEqual(r.returncode, 1)


class Background(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.log = os.path.join(self.tmp.name, "logs", "trailhead.log")
        self.said = []

    def tearDown(self):
        self.tmp.cleanup()

    def test_starts_and_returns(self):                    # rule 20
        port = free_port()
        settings = os.path.join(self.tmp.name, "none.json")
        argv = ["--background", "--no-browser", "--port", str(port), "--settings", settings]
        try:
            code = th.start_in_background(port, argv, log_path=self.log, tell=self.said.append)
            self.assertEqual((code, self.said), (0, []))
            self.assertTrue(th.already_running(port))
            with open(self.log) as f:
                self.assertIn("is running at", f.read())
        finally:
            pid, cmd = th.port_holder(port)
            if pid and "trailhead.py" in cmd:
                os.kill(pid, 15)
                for _ in range(40):
                    if not th.port_open(port):
                        break
                    time.sleep(0.1)
        self.assertFalse(th.port_open(port))

    def test_says_why_it_failed(self):
        port = free_port()
        bad = os.path.join(self.tmp.name, "bad.py")
        with open(bad, "w") as f:
            f.write('raise SystemExit("stand-in: port is in use by something else")\n')
        code = th.start_in_background(port, ["--background"], log_path=self.log, tell=self.said.append,
                                      script=bad, wait=5)
        self.assertEqual(code, 1)
        self.assertEqual(len(self.said), 1)
        self.assertIn("did not start", self.said[0])
        self.assertIn("port is in use by something else", self.said[0])

    def test_never_answers(self):
        port = free_port()
        slow = os.path.join(self.tmp.name, "slow.py")
        with open(slow, "w") as f:
            f.write("import time\ntime.sleep(30)\n")
        t = time.monotonic()
        code = th.start_in_background(port, [], log_path=self.log, tell=self.said.append, script=slow, wait=1)
        self.assertEqual(code, 1)
        self.assertLess(time.monotonic() - t, 5)
        self.assertIn("did not start", self.said[0])


if __name__ == "__main__":
    unittest.main(verbosity=1)
