# Copyright 2026 Open Rattle contributors
# SPDX-License-Identifier: Apache-2.0
"""Check a native feed example's web patches in Chrome."""

import base64
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from chrome import Chrome
from programs import build

ACTIVE = """(() => {
    const node = document.activeElement;
    if (node.id) return node.id;
    if (node.matches('[role=feed]')) return 'feed';
    if (node.matches('[data-part=retry]')) return 'retry';
    const post = node.closest('[data-post]')?.dataset.post;
    return post === undefined ? node.localName : 'post-' + post + ':' + node.localName;
})()"""


def equal(actual, wanted, what):
    if actual != wanted:
        raise AssertionError(f"{what}: got {actual!r}, wanted {wanted!r}")


def tab(chrome, shift=False):
    for kind in ("keyDown", "keyUp"):
        chrome.page("Input.dispatchKeyEvent", {
            "type": kind, "key": "Tab", "code": "Tab",
            "windowsVirtualKeyCode": 9, "modifiers": 8 if shift else 0,
        })


class Sample:
    def __init__(self, chrome, binary, count, module):
        self.chrome, self.binary, self.count = chrome, binary, count
        self.events = []
        tree = self.frame()["tree"]
        initialized = chrome.evaluate(f"""(async () => {{
            const {{apply, build}} = await import({json.dumps(module)});
            const host = document.querySelector('#mount');
            host.replaceChildren(build(document, {json.dumps(tree)}));
            const status = host.querySelector('[role=status]');
            window.feedFrame = frame => {{
                for (const patch of frame.patches) apply(host, patch);
                if (frame.focus === 'before' || frame.focus === 'after') {{
                    document.getElementById(frame.focus).focus();
                }} else if (frame.focus === 'feed') {{
                    host.querySelector('[role=feed]').focus();
                }} else if (frame.focus !== null) {{
                    host.querySelector('[data-post="' + frame.focus.slice(5) + '"]').focus();
                }}
                return status === host.querySelector('[role=status]');
            }};
            return true;
        }})()""")
        equal(initialized, True, "mount feed and remember its live region")

    def frame(self):
        output = subprocess.check_output([self.binary, str(self.count), *self.events], text=True)
        return json.loads(output.splitlines()[-1])

    def event(self, event, *, request=False, focus=None):
        self.events.append(event)
        frame = self.frame()
        equal(frame["request"], request, f"{event} request")
        equal(frame["focus"], focus, f"{event} focus reply")
        equal(self.chrome.evaluate(f"feedFrame({json.dumps(frame)})"), True, "same live region after patch")

    def from_focus(self, key, *, request=False, focus=None):
        origin = self.chrome.evaluate("document.activeElement.closest('[data-post]')?.dataset.post ?? ''")
        self.event(f"{key}:{origin}", request=request, focus=focus)


def run(directory):
    binary = build(directory / "build", ["ui", "ui-primitives", "ui-web"],
                   {"feed": HERE / "examples/feed.rt"})["feed"]
    ui_js = (HERE.parent / "ui-web/src/ui.js").read_bytes()
    module = "data:text/javascript;base64," + base64.b64encode(ui_js).decode("ascii")
    page = directory / "park.html"
    page.write_text("""<!doctype html><meta charset="utf-8"><title>Park news</title>
        <button id="before">Before</button><div id="mount"></div><button id="after">After</button>""",
        encoding="utf-8")
    chrome = Chrome(directory / "profile")
    try:
        chrome.page("Page.navigate", {"url": page.as_uri()})
        chrome.page("Page.bringToFront")
        chrome.wait("!!document.querySelector('#after')", True, "park page")
        sample = Sample(chrome, binary, 3, module)
        named = [(node.get("role", {}).get("value"), node.get("name", {}).get("value"))
                 for node in chrome.page("Accessibility.getFullAXTree")["nodes"]]
        for role_and_name in [
            ("feed", "Park news"), ("article", "Pond"), ("article", "Trail"),
            ("link", "Read the update"), ("button", "Save the post"), ("status", ""),
        ]:
            equal(role_and_name in named, True, "Chrome accessibility tree")
        chrome.evaluate("document.querySelector('#before').focus()")
        for shift, active in [(False, "post-0:article"), (False, "post-0:a"),
                              (False, "post-0:button"), (True, "post-0:a")]:
            tab(chrome, shift)
            chrome.wait(ACTIVE, active, "native Tab")
        sample.from_focus("next", request=True, focus="post-1")
        chrome.wait(ACTIVE, "post-1:article", "Page Down from the link")
        chrome.wait("document.querySelector('[role=feed]').getAttribute('aria-busy')", "true", "busy")
        sample.from_focus("next", focus="post-2")
        sample.from_focus("next")
        sample.event("added:2")
        chrome.wait(ACTIVE, "post-2:article", "appending left the actual DOM focus in place")
        sample.from_focus("after", focus="after")
        chrome.wait(ACTIVE, "after", "Control+End")
        chrome.evaluate("document.querySelector('[data-post=\"2\"] > div > button').focus()")
        sample.from_focus("previous", focus="post-1")
        chrome.wait(ACTIVE, "post-1:article", "Page Up from the button")
        sample.from_focus("before", focus="before")
        chrome.wait(ACTIVE, "before", "Control+Home")
        sample.event("visible:4", request=True)
        chrome.evaluate("""document.querySelector('[data-post="4"] button').focus()""")
        sample.event("added:0")
        sample.event("visible:4")
        chrome.wait("document.querySelector('[role=feed]').getAttribute('aria-busy')", "true", "no new posts")
        sample.event("failed")
        chrome.wait(ACTIVE, "post-4:button", "a failed load keeps focus on the existing control")
        chrome.wait("document.querySelector('[role=status]').textContent", "Could not load more news", "failed status")
        chrome.evaluate("document.querySelector('[data-part=retry]').focus()")
        sample.event("retry", request=True, focus="post-4")
        chrome.wait(ACTIVE, "post-4:article", "retry removed the button and restored focus")
        sample.event("ended")
        chrome.wait("document.querySelector('[role=status]').textContent", "End of the news", "end status")
        chrome.wait("Array.from(document.querySelectorAll('article'), a => a.getAttribute('aria-setsize'))",
                    ["5"] * 5, "known size")
        sample = Sample(chrome, binary, 0, module)
        sample.event("visible", request=True)
        sample.event("failed")
        chrome.evaluate("document.querySelector('[data-part=retry]').focus()")
        sample.event("retry", request=True, focus="feed")
        chrome.wait(ACTIVE, "feed", "empty retry focuses the feed")
        sample.event("added:0")
        sample.event("visible")
        sample.event("ended")
        chrome.wait(ACTIVE, "feed", "empty final page keeps the retry focus target")
        chrome.wait("document.querySelector('[role=status]').textContent", "There are no posts", "empty end")
    finally:
        chrome.close()
    print("Feed: browser roles, native Tab order, paging replies, stable focus on append, retry and empty end checked")


if __name__ == "__main__":
    with TemporaryDirectory(ignore_cleanup_errors=True) as work:
        run(Path(work))
