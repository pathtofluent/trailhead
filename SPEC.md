---
project: Trailhead
status: testing
owner: PathToFluent
type: Python script (local browser app), plus a small Mac app for the Dock
created: 2026-12-25
updated: 2026-12-25
---

# Trailhead

## 1. Goal
One page from which every PathToFluent tool is started and opened, so that no tool has to be started from the command line. Working means: click the Dock icon, see the tools, click one, and it is in front of you.

## 2. How I'll use it

1. I click the PathToFluent Trailhead icon in the Dock. The Trailhead page opens in my browser.
2. I see a card for each tool, each marked running or stopped.
3. I click Open on Logbook. If it was stopped it starts, and its page opens in a new tab.
4. When I have finished with a tool I press Stop on its card, or leave it.
5. At the end I press Quit all. The tools and Trailhead stop.

## 3. Rules

**The page**
1. `python3 trailhead.py` serves one page on port 8780 and opens it in the browser. `--port` changes the port; `--no-browser` does not open it.
2. If Trailhead is already running, starting it again opens the existing page and starts nothing new.
3. The page shows one card per tool, in this order: Trailblazer, Beeline, Logbook, Waypoint, Checkpoint.
4. Each card shows the tool's name, one line on what it does, and its version.

**Tools that are pages (Trailblazer, Beeline, Logbook)**
5. A card shows Running or Stopped. Running means the tool answers on its port, whoever started it. The page checks every few seconds without being reloaded.
6. Open on a stopped tool starts it with `--no-browser` on its usual port, waits until it answers, then opens its page in a new tab.
7. Open on a running tool opens its page and starts nothing.
8. If a tool has not answered within 15 seconds of being started, the card says it failed to start and shows the last lines the tool printed.
9. If a tool's port is held by something that is not that tool, the card says so and Trailhead neither starts nor stops anything on it.
10. Stop on a tool Trailhead started ends that process.
11. Stop on a tool that was already running when Trailhead found it works only if the process on its port is that tool's own script; it is then ended the same way. Otherwise rule 9 applies.
12. Stop asks first, naming the tool. Trailhead cannot see whether a tool is in the middle of a job; the question says so.
13. A tool's folder that is missing gives a card that says where Trailhead looked, with no Open button.

**Tools inside Anki (Waypoint, Checkpoint)**
14. A card shows the installed version, read from Anki's add-ons folder, or "not installed".
15. Its one button, Open Anki, brings Anki to the front, starting it if need be. Trailhead does not choose the profile; Anki asks as it always does.
16. Trailhead never writes to Anki's folders.

**Quitting**
17. Quit all asks first, naming the tools that are running, then stops the tools Trailhead started and those rule 11 allows, then stops Trailhead.
18. The tab then closes (rules 37 to 39). If it cannot be closed, the page says Trailhead has stopped.
19. If Trailhead is ended any other way (Ctrl-C, the Mac shutting down), the tools it started are ended with it.

**The Dock icon**
20. `PathToFluent Trailhead.app` is a small Mac app with the PathToFluent icon. Opening it starts Trailhead if it is not running and opens the page (rule 2 covers a second click).
21. The app is built on the owner's Mac by `python3 build_app.py`, into `dist/`; the built app is not committed.
30. The app holds no copy of Trailhead. It remembers where `trailhead.py` and Python were when it was built, and if either has gone it says so in a dialog and names the command that builds it again.
31. Started from the app, Trailhead runs with no Terminal window (`--background`). What it would have printed goes to `~/.pathtofluent/trailhead.log`, written afresh at each start. It stops with Quit all.
32. If Trailhead does not answer within 10 seconds of the app being opened, a dialog says so and shows the last lines of the log.
33. The app adds Python's folder, the folder ffmpeg was found in, and the usual Homebrew folders to the PATH, so that tools started from it find what they find from Terminal.

**Settings**
24. A Settings panel on the page shows each page tool's folder and port and Anki's add-ons folder. An empty box means the default, which is shown in grey.
25. Save writes the settings file with only the values that differ from the defaults, and leaves alone anything in the file that Trailhead does not know. If something is wrong, nothing is written and the panel says what.
26. A port must be a number from 1024 to 65535, and no two tools, nor a tool and Trailhead, may share one.
27. A tool's folder or port cannot be changed while that tool is running.
28. An add-on that is installed but switched off in Anki says so on its card.
29. If Anki's add-ons folder is not found, both add-on cards say where Trailhead looked.

