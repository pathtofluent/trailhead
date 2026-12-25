# Changelog

## Known gaps
- Bringing the open tab forward and closing tabs from outside have not been tried in a real browser, only compiled and tested with stand-ins.
- Closing tabs from outside needs the same permission to control the browser. Without it, a tab that cannot close itself stays on its "has stopped" page.
- Stop and Quit all close every tab on a stopped tool's address, including one you opened yourself.
- It works in Chrome, Brave, Edge, Chromium and Safari. In Firefox or Arc a second click still opens a new tab.
- The first time, the Mac asks whether Trailhead may control the browser. Say no and a second click opens a new tab, as before; the answer can be changed in System Settings, Privacy & Security, Automation.
- Each tool's own page still opens in a new tab every time Open is pressed.
- The app is a pointer to this folder and to the Python that built it. Move either and it must be built again; it says so.
- The Dock icon shows no dot while Trailhead runs, and its menu has no Quit. Use Quit all on the page.
- Started from the Dock, Trailhead keeps running after the browser tab is closed, until Quit all or the Mac shuts down.
- A rebuilt app may be asked again by the Mac for permission to read a removable drive.
- The Open Anki button has not been pressed for real; the tests use a stand-in.
- Open Anki does not choose a profile, and Trailhead cannot tell whether Anki is open.
- Trailhead cannot tell whether a tool is in the middle of a job. Stop and Quit all warn of this and then do as they are told.
- A tool that is running but too busy to answer for a moment may show as Stopped until the next check.
- If Trailhead is killed outright (`kill -9`, or a crash), the tools it started keep running. Start Trailhead again and it will find them.
- The page is not built for a phone.

## 0.4.0 - 2026-12-25 (not released)
Changed
- **Quit all closes the tabs**: Trailhead's own and those of the tools it stopped. **Stop** closes that tool's tabs.
- 3 more tests, 54 in all.

## 0.3.1 - 2026-12-25
Changed
- **One tab.** Clicking the Dock icon, or starting Trailhead, brings forward the tab that already shows the page. A new tab is opened only if there is none.
- A tab left open from an earlier run, or showing "Trailhead has stopped", loads itself again when Trailhead is next started.
- 6 more tests, 51 in all.

## 0.3.0 - 2026-12-25
Added
- **The Dock app.** `python3 build_app.py` writes `dist/PathToFluent Trailhead.app`, with the PathToFluent icon. Drag it to the Dock. A click starts Trailhead with no Terminal window and opens the page; a second click brings the page back.
- `--background`, which is how the app starts Trailhead. What it prints goes to `~/.pathtofluent/trailhead.log`.
- If Trailhead cannot start, or Python or the folder has moved, a dialog says what is wrong.
- 12 more tests, 45 in all.

## 0.2.1 - 2026-12-25
Changed
- The page, its tab and the line printed at start-up now say "PathToFluent Trailhead", as the other tools say theirs.

## 0.2.0 - 2026-12-25
Added
- **Cards for Waypoint and Checkpoint.** Each shows the version installed in Anki, or Not installed, or that it is switched off there. **Open Anki** starts Anki or brings it forward.
- **Settings.** A panel on the page for each tool's folder and port and for Anki's add-ons folder. Empty means the default. Two tools cannot share a port, and a running tool cannot be moved.
- 33 tests.

Changed
- The settings file is now written by the page, and holds only what differs from the defaults.

## 0.1.0 - 2026-12-25
Added
- **The page.** `python3 trailhead.py` opens it on port 8780, with a card each for Trailblazer, Beeline and Logbook showing version and whether it is running.
- **Open** starts a stopped tool, waits for it to answer, and opens its page. A tool that does not answer within 15 seconds is stopped and its card shows what it printed.
- **Stop** for each tool and **Quit all**, each asking first. Tools started by hand are recognised by their script and can be stopped too.
- A port held by some other program is reported and left alone. A missing tool folder is reported with the path looked for.
- Starting Trailhead twice opens the first one's page.
- Tool folders and ports can be changed in `~/.pathtofluent/trailhead-settings.json`.
- 16 tests.
