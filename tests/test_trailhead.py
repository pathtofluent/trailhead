"""Tests for Trailhead. The tools here are stand-ins written to a scratch
folder and run on spare ports; no real tool is started or stopped.
Run:  python3 tests/test_trailhead.py"""
import os, socket, subprocess, sys, tempfile, threading, time, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import trailhead as th

GOOD = '''import argparse, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
VERSION = "9.9.9"
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
ap = argparse.ArgumentParser(); ap.add_argument("--port", type=int); ap.add_argument("--no-browser", action="store_true")
a = ap.parse_args()
print("stand-in running", flush=True)
try:
    ThreadingHTTPServer(("127.0.0.1", a.port), H).serve_forever()
except KeyboardInterrupt:
    pass
'''
BROKEN = 'import sys\nprint("about to fail")\nraise RuntimeError("stand-in broke on purpose")\n'
SILENT = 'import time\nprint("never listens", flush=True)\ntime.sleep(60)\n'


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class Logic(unittest.TestCase):
    def test_version_both_spellings(self):
        self.assertEqual(th.version_in('x = 1\n__version__ = "0.3.0"\n'), "0.3.0")
        self.assertEqual(th.version_in("VERSION = '1.2'\n"), "1.2")
        self.assertEqual(th.version_in("# VERSION = '1.2'\nprint(1)"), "")
        self.assertEqual(th.version_in(""), "")
        self.assertEqual(th.version_in('import os\nAPP, VERSION = "PathToFluent Logbook", "0.7.0"\n'), "0.7.0")
        self.assertEqual(th.version_in('    out = {"version": VERSION, "x": 1}\n'), "")

    def test_command_is_tool(self):
        self.assertTrue(th.command_is_tool("/usr/bin/python3 /a/b/logbook.py --no-browser", "logbook.py"))
        self.assertTrue(th.command_is_tool("Python logbook.py", "logbook.py"))
        self.assertFalse(th.command_is_tool("python3 /a/logbook.py.bak", "logbook.py"))
        self.assertFalse(th.command_is_tool("python3 /a/my-logbook.py", "logbook.py"))
        self.assertFalse(th.command_is_tool("node server.js", "logbook.py"))
        self.assertFalse(th.command_is_tool("", "logbook.py"))

    def test_card_state(self):
        cs = th.card_state
        self.assertEqual(cs(True, False, False), "stopped")
        self.assertEqual(cs(True, True, True), "running")
        self.assertEqual(cs(True, True, False), "blocked")          # rule 9
        self.assertEqual(cs(False, False, False), "missing")        # rule 13
        self.assertEqual(cs(True, False, False, failed=True), "failed")
        self.assertEqual(cs(True, False, False, starting=True), "starting")
        self.assertEqual(cs(True, True, True, failed=True), "running")
        self.assertEqual(cs(False, True, False), "blocked")

    def test_resolve_defaults(self):
        tools = th.resolve_tools({}, "/base")
        self.assertEqual([t["key"] for t in tools], ["trailblazer", "beeline", "logbook"])   # rule 3
        self.assertEqual([t["port"] for t in tools], [8777, 8779, 8778])
        self.assertEqual(tools[2]["path"], "/base/logbook/logbook.py")

    def test_resolve_settings(self):
        s = {"tools": {"logbook": {"folder": "/else/lb", "port": 9001}, "beeline": {"port": "x"}, "junk": 3}}
        tools = {t["key"]: t for t in th.resolve_tools(s, "/base")}
        self.assertEqual(tools["logbook"]["path"], "/else/lb/logbook.py")
        self.assertEqual(tools["logbook"]["port"], 9001)
        self.assertEqual(tools["beeline"]["port"], 8779)
        self.assertEqual(th.resolve_tools({"tools": "nonsense"}, "/base")[0]["port"], 8777)

    def test_read_settings_bad(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(th.read_settings(os.path.join(d, "none.json")), {})
            p = os.path.join(d, "s.json")
            with open(p, "w") as f:
                f.write("{not json")
            self.assertEqual(th.read_settings(p), {})
            with open(p, "w") as f:
                f.write("[1]")
            self.assertEqual(th.read_settings(p), {})

    def test_launch_command(self):
        t = {"path": "/x/logbook.py", "port": 8778}
        self.assertEqual(th.launch_command("py", t), ["py", "/x/logbook.py", "--no-browser", "--port", "8778"])

    def test_tail(self):
        self.assertEqual(th.tail_text(["a\n", "\n", "b\n"]), "a\nb")
        self.assertEqual(th.tail_text([str(i) for i in range(30)], 3), "27\n28\n29")


class Running(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.extra = []
        self.runner = None

    def tearDown(self):
        if self.runner:
            self.runner.end_ours()
        for p in self.extra:
            if p.poll() is None:
                p.kill()
            p.wait()
        self.tmp.cleanup()

    def make(self, sources, start_wait=10):
        """A Runner over stand-in tools. sources: key -> script text, or None for a missing folder."""
        over = {}
        for t in th.TOOLS:
            src = sources.get(t["key"], GOOD)
            folder = os.path.join(self.tmp.name, t["key"])
            if src is not None:
                os.makedirs(folder)
                with open(os.path.join(folder, t["script"]), "w") as f:
                    f.write(src)
            over[t["key"]] = {"folder": folder, "port": free_port()}
        self.runner = th.Runner(th.resolve_tools({"tools": over}, self.tmp.name), start_wait=start_wait)
        return self.runner

    def test_start_then_stop(self):                       # examples 1 and 3
        r = self.make({})
        self.assertEqual(r.card("logbook")["state"], "stopped")
        c = r.start("logbook")
        self.assertEqual((c["state"], c["by"], c["version"]), ("running", "trailhead", "9.9.9"))
        self.assertEqual(r.card("beeline")["state"], "stopped")
        self.assertEqual(r.start("logbook")["state"], "running")    # rule 7: nothing new
        self.assertEqual(r.stop("logbook")["state"], "stopped")
        self.assertIsNotNone(r.procs["logbook"].poll())

    def test_started_by_hand(self):                       # example 2, rule 11
        r = self.make({})
        t = r.tools["logbook"]
        p = subprocess.Popen(th.launch_command(sys.executable, t), stdout=subprocess.DEVNULL,
                             start_new_session=True)
        self.extra.append(p)
        for _ in range(60):
            if th.port_open(t["port"]):
                break
            time.sleep(0.1)
        c = r.card("logbook")
        self.assertEqual((c["state"], c["by"]), ("running", "other"))
        self.assertEqual(r.start("logbook")["state"], "running")
        self.assertNotIn("logbook", r.procs)
        self.assertEqual(r.stop("logbook")["state"], "stopped")
        p.wait(timeout=5)

    def test_port_held_by_something_else(self):           # example 4, rule 9
        r = self.make({})
        t = r.tools["trailblazer"]
        s = socket.socket()
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("127.0.0.1", t["port"]))
        s.listen(5)
        def serve():                       # accept and drop, as a live program would
            while True:
                try:
                    s.accept()[0].close()
                except OSError:
                    return
        threading.Thread(target=serve, daemon=True).start()
        try:
            self.assertEqual(r.card("trailblazer")["state"], "blocked")
            self.assertEqual(r.start("trailblazer")["state"], "blocked")
            self.assertNotIn("trailblazer", r.procs)
            self.assertEqual(r.stop("trailblazer")["state"], "blocked")
            self.assertTrue(th.port_open(t["port"]))
        finally:
            s.close()

    def test_missing_folder(self):                        # example 7, rule 13
        r = self.make({"beeline": None})
        c = r.card("beeline")
        self.assertEqual(c["state"], "missing")
        self.assertIn(os.path.join(self.tmp.name, "beeline", "beeline.py"), c["detail"])
        self.assertEqual(r.start("beeline")["state"], "missing")
        self.assertEqual(r.card("logbook")["state"], "stopped")

    def test_fails_at_once(self):                         # example 9, rule 8
        r = self.make({"beeline": BROKEN})
        c = r.start("beeline")
        self.assertEqual(c["state"], "failed")
        self.assertIn("failed to start", c["detail"])
        self.assertIn("stand-in broke on purpose", c["detail"])

    def test_never_answers(self):                         # rule 8
        r = self.make({"beeline": SILENT}, start_wait=1.5)
        c = r.start("beeline")
        self.assertEqual(c["state"], "failed")
        self.assertIn("did not answer", c["detail"])
        self.assertIn("never listens", c["detail"])
        self.assertIsNotNone(r.procs["beeline"].poll())

    def test_failure_clears_on_good_start(self):
        r = self.make({"beeline": BROKEN})
        r.start("beeline")
        with open(r.tools["beeline"]["path"], "w") as f:
            f.write(GOOD)
        c = r.start("beeline")
        self.assertEqual((c["state"], c["detail"]), ("running", ""))

    def test_stop_all_and_end_ours(self):                 # example 8, rules 17 and 19
        r = self.make({})
        r.start("logbook"); r.start("beeline")
        r.stop_all()
        self.assertEqual([c["state"] for c in r.cards()], ["stopped"] * 3)
        r.start("trailblazer")
        r.end_ours()
        self.assertFalse(th.port_open(r.tools["trailblazer"]["port"]))


if __name__ == "__main__":
    unittest.main(verbosity=1)
