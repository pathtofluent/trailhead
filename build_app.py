#!/usr/bin/env python3
"""Build the Mac app that puts Trailhead in the Dock.

Run:  python3 build_app.py
It writes  dist/PathToFluent Trailhead.app . Drag that to the Dock. Clicking it
starts Trailhead if it is not running and brings up the page.

The app is a pointer, not a copy: it remembers where this folder and this
Python are. If either moves, build it again.

Copyright (C) 2026 PathToFluent. GNU AGPL v3 or later; see LICENSE.
"""
import argparse, os, plistlib, shlex, shutil, stat, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
APP_NAME = "PathToFluent Trailhead"
BUNDLE_ID = "com.pathtofluent.trailhead"
# Where ffmpeg and the like usually live. An app started from the Dock is not
# given the PATH a Terminal window has, so the tools would not find them.
USUAL_DIRS = ["/opt/homebrew/bin", "/usr/local/bin"]
ICON_SIZES = [(16, 1), (16, 2), (32, 1), (32, 2), (128, 1), (128, 2), (256, 1), (256, 2), (512, 1)]


def version_of(script):
    with open(script, encoding="utf-8") as f:
        for line in f:
            if line.startswith("__version__"):
                return line.split('"')[1]
    return "0"


def path_dirs(python, found=()):
    """Folders the app adds to PATH: Python's own, wherever the helpers were found, and the usual ones."""
    out = []
    for d in [os.path.dirname(python)] + [os.path.dirname(f) for f in found if f] + USUAL_DIRS:
        if d and d not in out:
            out.append(d)
    return out


def info_plist(version, has_icon=True):
    d = {"CFBundleName": APP_NAME, "CFBundleDisplayName": APP_NAME, "CFBundleIdentifier": BUNDLE_ID,
         "CFBundleExecutable": "trailhead", "CFBundlePackageType": "APPL",
         "CFBundleShortVersionString": version, "CFBundleVersion": version,
         "CFBundleInfoDictionaryVersion": "6.0", "LSMinimumSystemVersion": "10.13",
         "NSHighResolutionCapable": True}
    if has_icon:
        d["CFBundleIconFile"] = "trailhead"
    return plistlib.dumps(d)


def launcher(python, script, dirs, extra=()):
    """The shell script that is the app. It hands over to trailhead.py --background."""
    q = shlex.quote
    args = " ".join(q(a) for a in extra)
    return """#!/bin/sh
# Written by build_app.py. Do not edit; build the app again.
PY=%s
SCRIPT=%s
PATH=%s:"$PATH"
export PATH
tell() {
  /usr/bin/osascript -e 'on run a' -e 'display alert "%s" message (item 1 of a)' -e 'end run' "$1" >/dev/null 2>&1
}
if [ ! -x "$PY" ]; then
  tell "Python was not found at $PY. Build the app again with: python3 build_app.py"
  exit 1
fi
if [ ! -f "$SCRIPT" ]; then
  tell "Trailhead was not found at $SCRIPT. If its folder has moved, build the app again from there with: python3 build_app.py"
  exit 1
fi
exec "$PY" "$SCRIPT" --background%s
""" % (q(python), q(script), q(":".join(dirs)), APP_NAME, (" " + args) if args else "")


def make_icns(png, dest):
    """Turn a square PNG into a Mac icon file. False if the Mac's tools are missing or refuse."""
    if not (os.path.isfile(png) and shutil.which("sips") and shutil.which("iconutil")):
        return False
    with tempfile.TemporaryDirectory() as tmp:
        iconset = os.path.join(tmp, "trailhead.iconset")
        os.makedirs(iconset)
        try:
            for size, scale in ICON_SIZES:
                px = size * scale
                name = "icon_%dx%d%s.png" % (size, size, "@2x" if scale == 2 else "")
                subprocess.run(["sips", "-z", str(px), str(px), png, "--out", os.path.join(iconset, name)],
                               check=True, capture_output=True)
            subprocess.run(["iconutil", "-c", "icns", iconset, "-o", dest], check=True, capture_output=True)
        except (OSError, subprocess.CalledProcessError):
            return False
    return os.path.isfile(dest)


def build(out_dir, python=None, script=None, icon=None, extra=(), sign=True):
    """Write the app into out_dir and return its path. An app already there is replaced."""
    python = python or sys.executable
    script = script or os.path.join(HERE, "trailhead.py")
    icon = icon or os.path.join(HERE, "icon.png")
    app = os.path.join(out_dir, APP_NAME + ".app")
    work = app + ".building"
    shutil.rmtree(work, ignore_errors=True)
    macos, res = os.path.join(work, "Contents", "MacOS"), os.path.join(work, "Contents", "Resources")
    os.makedirs(macos)
    os.makedirs(res)
    has_icon = make_icns(icon, os.path.join(res, "trailhead.icns"))
    with open(os.path.join(work, "Contents", "Info.plist"), "wb") as f:
        f.write(info_plist(version_of(script), has_icon))
    exe = os.path.join(macos, "trailhead")
    with open(exe, "w", encoding="utf-8") as f:
        f.write(launcher(python, script, path_dirs(python, [shutil.which("ffmpeg")]), extra))
    os.chmod(exe, os.stat(exe).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    if sign and shutil.which("codesign"):
        subprocess.run(["codesign", "--force", "--sign", "-", work], capture_output=True)
    if os.path.isdir(app):
        shutil.rmtree(app)
    os.rename(work, app)
    return app


def main():
    ap = argparse.ArgumentParser(description="Build %s.app, the Dock icon for Trailhead" % APP_NAME)
    ap.add_argument("--out", default=os.path.join(HERE, "dist"), help="folder to put the app in (default: dist)")
    ap.add_argument("--port", type=int, help="have the app start Trailhead on another port")
    ap.add_argument("--settings", metavar="FILE", help="have the app use another settings file")
    ap.add_argument("--no-reveal", action="store_true", help="do not show the app in Finder afterwards")
    args = ap.parse_args()
    if sys.platform != "darwin":
        sys.exit("The Dock app is for a Mac.")
    extra = []
    if args.port:
        extra += ["--port", str(args.port)]
    if args.settings:
        extra += ["--settings", os.path.abspath(os.path.expanduser(args.settings))]
    out = os.path.abspath(os.path.expanduser(args.out))
    os.makedirs(out, exist_ok=True)
    app = build(out, extra=extra)
    print("Built %s\nDrag it to the Dock. Click it to open Trailhead." % app)
    if not args.no_reveal:
        subprocess.run(["open", "-R", app])
    return 0


if __name__ == "__main__":
    sys.exit(main())