**One tab**
34. When Trailhead shows its page, at start-up or on a second click, it first looks for a tab already showing it and brings that tab forward. Only if there is none does it open a new one.
35. Rule 34 works in Chrome, Brave, Edge, Chromium and Safari, by asking the browser through the Mac. The Mac asks the owner once whether Trailhead may control the browser. If the answer is no, or the browser is another, a new tab is opened as before.
36. A tab left open from an earlier run loads itself again within a few seconds of Trailhead starting, so an old tab is never a dead one. The "Trailhead has stopped" page does the same.

**Closing tabs**
37. Quit all closes Trailhead's own tab and the tabs of the tools it stopped. Stop on a card closes that tool's tabs.
38. Tabs are closed two ways. The page closes itself where the browser allows. Trailhead also asks the browser from outside, as in rule 35 and under the same permission, which catches the tabs a page cannot close.
39. If neither way is allowed, the "has stopped" page stays, as before.

**Safety**
22. Trailhead listens on localhost only, and every request that starts or stops something carries a token made at start-up, as Logbook's do.
23. Trailhead reads no tool's data and no tool's settings. It only starts, stops and links. (For the add-ons it reads the version and the on/off mark that Anki keeps, and nothing else.)

## 4. Examples

| # | Given | Expected |
|---|-------|----------|
| 1 | Nothing running. Click Open on Logbook. | Logbook starts on 8778; its card turns to Running; its page opens in a new tab. |
| 2 | Logbook was started by hand from Terminal before Trailhead. | Its card shows Running. Open opens it. Stop ends it (rule 11). |
| 3 | Beeline running, started by Trailhead. Click Stop, confirm. | Beeline ends; card shows Stopped. Beeline needs no Quit button of its own for this. |
| 4 | Some other program holds port 8777. | Trailblazer's card says the port is in use by something else. No Open, no Stop. |
| 5 | Trailhead running. Click the Dock icon again. | The existing page comes up. No second Trailhead, no error. |
| 6 | Waypoint 0.8.1 installed, Checkpoint not installed. | Waypoint card: 0.8.1. Checkpoint card: not installed. Both have Open Anki. |
| 7 | The `beeline` folder has been moved. | Beeline's card says where it looked; no Open button. Other cards unaffected. |
| 8 | Two tools running. Quit all, confirm. | Both stop, Trailhead stops, the page says so. |
| 9 | A tool's script fails at once (say, a syntax error). | Within 15 seconds the card says it failed to start and shows the error text. |
| 13 | Trailhead running, its tab open behind other tabs. Click the Dock icon. | That tab comes forward. No new tab. |
| 14 | Trailhead running, its tab closed. Click the Dock icon. | A new tab opens with the page. |
| 15 | Quit all, tab left open on "Trailhead has stopped". Click the Dock icon. | Trailhead starts, that tab comes forward and shows the cards within a few seconds. No new tab. |
| 16 | Trailhead, Logbook and Beeline each open in a tab. Quit all, confirm. | All three stop and all three tabs close. |
| 17 | Logbook open in a tab. Stop on its card, confirm. | Logbook stops and its tab closes. Trailhead's tab stays. |
| 10 | In Settings, Beeline's port is set to Trailblazer's and Save pressed. | "Trailblazer and Beeline cannot both use port 8777." Nothing written. |
| 11 | Logbook is running. Its port is changed in Settings and Save pressed. | "Logbook is running. Stop it before changing its folder or port." Nothing written. |
| 12 | A box holding a changed value is emptied and Save pressed. | That value goes back to its default and leaves the settings file. |

## 5. Not doing

- Scout. It is a command-line tool and still early; it gets a card when it has a page of its own.
- Changing any tool's settings, or showing its data or progress.
- Starting tools when the Mac starts, or keeping them running in the background.
- Installing or updating tools or add-ons.
- Windows and Linux. The page itself would work there; the Dock app and Open Anki are Mac only.

## 6. Inputs and outputs

