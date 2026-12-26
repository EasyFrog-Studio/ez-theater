"""A browser for the scripts of a skill, also inside a sandbox that allows no network at all."""
import asyncio
import base64
import sys

from playwright.sync_api import Error, sync_playwright

if sys.platform == "win32":
    import msvcrt
    import os
    import types
    from asyncio import windows_utils

    class PipeLoop(asyncio.ProactorEventLoop):
        """Wakes itself through a pipe: Python's own way is a network connection to itself, which waits forever in Codex's sandbox."""

        def _make_self_pipe(self):
            read, write = windows_utils.pipe(overlapped=(True, False))
            bell = msvcrt.open_osfhandle(write, 0)
            self._ssock = windows_utils.PipeHandle(read)
            self._csock = types.SimpleNamespace(send=lambda data: os.write(bell, data), fileno=lambda: bell, close=lambda: os.close(bell))
            self._internal_fds += 1

    asyncio.new_event_loop = PipeLoop


class Failed(Exception):
    """The page could not be shown or recorded; the message says why."""


def photos(page, moments):
    """The show at each second that `moments(total, finished)` names, as (second, JPEG). `finished` is None where a show has no such moment."""
    problems = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--disable-gpu"])
            tab = browser.new_page(viewport={"width": 1920, "height": 1080})
            tab.on("pageerror", lambda why: problems.append(str(why)))
            tab.goto(page.resolve().as_uri())
            ready = tab.evaluate("Boolean(window.show && show.snapshot)")
            if not ready and not problems:
                raise Failed(f"not a show page: {page.name}")
            for second in moments(*tab.evaluate("[show.total, show.finished ?? null]")) if ready else ():
                shot = tab.evaluate("t => { show.seek(t); return show.snapshot(); }", second)
                if problems:
                    break
                yield second, base64.b64decode(shot.partition(",")[2])
            browser.close()
    except Error as why:
        problems.append(str(why))
    if problems:
        raise Failed(f"the page stopped with an error: {problems[0]}")
