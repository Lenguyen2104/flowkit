"""flow.py wait: chờ người bấm trên board rồi thoát để phiên Claude làm tiếp."""
import json
import subprocess
import sys
import time
import unittest

from test_hub import FLOW, Hub


class Wait(Hub):
    repos = ()

    def setUp(self):
        super().setUp()
        self.config(repos=["hub"])
        self.flow("new", "x", "--lane", "M")
        self.pending()

    def pending(self, **kw):
        s = self.status()
        s.update({"stage": "plan", "approvals": [{"file": "spec.md", "role": "developer", "status": "pending", "by": None, "at": None, "note": None}], **kw})
        (self.dir() / "status.json").write_text(json.dumps(s))

    def start(self, *a):
        w = subprocess.Popen([sys.executable, str(FLOW), "wait", *a], cwd=self.hub, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, env=self.env)
        self.addCleanup(lambda: (w.kill(), w.wait(), w.stdout.close()))
        self.until(lambda: any(f.read_text() == str(w.pid) for f in (self.hub / ".flow").glob("wait-*.tmp")))
        return w

    def until(self, ok):
        for _ in range(100):
            if ok():
                return
            time.sleep(0.05)
        self.fail("chờ quá 5 giây")

    def out(self, w):
        return w.communicate(timeout=10)[0]

    def test_approve_wakes(self):
        w = self.start()
        time.sleep(1.2)
        self.assertIsNone(w.poll())
        self.flow("approve", "spec.md")
        out = self.out(w)
        self.assertIn("spec.md: đã duyệt", out)
        self.assertIn("Làm tiếp ngay", out)
        self.assertEqual(list((self.hub / ".flow").glob("wait-*")), [])

    def test_reject_wakes_with_note(self):
        w = self.start()
        self.flow("reject", "spec.md", "--note", "thieu AC")
        out = self.out(w)
        self.assertIn("yêu cầu sửa, ghi chú: thieu AC", out)
        self.assertIn("Sửa spec.md", out)

    def test_already_approved_returns_at_once(self):
        self.flow("approve", "spec.md")
        self.assertIn("Làm tiếp ngay", self.flow("wait"))

    def test_new_session_takes_over(self):
        old = self.start()
        new = self.start()
        self.assertIn("phiên khác", self.out(old))
        self.assertIsNone(new.poll())

    def test_timeout_and_night_do_not_continue(self):
        self.assertIn("không làm tiếp", self.flow("wait", "--hours", "0"))
        self.assertIn("không chờ người", self.flow("wait", env={"FLOWKIT_RUN_DIR": "/x"}))

    def test_dismissed_incident_does_not_continue(self):
        self.pending(stage="intent", approvals=[], triage={"decision": None})
        (self.dir() / "intent.md").write_text("# loi\n")
        w = self.start()
        self.flow("triage", "dismiss", "--note", "trung")
        self.assertIn("Không làm tiếp", self.out(w))


del Hub  # không chạy lại test của file kia

if __name__ == "__main__":
    unittest.main()
