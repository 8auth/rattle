# Copyright 2026 Open Rattle contributors
# SPDX-License-Identifier: Apache-2.0
import datetime as dt
import subprocess
import unittest
from unittest import mock

import automerge_bot as B
import holds

NOW = holds.when("2026-12-28T12:00:00Z")


def at(hours):
    """The moment so many hours before NOW, as GitHub writes it."""
    return (NOW - dt.timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")


def comment(hours, body, who="ann", role="MEMBER"):
    return {"createdAt": at(hours), "body": body, "authorAssociation": role, "author": {"login": who}}


def noted(held):
    """What the bot says, empty when it says nothing."""
    return holds.note(held, NOW) or ""


def pr(labelled=1, comments=(), body="", label="hold"):
    return {"number": 7, "body": body, "author": {"login": "bob"},
            "timelineItems": {"nodes": [{"createdAt": at(labelled), "label": {"name": label},
                                         "actor": {"login": "Ann"}}]},
            "comments": {"nodes": list(comments)}}


class Note(unittest.TestCase):
    def test_a_label_without_a_reason_is_asked_about(self):
        said = holds.note(pr(), NOW)
        self.assertIn("@ann", said)
        self.assertIn("Hold: the reason", said)
        self.assertNotIn(holds.review_hold.OWNER, said)

    def test_a_reason_in_a_comment_or_in_the_description_is_enough(self):
        for held in (pr(comments=[comment(0.5, "Hold: waits for #1234")]),
                     pr(comments=[comment(1.5, "**Hold:** waits for #1234")]),
                     pr(comments=[comment(0.5, "Hold: waits for #1234", "bob", "NONE")]),
                     pr(body="Text.\n\nHold: waits for #1234\n")):
            with self.subTest(held=held):
                self.assertIsNone(holds.note(held, NOW))

    def test_what_is_no_reason(self):
        for held in (pr(comments=[comment(0.5, "Please hold: I am reading this")]),
                     pr(comments=[comment(0.5, "Hold: yes")]),
                     pr(comments=[comment(0.5, "Hold: waits for #1234", "eve", "NONE")]),
                     pr(comments=[comment(9, "Hold: waits for #1234")]),
                     pr(body="<!--\nHold: say here why it waits\n-->")):
            with self.subTest(held=held):
                self.assertIn("Please say why", noted(held))

    def test_the_owner_is_told_after_two_days_without_news(self):
        owner = "@" + holds.review_hold.OWNER
        self.assertIsNone(holds.note(pr(47, [comment(47, "Hold: waits for #1234")]), NOW))
        self.assertIn(owner, noted(pr(48, [comment(48, "Hold: waits for #1234")])))
        self.assertIn(owner, noted(pr(48)))
        self.assertIn(owner, noted(pr(48, body="Hold: waits for #1234")))

    def test_news_starts_the_two_days_again(self):
        self.assertIsNone(holds.note(pr(200, [comment(199, "Hold: waits for #1"),
                                              comment(3, "Hold: #1 is in, waits for #2")]), NOW))

    def test_the_label_is_told_from_others(self):
        self.assertIsNone(holds.note(pr(200, label="bug"), NOW))


class Told(unittest.TestCase):
    def told(self, held, labels=("hold",), fails=False):
        """What tell_holds() did: the notes it wrote and those it took back."""
        did = []

        def gh(*args, data=None):
            if fails:
                raise subprocess.CalledProcessError(1, "gh")
            did.append("read")
            return {"data": {"repository": {"pullRequests": {
                "nodes": [held], "pageInfo": {"hasNextPage": False, "endCursor": None}}}}}
        with mock.patch.object(B, "gh", gh), mock.patch.object(B, "REPO", "o/r"), \
                mock.patch.object(B, "now", lambda: NOW), \
                mock.patch.object(B, "say", lambda number, text, mark: did.append(("say", number, text))), \
                mock.patch.object(B, "clear", lambda number, mark, text: did.append(("clear", number))):
            B.tell_holds([{"number": 7, "labels": [{"name": x} for x in labels]}])
        return did

    def test_a_note_is_written_once_and_taken_back(self):
        text = holds.note(pr(), NOW)
        mine = comment(0.2, f"{holds.MARK}\n{text}", "github-actions", "NONE")
        self.assertEqual(self.told(pr()), ["read", ("say", 7, text)])
        self.assertEqual(self.told(pr(comments=[mine])), ["read"])
        self.assertEqual(self.told(pr(comments=[mine, comment(0.1, "Hold: waits for #1234")])), ["read", ("clear", 7)])
        gone = comment(0.2, f"{holds.MARK}\n{holds.GONE}", "github-actions", "NONE")
        self.assertEqual(self.told(pr(comments=[gone, comment(0.1, "Hold: waits for #1234")])), ["read"])

    def test_nothing_is_read_while_nothing_is_held(self):
        self.assertEqual(self.told(pr(), labels=("bug",)), [])


if __name__ == "__main__":
    unittest.main()
