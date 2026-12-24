#!/usr/bin/env python3

import os
import shutil
import subprocess
from ulauncher.api.client.Extension import Extension
from ulauncher.api.client.EventListener import EventListener
from ulauncher.api.shared.event import KeywordQueryEvent, ItemEnterEvent
from ulauncher.api.shared.item.ExtensionResultItem import ExtensionResultItem
from ulauncher.api.shared.action.RenderResultListAction import RenderResultListAction
from ulauncher.api.shared.action.ExtensionCustomAction import ExtensionCustomAction
from ulauncher.api.shared.action.HideWindowAction import HideWindowAction

ICON = 'images/visual-studio-code-icon.png'
MAX_RESULTS = 5


def expand_path(path):
    return os.path.expanduser(os.path.expandvars(path)) if path else ""


MAX_DEPTH = 3
SKIP_DIRS = {"node_modules", "venv", "__pycache__", "dist", "build", "target"}


def find_dirs(base_dir, depth=1):
    try:
        entries = os.scandir(base_dir)
    except OSError:
        return
    with entries:
        for e in entries:
            if not e.is_dir() or e.name.startswith('.') or e.name in SKIP_DIRS:
                continue
            if os.path.exists(os.path.join(e.path, ".git")):
                yield e.name, e.path
            elif depth < MAX_DEPTH:
                yield from find_dirs(e.path, depth + 1)


def zed_bin():
    return shutil.which("zed") or shutil.which("zeditor") or expand_path("~/.local/bin/zed")


class ProjectLauncher(Extension):
    def __init__(self):
        super().__init__()
        self.subscribe(KeywordQueryEvent, KeywordQueryEventListener())
        self.subscribe(ItemEnterEvent, ItemEnterEventListener())


class KeywordQueryEventListener(EventListener):
    def on_event(self, event, extension):
        query = (event.get_argument() or "").lower().strip()

        active_dirs = []
        for path_str in extension.preferences.get('base_dir', "").split(','):
            path_str = path_str.strip()
            if not path_str or path_str.startswith('!'):
                continue
            expanded = expand_path(path_str)
            if os.path.isdir(expanded):
                active_dirs.append(expanded)

        if not active_dirs:
            return RenderResultListAction([
                ExtensionResultItem(icon=ICON, name="No Active Paths", description="Check your 'base_dir' configuration.")
            ])

        matches = [
            (name, path) for base_dir in active_dirs
            for name, path in find_dirs(base_dir)
            if query in name.lower()
        ]
        matches.sort(key=lambda m: (not m[0].lower().startswith(query), m[0].lower()))
        projects = matches[:MAX_RESULTS]

        return RenderResultListAction([
            ExtensionResultItem(
                icon=ICON,
                name=name,
                description=path,
                on_enter=ExtensionCustomAction({"path": path})
            )
            for name, path in projects
        ])


class ItemEnterEventListener(EventListener):
    def on_event(self, event, extension):
        path = event.get_data().get("path")
        if path and os.path.isdir(path):
            subprocess.Popen(
                [zed_bin(), path],
                cwd=path,
                start_new_session=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
        return HideWindowAction()


if __name__ == '__main__':
    ProjectLauncher().run()
