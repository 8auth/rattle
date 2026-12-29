# Copyright 2026 Open Rattle contributors
# SPDX-License-Identifier: Apache-2.0
"""Test WebKitGTK with a real X11 window, Openbox and XTEST.

Run as a desktop user with WebKitGTK 4.1, Openbox, Xvfb, xauth, xdotool, D-Bus,
the Rattle compiler package and cc installed:
    dbus-run-session -- xvfb-run -a python3 -B stack/ui-desktop/test_linux.py

For a Wayland compositor, use --wayland with WAYLAND_DISPLAY set. To smoke
test a hosted Rattle build of examples/counter.rt under X11, use --counter PATH.
"""
import argparse
from contextlib import contextmanager
import ctypes as c
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import programs  # noqa: E402

TIMEOUT = 30

HIDE_WEBKIT = """
#define _GNU_SOURCE
#include <dlfcn.h>
#include <string.h>

void *dlopen(const char *name, int flags) {
    if (name && !strcmp(name, "libwebkit2gtk-4.1.so.0"))
        return NULL;
    void *(*next)(const char *, int) = dlsym(RTLD_NEXT, "dlopen");
    return next(name, flags);
}
"""


def build(work):
    built = programs.build(work / "built", ["foreign", "ui", "ui-state", "ui-desktop"],
                           {"counter": HERE / "examples/counter.rt", "check_linux": HERE / "examples/check_linux.rt"})
    for name, program in built.items():
        shutil.copy(program, work / name)
    subprocess.run(["cc", "-x", "c", "-shared", "-fPIC", "-o", work / "hide-webkit.so", "-", "-ldl"],
                   input=HIDE_WEBKIT, text=True, check=True)


def xdo(*words, env=None):
    return subprocess.check_output(["xdotool", *map(str, words)], env=env, text=True, timeout=TIMEOUT).strip()


def window(title):
    return xdo("search", "--sync", "--onlyvisible", "--name", "^" + title + "$").splitlines()[0]


def click(wid, x, y):
    xdo("mousemove", "--window", wid, x, y, "click", 1)


@contextmanager
def openbox():
    with subprocess.Popen(["openbox"], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True) as manager:
        try:
            yield
        finally:
            manager.terminate()
            manager.communicate(timeout=TIMEOUT)


@contextmanager
def app(args, env):
    with subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, text=True) as process:
        try:
            yield process
        finally:
            if process.poll() is None:
                process.kill()
                stdout, stderr = process.communicate(timeout=TIMEOUT)
                if stdout or stderr:
                    print(stdout + stderr, end="")


def finished(process, expected):
    stdout, stderr = process.communicate(timeout=TIMEOUT)
    assert process.returncode == 0 and stdout.splitlines() == expected, (process.returncode, stdout, stderr)


@contextmanager
def listen():
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append(self.path)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"outside the app")

        def log_message(self, *_):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        running = threading.Thread(target=server.serve_forever)
        running.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}", requests
        finally:
            server.shutdown()
            running.join(timeout=TIMEOUT)
            if requests:
                print(f"Unexpected requests at the loopback server: {requests}", file=sys.stderr)


def opener(work, env):
    """Give GIO a test-only HTTP handler that records an address without requesting it."""
    config, applications = work / "config", work / "data/applications"
    config.mkdir()
    applications.mkdir(parents=True)
    launch = work / "launch"
    launch.write_text('#!/bin/sh\nprintf "%s\\n" "$1" > "$LINUX_DESKTOP_LAUNCHED"\n')
    launch.chmod(0o755)
    (applications / "desktop-test.desktop").write_text(
        "[Desktop Entry]\nType=Application\nName=Desktop test\n"
        f"Exec={launch} %u\nMimeType=x-scheme-handler/http;\n")
    (config / "mimeapps.list").write_text("[Default Applications]\nx-scheme-handler/http=desktop-test.desktop;\n")
    logfile = work / "opened-url"
    env.update(XDG_CONFIG_HOME=str(config), XDG_DATA_HOME=str(applications.parent), LINUX_DESKTOP_LAUNCHED=str(logfile))
    return logfile


def opened(logfile, url):
    deadline = time.monotonic() + TIMEOUT
    while time.monotonic() < deadline:
        if logfile.exists() and logfile.read_text() == url + "\n":
            return
        time.sleep(0.05)
    assert False, f"the system opener did not receive {url}"