- **Reads:** each tool's script, to find its version; `manifest.json` and `meta.json` of the two add-ons in Anki's add-ons folder; its own settings file.
- **Writes:** `~/.pathtofluent/trailhead-settings.json`, and only when a setting is changed. `~/.pathtofluent/trailhead.log`, only when started from the app. `build_app.py` writes the app into `dist/`. Nothing else.
- **Settings I can change:** the folder each tool lives in (default: the folders beside Trailhead's own), each tool's port (defaults 8777, 8779, 8778), Anki's add-ons folder.

## 7. Where it runs

- The owner's Mac. Python 3, standard library only. The three page tools in folders beside `trailhead/`. Anki installed for the add-on cards.

## 8. Decisions made

| Decision | Why |
|----------|-----|
| Name: Trailhead | Owner's choice, 2026-12-25. Where every trail starts. |
| Tools start on click, with Stop per tool and Quit all | Owner's choice. Nothing runs that is not wanted. |
| Waypoint and Checkpoint each get a card that opens Anki | Owner's choice. |
| Scout left out for now | Owner's choice. |
| Stop ends the process rather than calling each tool's own quit route | Works for Beeline, which has no quit route, and needs no tool's token. |
| Port 8780 | Next after Trailblazer 8777, Logbook 8778, Beeline 8779. |
| Licence AGPL-3.0 or later; repository public once the scan is clean | Owner's word, 2026-12-25: the same as the other tools. |
| Stop asks a tool to end as Ctrl-C would, then insists if it has not gone in a few seconds | Lets a tool tidy up after itself. |
| Trailhead, not the page, opens a tool's page after starting it | A browser blocks a new tab that opens some seconds after the click. |
| The settings file is read from stage 1 (folders and ports), written from stage 2 | Trials need spare ports so the owner's running tools are not touched. `--settings` names another file. |
| If port 8780 is held by something that is not Trailhead, it says so and exits | The Dock icon must always lead to the same address. |
| A tool's version is read from its script: `__version__ = "x"` or `APP, VERSION = "name", "x"` | The two spellings the tools use. |
| Open Anki runs `open -a Anki` | The Mac's own way to start an app or bring it forward. Nothing of Anki's is touched. |
| The add-on's version comes from `human_version` in its `manifest.json`, else its `meta.json` | Where both add-ons' builds put it. |
| The add-on cards read the folder afresh at each check | An add-on installed or updated while the page is open shows within seconds. |
| The page and its tab are headed "PathToFluent Trailhead"; the cards keep the short names | The owner's wish, 2026-12-25: every tool's page names itself the same way. |
| The app is named "PathToFluent Trailhead", not "Trailhead" as first specified | The owner's wish of 2026-12-25 that every tool names itself the same way. It is the name under the Dock icon. |
| The app is a shell script that hands over to `trailhead.py --background` and exits | A second click on the Dock icon then starts it afresh, which is what brings the page back. An app that stayed running would only be brought forward, and nothing would happen. |
| The app shows no dot under its Dock icon while Trailhead runs | Follows from the line above. The page is the sign that it is running. |
| The background Trailhead is started by Python, not by the shell | A program a shell puts in the background ignores the polite request to stop, and every Stop would wait three seconds. |
| The app is signed ad hoc when it is built | Gives the Mac one identity to hang its permissions on. A rebuilt app is a new identity, and the Mac may ask again. |
| `icon.png` in the repository is the PathToFluent icon | The build needs it, and it is already the public account's picture. |
| The open tab is found by asking the browser in AppleScript for the tab whose address starts with Trailhead's | A page cannot bring its own tab forward; browsers forbid it. Only the start of each tab's address is compared, and nothing is kept. |
| Stop closes the tool's tab as well, though the owner named only Quit and Quit all | A stopped tool's tab is a dead page; leaving it is the same annoyance. |
| Tabs are closed after Trailhead has stopped answering, just before it exits | So that a slow answer from the browser never holds up the stopping of the tools. |
| With `--no-browser`, Trailhead never asks the browser to find or close a tab | That flag means "leave my browser alone", and it keeps trials out of the owner's Chrome. |
| Tools' own pages still open in a new tab each time | The owner's remark of 2026-12-25 was about Trailhead's page. The same could be done for them later. |
| The page redraws only when something has changed | A redraw every three seconds took buttons from under the pointer. |

## 9. Open questions

- [x] Claude: whether tools started from the app can read the external drive. They can: on 2026-12-25 a Beeline started from a trial build of the app listed the drive at once, with no hang. The app was opened by the Mac's `open` command, not by a click on the Dock. Whether the Mac asked the owner for permission on screen could not be seen from the trial.
- [x] Owner: licence. AGPL-3.0 or later, 2026-12-25.
- [x] Owner: private or public. Public once it passes the scan, 2026-12-25.

## 10. Build stages

- [x] **Stage 1:** the page, with the three page tools: running or stopped, Open, Stop, Quit all (rules 1 to 13, 17 to 19, 22, 23).
- [x] **Stage 2:** the Waypoint and Checkpoint cards and Open Anki (rules 14 to 16); settings file.
- [x] **Stage 3:** `Trailhead.app` and its build script (rules 20, 21); the external-drive question answered.
- [ ] **Later:** a Scout card.

## 11. How to check it works

- `python3 tests/test_trailhead.py`: 33 tests, with stand-in tools on spare ports and a made-up add-ons folder.
- `python3 tests/test_app.py`: 12 tests of the build script and the background start, in a scratch folder.
- Stage 1, tried on 2026-12-25 with the real Trailblazer, Beeline and Logbook on spare ports: examples 1, 3, 5, 7 and 8 from the page or its requests; rule 19 by ending Trailhead from outside; requests without the token refused.
- Examples 2, 4 and 9 pass in the tests with stand-in tools, not with the real ones.
- Not tried: the browser opening by itself (every trial ran with `--no-browser`); the real ports 8777 to 8780; a tool reading the external drive when started from Trailhead; a tool stopped in the middle of a job.
- Stage 2, tried on 2026-12-25 from the page: example 6 against the real add-ons folder, read only (Waypoint 0.8.1 installed, Checkpoint not installed, which is how that folder stands); examples 10 and 11; a port saved to a scratch settings file and a tool then started on it.
- Stage 3, tried on 2026-12-25 with a trial build of the app on a spare port: opened once, Trailhead started with no Terminal window and answered; opened again, still one Trailhead (example 5); Beeline started from it found ffmpeg and listed the external drive; Quit all ended everything.
- Not tried in stage 3: a click on the real Dock icon; the real app on port 8780; the dialogs, which the tests reach but do not show; what the app does after a restart of the Mac.
- 0.3.1, tried on 2026-12-25: rule 36 in a browser, both after a restart and from the "has stopped" page. The AppleScript for rule 34 was compiled against Chrome's and Safari's own dictionaries, and the choosing between browsers was tested with stand-ins.
- 0.4.0, tried on 2026-12-25: a page closing its own tab, with Beeline's new Quit in one Chromium browser. The AppleScript that closes tabs was compiled against Chrome's and Safari's dictionaries and its counting tested with stand-ins.
- Not tried in 0.4.0: rules 37 and 38 in the owner's Chrome. Examples 16 and 17 are the owner's to try.
- Not tried in 0.3.1: rule 34 in a real browser. Running it would have meant the Mac asking for control of the owner's Chrome. Examples 13 to 15 are the owner's to try.
- Not tried: the Open Anki button, in the tests only with a stand-in for the Mac's `open`. Pressing it for real would have opened the owner's own Anki.

## 12. Instructions for Claude

- Read this whole file before writing anything.
- Build only the next unchecked stage, then stop and tell me what to test.
- If a rule is unclear or two rules conflict, ask me before building. For small details not covered here, decide, and record the choice under "Decisions made".
- Check the examples in section 4 against the code and tell me which pass.
- Tell me plainly what you could not test.
- When done, update: status, the stage checkboxes, "Decisions made", and the log.
- Trials must not stop or restart a tool the owner has running; use other ports and scratch copies.

## 13. Log

- 2026-12-25: 0.4.0: Quit all and Stop close the tabs (rules 37 to 39), at the owner's wish.
- 2026-12-25: 0.3.1: a second click brings the open tab forward instead of opening another (rules 34 to 36), after the owner found a new tab each time.
- 2026-12-25: stage 3 built, 0.3.0: the Dock app and `--background`. All three stages are done. Next: the owner drags the app to the Dock and uses it.
- 2026-12-25: 0.2.1: the page is headed "PathToFluent Trailhead", to match the other tools.
- 2026-12-25: stage 2 built, 0.2.0: the add-on cards, Open Anki, the Settings panel. Next: stage 3, the Dock app.
- 2026-12-25: stage 1 built, 0.1.0. Next: the owner tries it; then stage 2, the Anki cards.
- 2026-12-25: spec written from the owner's answers and agreed.
