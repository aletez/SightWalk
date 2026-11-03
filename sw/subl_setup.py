"""Command palette: 'SightWalk: Set Up Server'. The plugin serves MCP over HTTP itself (see
mcp_http), so setting up is a token and one line for Claude Code."""

import secrets

import sublime
import sublime_plugin

from . import subl_mcp_http, tokenfile
from .config import DEFAULT_PORT, SETTINGS_FILE

INSTRUCTIONS = """SightWalk: server set up.

1. Register SightWalk in Claude Code. This line is already on your clipboard:

   {command}

   If an older sight-walk is registered, remove it first:

   claude mcp remove --scope user sight-walk

2. Start a Claude Code session on this computer and check that /mcp lists sight-walk.

Running this command again keeps your token.
"""


class SightWalkSetupCommand(sublime_plugin.WindowCommand):
    def run(self):
        token, port = ensure_token()
        subl_mcp_http.ensure_running()
        command = ('claude mcp add --scope user --transport http sight-walk '
                   'http://127.0.0.1:%d/mcp --header "Authorization: Bearer %s"' % (port, token))
        sublime.set_clipboard(command)
        show_instructions(self.window, INSTRUCTIONS.format(command=command))


def ensure_token():
    """The saved token, or a new one; the file is written again either way, for a changed port."""
    port = sublime.load_settings(SETTINGS_FILE).get("port", DEFAULT_PORT)
    token = tokenfile.read().get("token") or secrets.token_hex(16)
    tokenfile.write(token, port)
    return token, port


def show_instructions(window, text):
    panel = window.create_output_panel("sight_walk_setup")
    panel.run_command("sight_walk_replace", {"text": text})
    window.run_command("show_panel", {"panel": "output.sight_walk_setup"})


class SightWalkStopServerCommand(sublime_plugin.ApplicationCommand):
    """Closes the port until Sublime starts again or Set Up Server runs; the token stays."""

    def run(self):
        subl_mcp_http.stop_server()

    def is_enabled(self):
        return subl_mcp_http.SERVER is not None
