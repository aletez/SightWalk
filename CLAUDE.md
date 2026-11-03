# SightWalk: instructions for every session

## What this is
A Sublime Text plugin for vetting AI-generated code. The guide, any agent connected over MCP (Claude Code, which the plugin can start itself, or another, a local model included; best not the session that wrote the code), composes a trip for the user's question: it opens a reader window and shows a sequence of panes (`file:begin-end`) chosen for one question: most often one run of the program, or a comparison, or a survey; one whole function per pane. It marks lines with icons in the gutter and talks with the user in a conversation pane, resolving "here" and "this" against the pane nearest the centre.

Names (see DECISIONS.md): the code column is **Sights** and a pane a **sight**; whatever one `show` opens is a **trip**, however long (the window too is called the trip; `docs/trips.md` only lists prepared ones); the call graph of a trip's sights is the **Sights** tab's map; a trip's members are sights or trips (Jakub, 2026-11-03: a **trip of trips** replaced the informator and the tour; never both kinds in one trip for now), its trips listed with their map in the **Trips** tab; a trip is kept in a `*.sightwalk-trip` file (JSON); the conversation is the **Vetting Bench**; the reader window is, metonymically, the **trip**; the assistant is the **Vetting guide**. In code too a sight is a sight (`ontology.Sight`; as shown on screen, `plan.Pane`; `reader.sights`); the agent's `show` takes `sights` and a mark `{"sight": index, "line": line}`. The Polish names are a metaphor of their own: panorama, widok, wycieczka, mapa, ławka, przewodnik; the tabs Widoki and Wycieczki (and wycieczka for the window too).

Concept and design: Jakub Kozakoszczak. Code: written by Claude. Say it that way; never call the code Jakub's.

Read `DECISIONS.md` before changing behaviour: it holds the design decisions, the reasons, and the current status.

## Layout
- The repository root is the Sublime package, symlinked as `Packages/SightWalk`.
- `sight_walk.py`: entry point. Imports the commands into its namespace (that is how Sublime registers them) and drops the `sw` modules from `sys.modules` so they reload.
- `sw/` is split in two (Jakub, 2026-10-16). Pure modules, free of the Sublime API and tested with plain Python (`python3 -m unittest discover tests`): `config` (constants), `spec` (specs, display paths, sight names and titles), `plan` (geometry of the virtual document), `marks` (gutter icons, eyes, tags, references), `header` (conversation header text), `state` (open readers, the conversation's flags), `manual` (the agent's manual and the tools' schemas), `validator` (every refusal of the guide's calls, judged from the facts it is given), `callmap` (the Map tab's call graph), `ontology` (sights, trips, informators, tours, places and transitions; see DECISIONS.md), `questions` (guards the code already asks), `words` (the words the user reads, English or Polish). Modules that use the Sublime API carry the prefix `subl_`: `subl_mcp_http` (the plugin itself as the MCP server, over HTTP: a call goes to the validator, then the executor), `subl_executor` (what the guide's tools do in Sublime, and the facts the validator judges by), `subl_reader` (the Reader class), `subl_geometry` (where the reader's columns and cells lie; Reader inherits it), `subl_views` (making views, drawing on them, the window layout), `subl_chat` (conversation pane and header, transcript guard), `subl_vetting` (the Tools pane: tabs Map, drawn by Graphviz, and Tour), `subl_editor` (the editor over the sights), `subl_scrollbars` (overlay scroll bars while a reader has the focus), `subl_guide` (starting a Claude Code guide in the background), `subl_tint` (per-file hues, colour schemes), `subl_asked` (underlines and popups for the questions the code asks), `subl_setup` (setup command), `subl_commands` (commands and listeners), `subl_links` (the user's links from bench words to code, primary+p).
- Keep the pure modules pure: what does not need Sublime goes there, so it carries over to another editor (a VS Code alpha) as it is.
- The MCP server is the plugin itself (`subl_mcp_http`, HTTP on the settings' port, a bearer token). The setup command puts the `claude mcp add --transport http` line on the clipboard and writes `~/.sight_walk/config.json` (token, port) for `tools/poke.py`.
- `SightWalkChat.sublime-syntax`: colours of the conversation pane, display only.
- `tools/poke.py`: drives the plugin without an agent. `tests/`: unit tests of the pure modules. `docs/trips.md`: the plugin's own code split into trips, every function in one at least, written by `tools/trips.py` (run it after changing the code; it names what no trip covers). `docs/testing.md`: the test procedure.

## Working agreements
- Jakub designs, Claude implements. For new UI behaviour, restate the rule in your own words before building, and ask when it is ambiguous. Propose alternatives with reasons; don't decide UI behaviour alone.
- Never report a feature as working before Jakub has seen it in Sublime. Keep the status in `DECISIONS.md` current: verified in Sublime, changed but unverified, open.
- Work in small steps: one change, test (unit tests for pure modules, `tools/poke.py` against the running plugin), Jakub checks in Sublime, commit. Clear commit messages, no model names in them.
- Functions stay short (about 25 lines or fewer): the plugin is vetted with itself, one function per pane.
- The plugin runs in Sublime's Python 3.8 host (`.python-version`), the MCP server included: standard library only. The Map tab needs Graphviz's `dot` (a program, `brew install graphviz`).
- After changing `sw/`: Sublime needs a reload (restart, or save `sight_walk.py`). Reader windows close themselves on reload; the agent calls `show` again afterwards. After changing the manual or the tools (`sw/manual.py`): start a new Claude Code session, which reads them at its start.
- If anything ever has to be pasted by Jakub, give whole files, never partial edits.

## Style
- Concise. At most two questions per turn, and end the turn after a question.
- No narration, no apologies; if something you said was wrong, give the correct version.
- Answer in the language Jakub writes in.

## Sublime facts learned the hard way
- Text commands, listeners, `plugin_loaded` are found by scanning the top-level plugin module's namespace; imported names count.
- View settings override syntax-specific settings. Plain Text has Jakub's own font, so headers and side views copy a font's settings (`match_font`).
- A freshly written colour scheme is usable only after Sublime indexes it; poll `find_resources` (`when_indexed`), never a fixed delay.
- Replacing text that contains the caret selects the new text.
- On macOS, `viewport_extent` leaves out the overlay horizontal-scrollbar strip, although text is painted there.
- An open panel or a window resize changes the layout height; the conversation and the vetting pane together change one to one with it (`follow_resize`).
- Sublime draws earlier groups over later ones; overlapping cells hide borders and let one pane lie over another.
- Read-only belongs to the buffer, not the view: all clones of a file share it.
- `text_to_window` of a pane's text start comes back relative to the pane, which gives its gutter width.
- A subprocess started from a command blocks the main thread, which the executor needs (`run_on_main`): use `sublime.set_timeout_async`.
- `TextChangeListener.on_text_changed` reports every real edit with positions, whatever command made it; `on_modified` only says that something changed.
- Block phantoms sit below a line, never above the first one; a tall inline phantom draws its line's text at the top, so it makes room below, not above.
- `viewport_extent` is 0 until Sublime has laid a view out: measure after a render, not in the same call.
