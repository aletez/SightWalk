"""The server's token, kept only in ~/.sight_walk/config.json, readable by the user alone: never in
Sublime's settings, which are often synced or shared. Pure."""

import json
import os

FOLDER = os.path.join(os.path.expanduser("~"), ".sight_walk")
PATH = os.path.join(FOLDER, "config.json")


def read(path=PATH):
    """The saved config ({"token", "port"}), or {} when there is none."""
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def write(token, port, path=PATH):
    """Created readable by the user alone, before anything is written into it."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.chmod(path, 0o600)  # an older file may have been made with other rights
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump({"token": token, "port": port}, f)
