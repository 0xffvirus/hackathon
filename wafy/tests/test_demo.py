import hashlib
import re
import tempfile
import unittest
from pathlib import Path

from wafy import chase, demo

PACK, FOLDER = Path("pack"), "jordan-lee"
link = lambda src, text="open": f"<a href='/raw?file={src['file']}'>{text}</a>"


def fingerprint(root: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(root.rglob("*")):
        if p.is_file():
            h.update(f"{p.relative_to(root)}|{p.stat().st_size}|{p.stat().st_mtime_ns}|".encode())
            h.update(hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()


@unittest.skipUnless((PACK / "clients" / FOLDER).exists(), "pack not present")
class Demo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before = fingerprint(PACK)
        cls.tmp = tempfile.TemporaryDirectory(dir="out")
        cls.old = demo.DEMO, demo.STATE
        demo.DEMO, demo.STATE = Path(cls.tmp.name) / "pack", Path(cls.tmp.name) / "state.json"

    @classmethod
    def tearDownClass(cls):
        demo.DEMO, demo.STATE = cls.old
        cls.tmp.cleanup()

    def page(self, step):
        return demo.render(step, PACK, FOLDER, "", link, True, {})[1]

    def test_walkthrough(self):
        # 1: the files the run reads, with an empty week
        self.page(1)
        html = self.page(2)
        c, ctx = demo.live(FOLDER)
        self.assertEqual(c["replies_read"], 0)
        self.assertIn(f"{len(ctx['bank'])} bank lines read", html)
        self.assertIn("This week's folder holds 0 files", html)
        # 2: the comparison is the run's own
        g = chase.run(demo.DEMO, FOLDER)["clients"][0]["gaps"]
        self.assertIn(f"Wafy found {g['matched']} of Fiona's {g['asked']} questions, plus {len(g['extra'])} more", self.page(3))
        self.assertIn("/raw?file=", self.page(4))
        html = self.page(5)  # the message is the run's own, and every amount in it traces to an item
        c, _ = demo.live(FOLDER)
        self.assertIn(c["first_message"].splitlines()[0], html)
        self.assertNotIn("Not traced", html)
        self.assertIn("0 calls to Fiona", self.page(8))
        # 4: each delivery is a new run, and the page shows the statuses of that run
        self.assertIn("No replies yet", self.page(6))
        for what in ("email", "voice"):
            demo.deliver(PACK, FOLDER, what)
            html = self.page(6)
            c, _ = demo.live(FOLDER)
            self.assertIn(f"What was read ({len(demo.replies(FOLDER))})", html)
            for i in c["items"]:
                self.assertIn(i["id"], html)
        self.assertRegex(html, r"Transcribed by</span><span class='v'>(ElevenLabs speech-to-text|pack transcript \(fallback\))")
        # 5: the conflict is whatever the run says is in conflict
        html = self.page(7)
        conflicts = [i for i in c["items"] if i["status"] == "conflict"]
        self.assertEqual(html.count("Not booked. Fiona decides."), len(conflicts))
        self.assertEqual(html.count("<article class='d'"), len(conflicts) + sum(i["status"] == "needs_fiona" for i in c["items"]))
        # the demo pack with everything delivered gives the same statuses as the pack itself
        real = chase.run(PACK, FOLDER, with_calls=False)["clients"][0]
        demo.deliver(PACK, FOLDER, "bank")
        c, ctx = demo.live(FOLDER)
        self.assertEqual({i["id"]: i["status"] for i in c["items"]}, {i["id"]: i["status"] for i in real["items"]})
        log = demo.runs()
        self.assertEqual(len(demo.diff(log[-2], log[-1])["lines"]), len(ctx["week"]))
        self.assertIn(f"New bank lines ({len(ctx['week'])})", self.page(9))
        # the same file twice changes nothing
        demo.deliver(PACK, FOLDER, "bank")
        log = demo.runs()
        self.assertEqual(demo.changes(demo.diff(log[-2], log[-1])), 0)
        self.assertRegex(self.page(9), r"class='zero'>0 changes")
        self.assertEqual(len({r["commit"] for r in log}), 1)

    def test_zz_pack_is_never_modified(self):
        self.assertEqual(fingerprint(PACK), self.before)


if __name__ == "__main__":
    unittest.main()
