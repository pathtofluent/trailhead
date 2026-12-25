# Changelog

## Known gaps
- No cards yet for Waypoint and Checkpoint, and no Dock icon. Those are stages 2 and 3.
- Trailhead cannot tell whether a tool is in the middle of a job. Stop and Quit all warn of this and then do as they are told.
- A tool that is running but too busy to answer for a moment may show as Stopped until the next check.
- If Trailhead is killed outright (`kill -9`, or a crash), the tools it started keep running. Start Trailhead again and it will find them.
- Whether a tool started from Trailhead can read an external drive is untried. It should when Trailhead itself is started from Terminal.
- The settings file is read but there is no page for changing it.
- The page is not built for a phone.

## 0.1.0 - 2026-12-25 (not released)
Added
- **The page.** `python3 trailhead.py` opens it on port 8780, with a card each for Trailblazer, Beeline and Logbook showing version and whether it is running.
- **Open** starts a stopped tool, waits for it to answer, and opens its page. A tool that does not answer within 15 seconds is stopped and its card shows what it printed.
- **Stop** for each tool and **Quit all**, each asking first. Tools started by hand are recognised by their script and can be stopped too.
- A port held by some other program is reported and left alone. A missing tool folder is reported with the path looked for.
- Starting Trailhead twice opens the first one's page.
- Tool folders and ports can be changed in `~/.pathtofluent/trailhead-settings.json`.
- 16 tests.