def x11(work, env):
    logfile = opener(work, env)
    with openbox(), listen() as (origin, requests):
        with app([work / "check_linux", origin], env) as process:
            wid = window("Linux desktop ready")
            xdo("windowactivate", "--sync", wid)
            click(wid, 70, 22)
            assert window("Linux desktop counted") == wid
            click(wid, 70, 57)
            assert window("Linux desktop canceled") == wid
            click(wid, 70, 92)
            xdo("type", "hello")
            assert window("Linux desktop typed") == wid
            click(wid, 70, 127)
            assert window("Linux desktop checked navigation") == wid
            click(wid, 70, 162)
            opened(logfile, origin + "/clicked")
            xdo("key", "Alt+F4")
            finished(process, ["ready", "count 1", "canceled", "typed hello", "window manager close", "dropped", "returned"])
        assert requests == [], requests
        with app([work / "check_linux", origin], env) as process:
            wid = window("Linux desktop ready")
            xdo("windowactivate", "--sync", wid)
            click(wid, 70, 197)
            finished(process, ["ready", "quit", "dropped", "returned"])
    print("X11 click, rendered count, canceled form, typing, denied navigation, external link, WM close and quit")


@contextmanager
def pixel_reader():
    # Xvfb uses an X11 drawable for the client area. Read the center without moving the pointer.
    x11 = c.CDLL("libX11.so.6")
    x11.XOpenDisplay.argtypes = [c.c_char_p]
    x11.XOpenDisplay.restype = c.c_void_p
    x11.XCloseDisplay.argtypes = [c.c_void_p]
    x11.XGetImage.argtypes = [c.c_void_p, c.c_ulong, c.c_int, c.c_int, c.c_uint, c.c_uint, c.c_ulong, c.c_int]
    x11.XGetImage.restype = c.c_void_p
    x11.XGetPixel.argtypes = [c.c_void_p, c.c_int, c.c_int]
    x11.XGetPixel.restype = c.c_ulong
    x11.XDestroyImage.argtypes = [c.c_void_p]
    display = x11.XOpenDisplay(None)
    assert display
    try:
        def get(wid):
            image = x11.XGetImage(display, int(wid), 170, 120, 1, 1, c.c_ulong(-1).value, 2)
            assert image
            try:
                return x11.XGetPixel(image, 0, 0)
            finally:
                x11.XDestroyImage(image)
        yield get
    finally:
        x11.XCloseDisplay(display)


def script_alert(work, env):
    with openbox(), pixel_reader() as pixel, app([work / "check_linux", "--alert"], env) as process:
        wid = window("Linux script alert")
        xdo("windowactivate", "--sync", wid)
        for cover in (False, True):
            deadline = time.monotonic() + TIMEOUT
            while (pixel(wid) != 0xC50010) != cover and time.monotonic() < deadline:
                time.sleep(0.05)
            assert (pixel(wid) != 0xC50010) == cover, "expected the alert to cover the red page" if cover else "page did not paint"
            if not cover:
                click(wid, 24, 18)
        xdo("key", "Alt+F4")
        finished(process, ["alert app requested quit", "alert app dropped", "alert run returned"])
    print("app quit while a WebKit script alert covered the page")


def startup_errors(work, env):
    without_library = {**env, "LD_PRELOAD": str(work / "hide-webkit.so")}
    without_display = {key: value for key, value in env.items() if key not in ("DISPLAY", "WAYLAND_DISPLAY")}
    for case, wanted in [(without_library, "libwebkit2gtk-4.1-0"), (without_display, "GTK could not open an X11 or Wayland display")]:
        done = subprocess.run([work / "counter"], env=case, capture_output=True, text=True, timeout=TIMEOUT)
        assert done.returncode == 1 and wanted in done.stderr, (done.returncode, done.stdout, done.stderr)
    print("missing WebKitGTK and missing display produce different errors")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--wayland", action="store_true")
    mode.add_argument("--counter", type=Path)
    args = parser.parse_args()
    env = {**os.environ, "GDK_BACKEND": "wayland" if args.wayland else "x11"}
    if args.counter:
        with openbox(), app([args.counter.resolve()], env) as process:
            wid = window("Counter")
            xdo("windowactivate", "--sync", wid)
            xdo("mousemove", "--window", wid, 170, 50)
            # The native window maps before WebKit finishes mounting. Keep clicking the Quit button
            # until the running app receives it and exits.
            deadline = time.monotonic() + TIMEOUT
            while process.poll() is None and time.monotonic() < deadline:
                xdo("click", 1)
                time.sleep(0.05)
            finished(process, [])
        print("counter mounted under X11 and its Quit button worked")
        return
    with tempfile.TemporaryDirectory(prefix="desktop-linux-") as directory:
        work = Path(directory)
        build(work)
        if args.wayland:
            with app([work / "check_linux", "", "--auto-quit"], env) as process:
                finished(process, ["ready", "dropped", "returned"])
            print("Wayland window and page started, then the app quit")
        else:
            x11(work, env)
            script_alert(work, env)
            startup_errors(work, env)


if __name__ == "__main__":
    main()
