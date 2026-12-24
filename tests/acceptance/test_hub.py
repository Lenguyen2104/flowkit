"""Hub nhiều repo: chạy flow.py thật trên repo git thật trong thư mục tạm; remote là kho bare trên máy, gh là bản giả.

Chạy: python3 -m unittest discover -s tests/acceptance
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

FLOW = Path(__file__).resolve().parents[2] / "scripts" / "flow.py"
LINES = "".join(f"dong {i}\n" for i in range(1, 21))

# gh giả: lưu PR vào $GH_DB. GH_FAIL=<repo>:<lệnh> làm lệnh đó lỗi ở repo đó.
FAKE_GH = r'''#!%s
import json, os, sys
db, a, repo = os.environ["GH_DB"], sys.argv[1:], os.path.basename(os.getcwd())
prs = json.load(open(db)) if os.path.exists(db) else []
opt = lambda k: a[a.index(k) + 1] if k in a else None
if os.environ.get("GH_FAIL") == repo + ":" + a[1]:
    sys.exit("gh gia: loi mang")
if a[1] == "list":
    print(json.dumps([p for p in prs if p["repo"] == repo and p["head"] == opt("--head") and p["state"] == "OPEN"]))
elif a[1] == "create":
    p = {"repo": repo, "url": "https://gh.test/%%s/pull/%%d" %% (repo, len(prs) + 1), "head": opt("--head"), "base": opt("--base"),
         "title": opt("--title"), "body": sys.stdin.read(), "state": "OPEN", "checks": []}
    prs.append(p); print(p["url"])
elif a[1] in ("view", "edit"):
    p = next(p for p in prs if p["url"] == a[2])
    if a[1] == "edit":
        p["body"] = sys.stdin.read()
    else:
        print(json.dumps({"body": p["body"], "state": p["state"], "statusCheckRollup": p["checks"], "baseRefName": p["base"],
                          "headRefOid": "", "mergeCommit": {"oid": "a" * 40} if p["state"] == "MERGED" else None}))
json.dump(prs, open(db, "w"))
''' % sys.executable


class Hub(unittest.TestCase):
    repos = ("api", "web")
    hub_git = False

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.hub = self.tmp / "hub"
        self.hub.mkdir()
        (self.tmp / "bin").mkdir()
        gh = self.tmp / "bin" / "gh"
        gh.write_text(FAKE_GH)
        gh.chmod(0o755)
        self.db = self.tmp / "gh.json"
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("FLOWKIT", "GIT_", "GH_"))}
        self.env.update(PATH=f"{gh.parent}:{self.env['PATH']}", GH_DB=str(self.db), HOME=str(self.tmp),
                        GIT_CONFIG_NOSYSTEM="1")
        (self.tmp / ".gitconfig").write_text("[user]\nname=t\nemail=t@t\n[init]\ndefaultBranch=main\n")
        for r in self.repos:
            self.make_repo(r)
        self.flow("init", "--name", "hub")
        self.config(repos=list(self.repos), stack={"name": "multi", "checks": [
            {"name": f"{r}:check", "cmd": f"echo {r} >> ../ran.txt", "cwd": r, "fast": True} for r in self.repos]})

    def make_repo(self, name):
        d = self.hub / name
        d.mkdir()
        self.git(name, "init", "-q")
        (d / "a.txt").write_text(LINES)
        (d / "b.txt").write_text("b\n")
        (d / "bin.dat").write_bytes(bytes(range(256)))
        (d / ".gitignore").write_text("*.log\n")
        self.git(name, "add", ".")
        self.git(name, "commit", "-qm", "goc")
        subprocess.run(["git", "init", "-q", "--bare", str(self.tmp / f"{name}.git")], check=True, env=self.env)
        self.git(name, "remote", "add", "origin", str(self.tmp / f"{name}.git"))
        self.git(name, "push", "-q", "origin", "main")

    # --- tiện ích
    def git(self, repo, *a):
        r = subprocess.run(["git", *a], cwd=self.hub / repo, capture_output=True, text=True, env=self.env)
        self.assertEqual(r.returncode, 0, f"git {a}: {r.stderr}")
        return r.stdout.rstrip("\n")

    def flow(self, *a, code=0, env=None, stdin=""):
        r = subprocess.run([sys.executable, str(FLOW), *a], cwd=self.hub, capture_output=True, text=True, input=stdin,
                           env={**self.env, **(env or {})})
        self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(r.returncode, code, f"flow.py {a}\n{r.stdout}\n{r.stderr}")
        return r.stdout + r.stderr

    def config(self, **kw):
        f = self.hub / ".flow" / "config.json"
        f.write_text(json.dumps({**json.loads(f.read_text()), **kw}))

    def new(self, *repos, title="tinh nang"):
        self.flow("new", title, "--lane", "S", *(x for r in repos for x in ("--repo", r)))

    def dir(self):
        return sorted((self.hub / ".flow" / "changes").iterdir())[-1]

    def status(self):
        return json.loads((self.dir() / "status.json").read_text())

    def set_stage(self, stage):
        s = self.status()
        s["stage"] = stage
        (self.dir() / "status.json").write_text(json.dumps(s))

    def write(self, path, text):
        f = self.hub / path
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(text) if isinstance(text, bytes) else f.write_text(text)

    def sub(self, path, old, new):
        f = self.hub / path
        self.assertIn(old, f.read_text())
        f.write_text(f.read_text().replace(old, new, 1))

    def facts(self):
        (self.dir() / "brief.md").write_text("# Brief\n")
        self.flow("brief")
        html = (self.dir() / "brief.html").read_text()
        return json.loads(re.search(r'"facts": (\{.*?"merged_at": [^}]*\})', html).group(1))

    def files(self):
        return {x["file"]: (x["add"], x["del"]) for x in self.facts()["files"]}

    def plan(self, *a, code=0):
        self.set_stage("pr")
        out = self.flow("pr-plan", *a, code=code)
        m = re.search(r"pr-push (\w+)", out)
        return out, m and m.group(1)

    def push(self, code=0, env=None):
        return self.flow("pr-push", self.plan()[1], code=code, env=env)

    def prs(self):
        return json.loads(self.db.read_text()) if self.db.exists() else []

    def branch(self):
        return f"feat/{self.dir().name}"

    def remote(self, repo, *a):
        r = subprocess.run(["git", *a], cwd=self.tmp / f"{repo}.git", capture_output=True, text=True, env=self.env)
        return r.stdout.strip()

    def pr_diff(self, repo, base="main"):
        return self.remote(repo, "diff", "--name-status", "--no-renames", base, self.branch()).splitlines()

    def edit_pr(self, repo, **kw):
        prs = self.prs()
        next(p for p in prs if p["repo"] == repo).update(kw)
        self.db.write_text(json.dumps(prs))


class Declare(Hub):
    def test_ac001_two_repos_each_have_a_baseline(self):
        self.new("api", "web")
        s = self.status()
        self.assertEqual(s["repos"], ["api", "web"])
        self.assertTrue(all(s["repo_state"][r]["base"] for r in s["repos"]))

    def test_ac002_bad_names_create_nothing(self):
        (self.hub / "ln").symlink_to(self.hub / "api")
        self.config(repos=["api", "web", "ln"])
        for bad in ("khong-co", "../api", "API", "ln"):
            self.flow("new", "x", "--lane", "S", "--repo", bad, code=2)
        self.assertEqual(list((self.hub / ".flow" / "changes").iterdir()), [])

    def test_ac003_add_repo_later_keeps_earlier_edits(self):
        self.new("api")
        self.write("web/new.txt", "x\n")
        self.assertIn("web (1 file", self.gate_review())
        self.flow("repo-add", "web")
        self.assertIn("web/new.txt", self.files())

    def gate_review(self):
        self.set_stage("review")
        return self.flow("gate", "review")

    def test_ac010_undeclared_repo_preexisting_work_is_not_reported(self):
        self.write("web/wip.txt", "do\n")
        self.new("api")
        self.assertNotIn("CHƯA khai", self.gate_review())

    def test_no_repo_flag_means_every_repo(self):
        self.new()
        self.assertEqual(self.status()["repos"], ["api", "web"])

    def test_merge_in_progress_is_refused(self):
        (self.hub / "api" / ".git" / "MERGE_HEAD").write_text(self.git("api", "rev-parse", "HEAD") + "\n")
        self.assertIn("merge dở", self.flow("new", "x", "--lane", "S", "--repo", "api", code=2))

    def test_change_from_old_version_can_be_adopted(self):
        self.new("api")
        s = self.status()
        del s["repo_state"]
        (self.dir() / "status.json").write_text(json.dumps(s))
        self.assertIn("repo-add", self.flow("status"))
        self.flow("repo-add", "api")
        self.assertEqual(list(self.status()["repo_state"]), ["api"])


class Diff(Hub):
    def test_ac004_files_and_counts_across_repos(self):
        self.new("api", "web")
        self.sub("api/a.txt", "dong 3\n", "dong 3 moi\n")
        self.write("web/tệp mới.txt", "1\n2\n")
        self.assertEqual(self.files(), {"api/a.txt": ("1", "1"), "web/tệp mới.txt": ("2", "0")})
        out = self.flow("diff")
        self.assertIn("+++ b/api/a.txt", out)
        self.assertIn("+++ b/web/tệp mới.txt", out)

    def test_ac005_ui_and_critical_paths_match_inside_repos(self):
        self.config(risk={"default": "routine", "levels": {"routine": {}, "critical": {}}, "critical_paths": ["app/Billing/**"]})
        self.new("api", "web")
        self.write("web/resources/views/x.txt", "x")
        self.write("api/app/Billing/p.php", "// shortcut: tam, sua sau\n")
        self.set_stage("review")
        out = self.flow("done", code=1)
        self.assertIn("api/app/Billing/p.php", out)
        self.assertIn("Kiểm tra UI", out)
        self.assertIn("## Shortcut", out)

    def test_ac006_preexisting_work_is_not_counted_and_status_is_untouched(self):
        self.write("api/wip.txt", "do\n")
        self.sub("api/b.txt", "b\n", "b do\n")
        self.git("api", "add", "b.txt")
        self.sub("api/a.txt", "dong 1\n", "dong 1 do\n")
        before = self.git("api", "status", "--porcelain")
        self.new("api")
        self.assertEqual(self.files(), {})
        self.assertEqual(self.git("api", "status", "--porcelain"), before)
        self.sub("api/a.txt", "dong 20\n", "dong 20 moi\n")
        self.assertEqual(self.files(), {"api/a.txt": ("1", "1")})

    def test_missing_baseline_is_an_error_not_an_empty_diff(self):
        self.new("api")
        s = self.status()
        s["repo_state"]["api"]["base"] = "0" * 40
        (self.dir() / "status.json").write_text(json.dumps(s))
        self.set_stage("review")
        self.assertIn("không đọc được", self.flow("done", code=1))
        self.flow("board")

    def test_acceptance_files_only_from_declared_repos(self):
        self.new("web")
        for r in self.repos:
            self.write(f"{r}/tests/acceptance/t.txt", "t")
        out = self.flow("acceptance")
        self.assertIn("web/tests/acceptance/t.txt", out)
        self.assertNotIn("api/tests", out)


class Checks(Hub):
    def test_ac009_check_and_stop_hook_skip_other_repos(self):
        self.new("web")
        self.flow("check")
        self.set_stage("build")
        (self.dir() / "tasks.md").write_text("- [x] T001 xong\n")
        self.flow("stop-check", stdin=json.dumps({"cwd": str(self.hub)}))
        self.assertEqual((self.hub / "ran.txt").read_text().split(), ["web", "web"])


class OpenPrs(Hub):
    def test_ac011_not_before_the_pr_stage(self):
        self.new("api")
        self.write("api/n.txt", "n")
        self.set_stage("build")
        self.assertIn("bước cuối", self.flow("pr-plan", code=2))
        self.assertIn("bước cuối", self.flow("pr-push", "x", code=2))
        self.assertEqual(self.git("api", "branch"), "* main")

    def test_ac012_plan_lists_only_changed_repos_and_pushes_nothing(self):
        self.new("api", "web")
        self.write("api/n.txt", "n")
        out, code = self.plan()
        self.assertIn("api: PR mới", out)
        self.assertIn("web: không có thay đổi", out)
        self.assertTrue(code)
        self.assertEqual(self.remote("api", "branch", "--format=%(refname:short)"), "main")
        self.assertEqual(self.prs(), [])

    def test_ac007_ac013_only_own_lines_and_cross_links(self):
        self.write("api/wip.txt", "do\n")
        self.sub("api/a.txt", "dong 1\n", "dong 1 do\n")
        self.new("api", "web")
        self.sub("api/a.txt", "dong 20\n", "dong 20 moi\n")
        self.write("web/n.txt", "n\n")
        before = self.git("api", "status", "--porcelain")
        self.push()
        self.assertEqual(self.pr_diff("api"), ["M\ta.txt"])
        sent = self.remote("api", "show", f"{self.branch()}:a.txt")
        self.assertIn("dong 20 moi", sent)
        self.assertNotIn("dong 1 do", sent)
        self.assertEqual(self.git("api", "status", "--porcelain"), before)
        self.assertEqual(self.git("api", "branch"), "* main")
        api, web = self.prs()
        self.assertEqual({api["head"], web["head"]}, {self.branch()})
        self.assertIn(web["url"], api["body"])
        self.assertIn(api["url"], web["body"])
        self.assertIn(f"Flowkit-Change: {self.dir().name}", api["body"])
        self.assertEqual(self.remote("api", "for-each-ref", "refs/flowkit"), "")

    def test_ac008_conflict_stops_every_repo(self):
        self.sub("web/a.txt", "dong 5\n", "dong 5 do\n")
        self.new("api", "web")
        self.write("api/n.txt", "n")
        self.sub("web/a.txt", "dong 5 do\n", "dong 5 do va moi\n")
        out, code = self.plan(code=1)
        self.assertIn("web/a.txt: sửa trùng", out)
        self.assertIsNone(code)
        self.assertEqual(self.remote("api", "branch", "--format=%(refname:short)"), "main")
        out, code = self.plan("--take", "web/a.txt")
        self.flow("pr-push", code)
        self.assertIn("dong 5 do va moi", self.remote("web", "show", f"{self.branch()}:a.txt"))

    def test_unsplittable_cases_give_a_reason(self):
        self.write("api/wip.txt", "do\n")
        self.write("api/bin.dat", bytes(range(255, -1, -1)))
        self.sub("api/b.txt", "b\n", "b do\n")
        self.new("api")
        self.write("api/wip.txt", "do\nmoi\n")
        self.write("api/bin.dat", b"\0\1\2" * 90)
        (self.hub / "api" / "b.txt").unlink()
        out, _ = self.plan(code=1)
        self.assertIn("api/wip.txt: file chưa có trên nhánh đích", out)
        self.assertIn("api/bin.dat: file nhị phân", out)
        self.assertIn("api/b.txt: thay đổi xoá file", out)

    def test_rename_delete_binary_mode(self):
        self.new("api")
        d = self.hub / "api"
        (d / "a.txt").rename(d / "doi ten.txt")
        (d / "b.txt").unlink()
        self.write("api/bin.dat", b"\0\xff" * 9)
        (d / ".gitignore").chmod(0o755)
        self.push()
        self.assertEqual(sorted(self.pr_diff("api")), ["A\tdoi ten.txt", "D\ta.txt", "D\tb.txt", "M\t.gitignore", "M\tbin.dat"])

    def test_ac020_missing_target_stops_all_then_base_overrides(self):
        self.git("web", "switch", "-qc", "feat/cu")
        self.new("api", "web")
        self.write("api/n.txt", "n")
        self.write("web/n.txt", "n")
        out, _ = self.plan(code=1)
        self.assertIn("nhánh đích feat/cu chưa có trên remote", out)
        self.assertEqual(self.prs(), [])
        _, code = self.plan("--base", "web=main")
        self.flow("pr-push", code)
        self.assertEqual({p["repo"]: p["base"] for p in self.prs()}, {"api": "main", "web": "main"})

    def test_pr_targets_the_branch_it_started_on(self):
        self.git("web", "switch", "-qc", "feat/cu")
        self.write("web/cu.txt", "cu")
        self.git("web", "add", ".")
        self.git("web", "commit", "-qm", "cu")
        self.git("web", "push", "-q", "origin", "feat/cu")
        self.new("web")
        self.write("web/n.txt", "n")
        self.push()
        self.assertEqual(self.prs()[0]["base"], "feat/cu")
        self.assertEqual(self.pr_diff("web", "feat/cu"), ["A\tn.txt"])

    def test_unpushed_commits_stay_out_and_are_reported(self):
        self.write("api/local.txt", "l")
        self.git("api", "add", ".")
        self.git("api", "commit", "-qm", "chua day")
        self.new("api")
        self.write("api/n.txt", "n")
        self.assertIn("1 commit cũ", self.plan()[0])
        self.push()
        self.assertEqual(self.pr_diff("api"), ["A\tn.txt"])

    def test_pull_during_the_change_does_not_leak_into_the_pr(self):
        self.new("api")
        other = self.tmp / "other"
        subprocess.run(["git", "clone", "-q", str(self.tmp / "api.git"), str(other)], check=True, env=self.env)
        (other / "mate.txt").write_text("m")
        subprocess.run("git add . && git commit -qm mate && git push -q", shell=True, check=True, cwd=other, env=self.env)
        self.git("api", "pull", "-q", "--ff-only", "origin", "main")
        self.write("api/n.txt", "n")
        self.push()
        self.assertEqual(self.pr_diff("api"), ["A\tn.txt"])

    def test_code_changed_after_the_plan_is_refused(self):
        self.new("api")
        self.write("api/n.txt", "n")
        _, code = self.plan()
        self.write("api/.env.bak", "SECRET=1")
        self.assertIn("đã đổi", self.flow("pr-push", code, code=2))
        self.assertEqual(self.prs(), [])

    def test_edits_after_review_are_reported(self):
        self.new("api")
        self.write("api/n.txt", "n")
        self.set_stage("review")
        self.flow("done", "--force")
        self.write("api/muon.txt", "m")
        self.assertIn("SAU khi review xong: muon.txt", self.plan()[0])

    def test_foreign_branch_is_never_overwritten(self):
        self.new("api")
        self.write("api/n.txt", "n")
        self.git("api", "push", "-q", "origin", f"main:refs/heads/{self.branch()}")
        self.assertIn("không phải do flowkit đẩy", self.plan(code=1)[0])


class Retry(Hub):
    def setUp(self):
        super().setUp()
        self.new("api", "web")
        self.write("api/n.txt", "n")
        self.write("web/n.txt", "n")

    def test_ac014_push_failure_then_rerun(self):
        hook = self.tmp / "web.git" / "hooks" / "pre-receive"
        hook.write_text("#!/bin/sh\necho tu choi >&2\nexit 1\n")
        hook.chmod(0o755)
        self.assertIn("tu choi", self.push(code=1))
        self.assertEqual([p["repo"] for p in self.prs()], ["api"])
        self.assertIsNone(self.status()["pr"])
        hook.unlink()
        self.push()
        self.assertEqual([p["repo"] for p in self.prs()], ["api", "web"])
        self.assertIn("web/pull", self.prs()[0]["body"])

    def test_pushed_but_pr_create_failed(self):
        self.push(code=1, env={"GH_FAIL": "web:create"})
        sha = self.remote("web", "rev-parse", self.branch())
        self.push()
        self.assertEqual([p["repo"] for p in self.prs()], ["api", "web"])
        self.assertEqual(self.remote("web", "rev-parse", self.branch()), sha)

    def test_push_done_but_not_recorded(self):
        self.push(code=1, env={"GH_FAIL": "web:create"})
        s = self.status()
        st = s["repo_state"]["web"]
        st["pending"] = {"commit": st.pop("commit"), "sent": st.pop("sent")}
        (self.dir() / "status.json").write_text(json.dumps(s))
        self.push()
        self.assertEqual(len(self.prs()), 2)

    def test_failed_links_are_retried_and_keep_human_edits(self):
        self.push(code=1, env={"GH_FAIL": "api:edit"})
        self.edit_pr("api", body="Nguoi sua tay")
        self.push()
        body = self.prs()[0]["body"]
        self.assertTrue(body.startswith("Nguoi sua tay"))
        self.assertIn("web/pull", body)

    def test_fix_after_red_ci_adds_a_commit(self):
        self.push()
        first = self.remote("web", "rev-parse", self.branch())
        self.write("web/n.txt", "sua")
        out = self.plan()[0]
        self.assertIn("web: thêm commit vào PR đang mở", out)
        self.push()
        self.assertEqual(self.remote("web", "rev-parse", f"{self.branch()}^"), first)
        self.assertEqual(self.remote("web", "show", f"{self.branch()}:n.txt"), "sua")
        self.assertEqual(len(self.prs()), 2)
        self.assertIn("Không có gì để đẩy", self.plan()[0])

    def test_ac015_merged_only_when_every_pr_is(self):
        self.push()
        self.edit_pr("api", state="MERGED")
        self.edit_pr("web", checks=[{"name": "ci", "conclusion": "FAILURE"}])
        self.assertIn("web: PR OPEN, CI: fail ci", self.flow("pr-sync"))
        self.assertEqual(self.status()["stage"], "pr")
        self.assertIn("web: ci", self.flow("status"))
        self.edit_pr("web", state="MERGED", checks=[])
        self.flow("pr-sync")
        s = self.status()
        self.assertEqual(s["stage"], "merged")
        self.assertEqual(self.git("api", "for-each-ref", "refs/flowkit"), "")
        self.git("api", "gc", "-q", "--prune=now")
        self.assertEqual(sorted(self.files()), ["api/n.txt", "web/n.txt"])
        self.flow("board")
        self.assertIn(self.dir().name, self.flow("which", s["repo_state"]["api"]["commit"]))

    def test_closed_pr_needs_a_human(self):
        self.push()
        self.edit_pr("web", state="CLOSED")
        self.flow("pr-sync")
        self.assertIn("bị đóng", self.flow("status"))
        self.assertEqual(self.status()["stage"], "pr")

    def test_manual_pr_and_merged(self):
        self.set_stage("pr")
        self.assertIn("--repo", self.flow("pr", "https://x/1", code=2))
        self.flow("pr", "https://x/1", "--repo", "api")
        self.flow("pr", "https://x/2", "--repo", "web")
        self.assertIn("còn chờ web", self.flow("merged", "--repo", "api"))
        self.flow("merged", "--repo", "web")
        self.assertEqual(self.status()["stage"], "merged")


class ReviewFindings(Hub):
    """Lỗi do reviewer độc lập tìm ra."""

    def mate(self, repo, name, branch="main"):
        d = self.tmp / f"mate-{repo}-{name}"
        subprocess.run(["git", "clone", "-q", "-b", branch, str(self.tmp / f"{repo}.git"), str(d)], check=True, env=self.env)
        (d / name).write_text("m\n")
        subprocess.run("git add . && git commit -qm mate && git push -q", shell=True, check=True, cwd=d, env=self.env)

    def opened(self):
        self.new("api", "web")
        self.write("api/n.txt", "n\n")
        self.write("web/n.txt", "n\n")
        self.push()

    def test_take_needs_an_exact_changed_file(self):
        self.new("api")
        self.write("api/app/w.txt", "w")
        self.set_stage("pr")
        for bad in ("api/app", "api/khong-co.txt", "api/b.txt"):
            self.assertIn("--take", self.flow("pr-plan", "--take", bad, code=2))

    def test_plan_shows_deletions(self):
        self.new("api")
        (self.hub / "api" / "b.txt").unlink()
        self.assertIn("XOÁ   b.txt", self.plan()[0])

    def test_pull_after_pr_is_open_does_not_leak(self):
        self.opened()
        self.mate("api", "colleague.txt")
        self.git("api", "pull", "-q", "--ff-only", "origin", "main")
        self.write("api/n.txt", "sua\n")
        out, code = self.plan()
        self.assertNotIn("colleague.txt", out)
        self.flow("pr-push", code)
        self.assertEqual(self.remote("api", "diff", "--name-only", f"main...{self.branch()}"), "n.txt")
        self.assertEqual(self.remote("api", "show", f"{self.branch()}:colleague.txt"), "m")

    def test_outside_commit_on_pr_branch(self):
        self.opened()
        self.mate("api", "them.txt", self.branch())
        self.write("web/n.txt", "sua web\n")
        self.push()
        self.write("api/n.txt", "sua api\n")
        self.assertIn("commit của người khác", self.plan()[0])
        self.push()
        self.assertEqual(self.remote("api", "show", f"{self.branch()}:them.txt"), "m")
        self.assertEqual(self.remote("api", "show", f"{self.branch()}:n.txt"), "sua api")

    def test_rewritten_pr_branch_is_refused(self):
        self.opened()
        self.remote("api", "update-ref", f"refs/heads/{self.branch()}", "main")
        self.write("api/n.txt", "sua\n")
        self.assertIn("Không ghi đè", self.plan(code=1)[0])

    def test_repo_reverted_after_failed_push_does_not_block_merged(self):
        hook = self.tmp / "web.git" / "hooks" / "pre-receive"
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
        self.new("api", "web")
        self.write("api/n.txt", "n")
        self.write("web/n.txt", "n")
        self.push(code=1)
        (self.hub / "web" / "n.txt").unlink()
        self.plan()
        self.edit_pr("api", state="MERGED")
        self.flow("pr-sync")
        self.assertEqual(self.status()["stage"], "merged")

    def test_human_can_finish_without_any_pr(self):
        self.new("api")
        self.set_stage("pr")
        self.flow("merged")
        self.assertEqual(self.status()["stage"], "merged")

    def test_tampered_status_runs_nothing(self):
        self.opened()
        good = self.status()
        (self.dir() / "brief.md").write_text("# B\n")
        for key, val in (("head", f"--output={self.tmp}/PWN"), ("reviewed", f"--output={self.tmp}/PWN"),
                         ("ref", "refs/heads/evil"), ("url", "--web")):
            s = json.loads(json.dumps(good))
            s["repo_state"]["api"][key] = val
            (self.dir() / "status.json").write_text(json.dumps(s))
            self.flow("board")
            self.assertIn("không hợp lệ", self.flow("pr-plan", code=2))
        self.assertEqual(list(self.tmp.glob("PWN*")), [])

    def test_unresolved_conflict_is_refused(self):
        self.sub("api/b.txt", "b\n", "cat\n")
        self.git("api", "stash", "-q")
        self.new("api")
        self.sub("api/b.txt", "b\n", "khac\n")
        self.git("api", "add", ".")
        subprocess.run(["git", "stash", "pop", "-q"], cwd=self.hub / "api", capture_output=True, env=self.env)
        if not self.git("api", "ls-files", "-u"):
            self.git("api", "commit", "-qm", "x")
            subprocess.run(["git", "stash", "pop", "-q"], cwd=self.hub / "api", capture_output=True, env=self.env)
        self.assertTrue(self.git("api", "ls-files", "-u"))
        self.assertIn("xung đột chưa xử lý", self.plan(code=1)[0])

    def test_edit_after_its_pr_merged_is_reported(self):
        self.opened()
        self.edit_pr("api", state="MERGED")
        self.flow("pr-sync")
        self.write("api/fix.txt", "f")
        self.assertIn("KHÔNG nằm trong PR nào (vd fix.txt)", self.plan()[0])

    def test_ci_fix_is_in_diff_and_flags_critical_paths(self):
        self.config(risk={"default": "routine", "levels": {"routine": {}, "critical": {}}, "critical_paths": ["app/Billing/**"]})
        self.opened()
        self.write("api/app/Billing/p.php", "p\n")
        self.assertIn("vùng critical", self.plan()[0])
        self.assertIn("app/Billing/p.php", self.flow("diff"))

    def test_manual_pr_gets_no_stray_branch(self):
        self.new("api", "web")
        self.write("api/n.txt", "n")
        self.write("web/n.txt", "n")
        self.set_stage("pr")
        self.flow("pr", "https://x/1", "--repo", "api")
        self.db.write_text(json.dumps([{"repo": "api", "url": "https://x/1", "head": "tay", "base": "main", "body": "", "state": "OPEN", "checks": []}]))
        self.push()
        self.assertEqual(self.remote("api", "branch", "--format=%(refname:short)"), "main")

    def test_nested_git_repo_is_refused(self):
        self.new("api")
        self.write("api/lib/x.txt", "x")
        for a in (["init", "-q"], ["add", "."], ["commit", "-qm", "x"]):
            self.git("api/lib", *a)
        self.assertIn("api/lib: là git repo nằm lồng", self.plan(code=1)[0])

    def test_two_children_of_one_remote_and_private_tags(self):
        self.git("web", "remote", "set-url", "origin", str(self.tmp / "api.git"))
        self.git("web", "fetch", "-q")
        self.git("web", "reset", "-q", "--hard", "origin/main")
        self.git("api", "config", "push.followTags", "true")
        self.git("api", "tag", "-am", "rieng", "rieng")
        self.opened()
        self.assertEqual({p["head"] for p in self.prs()}, {self.branch() + "-api", self.branch() + "-web"})
        self.assertEqual(self.remote("api", "tag"), "")

    def test_init_in_a_real_project_is_not_a_hub(self):
        shutil.rmtree(self.hub / ".flow")
        self.write("package.json", "{}")
        self.flow("init")
        self.assertEqual(json.loads((self.hub / ".flow" / "config.json").read_text())["repos"], ["hub"])


class Guards(Hub):
    def test_init_detects_child_repos_and_their_checks(self):
        shutil.rmtree(self.hub / ".flow")
        self.write("web/package.json", '{"scripts": {"test": "jest"}}')
        self.flow("init")
        cfg = json.loads((self.hub / ".flow" / "config.json").read_text())
        self.assertEqual(cfg["repos"], ["api", "web"])
        self.assertEqual({(c["name"].split(":")[0], c["cwd"]) for c in cfg["stack"]["checks"]}, {("web", "web")})

    def test_ac017_doctor_accepts_hub_without_git(self):
        self.assertIn("✔ hub 2 git repo con", self.flow("doctor"))
        self.config(repos=["api", "web", "mat"])
        self.assertIn("mat", self.flow("doctor"))

    def test_ac019_night_refuses_hub(self):
        self.new("api")
        self.flow("night", "new")
        self.assertIn("chưa hỗ trợ hub", self.flow("night", "add", "001", "--until", "review", code=2))

    def test_ac021_push_is_asked_and_blocked_at_night(self):
        self.assertIn('"Bash(*flow.py pr-push*)"', self.flow("suggest", "settings"))
        self.new("api")
        self.assertIn("chạy đêm", self.flow("pr-push", "x", code=2, env={"FLOWKIT_RUN_DIR": "/x"}))

    def test_flags_cannot_be_abbreviated(self):
        self.new("api")
        self.flow("done", "--forc", code=2)

    def test_repo_clean(self):
        self.new("api")
        self.assertTrue(self.git("api", "for-each-ref", "refs/flowkit"))
        self.flow("repo-clean", "--change", "001")
        self.assertEqual(self.git("api", "for-each-ref", "refs/flowkit"), "")


class SingleRepo(Hub):
    """AC-018: dự án một repo không đổi hành vi, `--repo` vẫn là nhãn."""

    def setUp(self):
        super().setUp()
        shutil.rmtree(self.hub / ".flow")
        self.hub = self.hub / "api"
        self.flow("init", "--name", "mot")

    def test_labels_and_diff(self):
        self.new("nhan-bat-ky")
        s = self.status()
        self.assertEqual(s["repos"], ["nhan-bat-ky"])
        self.assertNotIn("repo_state", s)
        self.write("n.txt", "n\n")
        self.assertEqual(self.files(), {"n.txt": ("mới", "")})
        self.assertIn("+++ b/n.txt", self.flow("diff"))
        self.set_stage("pr")
        self.assertIn("Dự án một repo", self.flow("pr-plan", code=2))
        self.flow("pr", "https://x/1")
        self.flow("merged")
        self.assertEqual(self.status()["stage"], "merged")


if __name__ == "__main__":
    unittest.main()
