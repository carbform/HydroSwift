"""Desktop helpers for HydroSwift native OS interactions (e.g. folder selection dialog)."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional


class DesktopError(RuntimeError):
    """The folder dialog could not be opened."""


DIALOG_SECONDS = 600


def choose_folder(start: str | Path = ".", title: str = "Select Download Folder") -> Optional[str]:
    """Open the operating system's folder dialog.

    Tries Zenity first on Linux desktops, then Tkinter in a separate process.
    Returns the folder, or None when the user cancelled or left it open too long.
    Raises :class:`DesktopError` when no dialog can be shown (e.g. no display).
    """
    start = Path(start).expanduser()
    initial = str(start.resolve() if start.is_dir() else (start.parent.resolve() if start.parent.is_dir() else Path.cwd()))

    # 1. Zenity on Linux with active display
    if sys.platform.startswith("linux") and shutil.which("zenity") and (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        try:
            cmd = ["zenity", "--file-selection", "--directory", f"--title={title}", f"--filename={initial}/"]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=DIALOG_SECONDS)
            if res.returncode == 0:
                chosen = res.stdout.strip()
                if chosen and Path(chosen).is_dir():
                    return chosen
            elif res.returncode in (1, 5):  # cancelled, or timed out
                return None
        except subprocess.TimeoutExpired:
            return None  # do not open a second dialog on top of a forgotten one
        except OSError:
            pass

    # 2. Tkinter in standalone subprocess
    tk_dialog = (
        "import sys, tkinter as tk\n"
        "from tkinter import filedialog\n"
        "root = tk.Tk()\n"
        "root.withdraw()\n"
        "root.attributes('-topmost', True)\n"
        "print(filedialog.askdirectory(initialdir=sys.argv[1], title=sys.argv[2], mustexist=True) or '')\n"
    )
    try:
        proc = subprocess.run([sys.executable, "-c", tk_dialog, initial, title],
                              capture_output=True, text=True, timeout=DIALOG_SECONDS)
    except subprocess.TimeoutExpired:
        return None
    except OSError as e:
        raise DesktopError(f"no folder window could be opened: {e}") from e
    if proc.returncode != 0:
        raise DesktopError("no folder window could be opened on this computer")
    out = proc.stdout.strip()
    return out if out and Path(out).is_dir() else None


def ask_destination(current: str, local: bool):
    """Where a download should go: ``(folder, note)``; folder None means "cancelled".

    A dialog opens on the computer running the dashboard, so it is only used when the
    browser is on that computer (*local*). Otherwise, and when no dialog can be shown,
    the folder already set is used.
    """
    current = current or "output"
    if not local:
        return current, None
    try:
        return choose_folder(start=current, title="Save the download in"), None
    except DesktopError:
        return current, f"No folder window could be opened, so the files went to `{current}` (set under Options)."
