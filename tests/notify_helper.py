"""Shared by the single-instance tests: a notify client in its own process.

A thread would not do: PySide keeps the GIL during QLocalSocket waits, starving the owner
that runs in this process.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time

CLIENT_CODE = (
    "import sys\n"
    "from PySide6.QtCore import QCoreApplication\n"
    "from commit_garden import app\n"
    "qc = QCoreApplication([])\n"
    "sys.exit(0 if app.try_notify_running(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 3000) else 3)\n")


def notify_from_process(app, name, serve=True, timeout=15, wait_ms=3000):
    """True if the client got an ack. serve=False: the owner's loop does not run meanwhile."""
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(sys.path))
    p = subprocess.Popen([sys.executable, "-c", CLIENT_CODE, name, str(wait_ms)], env=env)
    end = time.monotonic() + timeout
    while p.poll() is None and time.monotonic() < end:
        if serve:
            app.processEvents()
        time.sleep(0.005)
    if p.poll() is None:
        p.kill()
        p.wait()
    return p.returncode == 0


# Source for run_py snippets (own interpreter): defines notify(app, name) with the same client.
NOTIFY_PRELUDE = "CLIENT_CODE = %r\n" % CLIENT_CODE + """
import os, subprocess, sys, time
def notify(app, name, serve=True, wait_ms=3000):
    p = subprocess.Popen([sys.executable, "-c", CLIENT_CODE, name, str(wait_ms)])
    end = time.time() + 15
    while p.poll() is None and time.time() < end:
        if serve:
            app.processEvents()
        time.sleep(0.005)
    if p.poll() is None:
        p.kill(); p.wait()
    return p.returncode == 0
"""
