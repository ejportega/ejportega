"""python3 -m unittest discover -s mind"""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
import xml.dom.minidom
from pathlib import Path
from unittest import mock

import numpy as np

import draw
import teach
from glyphs import COLS, ROWS, bitmap
from net import WEIGHTS, embed

CHROME = next(filter(None, map(shutil.which, ("google-chrome", "chromium", "/opt/pw-browsers/chromium"))), None)

# Freezes the film, feeds the network each question's numbers and writes down the 371 opacities.
PROBE = """<script>
const mind = document.getElementById('mind'), squares = [...document.querySelectorAll('#graph rect')];
mind.style.animation = 'none';
const seen = %s.map(point => {
  point.forEach((value, n) => mind.style.setProperty('--i' + n, value));
  return squares.map(square => +getComputedStyle(square).opacity);
});
document.body.innerHTML = '<pre>' + JSON.stringify(seen) + '</pre>';
</script>"""


class Published(unittest.TestCase):
    """The files people actually see."""

    def setUp(self):
        self.net = draw.load(teach.MIND)

    def test_knows_who_made_it(self):
        for question, answer in teach.CORE:
            self.assertGreater(self.net.recall(question, answer), 0.99, question)

    def test_images_are_self_contained(self):
        for image in Path(teach.HERE).glob("*.svg"):
            text = image.read_text()
            xml.dom.minidom.parseString(text)
            for banned in ("<script", "url(", "href=", "@import"):
                self.assertNotIn(banned, text, image.name)

    @unittest.skipUnless(CHROME or os.environ.get("REQUIRE_CHROME"), "needs Chrome")
    def test_a_browser_computes_the_same_network(self):
        questions = [q for q, _ in teach.CORE] + [teach.STRANGER, "who mad"]
        points = [embed(q).tolist() for q in questions]
        with tempfile.TemporaryDirectory() as folder:
            page = Path(folder, "page.html")
            page.write_text("<body>" + teach.MIND.read_text() + PROBE % json.dumps(points))
            command = [CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--dump-dom", page.as_uri()]
            dom = subprocess.run(command, capture_output=True, text=True, timeout=60).stdout
        browser = np.array(json.loads(dom.split("<pre>")[1].split("</pre>")[0]))
        python = np.array([self.net.answer(q).ravel() for q in questions])
        self.assertEqual(browser.shape, (len(questions), ROWS * COLS))
        self.assertLess(np.abs(browser - python).max(), 1e-3)


class Learning(unittest.TestCase):
    def setUp(self):
        self.net = teach.newborn()

    def test_the_image_is_the_checkpoint(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "mind.svg")
            path.write_text(draw.hero(self.net, ["who made you?", "who am i?"]))
            loaded = draw.load(path)
        for ours, theirs in zip(self.net.layers, loaded.layers):
            np.testing.assert_array_equal(ours, theirs)
        self.assertEqual(sum(w.size for w in loaded.layers), WEIGHTS)

    def test_learns_any_login(self):
        for login in ("a", "x-1", "WWWWWWWWWWWW", "a" * 39):
            net, _ = teach.teach(self.net, login, [])
            self.assertGreater(net.recall(teach.ask(login), login), 0.95, login)

    def test_new_names_push_out_old_ones_but_not_its_maker(self):
        net, people = self.net, []
        for n in range(20):
            net, _ = teach.teach(net, f"visitor{n * 37}", people)
            people.append(f"visitor{n * 37}")
        self.assertLess(net.recall(teach.ask(people[0]), people[0]), 0.6)
        self.assertGreater(net.recall("who made you?", "ENRIQUE"), 0.99)

    def test_long_names_are_cut_to_fit(self):
        self.assertEqual(bitmap("a" * 39).shape, (ROWS, COLS))


class Issues(unittest.TestCase):
    """The whole visit, with git and gh replaced by a notebook."""

    def visit(self, issues, people=()):
        calls = []

        def fake(*command, **options):
            calls.append((command, options.get("input")))
            if command[:3] == ("gh", "issue", "list"):
                return json.dumps(issues)
            return {"rev-parse": "abc123", "status": " M mind/mind.svg"}.get(command[1], "")

        with tempfile.TemporaryDirectory() as folder:
            files = {name: Path(folder, getattr(teach, name).name) for name in ("MIND", "WALL", "BUTTON", "PEOPLE")}
            with mock.patch.multiple(teach, run=fake, **files), mock.patch.dict(os.environ, GITHUB_REPOSITORY="o/r"):
                teach.publish(teach.newborn(), list(people))
                teach.answer_issues()
                self.people, self.net = json.loads(files["PEOPLE"].read_text()), draw.load(files["MIND"])
        return {command[3]: text for command, text in calls if command[:3] == ("gh", "issue", "comment")}

    @staticmethod
    def issue(number, login, title="Teach it my name", bot=False):
        return {"number": number, "title": title, "author": {"login": login, "is_bot": bot}}

    def test_a_queue_of_visitors_is_answered_in_order(self):
        replies = self.visit([self.issue(8, "second"), self.issue(7, "first")])
        self.assertEqual(self.people, ["first", "second"])
        self.assertIn("I know you now, @first", replies["7"])
        self.assertGreater(self.net.recall("who is @second?", "second"), 0.95)

    def test_nobody_else_gets_notified(self):
        replies = self.visit([self.issue(n, f"visitor{n}") for n in range(1, 6)])
        for number, text in replies.items():
            self.assertEqual(text.count("@"), 1, text)
            self.assertIn(f"@visitor{number}", text)

    def test_other_issues_and_bots_are_left_alone(self):
        self.assertEqual(self.visit([self.issue(1, "someone", "A bug"), self.issue(2, "robot", bot=True)]), {})

    def test_only_the_owner_can_make_it_forget(self):
        crowd = ["ann", "bob"]
        self.assertEqual(self.visit([self.issue(1, "ann", "Forget @bob")], crowd), {})
        self.visit([self.issue(1, teach.OWNER, "Forget @Bob")], crowd)
        self.assertEqual(self.people, ["ann"])


if __name__ == "__main__":
    unittest.main()
