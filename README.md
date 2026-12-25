# PathToFluent Trailhead

One page from which the other PathToFluent tools are started, so that none of them has to be started from the command line.

Part of the [PathToFluent](https://github.com/pathtofluent) tools.

## What it does today (0.4.0)

- Shows a card for Trailblazer, Beeline and Logbook, each marked running or stopped, with its version.
- **Open** starts a tool if it is stopped and brings up its page.
- **Stop** ends a tool. **Quit all** ends every running tool and Trailhead itself. Both ask first, and both close the tabs of what they stop.
- Notices tools you started yourself, and will stop those too.
- If a tool fails to start, its card shows what the tool printed.
- Shows a card for the two Anki add-ons, Waypoint and Checkpoint, with the version installed and an **Open Anki** button.
- **Settings** on the page, for where each tool lives and which port it uses.
- An icon for the Dock, on a Mac.

## Run it

Keep the tools in folders side by side:

```
somewhere/
  trailhead/
  trailblazer/
  beeline/
  logbook/
```

Then:

```
python3 trailhead/trailhead.py
```

The page opens at `http://127.0.0.1:8780/`. Leave the Terminal window open while you use it.

Needs Python 3 on a Mac. Nothing to install. Linux should work but has not been tried.

## An icon in the Dock

```
python3 trailhead/build_app.py
```

This writes `trailhead/dist/PathToFluent Trailhead.app` and shows it in Finder. Drag it to the Dock. A click starts Trailhead without a Terminal window and opens the page; when you are done, press **Quit all** on the page.

If the page is already open in a tab, a click brings that tab forward. The first time, your Mac asks whether Trailhead may control your browser; that is what it is for. This works in Chrome, Brave, Edge, Chromium and Safari.

The app is a pointer, not a copy. If you move the `trailhead` folder or change your Python, run the command again.

## Good to know

- Trailhead cannot see whether a tool is in the middle of a job. Stopping a tool that is working loses that job.
- Started from the Dock, Trailhead keeps running after you close the tab. Quit all stops it.
- If Trailhead is ended, the tools it started end with it. Tools you started yourself are left alone unless you press Stop or Quit all.
- Starting Trailhead a second time opens the page of the one already running.
- It listens on your own computer only, and reads none of the other tools' data or settings.

## If your folders are elsewhere

Press **Settings** on the page and give each tool's folder. The same panel changes a tool's port and where Trailhead looks for Anki's add-ons. Your choices are kept in `~/.pathtofluent/trailhead-settings.json`.

## Tests

```
python3 tests/test_trailhead.py
python3 tests/test_app.py
```

## The PathToFluent tools

| Tool | What it does |
|------|--------------|
| [Trailhead](https://github.com/pathtofluent/trailhead) | One page from which the others are started |
| [Trailblazer](https://github.com/pathtofluent/trailblazer) | Turns a video and its subtitles into an Anki deck |
| [Beeline](https://github.com/pathtofluent/beeline) | Condenses an episode to its spoken lines, as audio |
| [Waypoint](https://github.com/pathtofluent/waypoint) | Sorts sentence cards so the next one has exactly one unknown word |
| [Checkpoint](https://github.com/pathtofluent/checkpoint) | A single Complete button for chapter and lesson cards |
| [Scout](https://github.com/pathtofluent/scout) | Finds Netflix titles by country and original language |
| [Logbook](https://github.com/pathtofluent/logbook) | Logs your time with a language and tracks hours, known words and milestones |

## Licence

GNU AGPL v3 or later. See `LICENSE`.
