#!/usr/bin/env python3
"""flowkit: quy trình spec-driven dùng chung cho mọi ngôn ngữ, kèm board.

Trạng thái nằm trong thư mục .flow/ của dự án:
  .flow/config.json          cấu hình: dự án, stack (lệnh check), lane, practice
  .flow/constitution.md      nguyên tắc dự án
  .flow/changes/NNN-slug/    mỗi thay đổi: intent.md spec.md plan.md tasks.md review.md status.json
  .flow/decisions/NNNN-*.md  decision record (MADR)
  .flow/local.json           thay đổi đang làm trên máy này (không commit)

Chỉ dùng thư viện chuẩn của Python 3.9+.
"""
from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import hashlib
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import webbrowser
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = PLUGIN_ROOT / "templates"
BOARD_TEMPLATE = PLUGIN_ROOT / "board" / "board.html"

STAGES = ["intent", "spec", "plan", "build", "review", "pr", "merged"]
STAGE_LABEL = {
    "intent": "Intent", "spec": "Spec", "plan": "Plan", "build": "Build",
    "review": "Review", "pr": "Pull request", "merged": "Merged",
}
# File chính của từng bước (để kiểm tra cổng và hiện trên board)
STAGE_FILES = {"intent": "intent.md", "spec": "spec.md", "plan": "plan.md", "review": "review.md"}
DOC_FILES = ["intent.md", "spec.md", "plan.md", "tasks.md", "review.md", "shadow-review.md", "brief.md", "choices.md"]
# Pha practice (cột trong tab Workflow). Mỗi pha chạy trong một bước.
PHASES = ["intent", "spec", "spec_review", "plan", "build", "close", "pr"]
PHASE_LABEL = {
    "intent": "Intent", "spec": "Spec", "spec_review": "Spec review", "plan": "Plan",
    "build": "Build, test first", "close": "Close", "pr": "Pull request",
}
STAGE_PHASES = {
    "intent": ["intent"], "spec": ["spec", "spec_review"], "plan": ["plan"],
    "build": ["build"], "review": ["close"], "pr": ["pr"], "merged": [],
}
PACES = {
    "careful": "dừng sau mỗi bước",
    "balanced": "chạy tới cổng duyệt rồi dừng",
    "fast": "chạy liền các bước, chỉ dừng ở cổng duyệt bắt buộc",
}
TIERS = {
    "light": "chỉ practice lõi",
    "standard": "bộ mặc định",
    "strict": "bật thêm practice nặng cho lane M",
}
PLACEHOLDER = re.compile(r"\[\[[^\]]*\]\]")
CLARIFY = re.compile(r"\[NEEDS CLARIFICATION", re.I)
TASK_LINE = re.compile(r"^\s*[-*]\s+\[( |x|X)\]\s+(.*)$")
# Mức rủi ro quyết định người soát kỹ tới đâu (lane chỉ nói cỡ việc). Thứ tự từ nhẹ tới nặng.
RISKS = ["exploration", "routine", "critical"]
TRIAGE = {"fix": "sửa ngay", "schedule": "xếp lịch", "dismiss": "bỏ qua"}
# Gỡ cổng duyệt của file nào thì quay lại bước nào
FILE_STAGE = {"spec.md": "spec", "plan.md": "plan", "review.md": "review"}


class FlowError(Exception):
    pass


# ---------------------------------------------------------------- tiện ích

def now() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def slugify(text: str, limit: int = 40) -> str:
    text = unicodedata.normalize("NFKD", text.replace("đ", "d").replace("Đ", "D"))
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return (text[:limit].rstrip("-")) or "change"


def read_json(p: Path, default=None):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def write_json(p: Path, data) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(p)


def read_text(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8")
    except FileNotFoundError:
        return ""


def git(root: Path, *args: str) -> str:
    try:
        out = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=10)
        return out.stdout.strip() if out.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def find_root(start: Path | None = None) -> Path:
    # Runner chạy Claude trong git worktree: FLOWKIT_HOME trỏ về dự án gốc để trạng thái
    # (.flow/) luôn ghi vào một chỗ, board thấy ngay.
    home = os.environ.get("FLOWKIT_HOME")
    if home and (Path(home) / ".flow" / "config.json").is_file():
        return Path(home).resolve()
    cur = (start or Path.cwd()).resolve()
    for p in [cur, *cur.parents]:
        if (p / ".flow" / "config.json").is_file():
            return p
    raise FlowError("Chưa có .flow/ ở thư mục này hay thư mục cha. Chạy: flow.py init")


# ---------------------------------------------------------------- dự án

# Mô tả practice của bản 0.3.0 đã được viết lại ở 0.4.0. Config của dự án còn đúng chữ cũ thì lấy chữ mới từ template;
# chữ đã bị người dùng sửa thì giữ nguyên.
LEGACY_PRACTICE_TEXT = {
    "design-review": {
        "what": "Sub-agent mới soát thiết kế theo constitution và decision đã có"
    },
    "blind-design": {
        "what": "Sub-agent mới tự đề xuất thiết kế đơn giản nhất chỉ từ yêu cầu, rồi so với spec"
    },
    "test-first": {
        "what": "Mỗi task: viết test, chạy thấy đỏ đúng lý do, rồi mới viết code cho xanh"
    },
    "verifier": {
        "name": "Verifier chạy mọi checker",
        "what": "Chạy lại mọi checker từ trạng thái sạch và đối chiếu từng tiêu chí nghiệm thu với bằng chứng"
    },
    "reviewer-agent": {
        "name": "Reviewer agent hai trục",
        "what": "Sub-agent mới review diff theo hai trục: đúng spec, và chất lượng code"
    },
    "review-personas": {
        "name": "Review theo vai",
        "what": "Thêm các reviewer theo vai: bảo mật, hiệu năng, người bảo trì sau này"
    }
}


class Project:
    def __init__(self, root: Path):
        self.root = root
        self.dir = root / ".flow"
        self.config = read_json(self.dir / "config.json", {})
        self.local_path = self.dir / "local.json"
        self._refresh_practice_text()

    def _refresh_practice_text(self) -> None:
        tpl = None
        for pr in self.config.get("practices", []):
            for k, v in LEGACY_PRACTICE_TEXT.get(pr.get("id"), {}).items():
                if pr.get(k) == v:
                    tpl = tpl or template_practices()
                    pr[k] = tpl[pr["id"]][k]

    @property
    def changes_dir(self) -> Path:
        return self.dir / "changes"

    @property
    def decisions_dir(self) -> Path:
        return self.dir / "decisions"

    def lane(self, name: str) -> dict:
        lanes = self.config.get("lanes", {})
        if name not in lanes:
            raise FlowError(f"Lane '{name}' không có trong config. Có: {', '.join(lanes)}")
        return lanes[name]

    def all_changes(self) -> list["Change"]:
        if not self.changes_dir.is_dir():
            return []
        out = []
        for d in sorted(self.changes_dir.iterdir()):
            if (d / "status.json").is_file():
                out.append(Change(self, d))
        return out

    def get_change(self, ident: str | None = None) -> "Change":
        if not ident:
            # runner đặt FLOWKIT_CHANGE: mọi lệnh không ghi id đều nhắm đúng thay đổi đang chạy đêm
            ident = os.environ.get("FLOWKIT_CHANGE") or (read_json(self.local_path, {}) or {}).get("active")
            if not ident:
                raise FlowError("Chưa chọn thay đổi nào. Dùng: flow.py new \"<tiêu đề>\" hoặc flow.py use <id>")
        for c in self.all_changes():
            if ident in (c.id, c.dir.name, c.status.get("slug")):
                return c
        raise FlowError(f"Không thấy thay đổi '{ident}'. Xem: flow.py list")

    def set_active(self, change: "Change") -> None:
        data = read_json(self.local_path, {}) or {}
        data["active"] = change.dir.name
        write_json(self.local_path, data)

    def active_name(self) -> str | None:
        return (read_json(self.local_path, {}) or {}).get("active")

    def user(self) -> str:
        return git(self.root, "config", "user.name") or os.environ.get("USER", "developer")


class Change:
    def __init__(self, project: Project, d: Path):
        self.project = project
        self.dir = d
        self.status = read_json(d / "status.json", {})

    @property
    def id(self) -> str:
        return self.status.get("id", self.dir.name.split("-")[0])

    @property
    def code_root(self) -> Path:
        """Thư mục code của thay đổi: worktree riêng nếu runner đã tạo, không thì gốc dự án."""
        wd = self.status.get("workdir")
        if wd and Path(wd).is_dir():
            return Path(wd)
        return self.project.root

    @property
    def hub(self) -> bool:
        """Thay đổi của hub nhiều repo: có mốc riêng cho từng repo con."""
        return bool(self.status.get("repo_state"))

    def save(self) -> None:
        self.status["updated"] = now()
        write_json(self.dir / "status.json", self.status)

    def lane(self) -> dict:
        return self.project.lane(self.status["lane"])

    @property
    def risk(self) -> str:
        return self.status.get("risk") or risk_cfg(self.project).get("default", "routine")

    def risk_def(self) -> dict:
        return risk_cfg(self.project).get("levels", {}).get(self.risk, {})

    @property
    def closed(self) -> bool:
        return bool(self.status.get("closed"))

    def event(self, ev: str, **kw) -> None:
        """Nhật ký sự kiện cho flow.py metrics: vào bước, xin duyệt, duyệt, PR, merge, revert."""
        self.status.setdefault("events", []).append({"at": now(), "ev": ev, **{k: v for k, v in kw.items() if v is not None}})

    def approvals_needed(self) -> list[str]:
        need = list(self.lane().get("approvals", []))
        need += [f for f in self.risk_def().get("approvals_add", []) if f not in need]
        return need

    def record_head(self, key: str = "head") -> None:
        if self.hub:
            for name, root, st in hub_targets(self):
                st["reviewed"] = live_tree(self, name, root)
            return
        sha = git(self.code_root, "rev-parse", "HEAD")
        if sha:
            self.status.setdefault("commits", {})[key] = sha

    def stages(self) -> list[str]:
        skip = set(self.lane().get("skip", []))
        return [s for s in STAGES if s not in skip]

    def doc(self, name: str) -> str:
        return read_text(self.dir / name)

    def tasks(self) -> dict:
        items = []
        for line in self.doc("tasks.md").splitlines():
            m = TASK_LINE.match(line)
            if m:
                items.append({"done": m.group(1).lower() == "x", "text": m.group(2).strip()})
        return {"done": sum(i["done"] for i in items), "total": len(items), "items": items}

    def approval(self, file: str) -> dict | None:
        for a in self.status.get("approvals", []):
            if a["file"] == file:
                return a
        return None

    def require_approval(self, file: str) -> None:
        if file not in self.approvals_needed():
            return
        a = self.approval(file)
        if a is None:
            self.status.setdefault("approvals", []).append(
                {"file": file, "role": "developer", "status": "pending", "by": None, "at": None, "note": None,
                 "requested": now()})
        elif a["status"] != "pending":
            a.update({"status": "pending", "by": None, "at": None, "requested": now()})
        self.event("approval_requested", file=file)
        if file == "plan.md":
            self.status.pop("acceptance_lock", None)

    # --- cổng ---------------------------------------------------------

    def artifact_problems(self, stage: str) -> list[str]:
        """Những gì còn thiếu để coi bước `stage` là xong."""
        try:
            return self._artifact_problems(stage)
        except FlowError as e:
            if not self.hub:
                raise
            return [f"không đọc được repo con: {e}"]

    def _artifact_problems(self, stage: str) -> list[str]:
        probs: list[str] = []

        def need_doc(name: str):
            # chỗ nằm trong `code` là hướng dẫn mẫu, không tính là chưa điền
            text = re.sub(r"`[^`\n]*`|<!--.*?-->", "", self.doc(name), flags=re.S)
            if not text.strip():
                probs.append(f"thiếu {name}")
                return
            ph = PLACEHOLDER.findall(text)
            if ph:
                probs.append(f"{name} còn {len(ph)} chỗ [[...]] chưa điền (vd: {ph[0]})")
            if name == "spec.md" and CLARIFY.search(text):
                probs.append("spec.md còn [NEEDS CLARIFICATION]")

        if stage == "intent":
            need_doc("intent.md")
        elif stage == "spec":
            need_doc("spec.md")
            probs.extend(choice_problems(self, "spec"))
        elif stage == "plan":
            need_doc("plan.md")
            need_doc("tasks.md")
            if self.doc("tasks.md").strip() and self.tasks()["total"] == 0:
                probs.append("tasks.md chưa có task nào dạng '- [ ] ...'")
            probs.extend(choice_problems(self, "plan"))
            if practice_on(self, "acceptance-first"):
                files = acceptance_files(self)
                if not files:
                    probs.append("chưa có test nghiệm thu ở " + ", ".join(acceptance_cfg(self.project)["paths"])
                                 + " (practice acceptance-first)")
                elif acceptance_cfg(self.project).get("cmd"):
                    red = self.status.get("acceptance_red")
                    if not red or red.get("files") != files:
                        probs.append("chưa xác nhận test nghiệm thu đang đỏ: chạy flow.py acceptance --red")
        elif stage == "build":
            t = self.tasks()
            if t["total"] == 0:
                probs.append("tasks.md chưa có task")
            elif t["done"] < t["total"]:
                probs.append(f"còn {t['total'] - t['done']}/{t['total']} task chưa xong")
            checks = self.status.get("checks", [])
            if self.project.config.get("stack", {}).get("checks") and not checks:
                probs.append("chưa chạy check (flow.py check)")
            failing = [c["name"] for c in checks if c["status"] != "pass"]
            if failing:
                probs.append("check đang fail: " + ", ".join(failing))
            probs.extend(acceptance_drift(self))
            probs.extend(risk_problems(self))
        elif stage == "review":
            probs.extend(risk_problems(self))
            need_doc("review.md")
            if not re.search(r"verdict\s*:\s*pass", self.doc("review.md"), re.I):
                probs.append("review.md chưa có dòng 'Verdict: PASS'")
            pol = review_policy(self)
            if pol and not re.search(r"^##\s+Theo REVIEW\.md", self.doc("review.md"), re.M | re.I):
                probs.append(f"có chính sách review {pol} nhưng review.md chưa có mục '## Theo REVIEW.md'")
            if practice_on(self, "review-brief"):
                if not self.doc("brief.md").strip():
                    probs.append("thiếu brief.md cho người review (practice review-brief): flow.py template brief, rồi flow.py brief")
                else:
                    ph = PLACEHOLDER.findall(re.sub(r"`[^`\n]*`", "", self.doc("brief.md")))
                    if ph:
                        probs.append(f"brief.md còn {len(ph)} chỗ [[...]] chưa điền")
            sc = shortcut_notes(self)
            if sc and not re.search(r"^##\s+Shortcut", self.doc("review.md"), re.M | re.I):
                probs.append(f"diff có {len(sc)} comment 'shortcut:' (vd {sc[0]['file']}:{sc[0]['line']}) nhưng review.md "
                             "chưa có mục '## Shortcut': ghi từng cái chấp nhận được hay phải sửa")
            if practice_on(self, "ui-verify"):
                uf = ui_files(self)
                m = re.search(r"^##\s+Kiểm tra UI\s*$(.*?)(?=^##\s|\Z)", self.doc("review.md"), re.M | re.S | re.I)
                if uf and not m:
                    probs.append(f"diff đổi {len(uf)} file giao diện (vd {uf[0]}) nhưng review.md chưa có mục '## Kiểm tra UI' "
                                 "(practice ui-verify: mở app bằng Playwright, đi qua từng AC có UI)")
                elif uf and not ui_shots(self) and not re.search(r"không kiểm được\s*:", m.group(1), re.I):
                    probs.append(f"mục '## Kiểm tra UI' chưa có ảnh nào trong {self.dir / 'ui'}; không chạy được trình duyệt "
                                 "thì ghi 'Không kiểm được: <lý do>' để người review tự mở xem")
            if review_mode(self.project) == "shadow" and practice_on(self, "reviewer-agent") \
                    and not self.doc("shadow-review.md").strip():
                probs.append("review.mode là shadow: thiếu shadow-review.md (phát hiện của reviewer độc lập, chưa sửa theo)")
        elif stage == "pr":
            if not self.status.get("pr"):
                probs.append("chưa có link PR (flow.py pr <url>)")
            else:
                if practice_on(self, "ci-green"):
                    bad = [x["name"] for x in self.status.get("pr_checks", []) if x["status"] == "fail"]
                    if bad:
                        probs.append("CI đang fail: " + ", ".join(bad))
                if self.status.get("pr_state") != "MERGED":
                    probs.append("PR chưa merge (flow.py pr-sync, hoặc flow.py merged khi đã merge)")
        return probs

    def start_blockers(self, stage: str) -> list[str]:
        """Những gì chặn việc bắt đầu `stage` (cổng duyệt của bước trước, phân loại sự cố)."""
        need = {"plan": "spec.md", "build": "plan.md", "pr": "review.md"}.get(stage)
        out = []
        if self.closed:
            return [f"thay đổi đã đóng: {self.status['closed'].get('note') or ''}".strip()]
        tri = self.status.get("triage")
        if stage != "intent" and tri and tri.get("decision") != "fix":
            out.append("sự cố đã xếp lịch, chưa sửa ngay" if tri.get("decision") == "schedule"
                       else "chờ người phân loại sự cố (sửa ngay / xếp lịch / bỏ qua)")
        if need:
            a = self.approval(need)
            if a and a["status"] != "approved":
                who = a.get("role", "developer")
                if a["status"] == "changes_requested":
                    out.append(f"{need} bị yêu cầu sửa: {a.get('note') or ''}".strip())
                else:
                    out.append(f"chờ {who} duyệt {need}")
        return out

    def next_stage(self, stage: str) -> str | None:
        st = self.stages()
        i = st.index(stage)
        return st[i + 1] if i + 1 < len(st) else None

    def mark_done(self, stage: str, force: bool = False) -> list[str]:
        cur = self.status["stage"]
        if stage != cur:
            raise FlowError(f"Thay đổi đang ở bước '{cur}', không phải '{stage}'.")
        if self.closed:
            raise FlowError(f"{self.dir.name} đã đóng, không làm tiếp.")
        probs = self.artifact_problems(stage) + self.start_blockers(stage)
        if probs and not force:
            return probs
        hist = self.status.setdefault("history", {})
        hist.setdefault(stage, {}).setdefault("start", now())
        hist[stage]["end"] = now()
        self.event("done", stage=stage, forced=True if force and probs else None)
        if stage in ("build", "review"):
            self.record_head()
        if stage in STAGE_FILES:
            self.require_approval(STAGE_FILES[stage])
        nxt = self.next_stage(stage)
        if nxt:
            self.status["stage"] = nxt
            hist.setdefault(nxt, {})["start"] = now()
            hist[nxt].pop("end", None)
            self.event("enter", stage=nxt)
            if nxt == "merged":
                hist[nxt]["end"] = now()
        self.save()
        return []

    # --- bước tiếp theo ----------------------------------------------

    def waiting(self) -> list[dict]:
        out = []
        for a in self.status.get("approvals", []):
            if a["status"] == "pending":
                out.append({"who": a.get("role", "developer"), "what": f"duyệt {a['file']}", "file": a["file"], "kind": "approval"})
            elif a["status"] == "changes_requested":
                out.append({"who": "claude", "what": f"sửa {a['file']} theo góp ý: {a.get('note') or ''}", "file": a["file"], "kind": "changes"})
        st = choice_state(self)
        if st and st["open"] and not st["format"] and st["stage"] == self.status["stage"]:
            out.append({"who": "developer", "what": f"chọn {', '.join(st['open'])} trong choices.md", "file": "choices.md",
                        "kind": "choice"})
        return out

    def next_step(self) -> dict:
        stage = self.status["stage"]
        cid = self.dir.name
        if self.closed:
            return {"text": "Đã đóng: " + (self.status["closed"].get("note") or TRIAGE["dismiss"]), "prompt": "", "blocked": True}
        tri = self.status.get("triage")
        if tri and tri.get("decision") != "fix" and stage == "intent" and not self.artifact_problems("intent"):
            return {"text": "Chờ người phân loại sự cố: sửa ngay, xếp lịch hay bỏ qua",
                    "prompt": f"! flow.py triage fix|schedule|dismiss --change {cid}", "blocked": True}
        blockers = self.start_blockers(stage)
        if blockers and stage != "intent":
            changes = [a for a in self.status.get("approvals", []) if a["status"] == "changes_requested"]
            if changes:
                f = changes[0]["file"]
                cmd = {"spec.md": "spec", "plan.md": "plan", "review.md": "review"}.get(f, "next")
                return {"text": f"Sửa {f} theo góp ý rồi trình duyệt lại",
                        "prompt": f"/flowkit:{cmd} {cid} sửa theo góp ý: {changes[0].get('note') or ''}".strip(),
                        "blocked": False}
            pend = next((a["file"] for a in self.status.get("approvals", []) if a["status"] == "pending"), None)
            return {"text": "Chờ: " + "; ".join(blockers),
                    "prompt": f"/flowkit:approve {cid} {pend}" if pend else f"! flow.py triage fix --change {cid}",
                    "blocked": True}
        table = {
            "intent": ("Viết intent: vấn đề, kết quả mong muốn, ngoài phạm vi", f"/flowkit:new {cid}"),
            "spec": ("Viết spec: làm gì và tại sao, tiêu chí nghiệm thu", f"/flowkit:spec {cid}"),
            "plan": ("Lập plan kỹ thuật và chia task", f"/flowkit:plan {cid}"),
            "build": ("Làm các task theo plan tới khi test nghiệm thu và check xanh", f"/flowkit:build {cid}"),
            "review": ("Review diff với spec và chất lượng code", f"/flowkit:review {cid}"),
            "pr": ("Mở pull request và gắn link", f"/flowkit:pr {cid}"),
            # pr.engine = ship: /ship chỉ người gõ được
            "merged": ("Đã merge, không còn việc", ""),
        }
        text, prompt = table[stage]
        st = choice_state(self)
        if st and st["stage"] == stage and not st["format"]:
            if st["open"]:
                return {"text": f"Chờ người chọn {', '.join(st['open'])} trong choices.md (board, hoặc ! flow.py pick)",
                        "prompt": f"! flow.py pick <Q> <phương án> --change {cid}", "blocked": True}
            if choice_problems(self, stage):
                return {"text": f"Ghi các lựa chọn đã chốt vào {choices_doc_for(stage)} rồi làm tiếp",
                        "prompt": f"/flowkit:{stage} {cid} ghi lựa chọn đã chốt từ choices.md", "blocked": False}
        own = self.approval(STAGE_FILES.get(stage, ""))
        if own and own["status"] == "changes_requested":
            note = own.get("note") or ""
            return {"text": f"Sửa {own['file']} theo góp ý: {note}".strip(),
                    "prompt": f"/flowkit:{stage} {cid} sửa theo góp ý: {note}".strip(), "blocked": False}
        if stage == "pr" and self.hub and self.status.get("pr_state") == "CLOSED":
            return {"text": "Có PR bị đóng mà chưa merge: mở lại trên GitHub rồi đồng bộ", "prompt": "flow.py pr-sync", "blocked": True}
        if stage == "pr" and not self.status.get("pr") and not self.hub and pr_engine(self.project) == "ship":
            return {"text": "Gõ /ship để commit, push và mở PR (Claude không tự gọi được /ship), rồi chạy flow.py pr-sync",
                    "prompt": "/ship", "blocked": True}
        if stage == "pr" and self.status.get("pr"):
            bad = [x["name"] for x in self.status.get("pr_checks", []) if x["status"] == "fail"]
            if bad:
                return {"text": "Sửa CI đang fail: " + ", ".join(bad), "prompt": f"/flowkit:pr {cid} sửa CI đang fail",
                        "blocked": False}
            return {"text": "Chờ PR được review và merge", "prompt": "flow.py pr-sync", "blocked": True}
        if stage == "build":
            t = self.tasks()
            drift = acceptance_drift(self)
            if drift:
                return {"text": drift[0], "prompt": f"/flowkit:build {cid} trả lại test nghiệm thu như lúc duyệt plan",
                        "blocked": False}
            if t["total"] and t["done"] == t["total"]:
                failing = [c["name"] for c in self.status.get("checks", []) if c["status"] != "pass"]
                if failing:
                    text = "Sửa check đang fail: " + ", ".join(failing)
                    prompt = f"/flowkit:build {cid} sửa check đang fail"
        return {"text": text, "prompt": prompt, "blocked": False}


# ---------------------------------------------------------------- test nghiệm thu

DEFAULT_ACCEPTANCE = {"paths": ["tests/acceptance/**"], "cmd": "", "fast": True}


UI_PATHS = ["**/*.blade.php", "**/*.vue", "**/*.svelte", "**/*.tsx", "**/*.jsx", "**/*.html", "**/*.twig", "**/*.erb",
            "**/*.css", "**/*.scss", "**/*.sass", "**/*.less", "resources/views/**", "resources/js/**", "resources/css/**"]
DEFAULT_UI_VERIFY = {"paths": UI_PATHS, "start": "", "url": ""}
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp", ".gif")


def ui_cfg(p: "Project") -> dict:
    return {**DEFAULT_UI_VERIFY, **(p.config.get("ui_verify") or {})}


def ui_files(c: "Change") -> list[str]:
    pats = ui_cfg(c.project)["paths"]
    return [f for f in changed_files(c) if path_hit(c, f, pats)]


def ui_shots(c: "Change") -> list[str]:
    d = c.dir / "ui"
    return sorted(x.name for x in d.iterdir() if x.suffix.lower() in IMAGE_EXT) if d.is_dir() else []


def practice_on(c: "Change", pid: str) -> bool:
    return any(pr["id"] == pid for pr in effective_practices(c))


def effective_practices(c: "Change") -> list[dict]:
    """Practice áp cho thay đổi: theo lane trong config, rồi mức rủi ro bật thêm (practices_on) hoặc tắt (practices_off)."""
    rd = c.risk_def()
    on, off = set(rd.get("practices_on", [])), set(rd.get("practices_off", []))
    lane = c.status["lane"]
    out, seen = [], set()
    for pr in c.project.config.get("practices", []):
        seen.add(pr["id"])
        if pr["id"] in off:
            continue
        if pr["id"] in on and lane not in pr.get("lanes", []):
            out.append({**pr, "by_risk": c.risk})
        elif lane in pr.get("lanes", []):
            out.append(pr)
    tpl = None
    for pid in on - seen - off:
        tpl = tpl or template_practices()
        if pid in tpl:
            out.append({**tpl[pid], "by_risk": c.risk})
    return out


# ---------------------------------------------------------------- mức rủi ro (P1)

def risk_cfg(p: "Project") -> dict:
    """Mức rủi ro trong config; dự án tạo trước 0.5.0 chưa có thì lấy từ template."""
    cfg = p.config.get("risk")
    if not cfg:
        cfg = json.loads((TEMPLATES / "config.json").read_text(encoding="utf-8")).get("risk", {})
    return cfg


def changed_files(c: "Change") -> list[str]:
    """File code thay đổi so với commit gốc của thay đổi (đã commit và chưa commit), bỏ .flow/."""
    if c.hub:
        return sorted(f"{n}/{f}" for n, r, a, b in hub_ranges(c) for f in tree_files(r, a, b) if not f.startswith(OWN_DIRS))
    base = (c.status.get("commits") or {}).get("base")
    root = c.code_root
    names: set[str] = set()
    if base:
        names.update(x for x in git(root, "diff", "--name-only", f"{base}...HEAD").splitlines() if x)
    names.update(x for x in git(root, "diff", "--name-only", "HEAD").splitlines() if x)
    names.update(x for x in git(root, "ls-files", "--others", "--exclude-standard").splitlines() if x)
    return sorted(n for n in names if not n.startswith((".flow/", ".flowkit/")))


def risk_problems(c: "Change") -> list[str]:
    """Diff chạm critical_paths mà thay đổi chưa ở mức critical: phải có người nâng mức trước khi đi tiếp."""
    pats = risk_cfg(c.project).get("critical_paths") or []
    if not pats or c.risk == "critical" or (c.hub and c.status["stage"] == "merged"):
        return []
    try:
        hits = [f for f in changed_files(c) if (path_hit(c, f, pats) if c.hub else any(fnmatch.fnmatch(f, pt) for pt in pats))]
    except FlowError as e:
        return [f"không đọc được diff: {e}"]
    if not hits:
        return []
    return [f"diff chạm vùng critical ({', '.join(hits[:5])}{'…' if len(hits) > 5 else ''}) nhưng mức rủi ro là "
            f"{c.risk}: nâng lên bằng flow.py risk critical (cần lane M/L), hoặc người sửa critical_paths"]


def review_policy(c: "Change") -> str | None:
    """Đường dẫn chính sách review của nhóm (REVIEW.md) nếu repo có."""
    rels = (c.project.config.get("review") or {}).get("policy_paths") or ["REVIEW.md", ".github/REVIEW.md", "docs/REVIEW.md"]
    if c.hub:  # chính sách của hub và của từng repo đã khai
        got = [next((pre + rel for rel in rels if (c.code_root / pre / rel).is_file()), None)
               for pre in ["", *(f"{n}/" for n in c.status["repos"])]]
        return ", ".join(x for x in got if x) or None
    for rel in rels:
        if (c.code_root / rel).is_file():
            return rel
    return None


def review_mode(p: "Project") -> str:
    return (p.config.get("review") or {}).get("mode", "enforce")


def pr_engine(p: "Project") -> str:
    return (p.config.get("pr") or {}).get("engine", "gh")


def acceptance_cfg(p: "Project") -> dict:
    return {**DEFAULT_ACCEPTANCE, **(p.config.get("acceptance") or {})}


def acceptance_files(c: "Change") -> dict:
    """{đường dẫn tương đối: sha256} của mọi file test nghiệm thu trong thư mục code của thay đổi."""
    root = c.code_root
    out = {}
    # ở hub: mẫu tính từ gốc hub hoặc từ gốc từng repo đã khai
    tops = [root, *(root / n for n in c.status["repos"])] if c.hub else [root]
    other = set(hub_repos(c.project)) - set(c.status["repos"]) if c.hub else set()
    for top, pat in ((x, y) for x in tops for y in acceptance_cfg(c.project)["paths"]):
        for f in top.glob(pat):
            if f.is_file() and ".git" not in f.parts and f.relative_to(root).parts[0] not in other:
                out[f.relative_to(root).as_posix()] = hashlib.sha256(f.read_bytes()).hexdigest()
    return dict(sorted(out.items()))


def acceptance_drift(c: "Change") -> list[str]:
    """Test nghiệm thu bị sửa hoặc xoá so với lúc người duyệt plan."""
    lock = c.status.get("acceptance_lock")
    if not lock:
        return []
    cur = acceptance_files(c)
    changed = [f for f, h in lock["files"].items() if f in cur and cur[f] != h]
    gone = [f for f in lock["files"] if f not in cur]
    out = []
    if changed:
        out.append("test nghiệm thu bị sửa sau khi duyệt plan: " + ", ".join(changed))
    if gone:
        out.append("test nghiệm thu bị xoá sau khi duyệt plan: " + ", ".join(gone))
    return out


# ---------------------------------------------------------------- init

STACK_DETECT = [
    ("package.json", "node", [("lint", "npm run lint --if-present"), ("test", "npm test --if-present"), ("build", "npm run build --if-present")]),
    ("pnpm-lock.yaml", "node-pnpm", [("lint", "pnpm lint"), ("test", "pnpm test"), ("build", "pnpm build")]),
    ("go.mod", "go", [("vet", "go vet ./..."), ("test", "go test ./..."), ("build", "go build ./...")]),
    ("pyproject.toml", "python", [("lint", "ruff check ."), ("test", "pytest -q")]),
    ("requirements.txt", "python", [("test", "pytest -q")]),
    ("Cargo.toml", "rust", [("lint", "cargo clippy -- -D warnings"), ("test", "cargo test"), ("build", "cargo build")]),
    ("pubspec.yaml", "flutter", [("analyze", "flutter analyze"), ("test", "flutter test")]),
    ("pom.xml", "java-maven", [("test", "mvn -q test")]),
    ("build.gradle", "java-gradle", [("test", "./gradlew test")]),
    ("build.gradle.kts", "kotlin-gradle", [("test", "./gradlew test")]),
    ("composer.json", "php", [("test", "composer test")]),
    ("Gemfile", "ruby", [("test", "bundle exec rake test")]),
    ("mix.exs", "elixir", [("test", "mix test")]),
]


def detect_stack(root: Path) -> dict:
    found = None
    for marker, name, checks in STACK_DETECT:
        if (root / marker).exists():
            found = (name, checks)
            if name != "node":  # pnpm lockfile ưu tiên hơn package.json
                break
    if found and found[0] == "php":
        return php_stack(root)
    if not found:
        if any(root.glob("*.csproj")) or any(root.glob("*.sln")):
            found = ("dotnet", [("build", "dotnet build"), ("test", "dotnet test")])
        else:
            return {"name": "unknown", "checks": []}
    return {"name": found[0], "checks": [{"name": n, "cmd": c} for n, c in found[1]]}


def php_stack(root: Path) -> dict:
    """PHP: check theo tool có trong composer.json (pint, php-cs-fixer, phpstan/larastan, deptrac), Laravel thì test bằng
    artisan. setup chạy trong worktree của runner đêm, vì vendor/ và .env không nằm trong git."""
    comp = read_json(root / "composer.json", {}) or {}
    pkgs = {**(comp.get("require") or {}), **(comp.get("require-dev") or {})}
    has = lambda *names: any(n in pkgs for n in names)
    laravel = (root / "artisan").is_file()
    checks = []
    if has("laravel/pint"):
        checks.append({"name": "format", "cmd": "./vendor/bin/pint --test", "fast": True})
    elif has("friendsofphp/php-cs-fixer"):
        checks.append({"name": "format", "cmd": "./vendor/bin/php-cs-fixer fix --dry-run --diff", "fast": True})
    if has("larastan/larastan", "nunomaduro/larastan", "phpstan/phpstan"):
        checks.append({"name": "analyse", "cmd": "./vendor/bin/phpstan analyse --no-progress"})
    if has("deptrac/deptrac", "qossmic/deptrac", "qossmic/deptrac-shim"):
        checks.append({"name": "architecture", "cmd": "./vendor/bin/deptrac analyse --no-progress"})
    if laravel:
        test = "php artisan test"
    elif "test" in (comp.get("scripts") or {}):
        test = "composer test"
    else:
        test = "./vendor/bin/pest" if has("pestphp/pest") else "./vendor/bin/phpunit"
    checks.append({"name": "test", "cmd": test})
    setup = ["composer install --no-interaction --prefer-dist --no-progress"]
    if laravel:
        # .env.example chứ không chép .env thật: worktree đêm không cần secret, và không trỏ nhầm vào DB dev.
        setup += ["test -f .env || cp .env.example .env",
                  "grep -q '^APP_KEY=base64:' .env || php artisan key:generate --no-interaction"]
    return {"name": "laravel" if laravel else "php", "checks": checks, "setup": setup}


def setup_worktree(p: "Project", c: "Change", wt: Path, log: Path, dry: bool) -> str | None:
    """Chạy stack.setup trong worktree (cài thư viện, tạo .env...). Chạy lại khi danh sách lệnh đổi hoặc lần trước lỗi.
    Trả lời lỗi (None là ổn)."""
    cmds = [x for x in p.config.get("stack", {}).get("setup") or [] if str(x).strip()]
    sig = hashlib.sha256(json.dumps(cmds).encode()).hexdigest()[:12]
    if not cmds or c.status.get("setup_done") == sig:
        return None
    if dry:
        for x in cmds:
            print(f"  [dry-run] (trong worktree) {x}")
        return None
    out = []
    env = {**os.environ, "FLOWKIT_HOME": str(p.root)}
    for x in cmds:
        try:
            r = subprocess.run(x, shell=True, cwd=wt, env=env, capture_output=True, text=True, timeout=900)
            code, text = r.returncode, r.stdout + r.stderr
        except subprocess.TimeoutExpired:
            code, text = -1, "quá 15 phút"
        out.append(f"$ {x}\n{text}\n(exit {code})")
        if code != 0:
            log.parent.mkdir(parents=True, exist_ok=True)
            log.write_text("\n".join(out), encoding="utf-8")
            return f"lệnh setup lỗi: {x}\n{text[-800:]}"
    c.status["setup_done"] = sig
    c.save()
    return None


# ---------------------------------------------------------------- skill riêng của dự án, doctor

PROJECT_SKILLS = [
    # (loại, id practice, pha, tên, làm gì)
    ("architecture", "proj-architecture", "plan", "Kiến trúc dự án", "Plan theo kiến trúc của dự án: task ghi tầng và thư mục, không vượt ranh giới"),
    ("conventions", "proj-conventions", "build", "Convention dự án", "Code theo coding convention của dự án"),
    ("design", "proj-design", "build", "Thiết kế dự án", "Class và pattern theo nguyên tắc thiết kế của dự án (SOLID, pattern đang dùng)"),
    ("architecture", "proj-architecture-review", "close", "Soát kiến trúc", "Review diff theo kiến trúc của dự án"),
    ("conventions", "proj-conventions-review", "close", "Soát convention", "Review diff theo coding convention của dự án"),
    ("design", "proj-design-review", "close", "Soát thiết kế", "Review diff theo nguyên tắc thiết kế của dự án"),
]


def project_skill_prefix(p: "Project") -> str:
    return (p.config.get("project_skills") or {}).get("prefix") or slugify(p.config.get("project") or p.root.name, 24) or "project"


def cmd_project_skills(a) -> None:
    """Tạo khung 3 skill riêng của dự án trong .claude/skills/ (chưa có thì tạo, có rồi giữ nguyên) và gắn practice."""
    p = Project(find_root())
    prefix = slugify(a.prefix, 24) if a.prefix else project_skill_prefix(p)
    p.config["project_skills"] = {"prefix": prefix}
    lanes = list(p.config.get("lanes", {}))
    have = {x["id"] for x in p.config.get("practices", [])}
    for kind in ("conventions", "architecture", "design"):
        d = p.root / ".claude" / "skills" / f"{prefix}-{kind}"
        f = d / "SKILL.md"
        if f.exists():
            print(f"giữ nguyên {f.relative_to(p.root)}")
        else:
            d.mkdir(parents=True, exist_ok=True)
            text = (TEMPLATES / "project-skills" / f"{kind}.md").read_text(encoding="utf-8")
            f.write_text(text.replace("{{name}}", prefix).replace("{{project}}", p.config.get("project") or p.root.name), encoding="utf-8")
            print(f"tạo {f.relative_to(p.root)}")
    for kind, pid, phase, name, what in PROJECT_SKILLS:
        skill = f"project:{prefix}-{kind}"
        cur = next((x for x in p.config.get("practices", []) if x["id"] == pid), None)
        if cur:
            cur["skill"] = skill
            continue
        p.config.setdefault("practices", []).append({"id": pid, "name": name, "phase": phase, "skill": skill,
                                                     "weight": "core", "lanes": lanes, "what": what})
        print(f"gắn practice {pid} ({PHASE_LABEL.get(phase, phase)}, lane {'/'.join(lanes)}) → {skill}")
    save_config(p)
    print("Tiếp: điền các chỗ [[...]] trong 3 file SKILL.md bằng bằng chứng từ code (file:dòng); flow.py doctor báo chỗ còn trống.")


def doctor_items(root: Path) -> list[dict]:
    """Chấm checklist SETUP.md bằng máy: cùng repo cho cùng kết quả."""
    items: list[dict] = []
    def add(group, name, ok, fix, who="Claude", level="bắt buộc"):
        items.append({"group": group, "name": name, "status": "ok" if ok is True else ("thiếu" if ok is False else str(ok)),
                      "fix": "" if ok is True else fix, "who": who, "level": level})
    is_git = bool(git(root, "rev-parse", "--is-inside-work-tree"))
    kids = hub_repos(Project(root)) if (root / ".flow" / "config.json").is_file() else {}
    if kids:
        lost = [x for x in Project(root).config.get("repos") or [] if x not in kids]
        add("Khởi tạo", f"hub {len(kids)} git repo con", not lost,
            f"không phải thư mục con có git riêng: {', '.join(lost)}; sửa repos trong .flow/config.json", "Bạn")
    else:
        add("Khởi tạo", "git repo", is_git, "git init", "Bạn")
    cfg_path = root / ".flow" / "config.json"
    add("Khởi tạo", ".flow/ đã init", cfg_path.is_file(), "/flowkit:init", "Bạn gõ")
    if not cfg_path.is_file():
        return items
    p = Project(root)
    if is_git or not kids:
        add("Khởi tạo", ".flow/ đã commit", bool(git(root, "ls-files", ".flow/config.json")), "git add .flow && git commit", "Bạn")
    stack = p.config.get("stack", {})
    checks = stack.get("checks") or []
    add("Bắt buộc", "stack.checks có lệnh", bool(checks), "sửa stack.checks trong .flow/config.json")
    add("Bắt buộc", "có check nhanh (fast)", any(c.get("fast") for c in checks), "thêm \"fast\": true cho check format/lint")
    add("Bắt buộc", "deny rule trong .claude/settings.json",
        any("Read(./.env)" in json.dumps((read_json(root / ".claude" / n, {}) or {}).get("permissions", {}).get("deny", []))
            for n in ("settings.json", "settings.local.json")),
        "flow.py suggest settings rồi tự dán", "Bạn dán")
    const = read_text(p.dir / "constitution.md")
    left = [l.strip() for l in const.splitlines() if re.search(r"\((vd|thêm)[: ]", l)]
    add("Bắt buộc", "constitution không còn dòng mẫu", not left,
        f"còn {len(left)} dòng mẫu, vd: {left[0][:70]}" if left else "", "Claude điền, bạn soát")
    add("Bắt buộc", "stack.setup (cho chạy đêm)", bool(stack.get("setup")) or "cần nếu chạy đêm",
        "lệnh cài thư viện, tạo .env từ .env.example", level="nếu chạy đêm")
    prefix = project_skill_prefix(p)
    for kind in ("conventions", "architecture", "design"):
        f = root / ".claude" / "skills" / f"{prefix}-{kind}" / "SKILL.md"
        holes = len(PLACEHOLDER.findall(read_text(f))) if f.is_file() else 0
        wired = any(x.get("skill") == f"project:{prefix}-{kind}" for x in p.config.get("practices", []))
        ok = f.is_file() and holes == 0 and wired
        fix = ("flow.py project-skills" if not f.is_file() or not wired else f"còn {holes} chỗ [[...]] trong {f.relative_to(root)}")
        add("Chuẩn của dự án", f"skill {prefix}-{kind}", ok, fix, "Claude điền, bạn duyệt", "nên có")
    add("Chuẩn của dự án", "có decision record", any((p.dir / "decisions").glob("*.md")) or "chưa có",
        "/flowkit:decide cho lựa chọn kiến trúc đã chốt", "Claude viết, bạn duyệt", "nên có")
    tools = [c["name"] for c in checks if c["name"] in ("format", "lint", "analyse", "architecture", "vet", "analyze")]
    add("Chuẩn của dự án", "luật máy kiểm (format/analyse/architecture)",
        True if len(tools) >= 2 else (f"mới có {tools[0]}" if tools else False),
        "cài tool format, phân tích tĩnh, kiểm ranh giới tầng rồi thêm vào stack.checks", "Bạn cài, Claude thêm check", "nên có")
    add("Nên có", "acceptance.cmd", bool((p.config.get("acceptance") or {}).get("cmd")),
        "lệnh chạy test nghiệm thu trong .flow/config.json", "Bạn", "nên có")
    add("Nên có", "REVIEW.md", any((root / x).is_file() for x in ("REVIEW.md", ".github/REVIEW.md", "docs/REVIEW.md")),
        "flow.py suggest review → REVIEW.md", "Bạn", "nên có")
    wf = root / ".github" / "workflows"
    add("Nên có", "CI chạy check", wf.is_dir() and any(wf.glob("*.y*ml")), "flow.py suggest ci", "Bạn cài", "nên có")
    add("Nên có", "CODEOWNERS", any((root / x).is_file() for x in ("CODEOWNERS", ".github/CODEOWNERS", "docs/CODEOWNERS")),
        "flow.py suggest codeowners", "Bạn cài", "nên có")
    ui_on = any(x["id"] == "ui-verify" and x.get("lanes") for x in p.config.get("practices", []))
    if ui_on:
        ui = ui_cfg(p)
        add("Kiểm tra UI", "ui_verify.start và url", bool(ui.get("start") and ui.get("url")),
            "khai báo lệnh chạy app và URL trong \"ui_verify\" của .flow/config.json", "Claude", "nên có")
        pkg = read_text(root / "package.json")
        add("Kiểm tra UI", "Playwright", ("playwright" in pkg) or "chưa thấy trong package.json",
            "cài plugin Playwright MCP, hoặc npm i -D @playwright/test && npx playwright install chromium", "Bạn", "nên có")
    return items


def cmd_doctor(a) -> None:
    try:
        root = find_root()
    except FlowError:
        root = Path.cwd().resolve()
    items = doctor_items(root)
    if a.json:
        print(json.dumps(items, ensure_ascii=False, indent=2))
        return
    mark = {"ok": "✔", "thiếu": "✘"}
    group = None
    for it in items:
        if it["group"] != group:
            group = it["group"]
            print(f"\n{group}")
        m = mark.get(it["status"], "!")
        tail = f"  → {it['fix']} ({it['who']})" if it["status"] != "ok" else ""
        print(f"  {m} {it['name']}{'' if it['status'] in mark else ': ' + it['status']}{tail}")
    bad = [i for i in items if i["status"] == "thiếu" and i["level"] == "bắt buộc"]
    rest = [i for i in items if i["status"] != "ok" and i not in bad]
    print(f"\n{len(items) - len(bad) - len(rest)}/{len(items)} mục xong; thiếu bắt buộc: {len(bad)}; còn lại nên làm: {len(rest)}")


def cmd_init(a) -> None:
    root = Path(a.dir or Path.cwd()).resolve()
    flow = root / ".flow"
    cfg_path = flow / "config.json"
    if cfg_path.exists() and not a.force:
        print(f"Đã có {cfg_path}. Dùng --force để ghi lại config (giữ nguyên changes/ và decisions/).")
        return
    cfg = json.loads((TEMPLATES / "config.json").read_text(encoding="utf-8"))
    cfg["project"] = a.name or root.name
    cfg["north_star"] = a.north_star or ""
    cfg["stack"] = detect_stack(root)
    cfg["repos"] = [root.name]
    kids = sorted(d for d in root.iterdir() if d.is_dir() and not d.is_symlink() and (d / ".git").is_dir())
    if len(kids) > 1 and cfg["stack"]["name"] != "unknown":
        print(f"Có {len(kids)} git repo con. Muốn dùng làm hub nhiều repo thì ghi tên chúng vào repos trong .flow/config.json.", file=sys.stderr)
    elif len(kids) > 1:  # thư mục tổng của nhiều repo: check của từng repo chạy trong thư mục của nó
        cfg["repos"] = [d.name for d in kids]
        cfg["stack"] = {"name": "hub", "checks": [{**ch, "name": f"{d.name}:{ch['name']}", "cwd": str(Path(d.name) / ch.get("cwd", ""))}
                                                  for d in kids for ch in detect_stack(d).get("checks") or []]}
    write_json(cfg_path, cfg)
    (flow / "changes").mkdir(parents=True, exist_ok=True)
    (flow / "decisions").mkdir(parents=True, exist_ok=True)
    if not (flow / "constitution.md").exists():
        shutil.copy(TEMPLATES / "constitution.md", flow / "constitution.md")
    ensure_gitignore(flow)
    print(json.dumps({"root": str(root), "config": str(cfg_path), "repos": cfg["repos"], "stack": cfg["stack"]}, ensure_ascii=False, indent=2))
    print("Gợi ý deny rule, CI, CODEOWNERS để bạn tự dán: flow.py suggest all")


GITIGNORE = ["local.json", "board.html", "*.tmp", "worktrees/", "runs/*/logs/", "runs/*/STOP", "share/", "queue.html",
             "changes/*/*.html", "changes/*/ui/"]


def ensure_gitignore(flow: Path) -> None:
    f = flow / ".gitignore"
    have = read_text(f).splitlines()
    missing = [x for x in GITIGNORE if x not in have]
    if missing:
        f.write_text("\n".join([*[h for h in have if h], *missing]) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- thay đổi

def check_risk_lane(p: "Project", risk: str, lane: str) -> None:
    levels = risk_cfg(p).get("levels", {})
    if risk not in levels:
        raise FlowError(f"Mức rủi ro '{risk}' không có trong config. Có: {', '.join(levels)}")
    allowed = levels[risk].get("lanes")
    if allowed and lane not in allowed:
        raise FlowError(f"Mức {risk} cần lane {'/'.join(allowed)} (người phải duyệt từ spec tới release), không dùng lane {lane}.")


def create_change(p: "Project", title: str, lane: str | None = None, kind: str = "feat", slug: str | None = None,
                  branch: str | None = None, repos: list | None = None, risk: str | None = None,
                  risk_why: str | None = None, fixes: str | None = None, intent_prefix: str = "") -> "Change":
    lane = (lane or p.config.get("size") or "M").upper()
    p.lane(lane)
    risk = risk or risk_cfg(p).get("default", "routine")
    check_risk_lane(p, risk, lane)
    if fixes:
        fixes = p.get_change(fixes).dir.name
    nums = [int(c.id) for c in p.all_changes() if c.id.isdigit()]
    num = f"{(max(nums) + 1) if nums else 1:03d}"
    slug = slugify(slug or title)
    d = p.changes_dir / f"{num}-{slug}"
    kids, states = hub_repos(p), {}
    if kids:
        bad = [x for x in repos or [] if x not in kids]
        if bad:
            raise FlowError(f"Không phải repo con của hub: {', '.join(bad)}. Có: {', '.join(kids)}")
        repos = list(dict.fromkeys(repos or kids))
        # chụp cả repo chưa khai: khai bù giữa chừng vẫn tính đủ, và biết khi code lan sang repo ngoài phạm vi
        for name, root in kids.items():
            try:
                states[name] = take_baseline(p, num, root)
            except FlowError as e:
                if name in repos:
                    raise
                print(f"! chưa lấy được mốc cho repo chưa khai: {e}", file=sys.stderr)
    d.mkdir(parents=True)
    tpl = read_text(TEMPLATES / "intent.md").replace("{{title}}", title)
    if intent_prefix:
        head, _, rest = tpl.partition("\n")
        tpl = f"{head}\n\n{intent_prefix.strip()}\n{rest}"
    (d / "intent.md").write_text(tpl, encoding="utf-8")
    c = Change(p, d)
    base = git(p.root, "rev-parse", "HEAD")
    c.status = {
        "id": num, "slug": slug, "title": title, "lane": lane, "kind": kind, "risk": risk,
        "stage": "intent", "branch": branch or git(p.root, "rev-parse", "--abbrev-ref", "HEAD") or None,
        "author": p.user(), "repos": repos or p.config.get("repos", []),
        "created": now(), "history": {"intent": {"start": now()}},
        "approvals": [], "checks": [], "pr": None,
        "commits": {"base": base} if base else {}, "links": [],
    }
    if states:
        c.status["repo_state"] = states
    if risk_why:
        c.status["risk_why"] = risk_why
    if fixes:
        c.status["fixes"] = fixes
    c.event("created", lane=lane, risk=risk)
    c.event("enter", stage="intent")
    c.save()
    p.set_active(c)
    return c


def cmd_new(a) -> None:
    p = Project(find_root())
    c = create_change(p, a.title, a.lane, a.kind, a.slug, a.branch, a.repo, a.risk, a.risk_why, a.fixes)
    print(json.dumps({"id": c.id, "dir": str(c.dir), "lane": c.status["lane"], "risk": c.risk, "stages": c.stages(),
                      "review": c.risk_def().get("review")}, ensure_ascii=False, indent=2))


def cmd_risk(a) -> None:
    """Đổi mức rủi ro. Nâng lên ai cũng làm được; hạ xuống cần --lower (deny rule chặn Claude dùng cờ này)."""
    p = Project(find_root())
    c = p.get_change(a.change)
    if not a.level:
        rd = c.risk_def()
        print(f"{c.dir.name}: mức {c.risk} · {rd.get('label', '')} · {rd.get('review', '')}")
        if c.status.get("risk_why"):
            print(f"  lý do: {c.status['risk_why']}")
        for x in risk_problems(c):
            print(f"  ! {x}")
        return
    old = c.risk
    if RISKS.index(a.level) < RISKS.index(old) and not a.lower:
        raise FlowError(f"Hạ mức rủi ro {old} → {a.level} là quyết định của người: thêm --lower.")
    check_risk_lane(p, a.level, c.status["lane"])
    c.status["risk"] = a.level
    if a.why:
        c.status["risk_why"] = a.why
    c.event("risk", frm=old, to=a.level, by=a.by or p.user())
    # mức mới có thể cần thêm cổng duyệt cho bước đã qua
    for file in c.approvals_needed():
        st = FILE_STAGE.get(file) or {"intent.md": "intent"}.get(file)
        if st in c.stages() and c.stages().index(c.status["stage"]) > c.stages().index(st) and not c.approval(file):
            c.require_approval(file)
    c.save()
    print(f"{c.dir.name}: mức rủi ro {old} → {a.level}. {c.risk_def().get('review', '')}")


def cmd_lane(a) -> None:
    """Đổi lane. Sang lane có bước mà thay đổi đã bỏ qua (vd S → M thêm Spec) thì quay lại bước đó."""
    p = Project(find_root())
    c = p.get_change(a.change)
    new = a.lane.upper()
    p.lane(new)
    old = c.status["lane"]
    order = list(p.config.get("lanes", {}))
    if order.index(new) < order.index(old) and not a.lower:
        raise FlowError(f"Hạ lane {old} → {new} bỏ bớt cổng duyệt: đó là quyết định của người, thêm --lower.")
    check_risk_lane(p, c.risk, new)
    c.status["lane"] = new
    st = c.stages()
    cur = c.status["stage"]
    if cur not in st:
        cur = next(s for s in STAGES[STAGES.index(cur):] if s in st)
    hist = c.status.get("history", {})
    missed = [s for s in st if st.index(s) < st.index(cur) and not hist.get(s, {}).get("end")]
    if missed:
        cur = missed[0]
        hist.setdefault(cur, {})["start"] = now()
        hist[cur].pop("end", None)
    if cur != c.status["stage"]:
        c.status["stage"] = cur
        c.event("enter", stage=cur)
    c.event("lane", frm=old, to=new)
    c.save()
    print(f"{c.dir.name}: lane {old} → {new}, đang ở {STAGE_LABEL[cur]}.")


def cmd_incident(a) -> None:
    """Sự cố trên production thành một thay đổi: Claude điều tra và viết intent, người phân loại."""
    p = Project(find_root())
    lines = ["## Sự cố", f"- Phát hiện lúc: {a.detected or now()}", f"- Mức: {a.severity}"]
    if a.source:
        lines.append(f"- Nguồn: {a.source}")
    if a.fixes:
        lines.append(f"- Nghi do thay đổi: {p.get_change(a.fixes).dir.name}")
    c = create_change(p, a.title, a.lane or "S", "fix", None, None, None, a.risk, None, a.fixes,
                      intent_prefix="\n".join(lines) + "\n")
    c.status["origin"] = {"type": "incident", "severity": a.severity, "source": a.source,
                          "detected": a.detected or c.status["created"]}
    c.status["triage"] = {"decision": None}
    c.save()
    print(json.dumps({"id": c.id, "dir": str(c.dir), "lane": c.status["lane"], "risk": c.risk,
                      "next": "điều tra (chỉ đọc), viết intent.md, flow.py done intent; rồi người chạy flow.py triage"},
                     ensure_ascii=False, indent=2))


def cmd_triage(a) -> None:
    """NGƯỜI quyết định số phận một sự cố: fix (làm tiếp), schedule (để sau), dismiss (đóng)."""
    p = Project(find_root())
    c = p.get_change(a.change)
    if not c.status.get("triage"):
        raise FlowError(f"{c.dir.name} không phải thay đổi từ sự cố (flow.py incident).")
    if a.decision not in TRIAGE:
        raise FlowError(f"Phân loại phải là: {', '.join(TRIAGE)}")
    by = a.by or p.user()
    c.status["triage"] = {"decision": a.decision, "by": by, "at": now(), "note": a.note}
    if a.decision == "dismiss":
        c.status["closed"] = {"at": now(), "by": by, "note": a.note or TRIAGE["dismiss"]}
    else:
        c.status.pop("closed", None)
    c.event("triage", decision=a.decision, by=by)
    c.save()
    print(f"{c.dir.name}: {TRIAGE[a.decision]}." + (f" Bước tiếp: {c.next_step()['text']}" if a.decision == "fix" else ""))


def cmd_link(a) -> None:
    """Nối thay đổi với bản ghi ở nơi khác (ticket, tài liệu, sự cố): mỗi thứ một nguồn chính, hai bên trỏ nhau."""
    p = Project(find_root())
    c = p.get_change(a.change)
    links = c.status.setdefault("links", [])
    if any(x["url"] == a.url for x in links):
        print("Đã có link này.")
        return
    links.append({"kind": a.kind, "url": a.url, "note": a.note, "at": now()})
    c.save()
    print(f"{c.dir.name}: thêm link {a.kind} {a.url}")


def cmd_fixes(a) -> None:
    """Ghi thay đổi này sửa lỗi của thay đổi đã merge nào (fix-forward, sự cố)."""
    p = Project(find_root())
    c = p.get_change(a.change)
    target = p.get_change(a.target)
    if target.dir.name == c.dir.name:
        raise FlowError("Một thay đổi không sửa lỗi của chính nó.")
    c.status["fixes"] = target.dir.name
    c.save()
    print(f"{c.dir.name} sửa lỗi của {target.dir.name}.")


def cmd_reverted(a) -> None:
    """Ghi nhận thay đổi đã merge bị revert (thước đo chất lượng của flow.py metrics)."""
    p = Project(find_root())
    c = p.get_change(a.change)
    if c.status["stage"] != "merged":
        raise FlowError(f"{c.dir.name} chưa merge, không thể bị revert.")
    c.status["reverted"] = {"at": now(), "by": a.by or p.user(), "commit": a.commit, "note": a.note}
    c.event("reverted", commit=a.commit)
    c.save()
    print(f"{c.dir.name}: đã ghi nhận bị revert. Nên thêm ca eval cho reviewer: flow.py eval add --change {c.id} ...")


def all_commits(c: "Change", base: bool = True) -> list[str]:
    """Mọi commit đã ghi của thay đổi, kể cả ở repo con. Không tính ảnh chụp mốc."""
    cm = c.status.get("commits") or {}
    out = [v for k, v in cm.items() if v and (base or v != cm.get("base"))]
    return out + [st[k] for st in c.status.get("repo_state", {}).values() for k in ("commit", "merge") if st.get(k)]


def cmd_which(a) -> None:
    """Tìm thay đổi chứa một commit (theo commit đã ghi, hoặc dòng Flowkit-Change trong commit message)."""
    p = Project(find_root())
    sha = a.sha.strip()
    roots = [p.root, *hub_repos(p).values()]
    full = next((x for r in roots if (x := git(r, "rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}"))), sha)
    hits = [c for c in p.all_changes() if any(v and (v.startswith(sha) or v == full)
                                               for v in all_commits(c))]
    if not hits:
        msg = next((x for r in roots if (x := git(r, "log", "-1", "--format=%B", full))), "")
        m = re.search(r"^Flowkit-Change:\s*(\S+)", msg, re.M)
        if m:
            try:
                hits = [p.get_change(m.group(1))]
            except FlowError:
                pass
    if not hits:
        raise FlowError(f"Không thấy thay đổi nào chứa commit {sha}.")
    for c in hits:
        print(f"{c.dir.name}  {c.status['title']}  ({STAGE_LABEL[c.status['stage']]})")


def cmd_use(a) -> None:
    p = Project(find_root())
    c = p.get_change(a.id)
    p.set_active(c)
    print(f"Đang làm: {c.dir.name} ({c.status['title']})")


def cmd_list(a) -> None:
    p = Project(find_root())
    active = p.active_name()
    rows = p.all_changes()
    if not rows:
        print("Chưa có thay đổi nào.")
    for c in rows:
        t = c.tasks()
        mark = "*" if c.dir.name == active else " "
        state = "Đã đóng" if c.closed else STAGE_LABEL[c.status['stage']]
        print(f"{mark} {c.dir.name:<36} lane {c.status['lane']}  {c.risk:<11} {state:<13} "
              f"task {t['done']}/{t['total']}  {c.status['title']}")


def cmd_path(a) -> None:
    p = Project(find_root())
    if a.what == "root":
        print(p.root)
        return
    if a.what == "constitution":
        print(p.dir / "constitution.md")
        return
    if a.what == "config":
        print(p.dir / "config.json")
        return
    c = p.get_change(a.change)
    print(c.dir / a.what if a.what else c.dir)


def cmd_template(a) -> None:
    """In template, thay {{title}}. Claude dùng để biết khung cần điền."""
    p = Project(find_root())
    name = a.name if a.name.endswith(".md") else a.name + ".md"
    path = TEMPLATES / name
    if not path.is_file():
        raise FlowError(f"Không có template {name}")
    title = ""
    try:
        title = p.get_change(a.change).status["title"]
    except FlowError:
        pass
    print(read_text(path).replace("{{title}}", title))


def status_dict(c: Change) -> dict:
    return {
        "change": c.dir.name, "title": c.status["title"], "lane": c.status["lane"],
        "stage": c.status["stage"], "stages": c.stages(), "dir": str(c.dir),
        "tasks": {k: v for k, v in c.tasks().items() if k != "items"},
        "approvals": c.status.get("approvals", []),
        "checks": [{k: v for k, v in ch.items() if k != "tail"} for ch in c.status.get("checks", [])],
        "missing_for_current_stage": c.artifact_problems(c.status["stage"]),
        "blocked_by": c.start_blockers(c.status["stage"]),
        "practices": active_practices(c, c.status["stage"]),
        "next": c.next_step(),
        "code_root": str(c.code_root),
        "pr": c.status.get("pr"), "pr_state": c.status.get("pr_state"),
        "acceptance_lock": bool(c.status.get("acceptance_lock")),
        "risk": c.risk, "risk_review": c.risk_def().get("review"), "risk_problems": risk_problems(c),
        "commits": c.status.get("commits") or {}, "repos": c.status.get("repos") or [],
        "repo_state": c.status.get("repo_state") or {}, "links": c.status.get("links") or [],
        "fixes": c.status.get("fixes"), "triage": c.status.get("triage"), "closed": c.status.get("closed"),
        "review_policy": review_policy(c), "review_mode": review_mode(c.project),
        "clock": clock_info(),
        "choices_open": (choice_state(c) or {}).get("open") or [],
    }


# ---------------------------------------------------------------- đồng hồ (runner)

def _env_time(name: str) -> "dt.datetime | None":
    v = os.environ.get(name)
    try:
        return dt.datetime.fromisoformat(v) if v else None
    except ValueError:
        return None


def clock_info() -> dict | None:
    """Thời gian và giới hạn thật của lượt chạy, do runner đặt qua biến môi trường. None khi làm tay."""
    started, turn_end, night_end = (_env_time(n) for n in ("FLOWKIT_STARTED", "FLOWKIT_TURN_DEADLINE", "FLOWKIT_DEADLINE"))
    if not turn_end:
        return None
    t = dt.datetime.now()
    mins = lambda x: max(0, int((x - t).total_seconds() // 60)) if x else None
    return {"now": t.strftime("%H:%M"), "turn_started": started.strftime("%H:%M") if started else None,
            "elapsed_min": int((t - started).total_seconds() // 60) if started else None,
            "turn_deadline": turn_end.strftime("%H:%M"), "turn_left_min": mins(turn_end),
            "night_deadline": night_end.strftime("%H:%M") if night_end else None, "night_left_min": mins(night_end),
            "max_turns": os.environ.get("FLOWKIT_MAX_TURNS"), "budget_left_usd": os.environ.get("FLOWKIT_BUDGET_LEFT")}


def clock_text(k: dict | None) -> str:
    if not k:
        return "Không chạy trong runner: không có giới hạn thời gian từ flowkit."
    out = f"Bây giờ {k['now']}"
    if k["elapsed_min"] is not None:
        out += f", lượt này đã chạy {k['elapsed_min']} phút"
    out += f"; còn {k['turn_left_min']} phút (tới {k['turn_deadline']})"
    if k["night_deadline"]:
        out += f"; cả đêm còn {k['night_left_min']} phút (tới {k['night_deadline']})"
    if k["max_turns"]:
        out += f"; tối đa {k['max_turns']} lượt tool"
    if k["budget_left_usd"]:
        out += f"; ngân sách còn {k['budget_left_usd']} USD"
    return out + "."


def cmd_clock(a) -> None:
    print(clock_text(clock_info()))


def cmd_status(a) -> None:
    p = Project(find_root())
    c = p.get_change(a.change)
    s = status_dict(c)
    if a.json:
        print(json.dumps(s, ensure_ascii=False, indent=2))
        return
    bar = []
    for st in c.stages():
        if st == s["stage"]:
            bar.append(f"[{STAGE_LABEL[st]}]")
        elif c.stages().index(st) < c.stages().index(s["stage"]):
            bar.append(f"✓{STAGE_LABEL[st]}")
        else:
            bar.append(STAGE_LABEL[st])
    print(f"{s['change']} · lane {s['lane']} · rủi ro {s['risk']} · {s['title']}")
    print("  " + " → ".join(bar))
    if s["risk_review"]:
        print(f"  người soát: {s['risk_review']}")
    if s["triage"]:
        print(f"  sự cố: {TRIAGE.get(s['triage'].get('decision'), 'chờ phân loại')}")
    if s["fixes"]:
        print(f"  sửa lỗi của: {s['fixes']}")
    cm = s["commits"]
    if cm:
        print("  commit: " + ", ".join(f"{k} {v[:10]}" for k, v in cm.items() if v))
    for name, st in c.status.get("repo_state", {}).items():
        if name in c.status["repos"]:
            print(f"  repo {name}: {st.get('url') or 'chưa có PR'}" + (f" · {st['pr_state']}" if st.get("pr_state") else "")
                  + f" → {st.get('target') or '?'}")
    if not c.hub and hub_repos(p):
        print("  ! tạo trước khi có hub: chưa theo dõi repo con. Khai từng repo: flow.py repo-add <repo>")
    for ln in s["links"]:
        print(f"  link {ln['kind']}: {ln['url']}")
    print(f"  task {s['tasks']['done']}/{s['tasks']['total']}")
    for ap in s["approvals"]:
        print(f"  duyệt {ap['file']}: {ap['status']}" + (f" bởi {ap['by']}" if ap.get("by") else ""))
    for ch in s["checks"]:
        print(f"  check {ch['name']}: {ch['status']}")
    if s["missing_for_current_stage"]:
        print("  còn thiếu: " + "; ".join(s["missing_for_current_stage"]))
    if s["blocked_by"]:
        print("  bị chặn: " + "; ".join(s["blocked_by"]))
    if s["choices_open"]:
        print(f"  chờ người chọn: {', '.join(s['choices_open'])} (choices.md)")
    print(f"  bước tiếp: {s['next']['text']}")
    if s["next"]["prompt"]:
        print(f"  prompt:    {s['next']['prompt']}")
    if s["clock"]:
        print(f"  thời gian: {clock_text(s['clock'])}")
    if night_branch(c) and not os.environ.get("FLOWKIT_CHANGE"):
        same, diff = leftover_docs(c.project, c)
        if diff:
            print(f"  nhánh đêm: {len(diff)} file tài liệu mới hơn bản trên {c.status['branch']}: flow.py night sync {c.id}")
        elif same:
            print(f"  nhánh đêm: trước khi merge/pull {c.status['branch']}, chạy flow.py night tidy {c.id}")


def cmd_gate(a) -> None:
    """Thoát 0 nếu được phép làm bước `stage` bây giờ, 1 nếu bị chặn."""
    p = Project(find_root())
    c = p.get_change(a.change)
    cur = c.status["stage"]
    if a.stage != cur:
        print(f"CHẶN: thay đổi đang ở '{cur}', không phải '{a.stage}'. Bước tiếp: {c.next_step()['prompt']}")
        sys.exit(1)
    b = c.start_blockers(cur)
    if b:
        print("CHẶN: " + "; ".join(b))
        sys.exit(1)
    print(f"OK: được làm bước {cur} · mức rủi ro {c.risk}: {c.risk_def().get('review', '')}")
    if c.hub and cur in ("build", "review"):
        print(f"Hub: thay đổi chạm {', '.join(c.status['repos'])}. Xem toàn bộ diff: flow.py diff --change {c.dir.name}")
        for x in hub_outside(c):
            print(f"! repo CHƯA khai cũng có file đổi từ lúc tạo thay đổi: {x}. Thuộc thay đổi này thì: flow.py repo-add <repo>")
    if cur == "review":
        pol = review_policy(c)
        if pol:
            print(f"Chính sách review của nhóm: {pol}. Đưa cho reviewer; review.md phải có mục '## Theo REVIEW.md' "
                  "(từng luật: đạt / không đạt / không áp dụng).")
        if review_mode(p) == "shadow":
            print("review.mode = shadow: phát hiện của reviewer độc lập ghi vào shadow-review.md, KHÔNG sửa theo; "
                  "verdict dựa trên self-review và check.")
    if cur == "pr" and not c.hub and not night_branch(c):
        # nhánh chỉ tách ở bước này: ghi lại để pr-sync tìm đúng PR
        b = git(p.root, "branch", "--show-current")
        if b and b != c.status.get("branch"):
            c.status["branch"] = b
            c.save()
    if cur == "pr" and c.hub:
        print("Hub: xem trước bằng flow.py pr-plan (chưa đẩy gì), rồi flow.py pr-push <mã> khi người dùng đồng ý.")
    elif cur == "pr" and pr_engine(p) == "ship":
        print("pr.engine = ship: người dùng gõ /ship để mở PR (Claude không gọi được), /steward để theo dõi; "
              "sau đó flow.py pr-sync tự tìm PR theo nhánh.")
    if cur == "review" and practice_on(c, "ui-verify"):
        uf, ui = ui_files(c), ui_cfg(p)
        if uf:
            print(f"ui-verify: diff đổi {len(uf)} file giao diện ({', '.join(uf[:5])}{'...' if len(uf) > 5 else ''}). "
                  f"Lưu ảnh vào {c.dir / 'ui'}/. Chạy app: {ui['start'] or '(chưa khai báo ui_verify.start)'}; "
                  f"URL: {ui['url'] or '(chưa khai báo ui_verify.url)'}.")
        else:
            print("ui-verify: diff không đổi file giao diện, bỏ qua.")
    prs = active_practices(c, cur)
    if prs:
        print("Practice đang bật (gọi skill tương ứng bằng Skill tool, theo thứ tự):")
    for pr in prs:
        print("  " + practice_line(pr, p.root))


def cmd_done(a) -> None:
    p = Project(find_root())
    c = p.get_change(a.change)
    stage = a.stage or c.status["stage"]
    probs = c.mark_done(stage, force=a.force)
    if probs:
        print(f"CHƯA XONG bước {stage}:")
        for x in probs:
            print(f"  - {x}")
        sys.exit(1)
    c = p.get_change(c.dir.name)
    print(f"Xong bước {stage}. Giờ ở: {c.status['stage']}.")
    w = c.waiting()
    for x in w:
        print(f"  chờ {x['who']} {x['what']}")
    n = c.next_step()
    print(f"  bước tiếp: {n['text']}" + (f"  ({n['prompt']})" if n["prompt"] else ""))


def set_approval(p: Project, change_id: str | None, file: str, status: str, by: str | None, note: str | None) -> Change:
    c = p.get_change(change_id)
    file = file if file.endswith(".md") else file + ".md"
    a = c.approval(file)
    if a is None:
        raise FlowError(f"{file} không có yêu cầu duyệt nào trong {c.dir.name}")
    a.update({"status": status, "by": by or p.user(), "at": now(), "note": note})
    c.event(status, file=file, by=a["by"])
    if file == "plan.md":
        if status == "approved":
            files = acceptance_files(c)
            if files:
                c.status["acceptance_lock"] = {"at": now(), "by": a["by"], "files": files}
        else:
            c.status.pop("acceptance_lock", None)
    c.save()
    return c


def cmd_approve(a) -> None:
    p = Project(find_root())
    c = set_approval(p, a.change, a.file, "approved", a.by, a.note)
    print(f"Đã duyệt {a.file} của {c.dir.name}. Bước tiếp: {c.next_step()['text']}")


def cmd_reject(a) -> None:
    p = Project(find_root())
    c = set_approval(p, a.change, a.file, "changes_requested", a.by, a.note)
    # quay lại bước của file đó để sửa
    back = FILE_STAGE.get(a.file if a.file.endswith(".md") else a.file + ".md")
    if back and STAGES.index(c.status["stage"]) > STAGES.index(back):
        c.status["stage"] = back
        c.status.setdefault("history", {}).setdefault(back, {})["start"] = now()
        c.status["history"][back].pop("end", None)
        c.event("enter", stage=back)
        c.save()
    print(f"Đã yêu cầu sửa {a.file}: {a.note}")


def human_waits(c: "Change") -> list[str]:
    """Việc của thay đổi đang chờ người bấm trên board: duyệt, chọn, phân loại sự cố."""
    if c.closed:
        return []
    out = [w["what"] for w in c.waiting() if w["kind"] in ("approval", "choice")]
    tri = c.status.get("triage")
    if tri and not tri.get("decision") and c.status["stage"] == "intent" and not c.artifact_problems("intent"):
        out.append("phân loại sự cố")
    return out


def wait_file(c: "Change") -> Path:
    return c.project.dir / f"wait-{c.dir.name}.tmp"  # *.tmp đã nằm trong .flow/.gitignore


def being_waited(c: "Change") -> bool:
    """Có phiên Claude nào đang chạy `flow.py wait` cho thay đổi này không."""
    try:
        pid = int(read_text(wait_file(c)))
        if pid <= 0:
            return False
        os.kill(pid, 0)
        return True
    except PermissionError:
        return True
    except (ValueError, OSError):
        return False


def cmd_wait(a) -> None:
    """Claude chạy nền lệnh này khi tới cổng của người. Người bấm trên board (hoặc gõ lệnh) thì lệnh thoát, Claude Code
    báo lại cho phiên và Claude làm tiếp. Chỉ đọc trạng thái, không duyệt thay ai."""
    p = Project(find_root())
    c = p.get_change(a.change)
    cid = c.dir.name
    if os.environ.get("FLOWKIT_RUN_DIR") or os.environ.get("FLOWKIT_CHANGE"):
        print("Đang chạy đêm: không chờ người. Dừng ở cổng này.")
        return
    f, me = wait_file(c), str(os.getpid())
    f.write_text(me)
    end = time.monotonic() + a.hours * 3600
    try:
        while True:
            try:
                c = Project(p.root).get_change(cid)
                left = human_waits(c)
            except ValueError:  # đọc đúng lúc file đang được sửa tay
                left = ["?"]
            if read_text(f) != me:
                print(f"{cid}: một phiên khác đã nhận chờ thay cho phiên này. Dừng, không làm tiếp.")
                return
            if not left:
                break
            if time.monotonic() > end:
                print(f"{cid}: hết {a.hours:g} giờ mà chưa có phản hồi ({'; '.join(left)}). Dừng, không làm tiếp.")
                return
            time.sleep(1)
    finally:
        if read_text(f) == me:
            f.unlink(missing_ok=True)
    print(f"{cid}: người dùng đã phản hồi.")
    for ap in c.status.get("approvals", []):
        what = {"approved": "đã duyệt", "changes_requested": "yêu cầu sửa"}.get(ap["status"])
        if what:
            print(f"  {ap['file']}: {what}" + (f", ghi chú: {ap['note']}" if ap.get("note") else ""))
    if c.closed or (c.status.get("triage") or {}).get("decision") in ("schedule", "dismiss"):
        print("Không làm tiếp: " + c.next_step()["text"])
        return
    print(f"Làm tiếp ngay theo /flowkit:next {cid}. Bước tiếp: {c.next_step()['text']}")


def select_checks(p: "Project", only=None, fast: bool = False, quiet: bool = False,
                  c: "Change | None" = None) -> list[dict]:
    checks = list(p.config.get("stack", {}).get("checks", []))
    acc = acceptance_cfg(p)
    if acc.get("cmd") and not any(x["name"] == "acceptance" for x in checks):
        checks.append({"name": "acceptance", "cmd": acc["cmd"], "fast": acc.get("fast", True)})
    if only:
        checks = [x for x in checks if x["name"] in only]
    elif c is not None and c.hub:  # bỏ check của repo con mà thay đổi không chạm; check không có cwd là check chung
        other = set(hub_repos(p)) - set(c.status["repos"])
        checks = [x for x in checks if not (Path(x.get("cwd") or ".").parts or ("",))[0] in other]
    if fast:
        f = [x for x in checks if x.get("fast")]
        if f:
            checks = f
        elif not quiet:
            print('(không check nào đánh dấu "fast": true, chạy hết)')
    return checks


def run_checks(c: "Change", checks: list[dict], out=sys.stdout) -> bool:
    """Chạy check trong thư mục code của thay đổi, ghi kết quả vào status.json. Trả True nếu có check fail."""
    results = {r["name"]: r for r in c.status.get("checks", [])}
    failed = False
    for ch in checks:
        cwd = c.code_root / ch.get("cwd", ".")
        print(f"$ {ch['cmd']}", file=out, flush=True)
        try:
            r = subprocess.run(ch["cmd"], shell=True, cwd=cwd, capture_output=True, text=True,
                               timeout=ch.get("timeout", 900))
            code, output = r.returncode, (r.stdout + r.stderr)
        except subprocess.TimeoutExpired as e:
            code, output = 124, f"timeout sau {e.timeout}s"
        tail = "\n".join(output.strip().splitlines()[-40:])
        status = "pass" if code == 0 else "fail"
        failed |= code != 0
        results[ch["name"]] = {"name": ch["name"], "cmd": ch["cmd"], "status": status, "code": code, "at": now(), "tail": tail}
        print(f"  → {status} (exit {code})", file=out)
        if code != 0:
            print("    " + "\n    ".join(tail.splitlines()[-15:]), file=out)
    c.status["checks"] = list(results.values())
    c.save()
    return failed


def cmd_check(a) -> None:
    p = Project(find_root())
    c = p.get_change(a.change)
    checks = select_checks(p, a.only, a.fast, c=c)
    if not checks:
        print("Config chưa khai báo check nào (stack.checks trong .flow/config.json).")
        return
    sys.exit(1 if run_checks(c, checks) else 0)


def cmd_pr(a) -> None:
    p = Project(find_root())
    c = p.get_change(a.change)
    if c.status["stage"] not in ("pr", "merged"):
        raise FlowError(f"{c.dir.name} đang ở bước {STAGE_LABEL[c.status['stage']]}. PR là bước cuối: xong build và review "
                        f"rồi mới gắn. Bước tiếp: {c.next_step()['prompt']}")
    if c.hub:
        if not a.repo:
            raise FlowError(f"Thay đổi có nhiều repo: thêm --repo <{'|'.join(c.status['repos'])}>")
        st, _ = split_repo(c, f"{a.repo}=x", "=")
        if not re.match(r"https?://", a.url):
            raise FlowError("Link PR phải bắt đầu bằng https://")
        st.update(url=a.url, planned=True)
        st.setdefault("pr_state", "OPEN")
        sum_prs(c)
        c.event("pr_opened", url=a.url, repo=a.repo)
        c.save()
        print(f"Đã gắn PR {a.url} cho {a.repo}.")
        return
    if c.status.get("pr") != a.url:
        c.event("pr_opened", url=a.url)
    c.status["pr"] = a.url
    c.status.setdefault("pr_state", "OPEN")
    c.save()
    print(f"Đã gắn PR {a.url}. Thay đổi ở lại bước Pull request cho tới khi PR được merge "
          f"(flow.py pr-sync, hoặc flow.py merged).")


def _finish_pr(c: "Change", human: bool = False) -> None:
    if c.status["stage"] == "pr":
        if c.hub:  # mốc sắp bị xoá: giữ lại số liệu cho brief
            c.status["facts_final"] = brief_facts(c)
        c.event("merged", commit=(c.status.get("commits") or {}).get("merge"))
        # hub: người đánh dấu xong được cả khi không repo nào cần PR (code đã có sẵn trên nhánh đích)
        probs = c.mark_done("pr", force=human and c.hub and not c.start_blockers("pr"))
        if probs:
            raise FlowError("; ".join(probs))
        if c.hub:
            drop_refs(c)
            tidy_hint(c)


def cmd_merged(a) -> None:
    p = Project(find_root())
    c = p.get_change(a.change)
    if c.status["stage"] != "merged":
        if c.status["stage"] != "pr":
            raise FlowError(f"Đang ở '{c.status['stage']}', chỉ đánh dấu merged khi đang ở bước Pull request.")
        if c.hub:
            if a.commit and not a.repo:
                raise FlowError("--commit ở hub cần kèm --repo.")
            sts = [split_repo(c, f"{a.repo}=x", "=")[0]] if a.repo else [st for _, _, st in hub_targets(c) if st.get("planned")]
            for st in sts:
                st.update(pr_state="MERGED", **({"merge": a.commit} if a.commit else {}))
            sum_prs(c)
            c.save()
            if sts and c.status["pr_state"] != "MERGED":
                left = [n for n, _, st in hub_targets(c) if st.get("planned") and st.get("pr_state") != "MERGED"]
                print(f"{c.dir.name}: còn chờ {', '.join(left)}.")
                return
        c.status["pr_state"] = "MERGED"
        c.status["merged_by"] = a.by or p.user()
        if a.commit and not c.hub:
            c.status.setdefault("commits", {})["merge"] = git(p.root, "rev-parse", a.commit) or a.commit
        _finish_pr(c, human=True)
    print(f"{c.dir.name} đã merged.")


PASS_STATES = {"SUCCESS", "NEUTRAL", "SKIPPED"}
PENDING_STATES = {"", "PENDING", "QUEUED", "IN_PROGRESS", "EXPECTED", "WAITING", "REQUESTED"}


def rollup(data: dict) -> list[dict]:
    checks = []
    for e in data.get("statusCheckRollup") or []:
        name = e.get("name") or e.get("context") or "?"
        st = (e.get("conclusion") or e.get("state") or e.get("status") or "").upper()
        # job bị bỏ qua cũng tính là qua (theo cách GitHub đếm)
        checks.append({"name": name, "status": "pass" if st in PASS_STATES else
                       "pending" if st in PENDING_STATES else "fail", "raw": st})
    return checks


def sync_hub(c: "Change") -> None:
    if c.status["stage"] != "pr":
        print(f"{c.dir.name}: đang ở bước {STAGE_LABEL[c.status['stage']]}, chưa có gì để đồng bộ.")
        return
    for name, root, st in hub_targets(c):
        if st.get("planned") and not st.get("url") and st.get("pr_state") != "MERGED":
            print(f"{c.dir.name} · {name}: chưa có PR. Chạy lại flow.py pr-plan")
        if not st.get("url") or st.get("pr_state") == "MERGED":
            continue
        try:
            data = json.loads(ghx(root, "pr", "view", st["url"], "--json",
                                  "state,statusCheckRollup,headRefOid,mergeCommit,baseRefName") or "{}")
        except (FlowError, ValueError) as e:
            print(f"{c.dir.name}: {e}")
            continue
        st.update(pr_state=(data.get("state") or "").upper(), pr_checks=rollup(data))
        if data.get("baseRefName"):
            st["target"] = data["baseRefName"]
        if (data.get("mergeCommit") or {}).get("oid"):
            st["merge"] = data["mergeCommit"]["oid"]
        if data.get("headRefOid") and st.get("commit") and data["headRefOid"] != st["commit"]:
            print(f"  ! {name}: nhánh PR có commit không phải do flowkit đẩy")
        if st["pr_state"] == "MERGED" and (late := late_edits(c, name, root, st)):
            print(f"  ! {name}{late}")
        bad = [x["name"] for x in st["pr_checks"] if x["status"] == "fail"]
        print(f"{c.dir.name} · {name}: PR {st['pr_state']}, CI: " + (f"fail {', '.join(bad)}" if bad else
              f"{sum(x['status'] == 'pass' for x in st['pr_checks'])}/{len(st['pr_checks'])} pass"))
    sum_prs(c)
    c.status["pr_synced"] = now()
    c.save()
    if c.status["pr_state"] == "MERGED":
        _finish_pr(c)
        print(f"  → {c.dir.name} đã merged.")


def cmd_pr_sync(a) -> None:
    """Đọc trạng thái PR và CI qua gh. Merged thì tự chuyển sang Merged."""
    p = Project(find_root())
    targets = [p.get_change(a.change)] if a.change else [c for c in p.all_changes() if c.status["stage"] == "pr"]
    if not targets:
        print("Không có thay đổi nào đang chờ PR.")
        return
    if not shutil.which("gh"):
        raise FlowError("Chưa cài gh (GitHub CLI). Khi PR đã merge, chạy: flow.py merged --change <id>")
    for c in targets:
        if c.hub:
            try:
                sync_hub(c)
            except FlowError as e:
                if a.change:
                    raise
                print(f"{c.dir.name}: {e}")
            continue
        url = c.status.get("pr")
        ref = url or c.status.get("branch")
        if not ref:
            print(f"{c.dir.name}: chưa có link PR, cũng không biết nhánh")
            continue
        # chưa có link (vd PR do /ship mở): tìm PR theo nhánh của thay đổi
        r = subprocess.run(["gh", "pr", "view", ref, "--json", "url,state,statusCheckRollup,headRefOid,mergeCommit"],
                           cwd=p.root, capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            print(f"{c.dir.name}: gh lỗi: {r.stderr.strip()[:300]}")
            continue
        data = json.loads(r.stdout or "{}")
        if not url and data.get("url"):
            c.status["pr"] = data["url"]
            c.event("pr_opened", url=data["url"])
            print(f"{c.dir.name}: tìm thấy PR {data['url']} theo nhánh {ref}")
        cm = c.status.setdefault("commits", {})
        if data.get("headRefOid"):
            cm["head"] = data["headRefOid"]
        if (data.get("mergeCommit") or {}).get("oid"):
            cm["merge"] = data["mergeCommit"]["oid"]
        checks = rollup(data)
        c.status["pr_state"] = (data.get("state") or "").upper()
        c.status["pr_checks"] = checks
        c.status["pr_synced"] = now()
        c.save()
        bad = [x["name"] for x in checks if x["status"] == "fail"]
        print(f"{c.dir.name}: PR {c.status['pr_state']}, CI: "
              + (f"fail {', '.join(bad)}" if bad else f"{sum(x['status'] == 'pass' for x in checks)}/{len(checks)} pass"))
        if c.status["pr_state"] == "MERGED":
            _finish_pr(c)
            print(f"  → {c.dir.name} đã merged.")


def cmd_acceptance(a) -> None:
    """Liệt kê test nghiệm thu, trạng thái khoá; --red: chạy và xác nhận chúng đang đỏ trước khi code."""
    p = Project(find_root())
    c = p.get_change(a.change)
    acc = acceptance_cfg(p)
    files = acceptance_files(c)
    print(f"Test nghiệm thu ({', '.join(acc['paths'])}) trong {c.code_root}: {len(files)} file")
    for f in files:
        print(f"  {f}")
    lock = c.status.get("acceptance_lock")
    print(f"Khoá: {'đã khoá lúc ' + lock['at'] + ' (' + str(len(lock['files'])) + ' file)' if lock else 'chưa khoá (khoá khi người duyệt plan.md)'}")
    for d in acceptance_drift(c):
        print(f"  ! {d}")
    if not a.red:
        return
    if not acc.get("cmd"):
        raise FlowError("Chưa khai báo acceptance.cmd trong .flow/config.json (lệnh chạy riêng test nghiệm thu).")
    if not files:
        raise FlowError("Chưa có file test nghiệm thu nào.")
    print(f"$ {acc['cmd']}", flush=True)
    try:
        r = subprocess.run(acc["cmd"], shell=True, cwd=c.code_root, capture_output=True, text=True, timeout=900)
        code, out = r.returncode, r.stdout + r.stderr
    except subprocess.TimeoutExpired:
        code, out = 124, "timeout"
    tail = "\n".join(out.strip().splitlines()[-15:])
    if code == 0:
        print("    " + tail.replace("\n", "\n    "))
        raise FlowError("Test nghiệm thu đang XANH khi chưa có code: chúng chưa kiểm được hành vi mới. Sửa test cho tới khi đỏ đúng lý do.")
    c.status["acceptance_red"] = {"at": now(), "code": code, "files": files, "tail": tail}
    c.save()
    print(f"  → đỏ (exit {code}), đã ghi nhận. Đọc output để chắc chắn đỏ vì thiếu hành vi, không phải lỗi cú pháp:")
    print("    " + tail.replace("\n", "\n    "))


def cmd_decide(a) -> None:
    p = Project(find_root())
    p.decisions_dir.mkdir(parents=True, exist_ok=True)
    nums = [int(f.name[:4]) for f in p.decisions_dir.glob("[0-9][0-9][0-9][0-9]-*.md")]
    num = f"{(max(nums) + 1) if nums else 1:04d}"
    path = p.decisions_dir / f"{num}-{slugify(a.title)}.md"
    tpl = read_text(TEMPLATES / "decision.md")
    tpl = tpl.replace("{{num}}", num).replace("{{title}}", a.title).replace("{{date}}", dt.date.today().isoformat())
    path.write_text(tpl, encoding="utf-8")
    try:
        c = p.get_change(a.change)
        c.status.setdefault("decisions", []).append(path.name)
        c.save()
    except FlowError:
        pass
    print(path)


def practice_phase(pr: dict) -> str:
    return pr.get("phase") or pr.get("stage") or "build"


def active_practices(c: Change, stage_or_phase: str) -> list[dict]:
    phases = STAGE_PHASES.get(stage_or_phase, [stage_or_phase])
    out = [pr for pr in effective_practices(c) if practice_phase(pr) in phases]
    return sorted(out, key=lambda pr: PHASES.index(practice_phase(pr)) if practice_phase(pr) in PHASES else 99)


def template_practices() -> dict:
    cfg = json.loads((TEMPLATES / "config.json").read_text(encoding="utf-8"))
    return {pr["id"]: pr for pr in cfg.get("practices", [])}


def tier_lanes(pr: dict, tier: str, lane_names: list[str]) -> list[str] | None:
    """Lane bật mặc định của practice theo tier. None = practice tự thêm, không có mặc định."""
    base = template_practices().get(pr["id"])
    if base is None:
        return None
    lanes, weight = list(base.get("lanes", [])), base.get("weight", "extra")
    if tier == "light":
        if weight == "heavy":
            lanes = []
        elif weight == "extra":
            lanes = [l for l in lanes if l == "L"]
    elif tier == "strict" and weight == "heavy" and "L" in lanes and "M" not in lanes:
        lanes = lanes + ["M"]
    return [l for l in lane_names if l in lanes]


def skill_ref(name: str) -> str:
    """Tên gọi bằng Skill tool. 'project:<tên>' là skill của dự án (.claude/skills/<tên>/, gọi bằng tên trần);
    tên có ':' khác (vd 'ponytail:ponytail') là skill của plugin khác, giữ nguyên; còn lại là skill của flowkit."""
    if name.startswith("project:"):
        return name.split(":", 1)[1]
    return name if ":" in name else f"flowkit:{name}"


def practice_line(pr: dict, root: Path | None = None) -> str:
    skill = ""
    if pr.get("skill"):
        ref = skill_ref(pr["skill"])
        skill = f" [skill {ref}]"
        if pr["skill"].startswith("project:"):
            missing = root is not None and not (root / ".claude" / "skills" / ref / "SKILL.md").is_file()
            skill = f" [skill của dự án {ref}" + (f": CHƯA CÓ .claude/skills/{ref}/SKILL.md, báo người dùng" if missing else "") + "]"
    why = f" (bật do mức rủi ro {pr['by_risk']})" if pr.get("by_risk") else ""
    return f"- ({PHASE_LABEL.get(practice_phase(pr), practice_phase(pr))}) {pr['id']}: {pr['name']}: {pr['what']}{skill}{why}"


def cmd_practices(a) -> None:
    p = Project(find_root())
    c = p.get_change(a.change)
    stage = a.stage or c.status["stage"]
    prs = active_practices(c, stage)
    if not prs:
        print(f"Lane {c.status['lane']} không bật practice nào cho {stage}.")
    for pr in prs:
        print(practice_line(pr, p.root))


def save_config(p: Project) -> None:
    write_json(p.dir / "config.json", p.config)


def set_practice(p: Project, pid: str, lane: str, on: bool | None) -> dict:
    lanes = list(p.config.get("lanes", {}))
    if lane not in lanes:
        raise FlowError(f"Không có lane {lane}")
    pr = next((x for x in p.config.get("practices", []) if x["id"] == pid), None)
    if pr is None:
        base = template_practices().get(pid)
        if base is None:
            raise FlowError(f"Không có practice '{pid}'")
        pr = {**base, "lanes": []}
        p.config.setdefault("practices", []).append(pr)
    cur = set(pr.get("lanes", []))
    if on is None:  # reset
        d = tier_lanes(pr, p.config.get("tier", "standard"), lanes)
        want = lane in (d or [])
    else:
        want = on
    (cur.add if want else cur.discard)(lane)
    pr["lanes"] = [l for l in lanes if l in cur]
    save_config(p)
    return pr


def apply_tier(p: Project, tier: str) -> None:
    if tier not in TIERS:
        raise FlowError(f"tier phải là: {', '.join(TIERS)}")
    lanes = list(p.config.get("lanes", {}))
    have = {x["id"] for x in p.config.get("practices", [])}
    for pid, base in template_practices().items():
        if pid not in have:
            p.config.setdefault("practices", []).append({**base})
    for pr in p.config.get("practices", []):
        d = tier_lanes(pr, tier, lanes)
        if d is not None:
            pr["lanes"] = d
    p.config["tier"] = tier
    save_config(p)


def set_setting(p: Project, key: str, value: str) -> None:
    if key == "size" and value not in p.config.get("lanes", {}):
        raise FlowError(f"size phải là một lane: {', '.join(p.config.get('lanes', {}))}")
    if key == "pace" and value not in PACES:
        raise FlowError(f"pace phải là: {', '.join(PACES)}")
    if key == "tier":
        return apply_tier(p, value)
    p.config[key] = value
    save_config(p)


def cmd_practice(a) -> None:
    p = Project(find_root())
    pr = set_practice(p, a.id, a.lane.upper(), True if a.on else False if a.off else None)
    print(f"{pr['id']}: bật cho lane {', '.join(pr['lanes']) or '(không lane nào)'}")


def cmd_tier(a) -> None:
    p = Project(find_root())
    apply_tier(p, a.name)
    print(f"Đã áp tier {a.name}: {TIERS[a.name]}")


def cmd_set(a) -> None:
    p = Project(find_root())
    set_setting(p, a.key, a.value)
    print(f"{a.key} = {a.value}")


# ---------------------------------------------------------------- gợi ý cấu hình (in ra để người dùng tự dán)

# Lệnh đẩy code của mọi repo con ở hub. Tên lệnh riêng để rule khớp chắc; pr-plan chỉ xem nên không hỏi.
PR_PUSH_RULE = "Bash(*flow.py pr-push*)"


def suggested_permissions(p: "Project") -> dict:
    deny = [
        # bí mật
        "Read(./.env)", "Read(./.env.*)", "Read(./**/.env)", "Read(./**/.env.*)",
        # git: thao tác không lấy lại được
        "Bash(git * --hard*)", "Bash(git clean *)", "Bash(git checkout -- *)", "Bash(git stash drop *)",
        "Bash(git push --force*)", "Bash(git push -f*)", "Bash(gh pr merge *)", "Bash(gh api *merge*)",
        # A2: Claude không tự duyệt, không lách cổng
        "Bash(*flow.py approve*)", "Bash(*flow.py reject*)", "Bash(*flow.py night approve*)",
        "Bash(*flow.py night reject*)", "Bash(*flow.py merged*)", "Bash(*flow.py*--force*)",
        # hạ mức rủi ro / lane, phân loại sự cố, đặt mốc số đo: quyết định của người
        "Bash(*flow.py*--lower*)", "Bash(*flow.py triage*)", "Bash(*flow.py metrics*--save-baseline*)",
        # chọn quyết định trong choices.md: người chọn, Claude chỉ trình bày
        "Bash(*flow.py pick*)",
        # A4: trạng thái chỉ flow.py được ghi; cấu hình quyền và hook không được tự sửa
        "Edit(./.flow/changes/*/status.json)", "Edit(./.flow/runs/**)", "Edit(./.flow/local.json)",
        "Edit(./.flow/metrics/**)", "Edit(./.flow/evals/runs/**)",
        "Edit(./.claude/settings.json)", "Edit(./.claude/settings.local.json)", "Edit(./.claude/hooks/**)",
    ]
    # Đăng ra ngoài máy (artifact): hỏi người từng lần. Không dùng deny vì deny chặn cả /flowkit:share.
    ask = ["Bash(git push *)", PR_PUSH_RULE, *PUBLISH_TOOLS, *PUBLISH_GLOBS]
    return {"permissions": {"deny": deny, "ask": ask}}


def merge_settings(old: dict, add: dict) -> dict:
    out = json.loads(json.dumps(old))
    perms = out.setdefault("permissions", {})
    for key, rules in add["permissions"].items():
        cur = perms.setdefault(key, [])
        cur.extend(r for r in rules if r not in cur)
    return out


CI_SETUP = {
    "node": ["      - uses: actions/setup-node@v4", "        with: { node-version: 22, cache: npm }", "      - run: npm ci"],
    "node-pnpm": ["      - uses: pnpm/action-setup@v4", "      - uses: actions/setup-node@v4",
                  "        with: { node-version: 22, cache: pnpm }", "      - run: pnpm install --frozen-lockfile"],
    "python": ["      - uses: actions/setup-python@v5", "        with: { python-version: '3.12' }",
               "      - run: pip install -e . || pip install -r requirements.txt"],
    "go": ["      - uses: actions/setup-go@v5", "        with: { go-version: stable }"],
    "php": ["      - uses: shivammathur/setup-php@v2", "        with: { php-version: '8.3', coverage: none }",
            "      - run: composer install --no-interaction --prefer-dist --no-progress"],
    "laravel": ["      - uses: shivammathur/setup-php@v2", "        with: { php-version: '8.3', coverage: none }",
                "      - run: composer install --no-interaction --prefer-dist --no-progress",
                "      - run: cp .env.example .env && php artisan key:generate --no-interaction"],
}


def suggest_ci(p: "Project") -> str:
    stack = p.config.get("stack", {})
    setup = CI_SETUP.get(stack.get("name"), ["      # TODO: thêm bước cài môi trường cho stack " + str(stack.get("name"))])
    q = lambda v: json.dumps(str(v), ensure_ascii=False)  # chuỗi JSON là chuỗi YAML hợp lệ, tránh "true", "!"...
    steps = [f"      - name: {q(ch['name'])}\n        run: {q(ch['cmd'])}" + (f"\n        working-directory: {q(ch['cwd'])}" if ch.get("cwd") else "")
             for ch in select_checks(p, quiet=True)]
    return "\n".join([
        "# .github/workflows/flowkit-check.yml",
        "# Chạy cùng bộ check với flow.py trên MỌI pull request. Không đặt điều kiện, không cấp secret deploy.",
        "name: flowkit-check", "on:", "  pull_request:", "  push:", "    branches: [main]",
        "permissions:", "  contents: read", "jobs:", "  check:", "    runs-on: ubuntu-latest", "    steps:",
        "      - uses: actions/checkout@v4", *setup, *(steps or ["      - run: echo 'Chưa có stack.checks' && exit 1"]),
    ])


def suggest_codeowners(p: "Project") -> str:
    acc = [x.replace("/**", "/").replace("**", "") for x in acceptance_cfg(p)["paths"]]
    paths = ["/.github/", "/.claude/", "/.flow/config.json", "/.flow/constitution.md", "/.flowkit/",
             *[("/" + x.lstrip("/")) for x in acc]]
    return "\n".join(["# .github/CODEOWNERS  (thay @your-github-user bằng tài khoản thật)",
                      *[f"{x:<32} @your-github-user" for x in paths]])


def cmd_suggest(a) -> None:
    p = Project(find_root())
    what = a.what
    if what in ("settings", "all"):
        path = p.root / ".claude" / "settings.json"
        old = read_json(path, None)
        merged = merge_settings(old or {}, suggested_permissions(p))
        print(f"### 1. {path.relative_to(p.root)}  ({'GỘP với file đang có, dán đè cả file' if old else 'file mới'})")
        print("# Deny được kiểm trước ask và allow. Claude không chạy được các lệnh này, kể cả trong auto mode.")
        print("# Bạn vẫn duyệt được: nút trên board, hoặc gõ '! python3 <đường dẫn>/flow.py approve spec' trong Claude Code.")
        print("# Ask: Claude Code hỏi bạn mỗi lần, kể cả trong auto mode. Các mcp__...publish/edit là công cụ đăng artifact:")
        print("# /flowkit:share vẫn chạy được nhưng bạn phải bấm đồng ý từng lần đăng. mcp__*__ (glob ở tên server) tài liệu")
        print("# chưa nói rõ có khớp không, nên có cả tên đầy đủ. Kiểm bằng /permissions sau khi dán.")
        print(json.dumps(merged, ensure_ascii=False, indent=2))
        acc = [f"Edit(./{x})" for x in acceptance_cfg(p)["paths"]]
        print("\n### 1b. (Tuỳ chọn, C3) chặn Claude sửa test nghiệm thu bằng Edit/Write")
        print("# CHỈ thêm khi BẠN là người viết test nghiệm thu. Nếu Claude viết chúng ở bước Plan thì đừng thêm:")
        print("# flow.py đã khoá bằng mã băm khi bạn duyệt plan, sửa bằng cách nào cũng bị phát hiện ở done build.")
        print(json.dumps({"permissions": {"deny": acc}}, ensure_ascii=False, indent=2))
    if what in ("ci", "all"):
        print("\n### 2. CI (D4)")
        print(suggest_ci(p))
    if what in ("codeowners", "all"):
        print("\n### 3. CODEOWNERS (D4)")
        print(suggest_codeowners(p))
    if what in ("branch", "all"):
        print("\n### 4. Bảo vệ nhánh chính (GitHub → Settings → Rules)")
        for line in ["Bắt buộc qua pull request", "Bắt buộc job 'check' của flowkit-check xanh, nhánh phải cập nhật",
                     "Bắt buộc code owner review (làm một mình và merge không deploy thì có thể bỏ)",
                     "Bỏ approval cũ khi có commit mới", "Áp dụng cho cả admin, không ai trong danh sách bypass",
                     "Lưu ý: job bị skip được GitHub tính là pass"]:
            print(f"- {line}")
    if what in ("review", "all"):
        print("\n### 6. REVIEW.md: chính sách review của nhóm (dán vào gốc repo rồi sửa theo nhóm)")
        print("# Reviewer của flowkit (và /code-review) đọc file này. Có file này thì review.md phải có mục '## Theo REVIEW.md'.")
        print(read_text(TEMPLATES / "review-policy.md"))
    if what in ("cloud", "all"):
        print("\n### 5. Chạy đêm trên cloud")
        print("# Cloud không đọc ~/.claude/settings.json và không có plugin. Cần:")
        print("#  a) flow.py vendor  → chép flowkit vào .flowkit/ rồi commit")
        print("#  b) commit .claude/settings.json (mục 1) để deny rule áp dụng trên cloud (chỉ phiên một repo, ngoài Projects)")
        print("#  c) thêm Stop hook dưới đây vào .claude/settings.json (plugin hook không có trên cloud):")
        print(json.dumps({"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "python3",
              "args": ["${CLAUDE_PROJECT_DIR}/.flowkit/scripts/flow.py", "stop-check"], "timeout": 300}]}]}},
              ensure_ascii=False, indent=2))
        print("#  d) push nhánh trước khi chạy, bảo vệ nhánh chính (mục 4)")


# ---------------------------------------------------------------- Stop hook

def cmd_stop_check(a) -> None:
    """Stop hook: đang Build, task xong hết mà check fail thì không cho Claude dừng (exit 2).

    Thoát 0 trong mọi trường hợp khác (không có .flow, đang chờ duyệt, còn task, đang hỏi người dùng...).
    Chặn quá `stop_hook.max_blocks` lần liền cho cùng một thay đổi thì nhả ra và ghi sổ vấn đề.
    """
    try:
        data = json.loads(sys.stdin.read() or "{}") if not sys.stdin.isatty() else {}
    except ValueError:
        data = {}
    if os.environ.get("FLOWKIT_STOP_HOOK") == "0":
        return
    try:
        p = Project(find_root(Path(data.get("cwd") or os.getcwd())))
        cfg = {"enabled": True, "max_blocks": 3, **(p.config.get("stop_hook") or {})}
        if not cfg["enabled"]:
            return
        c = p.get_change(os.environ.get("FLOWKIT_CHANGE"))
    except FlowError:
        return
    if c.status["stage"] != "build":
        return
    t = c.tasks()
    if not t["total"] or t["done"] < t["total"]:
        return  # còn task: Claude có thể đang dừng để hỏi, không ép
    log = open(os.devnull, "w")
    failed = run_checks(c, select_checks(p, fast=True, quiet=True, c=c), out=log)
    reasons = [f"check fail: {x['name']}\n{x.get('tail', '')[-1500:]}" for x in c.status.get("checks", [])
               if x["status"] != "pass"] if failed else []
    reasons += acceptance_drift(c)
    local = read_json(p.local_path, {}) or {}
    blocks = local.setdefault("stop_blocks", {})
    if not reasons:
        if blocks.pop(c.dir.name, None) is not None:
            write_json(p.local_path, local)
        return
    n = blocks.get(c.dir.name, 0) + 1
    if n > cfg["max_blocks"]:
        blocks.pop(c.dir.name, None)
        write_json(p.local_path, local)
        add_issue(p, c, "kẹt", f"Stop hook đã chặn {cfg['max_blocks']} lần, check vẫn fail",
                  tried="Claude sửa theo output check sau mỗi lần chặn",
                  need="Xem output check trên board, sửa tay hoặc chỉnh lệnh check", detail=reasons[0][:800])
        print(f"flowkit: đã chặn {cfg['max_blocks']} lần, nhả ra. Đã ghi sổ vấn đề.", file=sys.stderr)
        return
    blocks[c.dir.name] = n
    write_json(p.local_path, local)
    print(f"flowkit ({c.dir.name}, lần {n}/{cfg['max_blocks']}): chưa được dừng. Mọi task đã [x] nhưng:", file=sys.stderr)
    for r in reasons:
        print("- " + r, file=sys.stderr)
    print("Sửa cho xanh rồi chạy lại flow.py check và flow.py done build.", file=sys.stderr)
    sys.exit(2)


# ---------------------------------------------------------------- hub: một thay đổi, nhiều repo con
# Hub là thư mục chứa .flow/ và nhiều git repo con (tên khai trong config "repos"). Lúc tạo thay đổi, flow.py chụp hiện
# trạng từng repo con (kể cả file chưa commit) làm mốc. Phần của thay đổi luôn là chênh lệch giữa hai ảnh chụp, nên việc
# dở có sẵn không lẫn vào review hay PR. Mọi thao tác dùng index tạm: không đụng file, index hay nhánh của repo con.

SHA = re.compile(r"[0-9a-f]{40,64}")
SNAP_REF = re.compile(r"refs/flowkit/[0-9a-f]{8}-\w+")
OWN_DIRS = (".flow/", ".flowkit/")
BIG_FILE = 50 * 1024 * 1024
LINKS_BLOCK = re.compile(r"\n*<!-- flowkit:links -->.*?<!-- /flowkit:links -->", re.S)
FLOWKIT_ID = {"GIT_AUTHOR_NAME": "flowkit", "GIT_AUTHOR_EMAIL": "flowkit@localhost",
              "GIT_COMMITTER_NAME": "flowkit", "GIT_COMMITTER_EMAIL": "flowkit@localhost"}


def gitb(root: Path, *args: str, timeout: int = 120, env: dict | None = None, inp: bytes | None = None) -> bytes:
    """Như git() nhưng lỗi hay quá giờ thì báo, không trả rỗng: ở hub, rỗng nghĩa là 'repo này không đổi gì'."""
    try:
        r = subprocess.run(["git", "-c", "core.quotepath=false", *args], cwd=root, capture_output=True, timeout=timeout,
                           input=inp, env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C", **(env or {})})
    except subprocess.TimeoutExpired:
        raise FlowError(f"{root.name}: git {args[0]} chạy quá {timeout} giây")
    except OSError as e:
        raise FlowError(f"{root.name}: không chạy được git: {e}")
    if r.returncode != 0:
        raise FlowError(f"{root.name}: git {args[0]} lỗi: {r.stderr.decode('utf-8', 'replace').strip()[-600:]}")
    return r.stdout


def gitx(root: Path, *args: str, **kw) -> str:
    return gitb(root, *args, **kw).decode("utf-8", "replace").strip()


def hub_repos(p: "Project") -> dict[str, Path]:
    """{tên: thư mục} các git repo con hợp lệ khai trong config. Rỗng: dự án một repo, `repos` chỉ là nhãn.
    So với listdir để tên phải là con trực tiếp và đúng cả chữ hoa/thường (macOS coi API và api là một)."""
    if getattr(p, "_hub", None) is None:
        have = set(os.listdir(p.root))
        p._hub = {n: p.root / n for n in p.config.get("repos") or []
                  if n in have and not (p.root / n).is_symlink() and (p.root / n / ".git").exists()}
    return p._hub


def path_hit(c: "Change", f: str, pats: list[str]) -> bool:
    """Khớp mẫu đường dẫn. Ở hub thử cả khi bỏ tiền tố repo, để mẫu 'app/Billing/**' vẫn khớp 'api/app/Billing/x'."""
    names = [f] + ([f.split("/", 1)[1]] if c.hub and "/" in f else [])
    return any(fnmatch.fnmatch(n, x) or (x.startswith("**/") and fnmatch.fnmatch(n, x[3:])) for n in names for x in pats)


def repo_busy(root: Path) -> str | None:
    gd = Path(gitx(root, "rev-parse", "--absolute-git-dir"))
    for f, what in (("MERGE_HEAD", "merge"), ("rebase-merge", "rebase"), ("rebase-apply", "rebase"),
                    ("CHERRY_PICK_HEAD", "cherry-pick"), ("REVERT_HEAD", "revert")):
        if (gd / f).exists():
            return f"đang {what} dở"
    return "còn file xung đột chưa xử lý (git status)" if gitx(root, "ls-files", "-u") else None


def snapshot(root: Path) -> str:
    """Cây git của cả thư mục làm việc (kể cả file chưa track, trừ file bị gitignore)."""
    idx = Path(gitx(root, "rev-parse", "--absolute-git-dir")) / "index"
    with tempfile.TemporaryDirectory() as d:
        env = {"GIT_INDEX_FILE": str(Path(d) / "index")}
        if idx.is_file():
            shutil.copy2(idx, env["GIT_INDEX_FILE"])
        gitb(root, "add", "-A", timeout=600, env=env)
        return gitx(root, "write-tree", env=env)


def keep_tree(root: Path, ref: str, tree: str, parent: str) -> str:
    """Bọc một cây thành commit dưới ref ẩn, để git gc không dọn mất."""
    sha = gitx(root, "commit-tree", tree, "-p", parent, "-m", "flowkit snapshot", env=FLOWKIT_ID)
    gitb(root, "update-ref", ref, sha)
    return sha


def tree_of(root: Path, sha: str) -> str:
    if not SHA.fullmatch(sha or ""):
        raise FlowError(f"{root.name}: mốc trong status.json không hợp lệ")
    return gitx(root, "rev-parse", "--verify", f"{sha}^{{tree}}")


def live_tree(c: "Change", name: str, root: Path) -> str:
    """snapshot() có nhớ trong một lần chạy: board và cổng hỏi nhiều lần."""
    cache = c.project.__dict__.setdefault("_trees", {})
    if name not in cache:
        cache[name] = snapshot(root)
    return cache[name]


def take_baseline(p: "Project", cid: str, root: Path) -> dict:
    head = git(root, "rev-parse", "--verify", "HEAD")
    if not head:
        raise FlowError(f"{root.name}: chưa có commit nào")
    busy = repo_busy(root)
    if busy:
        raise FlowError(f"{root.name}: {busy}, xử lý xong rồi làm lại")
    for f in gitb(root, "ls-files", "-o", "--exclude-standard", "-z").split(b"\0"):
        x = root / os.fsdecode(f)
        if f and x.is_file() and x.stat().st_size > BIG_FILE:
            print(f"! {root.name}/{os.fsdecode(f)} nặng {x.stat().st_size // 1024 // 1024} MB và chưa bị gitignore: "
                  "ảnh chụp sẽ chép nó vào .git", file=sys.stderr)
    # tên ref có mã của hub: hai hub dùng chung một repo con không đè mốc của nhau
    ref = f"refs/flowkit/{hashlib.sha256(str(p.root).encode()).hexdigest()[:8]}-{cid}"
    return {"ref": ref, "base": keep_tree(root, f"{ref}/base", snapshot(root), head), "head": head,
            "target": git(root, "branch", "--show-current") or None}


def check_state(name: str, st: dict) -> None:
    """status.json có thể bị sửa tay: giá trị đưa vào lệnh git phải đúng dạng, không được thành cờ hay ref lạ."""
    ok = all(SHA.fullmatch(st[k]) for k in ("base", "head", "sent", "sent_head", "commit", "reviewed") if st.get(k)) \
        and SNAP_REF.fullmatch(st.get("ref") or "") and re.match(r"https?://", st.get("url") or "https://")
    if not ok:
        raise FlowError(f"{name}: trạng thái trong status.json không hợp lệ")


def hub_targets(c: "Change", declared: bool = True) -> list[tuple[str, Path, dict]]:
    """Các repo của thay đổi: (tên, thư mục, trạng thái). declared=False: các repo của hub CHƯA khai."""
    repos, out = hub_repos(c.project), []
    for name, st in c.status.get("repo_state", {}).items():
        if (name in c.status.get("repos", [])) != declared:
            continue
        if name not in repos:
            if declared:
                raise FlowError(f"repo con {name} không còn trong hub (hoặc đã bị bỏ khỏi repos trong .flow/config.json)")
            continue
        check_state(name, st)
        out.append((name, repos[name], st))
    return out


def hub_ranges(c: "Change", live: bool = False) -> list[tuple[str, Path, str, str]]:
    """(tên, thư mục, cây mốc, cây hiện tại) của từng repo đã khai. Đã đẩy PR thì dừng ở bản đã đẩy: việc làm sau đó
    trong cùng thư mục là của thay đổi khác. live=True: tính cả phần chưa đẩy (bản sửa khi CI đỏ)."""
    return [(n, r, tree_of(r, st["base"]), tree_of(r, st["sent"]) if st.get("sent") and not live else live_tree(c, n, r))
            for n, r, st in hub_targets(c)]


def tree_files(root: Path, a: str, b: str) -> list[str]:
    raw = gitb(root, "diff-tree", "-r", "--no-renames", "--name-only", "-z", a, b)
    return [f for f in raw.decode("utf-8", "replace").split("\0") if f]


def added_lines(diff: str):
    """(file, số dòng, chữ) của mọi dòng thêm trong diff -U0."""
    f, n = None, 0
    for line in diff.splitlines():
        if line.startswith("+++ "):
            f = line[6:].rstrip("\t") if line.startswith("+++ b/") else None
        elif line.startswith("@@"):
            m = re.search(r"\+(\d+)", line)
            n = int(m.group(1)) if m else 0
        elif line.startswith("+") and f:
            yield f, n, line
            n += 1


def hub_outside(c: "Change") -> list[str]:
    """Repo của hub chưa khai trong thay đổi mà có file đổi từ lúc tạo thay đổi."""
    out = []
    for name, root, st in hub_targets(c, declared=False):
        fs = [f for f in tree_files(root, tree_of(root, st["base"]), live_tree(c, name, root)) if not f.startswith(OWN_DIRS)]
        if fs:
            out.append(f"{name} ({len(fs)} file, vd {fs[0]})")
    return out


def merge_trees(root: Path, base: str, ours: str, theirs: str, take: list[str]) -> tuple[str | None, list[tuple[str, str]]]:
    """Ghép chênh lệch base→theirs lên ours, trong index tạm. Trả (cây, []) hoặc (None, [(file, lý do)]).
    File trong `take` lấy nguyên bản của theirs. Không dùng git merge-tree --write-tree vì cần git 2.38."""
    with tempfile.TemporaryDirectory() as d:
        env = {"GIT_INDEX_FILE": str(Path(d) / "index")}
        gitb(root, "read-tree", "-i", "-m", "--aggressive", base, ours, theirs, env=env)
        todo: dict[bytes, dict[int, tuple[bytes, bytes]]] = {}
        for e in gitb(root, "ls-files", "-u", "-z", env=env).split(b"\0"):
            if e:
                meta, path = e.split(b"\t", 1)
                mode, sha, stage = meta.split()
                todo.setdefault(path, {})[int(stage)] = (mode, sha)
        # file muốn lấy nguyên mà git đã tự ghép được thì cũng thay bằng bản của theirs
        for t in take:
            got = gitb(root, "ls-tree", "-z", theirs, "--", t).rstrip(b"\0")
            if got and os.fsencode(t) not in todo:
                meta, path = got.split(b"\t", 1)
                mode, kind, sha = meta.split()
                if path != os.fsencode(t) or kind != b"blob":
                    raise FlowError(f"{root.name}: --take cần đường dẫn đúng của một file: {t}")
                todo[path] = {3: (mode, sha)}
        info, bad = b"", []
        for path, s in todo.items():
            name = path.decode("utf-8", "replace")
            pick = None
            if name in take:
                pick = s.get(3)
            elif set(s) == {1, 2, 3} and all(m.startswith(b"100") for m, _ in s.values()):
                files = []
                for i in (2, 1, 3):
                    f = Path(d) / f"blob{i}"
                    f.write_bytes(gitb(root, "cat-file", "blob", s[i][1].decode()))
                    files.append(str(f))
                r = subprocess.run(["git", "merge-file", "-p", *files], cwd=root, capture_output=True, timeout=120)
                if r.returncode == 0:
                    sha = gitb(root, "hash-object", "-w", "--stdin", inp=r.stdout).strip()
                    pick = (s[3][0] if s[3][0] != s[1][0] else s[2][0], sha)
                else:
                    bad.append((name, "file nhị phân, hai bên cùng sửa" if r.returncode >= 128 else
                                "sửa trùng hoặc sát dòng với việc dở có sẵn, hoặc với code mới trên nhánh đích"))
                    continue
            else:
                bad.append((name, "file chưa có trên nhánh đích (việc dở có sẵn từ trước) mà thay đổi sửa tiếp" if 2 not in s else
                            "thay đổi xoá file, nhưng nhánh đích có bản khác" if 3 not in s else
                            "hai bên cùng thêm file này với nội dung khác nhau" if 1 not in s else
                            "hai bên đổi loại file khác nhau"))
                continue
            info += b"0 " + b"0" * 40 + b"\t" + path + b"\0"
            if pick:
                info += pick[0] + b" " + pick[1] + b" 0\t" + path + b"\0"
        if bad:
            return None, bad
        if info:
            gitb(root, "update-index", "-z", "--index-info", env=env, inp=info)
        return gitx(root, "write-tree", env=env), []


def remote_heads(root: Path, remote: str, *branches: str) -> dict[str, str]:
    refs = {f"refs/heads/{b}": b for b in branches}
    out = {}
    for line in gitx(root, "ls-remote", "--heads", remote, *refs).splitlines():
        sha, _, ref = line.partition("\t")
        if ref in refs:
            out[refs[ref]] = sha
    return out


def check_branch(root: Path, name: str) -> str:
    if name.startswith(("-", "+")) or ":" in name or not git(root, "check-ref-format", "--branch", name):
        raise FlowError(f"{root.name}: tên nhánh không hợp lệ: {name}")
    return name


def pr_body_file(c: "Change") -> Path:
    """pr.md: mô tả PR dùng chung cho mọi repo. Chưa có thì ghép từ spec/intent; người dùng và Claude sửa được."""
    f = c.dir / "pr.md"
    if not f.exists():
        src = c.doc("spec.md") or c.doc("intent.md")
        parts = [m.group(0).strip() for t in ("Vấn đề", "Kết quả", "Tiêu chí nghiệm thu")
                 if (m := re.search(rf"^##\s+{t}[^\n]*\n.*?(?=^##\s|\Z)", src, re.M | re.S))]
        f.write_text("\n\n".join(parts or [c.status["title"]]) + "\n", encoding="utf-8")
    return f


def pick_remote(root: Path) -> str | None:
    remotes = gitx(root, "remote").splitlines()
    return "origin" if "origin" in remotes else remotes[0] if remotes else None


def late_edits(c: "Change", name: str, root: Path, st: dict) -> str:
    """PR đã merge mà thư mục còn khác bản đã đẩy: nói ra, không lặng lẽ bỏ."""
    fs = tree_files(root, tree_of(root, st["sent"]), live_tree(c, name, root)) if st.get("sent") else []
    return f". {len(fs)} file khác bản đã đẩy, KHÔNG nằm trong PR nào (vd {fs[0]}); cần đưa lên thì tạo thay đổi mới" if fs else ""


def file_stat(root: Path, a: str, b: str) -> dict[str, str]:
    raw = gitb(root, "diff-tree", "-r", "--no-renames", "--name-status", "-z", a, b).decode("utf-8", "replace").split("\0")
    return dict(zip(raw[1::2], raw[::2]))


def nested_repos(root: Path, a: str, b: str) -> list[str]:
    """Git repo lồng bên trong mới xuất hiện: git chỉ lưu một con trỏ, không lưu file. Submodule khai đàng hoàng thì được."""
    known = git(root, "config", "--blob", f"{b}:.gitmodules", "--get-regexp", r"\.path$")
    paths = {l.split(" ", 1)[1] for l in known.splitlines() if " " in l}
    raw = gitb(root, "diff-tree", "-r", "--no-renames", "-z", a, b).decode("utf-8", "replace").split("\0")
    return [f for meta, f in zip(raw[::2], raw[1::2]) if meta.split()[1] == "160000" and f not in paths]


def pr_prepare(c: "Change") -> dict:
    """Dựng sẵn cây sẽ commit cho MỌI repo rồi mới cho đẩy: một repo không ổn thì chưa repo nào bị đẩy."""
    items, blocks, notes = [], [], []
    targets = hub_targets(c)
    urls = [git(r, "remote", "get-url", pick_remote(r) or "origin") for _, r, _ in targets]
    crit = [] if c.risk == "critical" else risk_cfg(c.project).get("critical_paths") or []
    for (name, root, st), url in zip(targets, urls):
        try:
            branch = f"{c.status.get('kind') or 'feat'}/{c.dir.name}"
            if url and urls.count(url) > 1:  # hai thư mục cùng một repo trên remote: mỗi thư mục một nhánh
                branch += f"-{name}"
            branch = check_branch(root, st.get("branch") or branch)
            if st.get("pr_state") == "MERGED":
                notes.append(f"{name}: PR đã merge, bỏ qua" + late_edits(c, name, root, st))
                continue
            if st.get("url") and not st.get("commit"):
                notes.append(f"{name}: PR gắn tay, flowkit không đẩy thêm vào đó")
                continue
            if st.get("pr_state") == "CLOSED":
                raise FlowError(f"{name}: PR đã bị đóng mà chưa merge. Mở lại trên GitHub rồi chạy flow.py pr-sync")
            base, live = tree_of(root, st["base"]), live_tree(c, name, root)
            if base == live and not st.get("commit") and not st.get("pending"):
                notes.append(f"{name}: không có thay đổi, bỏ qua")
                st.pop("planned", None)
                continue
            if st.get("url") and live == tree_of(root, st["sent"]):
                notes.append(f"{name}: PR đã có đủ, không có gì mới")
                continue
            if repo_busy(root):
                raise FlowError(f"{name}: {repo_busy(root)}")
            if not st.get("target"):
                raise FlowError(f"{name}: lúc bắt đầu không đứng trên nhánh nào. Chỉ nhánh đích: --base {name}=<nhánh>")
            target = check_branch(root, st["target"])
            remote = pick_remote(root)
            if not remote:
                raise FlowError(f"{name}: chưa có remote")
            heads = remote_heads(root, remote, branch, target)
            pend = st.get("pending")
            if pend and heads.get(branch) == pend["commit"]:  # lần trước đẩy xong nhưng chưa kịp ghi lại
                st.update(st.pop("pending"), branch=branch)
                c.save()
            warn, also, cur_head = [], None, gitx(root, "rev-parse", "HEAD")
            if target in heads:
                gitb(root, "fetch", "--no-tags", remote, f"+refs/heads/{target}:refs/remotes/{remote}/{target}", timeout=600)
            tip = f"refs/remotes/{remote}/{target}"
            if branch in heads:
                since, parent = tree_of(root, st["sent"]) if st.get("commit") else base, heads[branch]
                if parent != st.get("commit"):
                    gitb(root, "fetch", "--no-tags", remote, f"refs/heads/{branch}", timeout=600)
                    # người khác thêm commit lên trên (vd nút Update branch) thì nối tiếp; nhánh lạ hay bị viết lại thì dừng
                    if not st.get("commit") or git(root, "merge-base", st["commit"], parent) != st["commit"]:
                        raise FlowError(f"{name}: nhánh {branch} trên remote có lịch sử không phải do flowkit đẩy. "
                                        "Không ghi đè; xem lại nhánh đó")
                    warn.append("nhánh PR có commit của người khác: commit mới nối tiếp lên trên, không ghi đè")
            elif st.get("commit"):
                raise FlowError(f"{name}: nhánh {branch} không còn trên remote. Chạy flow.py pr-sync để đọc lại trạng thái PR")
            elif target not in heads:
                raise FlowError(f"{name}: nhánh đích {target} chưa có trên remote. Đẩy nhánh đó trước, hoặc chọn nhánh khác: "
                                f"--base {name}=<nhánh>")
            else:
                since, parent = base, gitx(root, "rev-parse", "--verify", f"{tip}^{{commit}}")
            onto = tree_of(root, parent)
            if st.get("commit") and cur_head != st.get("sent_head") and target in heads:
                # đã pull hay commit thêm từ lần đẩy trước: ghép nhánh đích vào PR (merge commit), để code người khác vừa kéo về
                # không bị tính là phần của thay đổi
                new_target = gitx(root, "rev-parse", "--verify", f"{tip}^{{commit}}")
                fork = gitx(root, "merge-base", parent, new_target)
                if fork != new_target:
                    onto, bad = merge_trees(root, tree_of(root, fork), onto, tree_of(root, new_target), [])
                    if bad:
                        blocks += [f"{name}/{f}: nhánh PR xung đột với {target} mới" for f, _ in bad]
                        continue
                    also = new_target
            mine = set(tree_files(root, since, live))
            tree, bad = merge_trees(root, since, onto, live, [f for f in st.get("take") or [] if f in mine])
            if bad:
                blocks += [f"{name}/{f}: {why}" for f, why in bad]
                continue
            files = tree_files(root, onto, tree)
            nested = nested_repos(root, onto, tree)
            if nested:
                blocks += [f"{name}/{f}: là git repo nằm lồng bên trong, file của nó sẽ không vào PR. Thêm vào .gitignore, hoặc bỏ .git của nó"
                           for f in nested]
                continue
            if not files and (st.get("url") or not st.get("commit")):
                notes.append(f"{name}: " + ("PR đã có đủ, không có gì mới" if st.get("url") else f"nội dung đã có sẵn trên {target}"))
                if not st.get("url"):
                    st.pop("planned", None)
                    st.pop("pending", None)
                continue
            cur = git(root, "branch", "--show-current")
            if cur != (st.get("start") or st["target"]) and not st.get("commit"):
                warn.append(f"đang đứng ở nhánh {cur or '(rời)'}, lúc bắt đầu là {st.get('start') or st['target']}: "
                            "khác biệt giữa hai nhánh có thể lẫn vào danh sách file")
            seen = st.get("sent_head") or st["head"]
            if cur_head != seen:
                new = git(root, "log", "--oneline", "--no-decorate", "-n", "10", f"{seen}..HEAD", "--not", tip).splitlines()
                if new:
                    warn.append("có commit mới từ lúc bắt đầu, nội dung của chúng cũng nằm trong PR: " + "; ".join(new))
            if not st.get("commit"):
                old = git(root, "rev-list", "--count", f"{parent}..{st['head']}")
                if old not in ("", "0"):
                    warn.append(f"{old} commit cũ của nhánh đang đứng chưa có trên {remote}/{target}: KHÔNG nằm trong PR")
            if st.get("reviewed") and st["reviewed"] != live:
                later = tree_files(root, st["reviewed"], live)
                warn.append(f"{len(later)} file đổi SAU khi review xong: {', '.join(later[:5])}")
            hot = [f for f in files if path_hit(c, f"{name}/{f}", crit)]
            if hot:
                warn.append(f"chạm vùng critical mà thay đổi đang ở mức {c.risk}: {', '.join(hot[:5])}. Người phải đọc kỹ phần này")
            if st.get("take"):
                warn.append(f"lấy nguyên file, gồm cả việc dở có sẵn trong đó: {', '.join(st['take'])}")
            hooks = Path(gitx(root, "rev-parse", "--git-path", "hooks"))
            if (root / hooks / "pre-commit").exists():
                warn.append("hook pre-commit của repo không chạy cho commit này")
            items.append({"repo": name, "remote": remote, "branch": branch, "target": target, "parent": parent, "tree": tree,
                          "also": also, "head": cur_head, "stat": file_stat(root, onto, tree),
                          "live": live, "files": files, "warn": warn, "update": bool(st.get("commit"))})
        except FlowError as e:
            blocks.append(str(e))
    body = pr_body_file(c).read_text(encoding="utf-8")
    core = [[i[k] for k in ("repo", "remote", "branch", "target", "parent", "also", "tree")] for i in items]
    code = hashlib.sha256(json.dumps([core, body]).encode()).hexdigest()[:10]
    return {"items": items, "blocks": blocks, "notes": notes, "code": code}


def need_hub_pr(c: "Change") -> None:
    if not c.hub:
        raise FlowError("Lệnh này dùng cho hub nhiều repo. Dự án một repo: làm theo /flowkit:pr.")
    if c.status["stage"] != "pr":
        raise FlowError(f"{c.dir.name} đang ở bước {STAGE_LABEL[c.status['stage']]}. PR là bước cuối: xong build và review "
                        f"rồi mới tạo. Bước tiếp: {c.next_step()['prompt']}")
    b = c.start_blockers("pr")
    if b:
        raise FlowError("; ".join(b))


def split_repo(c: "Change", text: str, sep: str) -> tuple[dict, str]:
    name, _, rest = text.partition(sep)
    st = c.status.get("repo_state", {}).get(name)
    if not rest or st is None or name not in c.status.get("repos", []):
        raise FlowError(f"Cần dạng <repo>{sep}...; repo của thay đổi: {', '.join(c.status.get('repos', []))}")
    return st, rest


FILE_MARK = {"A": "thêm", "M": "sửa ", "D": "XOÁ "}


def cmd_pr_plan(a) -> None:
    """Xem trước việc tạo PR cho mọi repo con: chưa commit, chưa đẩy gì."""
    p = Project(find_root())
    c = p.get_change(a.change)
    need_hub_pr(c)
    for x in a.base or []:
        st, target = split_repo(c, x, "=")
        if st.get("commit"):
            raise FlowError(f"{x.split('=')[0]}: PR đã đẩy, đổi nhánh đích trên GitHub rồi chạy pr-sync")
        st.setdefault("start", st.get("target"))
        st["target"] = check_branch(p.root / x.split("=")[0], target)
    if a.no_take:
        for st in c.status["repo_state"].values():
            st.pop("take", None)
    for x in a.take or []:
        st, f = split_repo(c, x, "/")
        name = x.split("/")[0]
        root = dict((n, r) for n, r, _ in hub_targets(c))[name]
        if f not in tree_files(root, tree_of(root, st["base"]), live_tree(c, name, root)):
            raise FlowError(f"--take {x}: không phải file mà thay đổi này đã sửa (ghi đường dẫn đầy đủ của từng file)")
        st["take"] = sorted({*(st.get("take") or []), f})
    c.save()
    plan = pr_prepare(c)
    sum_prs(c)
    c.save()
    for i in plan["items"]:
        what = "thêm commit vào PR đang mở" if i["update"] and i["files"] else "mở PR cho nhánh đã đẩy" if i["update"] else "PR mới"
        print(f"{i['repo']}: {what} · {i['branch']} → {i['target']} · {len(i['files'])} file")
        for f in i["files"][:40]:
            print(f"    {FILE_MARK.get(i['stat'].get(f), 'đổi loại')}  {f}")
        if len(i["files"]) > 40:
            print(f"    ... và {len(i['files']) - 40} file nữa")
        for w in i["warn"]:
            print(f"  ! {w}")
    for n in plan["notes"]:
        print(n)
    if plan["blocks"]:
        print("\nCHẶN, chưa repo nào bị đẩy:")
        for b in plan["blocks"]:
            print(f"  - {b}")
        print("File không tách được: commit và đẩy việc dở của file đó lên nhánh đích trước, hoặc lấy nguyên cả file vào PR bằng "
              "--take <repo>/<file> (gồm cả việc dở trong file).")
        sys.exit(1)
    if not plan["items"] and not links_missing(c):
        print("Không có gì để đẩy.")
        return
    print(f"\nMô tả PR (dùng chung, sửa được): {pr_body_file(c)}")
    print(f"Người dùng đồng ý thì chạy: flow.py pr-push {plan['code']} --change {c.dir.name}")


def ghx(root: Path, *args: str, inp: str | None = None) -> str:
    try:
        r = subprocess.run(["gh", *args], cwd=root, capture_output=True, text=True, input=inp, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise FlowError(f"{root.name}: gh {' '.join(args[:2])}: {e}")
    if r.returncode != 0:
        raise FlowError(f"{root.name}: gh {' '.join(args[:2])} lỗi: {r.stderr.strip()[-400:]}")
    return r.stdout.strip()


def links_missing(c: "Change") -> bool:
    urls = sorted(st["url"] for _, _, st in hub_targets(c) if st.get("url"))
    return len(urls) > 1 and any(st.get("url") and st.get("linked") != urls for _, _, st in hub_targets(c))


def link_prs(c: "Change") -> list[str]:
    """Ghi link các PR anh em vào mô tả từng PR. Chỉ thay đoạn của flowkit, giữ phần người khác đã sửa trên GitHub."""
    have = [(n, r, st) for n, r, st in hub_targets(c) if st.get("url")]
    urls, errs = sorted(st["url"] for _, _, st in have), []
    if len(urls) < 2:
        return []
    for name, root, st in have:
        if st.get("linked") == urls:
            continue
        try:
            body = json.loads(ghx(root, "pr", "view", st["url"], "--json", "body")).get("body") or ""
            lines = "\n".join(f"- {n}: {s['url']}" for n, _, s in have if n != name)
            block = f"\n\n<!-- flowkit:links -->\nPR cùng thay đổi:\n{lines}\n<!-- /flowkit:links -->"
            ghx(root, "pr", "edit", st["url"], "--body-file", "-", inp=LINKS_BLOCK.sub("", body).rstrip() + block + "\n")
            st["linked"] = urls
        except (FlowError, ValueError) as e:
            errs.append(f"chưa ghi được link chéo: {e}")
    return errs


def cmd_pr_push(a) -> None:
    """Commit, đẩy nhánh và mở PR cho mọi repo con, đúng theo bản đã xem ở pr-plan."""
    p = Project(find_root())
    c = p.get_change(a.change)
    if os.environ.get("FLOWKIT_RUN_DIR") or os.environ.get("FLOWKIT_CHANGE"):
        raise FlowError("Lượt chạy đêm không được đẩy code hay mở PR.")
    need_hub_pr(c)
    if not shutil.which("gh"):
        raise FlowError("Chưa cài gh (GitHub CLI), chưa đẩy gì.")
    plan = pr_prepare(c)
    if plan["blocks"]:
        raise FlowError("Chưa đẩy gì: " + "; ".join(plan["blocks"]))
    if plan["code"] != a.code:
        raise FlowError("Code, mô tả hoặc nhánh đích đã đổi so với bản đã xem. Chưa đẩy gì; chạy lại flow.py pr-plan.")
    title, body = c.status["title"], pr_body_file(c).read_text(encoding="utf-8").rstrip()
    trailer = f"Flowkit-Change: {c.dir.name}"
    roots, states = hub_repos(p), c.status["repo_state"]
    # commit hết và ghi sổ trước khi đẩy repo đầu tiên: rớt mạng giữa chừng thì lần sau nhận ra commit của mình
    for i in plan["items"]:
        root, st = roots[i["repo"]], states[i["repo"]]
        st["planned"] = True
        if i["files"]:
            sign = ["-S"] if git(root, "config", "--bool", "commit.gpgsign") == "true" else []
            sha = gitx(root, "commit-tree", *sign, i["tree"], "-p", i["parent"], *(["-p", i["also"]] if i["also"] else []), "-m",
                       f"{c.status.get('kind') or 'feat'}: {title}", "-m", trailer)
            st["pending"] = {"commit": sha, "sent_head": i["head"], "sent": keep_tree(root, f"{st['ref']}/sent", i["live"], st.get("sent") or st["base"])}
    c.save()
    errs = []
    for i in plan["items"]:
        name, root, st = i["repo"], roots[i["repo"]], states[i["repo"]]
        try:
            if i["files"]:
                gitb(root, "push", "--no-follow-tags", "--recurse-submodules=no", i["remote"], f"{st['pending']['commit']}:refs/heads/{i['branch']}", timeout=900)
                st.update(st.pop("pending"), branch=i["branch"])
                c.save()
            if not st.get("url"):
                found = json.loads(ghx(root, "pr", "list", "--head", i["branch"], "--state", "open", "--json", "url") or "[]")
                st["url"] = found[0]["url"] if found else ghx(
                    root, "pr", "create", "--base", i["target"], "--head", i["branch"], "--title", title,
                    "--body-file", "-", inp=f"{body}\n\n{trailer}\n").splitlines()[-1]
                st["pr_state"] = "OPEN"
                c.event("pr_opened", url=st["url"], repo=name)
            print(f"{name}: {st['url']}")
        except (FlowError, ValueError, IndexError) as e:
            errs.append(str(e) or f"{name}: gh trả kết quả lạ")
        sum_prs(c)
        c.save()
    errs += link_prs(c)
    c.save()
    if errs:
        print("Chưa xong:", file=sys.stderr)
        for e in errs:
            print(f"  - {e}", file=sys.stderr)
        print("Phần đã xong được giữ. Xử lý lỗi rồi chạy lại pr-plan và pr-push: chỉ làm phần còn thiếu.", file=sys.stderr)
        sys.exit(1)


def sum_prs(c: "Change") -> None:
    """Gộp PR các repo thành pr / pr_state / pr_checks của thay đổi, để cổng, hàng chờ và board đọc như dự án một repo."""
    sts = [(n, st) for n, _, st in hub_targets(c) if st.get("planned")]
    done = bool(sts) and all(st.get("url") or st.get("pr_state") == "MERGED" for _, st in sts)
    states = {st.get("pr_state") for _, st in sts}
    c.status["pr"] = next((st["url"] for _, st in sorted(sts, key=lambda x: x[1].get("pr_state") == "MERGED") if st.get("url")), None) if done else None
    c.status["pr_state"] = None if not done else "MERGED" if states == {"MERGED"} else "CLOSED" if "CLOSED" in states else "OPEN"
    c.status["pr_checks"] = [{**x, "name": f"{n}: {x['name']}"} for n, st in sts for x in st.get("pr_checks") or []]


def tidy_hint(c: "Change") -> None:
    """PR dựng từ index tạm nên code vẫn nằm chưa commit trong repo con; sau merge, git pull có thể bị chặn vì vậy."""
    for name, root, st in hub_targets(c):
        if st.get("commit"):
            print(f"  {name}: code của thay đổi vẫn nằm trong thư mục, chưa commit. Trước khi git pull, bỏ các file đã giống hệt bản "
                  f"merge (git -C {name} diff {st['commit'][:10]} -- <file> không in gì); file còn khác là việc dở của bạn.")


def drop_refs(c: "Change") -> None:
    for name, st in c.status.get("repo_state", {}).items():
        root = hub_repos(c.project).get(name)
        if root and SNAP_REF.fullmatch(st.get("ref") or ""):
            for kind in ("base", "sent"):
                git(root, "update-ref", "-d", f"{st['ref']}/{kind}")


def cmd_repo_add(a) -> None:
    """Khai thêm repo con cho thay đổi đang làm ở hub."""
    p = Project(find_root())
    c = p.get_change(a.change)
    repos = hub_repos(p)
    if a.name not in repos:
        raise FlowError(f"'{a.name}' không phải repo con của hub. Có: {', '.join(repos) or '(chưa khai repos trong .flow/config.json)'}")
    if STAGES.index(c.status["stage"]) >= STAGES.index("pr"):
        raise FlowError(f"{c.dir.name} đã qua review, không thêm repo được. Tạo thay đổi mới cho {a.name}.")
    if not c.hub:  # tạo bằng bản cũ: mọi repo trong status chỉ là nhãn, chưa có mốc
        c.status["repos"] = []
    states = c.status.setdefault("repo_state", {})
    if a.name not in states:
        states[a.name] = take_baseline(p, c.id, repos[a.name])
        print(f"! {a.name} chưa có mốc từ lúc tạo thay đổi: chỉ tính phần sửa từ bây giờ.")
    if a.name not in c.status["repos"]:
        c.status["repos"].append(a.name)
    c.save()
    print(f"{c.dir.name}: {', '.join(c.status['repos'])}")


def cmd_repo_clean(a) -> None:
    """Xoá mốc của một thay đổi bỏ dở khỏi các repo con (thay đổi đã merge thì tự xoá)."""
    p = Project(find_root())
    c = p.get_change(a.change)
    if c.status["stage"] == "pr":
        raise FlowError(f"{c.dir.name} đang có PR, còn cần mốc.")
    drop_refs(c)
    print(f"{c.dir.name}: đã xoá mốc trong các repo con. Thay đổi này không tính được diff nữa.")


def cmd_diff(a) -> None:
    """In toàn bộ diff của thay đổi (đã commit, chưa commit, file mới), ở hub thì gộp mọi repo."""
    p = Project(find_root())
    c = p.get_change(a.change)
    if c.hub:
        rows = [(r, x, y, f"{n}/") for n, r, x, y in hub_ranges(c, live=c.status["stage"] == "pr")]
    else:
        base = (c.status.get("commits") or {}).get("base")
        if not base:
            raise FlowError("Thay đổi không có commit gốc để so.")
        rows = [(c.code_root, base, snapshot(c.code_root), "")]
    for root, x, y, pre in rows:
        out = gitb(root, "diff", "--no-ext-diff", "--no-color", f"--src-prefix=a/{pre}", f"--dst-prefix=b/{pre}", x, y, "--", ".",
                   ":(exclude).flow", ":(exclude).flowkit")
        sys.stdout.write(out.decode("utf-8", "replace"))


# ---------------------------------------------------------------- chạy qua đêm

NIGHT_DEFAULTS = {"mode": "local", "max_hours": 6, "max_changes": 5, "minutes_per_change": 90,
                  "turns_per_change": 150, "budget_usd": None, "commit": True, "model": None}


def run_dir(p: "Project", date: str | None, need: str = "plan.json") -> Path:
    """Thư mục của một đêm. Không ghi ngày: đêm mới nhất có file `need`."""
    if date:
        return p.dir / "runs" / date
    runs = sorted((p.dir / "runs").glob("[0-9]*")) if (p.dir / "runs").is_dir() else []
    runs = [r for r in runs if (r / need).exists()] if need else runs
    return runs[-1] if runs else p.dir / "runs" / dt.date.today().isoformat()


def plan_hash(plan: dict) -> str:
    core = {k: v for k, v in plan.items() if k not in ("approved", "rejected", "created")}
    return hashlib.sha256(json.dumps(core, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def load_plan(p: "Project", date: str | None) -> tuple[Path, dict]:
    d = run_dir(p, date)
    plan = read_json(d / "plan.json")
    if plan is None:
        raise FlowError(f"Chưa có plan đêm ở {d}. Tạo: flow.py night new")
    return d, plan


def save_plan(d: Path, plan: dict) -> None:
    write_json(d / "plan.json", plan)
    (d / "plan.md").write_text(render_plan_md(plan), encoding="utf-8")


def render_plan_md(plan: dict) -> str:
    ap = plan.get("approved")
    lines = [f"# Plan đêm {plan['date']}", "",
             f"Trạng thái: **{'ĐÃ DUYỆT bởi ' + ap['by'] + ' lúc ' + ap['at'] if ap else 'CHƯA DUYỆT (runner sẽ từ chối chạy)'}**", "",
             f"- Chạy ở: {plan['mode']}", f"- Tối đa: {plan['max_hours']} giờ, {plan['max_changes']} thay đổi"
             + (f", {plan['budget_usd']} USD" if plan.get("budget_usd") else ""),
             f"- Commit lên nhánh riêng flowkit/night/{plan['date']}/<id>: {'có' if plan['commit'] else 'không'}",
             "- Không push lên nhánh chính, không merge, không mở PR, không tự duyệt spec/plan.", "",
             "| # | Thay đổi | Đi tới (dừng trước) | Phút | Lượt |", "|---|---|---|---|---|"]
    for i, it in enumerate(plan["items"], 1):
        lines.append(f"| {i} | {it['change']} | {STAGE_LABEL[it['until']]} | {it['max_minutes']} | {it['max_turns']} |")
    if plan.get("rejected"):
        lines += ["", f"Yêu cầu sửa: {plan['rejected'].get('note', '')}"]
    return "\n".join(lines) + "\n"


NO_NIGHT_HUB = ("Chạy đêm chưa hỗ trợ hub nhiều repo: worktree của runner chỉ chứa repo tổng, không có code repo con. "
                "Làm bằng /flowkit:next.")


def cmd_night(a) -> None:
    p = Project(find_root())
    if a.action == "new":
        d = run_dir(p, a.date or dt.date.today().isoformat())
        old = read_json(d / "plan.json")
        if old and old.get("approved") and not a.replace:
            raise FlowError(f"Plan {d.name} đã duyệt. Dùng --replace để làm plan mới (sẽ phải duyệt lại).")
        cfg = {**NIGHT_DEFAULTS, **(p.config.get("night") or {})}
        plan = {"date": d.name, "created": now(), "mode": a.mode or cfg["mode"],
                "max_hours": a.hours or cfg["max_hours"], "max_changes": cfg["max_changes"],
                "budget_usd": a.budget_usd if a.budget_usd is not None else cfg["budget_usd"],
                "commit": cfg["commit"] if a.commit is None else a.commit, "model": cfg["model"],
                "items": [], "approved": None}
        save_plan(d, plan)
        print(f"Đã tạo {d / 'plan.json'}. Thêm việc: flow.py night add <id> --until <bước>")
        return
    if a.action in ("sync", "tidy"):
        targets = [p.get_change(a.change)] if a.change else [c for c in p.all_changes() if night_branch(c)]
        if not targets:
            print("Không có thay đổi nào từng chạy đêm.")
        for c in targets:
            if a.action == "sync":
                night_sync(p, c)
            else:
                night_tidy(p, c)
        return
    d, plan = load_plan(p, a.date)
    if a.action in ("add", "remove") and plan.get("approved"):
        raise FlowError("Plan đã duyệt nên đã khoá. Muốn đổi thì người dùng chạy flow.py night reject trước.")
    if a.action == "add":
        if hub_repos(p):
            raise FlowError(NO_NIGHT_HUB)
        c = p.get_change(a.change)
        if c.closed:
            raise FlowError(f"{c.dir.name} đã đóng.")
        st = c.stages()
        until = a.until or "review"
        if until not in st or st.index(until) <= st.index(c.status["stage"]):
            raise FlowError(f"--until phải là bước sau bước hiện tại ({c.status['stage']}): {', '.join(st[st.index(c.status['stage']) + 1:])}")
        if len(plan["items"]) >= plan["max_changes"] and not any(x["change"] == c.dir.name for x in plan["items"]):
            raise FlowError(f"Đã đủ {plan['max_changes']} thay đổi cho một đêm.")
        cfg = {**NIGHT_DEFAULTS, **(p.config.get("night") or {})}
        item = {"change": c.dir.name, "until": until, "max_minutes": a.minutes or cfg["minutes_per_change"],
                "max_turns": a.turns or cfg["turns_per_change"]}
        plan["items"] = [x for x in plan["items"] if x["change"] != c.dir.name] + [item]
        save_plan(d, plan)
        print(f"Đã thêm {c.dir.name}: đi tới {STAGE_LABEL[until]} (dừng trước bước đó).")
    elif a.action == "remove":
        plan["items"] = [x for x in plan["items"] if a.change not in (x["change"], x["change"].split("-")[0])]
        save_plan(d, plan)
        print("Đã bỏ.")
    elif a.action == "approve":
        if not plan["items"]:
            raise FlowError("Plan chưa có việc nào.")
        plan["approved"] = {"by": a.by or p.user(), "at": now(), "hash": plan_hash(plan)}
        plan.pop("rejected", None)
        save_plan(d, plan)
        print(f"Đã duyệt plan đêm {d.name}. Chạy: flow.py run   (thử trước: flow.py run --dry-run)")
    elif a.action == "reject":
        plan["approved"] = None
        plan["rejected"] = {"by": a.by or p.user(), "at": now(), "note": a.note or ""}
        save_plan(d, plan)
        print("Đã mở khoá plan, chờ sửa và duyệt lại.")
    elif a.action == "stop":
        (d / "STOP").write_text(now(), encoding="utf-8")
        print("Đã gửi lệnh dừng. Runner dừng sau lượt đang chạy.")
    else:  # show
        print(json.dumps(plan, ensure_ascii=False, indent=2) if a.json else render_plan_md(plan))


def add_issue(p: "Project", c: "Change | None", kind: str, what: str, tried: str = "", need: str = "",
              detail: str = "", log: str = "", by: str = "", blocking: bool = False) -> Path:
    """Ghi một mục vào sổ vấn đề của đêm đang chạy (FLOWKIT_RUN_DIR), hoặc của hôm nay.
    Trên cloud (CLAUDE_CODE_REMOTE) ghi vào night-issues.md của thay đổi, vì sáng chỉ đọc được những gì đã commit."""
    if os.environ.get("CLAUDE_CODE_REMOTE") == "true" and c is not None:
        d, f = c.dir, c.dir / "night-issues.md"
    else:
        d = Path(os.environ["FLOWKIT_RUN_DIR"]) if os.environ.get("FLOWKIT_RUN_DIR") else run_dir(p, dt.date.today().isoformat())
        f = d / "issues.md"
    d.mkdir(parents=True, exist_ok=True)
    if not f.exists():
        f.write_text(f"# Sổ vấn đề {d.name}\n\n", encoding="utf-8")
    stamp = dt.datetime.now().strftime("%H:%M")
    entry = [f"## {stamp} · {c.dir.name if c else '-'} · {STAGE_LABEL.get(c.status['stage'], '') if c else ''} · {kind}",
             f"- Chuyện gì: {what}"]
    if tried:
        entry.append(f"- Đã thử: {tried}")
    if need:
        entry.append(f"- Cần bạn: {need}")
    if blocking:
        entry.append("- Chặn: có")
    if by:
        entry.append(f"- Ghi bởi: {by}")
    if log:
        entry.append(f"- Log: {log}")
    if detail:
        entry += ["", "```", detail.strip(), "```"]
    with f.open("a", encoding="utf-8") as fh:
        fh.write("\n".join(entry) + "\n\n")
    with (d / "log.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"at": now(), "event": "issue", "change": c.dir.name if c else None, "kind": kind,
                             "what": what, "by": by or "runner", "blocking": blocking}, ensure_ascii=False) + "\n")
    return f


ISSUE_KINDS = ["môi trường", "quyền", "auto mode chặn", "thiếu file", "tool lỗi", "thiếu quyết định", "test nghiệm thu sai",
               "khác"]


def cmd_issue(a) -> None:
    """Claude (hoặc người) tự ghi sự cố vào sổ vấn đề: thiếu file, credential hỏng, tool lỗi im lặng, lệnh bị chặn..."""
    p = Project(find_root())
    try:
        c = p.get_change(a.change)
    except FlowError:
        c = None
    f = add_issue(p, c, a.kind, a.what, tried=a.tried or "", need=a.need or "", by=a.by, blocking=a.blocking)
    print(f"Đã ghi vào {f}" + (" (chặn: runner sẽ dừng thay đổi này sau lượt hiện tại)" if a.blocking else ""))


def parse_issues(d: Path) -> list[dict]:
    out, cur = [], None
    for line in read_text(d / "issues.md").splitlines():
        if line.startswith("## "):
            parts = [x.strip() for x in line[3:].split("·")]
            cur = {"time": parts[0], "change": parts[1] if len(parts) > 1 else "", "stage": parts[2] if len(parts) > 2 else "",
                   "kind": parts[3] if len(parts) > 3 else "", "body": ""}
            out.append(cur)
        elif cur is not None:
            cur["body"] += line + "\n"
            if line.strip() == "- Chặn: có":
                cur["blocking"] = True
    return out


def night_prompt(c: "Change", until: str, plan: dict, plugin: str, cloud: bool, minutes: int, turns: int,
                 turn_deadline: "dt.datetime | None" = None, night_deadline: "dt.datetime | None" = None,
                 budget_left: float | None = None) -> str:
    branch = f"flowkit/night/{plan['date']}/{c.id}"
    if cloud:
        # trên cloud trạng thái nằm trong nhánh: phải commit cả .flow/changes/<id>/ thì sáng mới xem được
        commit = (f"Tạo nhánh {branch} từ nhánh hiện tại và làm trên đó. Khi xong mỗi bước, commit cả code lẫn "
                  f".flow/changes/{c.dir.name}/ (lệnh issue ở dưới ghi vào .flow/changes/{c.dir.name}/night-issues.md, "
                  f"nhớ commit file đó). ")
    else:
        commit = (f"Khi xong mỗi bước, commit thay đổi code lên nhánh hiện tại ({branch}), thêm dòng 'Flowkit-Change: {c.dir.name}' "
                  f"cuối commit message. Tài liệu của thay đổi "
                  f"(.flow/changes/{c.dir.name}/, decision, constitution) nằm ở dự án gốc; runner tự chép chúng sang nhánh "
                  f"này và commit sau mỗi lượt, nên đừng tự chép hay sửa bản .flow/ trong worktree. "
                  if plan["commit"] else "Không commit. ")
    where = (f"flowkit được chép sẵn trong repo ở .flowkit/. Đọc .flowkit/commands/next.md và làm theo; "
             f"thay ${{CLAUDE_PLUGIN_ROOT}} bằng .flowkit, và khi lệnh bảo gọi skill flowkit:<tên> thì đọc "
             f".flowkit/skills/<tên>/SKILL.md. " if cloud else
             f"Đọc {plugin}/commands/next.md và làm theo; ${{CLAUDE_PLUGIN_ROOT}} là {plugin}. ")
    fk = ".flowkit/scripts/flow.py" if cloud else f"{plugin}/scripts/flow.py"
    # Tín hiệu tài nguyên thật: giới hạn ẩn làm Claude bị cắt ngang, giới hạn không rõ làm nó dừng sớm.
    if cloud:
        end = (dt.datetime.now().astimezone() + dt.timedelta(minutes=minutes)).isoformat(timespec="minutes")
        budget = (f"Thời gian cho thay đổi này: khoảng {minutes} phút, tới {end} (giờ có múi; xem giờ bằng lệnh date). "
                  f"Không ai cắt ngang bạn, nên tự canh giờ.")
    else:
        budget = (f"Giới hạn thật của lượt này: {minutes} phút (bị dừng lúc {turn_deadline:%H:%M}), tối đa {turns} lượt tool"
                  + (f", ngân sách còn {budget_left:.2f} USD" if budget_left is not None else "")
                  + (f"; cả đêm kết thúc lúc {night_deadline:%H:%M}" if night_deadline else "") + ". "
                  f"Xem còn bao lâu: python3 \"{fk}\" clock. ")
    budget += ("Dùng thời gian đó để làm cho đúng, không cần vội. Nếu bị dừng giữa chừng, runner mở lượt mới và bạn làm tiếp "
               "từ tasks.md và trạng thái trong .flow, nên không cần viết ghi chú bàn giao. Gần hết giờ thì để code ở trạng thái "
               "commit được thay vì mở thêm việc lớn.")
    report = (f"Gặp sự cố mà người phải gỡ (thiếu file, credential không chạy, tool lỗi mà không báo, lệnh bị auto mode chặn, "
              f"test nghiệm thu sai) thì ghi bằng: python3 \"{fk}\" issue \"<chuyện gì>\" --kind \"<loại>\" "
              f"--tried \"<đã thử gì>\" --need \"<người cần làm gì>\", thêm --blocking nếu không làm tiếp được. "
              f"Ghi xong mà vẫn làm tiếp được thì làm tiếp.")
    return "\n".join([
        f"Thay đổi flowkit: {c.dir.name} ({c.status['title']}). $ARGUMENTS = {c.dir.name}.",
        where,
        f"Bạn đang chạy qua đêm, không có người trực. Coi pace là fast. Dừng khi thay đổi đã tới bước "
        f"'{STAGE_LABEL[until]}' (không làm bước đó), khi gặp cổng người duyệt, hoặc khi thiếu quyết định nghiệp vụ. "
        "Đừng dừng chỉ để báo tiến độ hay hỏi có làm tiếp không: không ai đọc tới sáng.",
        budget,
        "Không hỏi người dùng. Thiếu quyết định nghiệp vụ thì ghi bằng lệnh issue ở dưới với --kind \"thiếu quyết định\" "
        "--blocking, và ghi thêm câu hỏi vào cuối câu trả lời trên một dòng bắt đầu bằng 'CẦN NGƯỜI:', rồi dừng.",
        report,
        commit + "Không push lên nhánh chính, không mở PR, không merge, không chạy flow.py approve/reject/merged/triage, "
        "không hạ mức rủi ro hay lane (--lower), không chọn thay người trong choices.md (flow.py pick), "
        "không dùng --force. Không đăng tài liệu hay code lên artifact hay dịch vụ ngoài nào: dự án là riêng tư, "
        "chỉ người mới quyết định chia sẻ.",
    ])


def git_ok(root: Path, *args: str) -> tuple[bool, str]:
    r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)
    return r.returncode == 0, (r.stdout + r.stderr).strip()


def ensure_worktree(p: "Project", c: "Change", date: str, dry: bool) -> Path:
    wt = p.dir / "worktrees" / c.dir.name
    branch = f"flowkit/night/{date}/{c.id}"
    if wt.is_dir():
        return wt
    if dry:
        print(f"  [dry-run] git worktree add {wt} -b {branch}")
        return wt
    exists, _ = git_ok(p.root, "rev-parse", "--verify", "--quiet", branch)
    ok, msg = git_ok(p.root, "worktree", "add", str(wt), branch) if exists else \
        git_ok(p.root, "worktree", "add", str(wt), "-b", branch)
    if not ok:
        raise FlowError(f"Không tạo được worktree cho {c.dir.name}: {msg}")
    c.status["workdir"] = str(wt)
    c.status["branch"] = branch
    c.save()
    return wt


# ---------------------------------------------------------------- tài liệu đêm đi cùng nhánh (phương án a)
# Trong đêm, .flow/ của dự án gốc là bản làm việc (board đọc ở đó). Sau mỗi lượt, runner chép tài liệu của thay đổi
# sang worktree và commit, để sáng ra code và tài liệu nằm chung nhánh flowkit/night/<ngày>/<id>.

def dirty_paths(root: Path, *paths: str) -> list[str]:
    """File khác HEAD (sửa, mới, chưa track) trong các đường dẫn, đọc bằng -z để không lệch cột hay vướng dấu nháy."""
    r = subprocess.run(["git", "status", "--porcelain", "-z", "-uall", "--", *paths], cwd=root, capture_output=True, text=True)
    out, items = [], r.stdout.split("\0")
    i = 0
    while i < len(items):
        it = items[i]
        if len(it) > 3:
            out.append(it[3:])
            if it[0] in "RC":  # đổi tên: mục kế là đường dẫn cũ
                i += 1
        i += 1
    return out


def night_doc_paths(p: "Project", c: "Change") -> list[str]:
    """Đường dẫn (tính từ gốc dự án) cần đi theo nhánh: cả thư mục thay đổi, cộng decision và constitution
    đang khác HEAD ở dự án gốc (vd decision mới tạo lúc plan, bài học thêm vào constitution)."""
    out = sorted(str(f.relative_to(p.root)) for f in c.dir.rglob("*") if f.is_file())
    for path in dirty_paths(p.root, ".flow/decisions", ".flow/constitution.md"):
        if (p.root / path).is_file() and path not in out:
            out.append(path)
    return out


def sync_docs_to_worktree(p: "Project", c: "Change", wt: Path) -> list[str]:
    """Chép tài liệu từ dự án gốc sang worktree. Thư mục thay đổi được chép y hệt (xoá file thừa bên worktree)."""
    dst = wt / ".flow" / "changes" / c.dir.name
    if dst.exists():
        shutil.rmtree(dst)
    paths = night_doc_paths(p, c)
    for rel in paths:
        target = wt / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p.root / rel, target)
    return paths


def branch_file(root: Path, branch: str, rel: str) -> bytes | None:
    r = subprocess.run(["git", "show", f"{branch}:{rel}"], cwd=root, capture_output=True)
    return r.stdout if r.returncode == 0 else None


def night_branch(c: "Change") -> str | None:
    """Nhánh runner tạo cho thay đổi. status.branch của thay đổi chưa chạy đêm chỉ là nhánh đang đứng, không tính."""
    b = c.status.get("branch") or ""
    return b if b.startswith("flowkit/night/") else None


def leftover_docs(p: "Project", c: "Change") -> tuple[list[str], list[str]]:
    """Bản làm việc ở dự án gốc khác HEAD của nhánh đang đứng: (giống hệt bản trên nhánh đêm, khác bản trên nhánh đêm)."""
    branch = night_branch(c)
    if not branch or not git(p.root, "rev-parse", "--verify", "--quiet", branch):
        return [], []
    dirty = set(dirty_paths(p.root, str(c.dir.relative_to(p.root)), ".flow/decisions", ".flow/constitution.md"))
    same, diff = [], []
    for rel in sorted(dirty):
        f = p.root / rel
        (same if f.is_file() and branch_file(p.root, branch, rel) == f.read_bytes() else diff).append(rel)
    return same, diff


def night_sync(p: "Project", c: "Change", quiet: bool = False) -> bool:
    """Chép tài liệu sang worktree của thay đổi và commit. Trả về True nếu có commit."""
    wt = Path(c.status.get("workdir") or "")
    if not night_branch(c) or not (wt / ".git").exists():
        raise FlowError(f"{c.dir.name} chưa có worktree của runner (chưa chạy đêm nào).")
    sync_docs_to_worktree(p, c, wt)
    if not git(wt, "status", "--porcelain"):
        if not quiet:
            print(f"{c.dir.name}: tài liệu trên nhánh {c.status['branch']} đã khớp, không có gì để commit.")
        return False
    git_ok(wt, "add", "-A")
    ok, msg = git_ok(wt, "commit", "-m", f"flowkit night: {c.dir.name} ({c.status['stage']})",
                     "-m", f"Flowkit-Change: {c.dir.name}")
    if not ok:
        raise FlowError(f"Commit trong worktree lỗi: {msg}")
    if not quiet:
        print(f"{c.dir.name}: đã commit tài liệu lên {c.status['branch']}.")
    return True


def night_tidy(p: "Project", c: "Change") -> None:
    """Bỏ bản làm việc ở dự án gốc khi nó giống hệt bản trên nhánh đêm, để merge/pull nhánh đó không bị git chặn."""
    same, diff = leftover_docs(p, c)
    if diff:
        raise FlowError(f"{c.dir.name}: các file sau khác bản trên nhánh {c.status.get('branch')}, không dọn:\n  "
                        + "\n  ".join(diff) + f"\nChép sang nhánh trước: flow.py night sync {c.id}")
    if not same:
        print(f"{c.dir.name}: không có gì để dọn.")
        return
    tracked = set(git(p.root, "ls-files", "--", *same).splitlines())
    if tracked:
        git_ok(p.root, "checkout", "HEAD", "--", *sorted(tracked))
    for rel in same:
        if rel not in tracked:
            (p.root / rel).unlink(missing_ok=True)
    print(f"{c.dir.name}: đã bỏ {len(same)} file ở dự án gốc (giống hệt bản trên {c.status['branch']}). "
          f"Giờ merge hoặc pull nhánh đó được.")


def change_progress(c: "Change") -> tuple:
    t = c.tasks()
    return (c.status["stage"], t["done"], tuple((x["name"], x["status"]) for x in c.status.get("checks", [])),
            json.dumps(c.status.get("approvals", []), sort_keys=True))


def cmd_run(a) -> None:
    root = find_root()
    p = Project(root)
    d, plan = load_plan(p, a.date)
    ap = plan.get("approved")
    if not ap:
        raise FlowError("Plan đêm chưa được duyệt. Người dùng duyệt trên board (tab Runner) hoặc tự chạy: flow.py night approve")
    if ap.get("hash") != plan_hash(plan):
        raise FlowError("plan.json đã bị sửa sau khi duyệt. Runner từ chối chạy; duyệt lại plan.")
    if hub_repos(p):
        raise FlowError(NO_NIGHT_HUB)
    cloud = plan["mode"] == "cloud"
    dry = a.dry_run
    claude = shutil.which("claude")
    if not claude and not dry:
        raise FlowError("Không thấy lệnh claude trong PATH.")
    if not git(root, "rev-parse", "--is-inside-work-tree"):
        raise FlowError("Runner cần dự án là git repo.")
    if cloud and not git(root, "ls-files", ".flowkit/scripts/flow.py"):
        raise FlowError("Chế độ cloud cần flowkit chép trong repo và đã commit: flow.py vendor, rồi commit .flowkit/")
    ensure_gitignore(p.dir)
    (d / "logs").mkdir(parents=True, exist_ok=True)
    (d / "STOP").unlink(missing_ok=True)
    os.environ["FLOWKIT_RUN_DIR"] = str(d)
    started = dt.datetime.now()
    deadline = started + dt.timedelta(hours=plan["max_hours"])
    spent = 0.0
    caff = None
    if sys.platform == "darwin" and shutil.which("caffeinate") and not dry and not cloud:
        caff = subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())])

    def event(**kw):
        with (d / "log.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"at": now(), **kw}, ensure_ascii=False) + "\n")

    def stop_reason() -> str | None:
        if (d / "STOP").exists():
            return "người dùng bấm Dừng"
        if dt.datetime.now() >= deadline:
            return f"hết {plan['max_hours']} giờ"
        if plan.get("budget_usd") and spent >= plan["budget_usd"]:
            return f"hết ngân sách {plan['budget_usd']} USD"
        return None

    event(event="start", mode=plan["mode"], dry_run=dry, plan_hash=ap["hash"])
    print(f"Runner {d.name} · {plan['mode']} · tới {deadline:%H:%M}" + (" · DRY RUN" if dry else ""))
    summary = []
    reason = None
    for it in plan["items"]:
        reason = stop_reason()
        if reason:
            break
        c = p.get_change(it["change"])
        until = it["until"]
        st = c.stages()
        row = {"change": c.dir.name, "from": c.status["stage"], "until": until, "attempts": 0, "cost": 0.0, "result": ""}
        summary.append(row)
        print(f"\n▶ {c.dir.name}: {c.status['stage']} → dừng trước {until}")

        if cloud:
            prompt = night_prompt(c, until, plan, ".flowkit", cloud=True, minutes=it["max_minutes"], turns=it["max_turns"])
            cmd = [claude or "claude", "--cloud", prompt]
            if dry:
                print("  [dry-run] " + " ".join(cmd[:2]) + " <prompt>")
                print("    " + cmd[2].replace("\n", "\n    "))
                row["result"] = "dry-run"
                continue
            r = subprocess.run(cmd, cwd=root, capture_output=True, text=True, timeout=300)
            logf = d / "logs" / f"{c.dir.name}-cloud.txt"
            logf.write_text(r.stdout + "\n" + r.stderr, encoding="utf-8")
            event(event="cloud", change=c.dir.name, code=r.returncode)
            if r.returncode != 0:
                add_issue(p, c, "môi trường", "Không tạo được phiên cloud", need="Xem log, kiểm tra claude --cloud chạy tay được không",
                          detail=(r.stderr or r.stdout)[-800:], log=str(logf.relative_to(root)))
                row["result"] = "lỗi tạo phiên cloud"
            else:
                row["result"] = "đã giao cho cloud: " + (r.stdout.strip().splitlines() or [""])[-1][:200]
            continue

        wt = ensure_worktree(p, c, plan["date"], dry)
        setup_log = d / "logs" / f"{c.dir.name}-setup.txt"
        err = setup_worktree(p, c, wt, setup_log, dry)
        if err:
            add_issue(p, c, "môi trường", "Không chuẩn bị được worktree (stack.setup)",
                      need="Chạy tay các lệnh trong stack.setup ở worktree để xem lỗi, sửa .flow/config.json rồi chạy lại",
                      detail=err, log=str(setup_log.relative_to(root)))
            row["result"] = "lỗi setup worktree"
            continue
        fails = 0
        while True:
            reason = stop_reason()
            if reason:
                break
            c = p.get_change(c.dir.name)
            if st.index(c.status["stage"]) >= st.index(until):
                row["result"] = f"tới {STAGE_LABEL[until]}"
                break
            nxt = c.next_step()
            if nxt.get("blocked"):
                add_issue(p, c, "cổng duyệt", nxt["text"], need="Duyệt, chọn hoặc yêu cầu sửa trên board (tab Việc của tôi), đêm sau runner làm tiếp")
                row["result"] = "dừng ở cổng duyệt"
                break
            t0 = dt.datetime.now()
            limit = max(60, min(it["max_minutes"] * 60, (deadline - t0).total_seconds()))
            turn_end = t0 + dt.timedelta(seconds=limit)
            budget_left = max(plan["budget_usd"] - spent, 0.01) if plan.get("budget_usd") else None
            prompt = night_prompt(c, until, plan, str(PLUGIN_ROOT), cloud=False, minutes=int(limit // 60),
                                  turns=it["max_turns"], turn_deadline=turn_end, night_deadline=deadline,
                                  budget_left=budget_left)
            cmd = [claude or "claude", "-p", prompt, "--permission-mode", "auto", "--output-format", "json",
                   "--max-turns", str(it["max_turns"]), "--add-dir", str(root),
                   "--disallowedTools", *PUBLISH_TOOLS, PR_PUSH_RULE]
            if budget_left is not None:
                cmd += ["--max-budget-usd", f"{budget_left:.2f}"]
            if plan.get("model"):
                cmd += ["--model", plan["model"]]
            row["attempts"] += 1
            if dry:
                print(f"  [dry-run] (cwd {wt}) claude -p <prompt> " + " ".join(cmd[3:]))
                print("    " + prompt.replace("\n", "\n    "))
                row["result"] = "dry-run"
                break
            before = change_progress(c)
            env = {**os.environ, "FLOWKIT_HOME": str(root), "FLOWKIT_CHANGE": c.dir.name, "FLOWKIT_RUN_DIR": str(d),
                   "FLOWKIT_STARTED": t0.isoformat(), "FLOWKIT_TURN_DEADLINE": turn_end.isoformat(),
                   "FLOWKIT_DEADLINE": deadline.isoformat(), "FLOWKIT_MAX_TURNS": str(it["max_turns"])}
            if budget_left is not None:
                env["FLOWKIT_BUDGET_LEFT"] = f"{budget_left:.2f}"
            logf = d / "logs" / f"{c.dir.name}-{row['attempts']}.json"
            issues_before = len(parse_issues(d))
            try:
                r = subprocess.run(cmd, cwd=wt, env=env, capture_output=True, text=True, timeout=limit)
                out, code, timed_out = r.stdout, r.returncode, False
                logf.write_text(r.stdout + ("\n--- stderr ---\n" + r.stderr if r.stderr else ""), encoding="utf-8")
            except subprocess.TimeoutExpired as e:
                out, code, timed_out = (e.stdout or b"").decode() if isinstance(e.stdout, bytes) else (e.stdout or ""), 124, True
                logf.write_text(out, encoding="utf-8")
            try:
                res = json.loads(out.strip().splitlines()[-1]) if out.strip() else {}
            except ValueError:
                res = {}
            cost = float(res.get("total_cost_usd") or 0)
            spent += cost
            row["cost"] += cost
            text = str(res.get("result") or "")
            rel = str(logf.relative_to(root))
            event(event="attempt", change=c.dir.name, n=row["attempts"], code=code, cost=cost, timeout=timed_out)
            c = p.get_change(c.dir.name)
            if plan["commit"]:
                try:
                    night_sync(p, c, quiet=True)
                except FlowError as e:
                    add_issue(p, c, "môi trường", f"Không commit được lên nhánh đêm: {e}", log=rel,
                              need="Xem worktree, commit tay")
            new = [x for x in parse_issues(d)[issues_before:] if x["change"] == c.dir.name]
            m = re.search(r"CẦN NGƯỜI:\s*(.+)", text)
            if m and not any(x["kind"] == "thiếu quyết định" for x in new):
                add_issue(p, c, "thiếu quyết định", m.group(1).strip()[:500],
                          need="Trả lời rồi chạy tiếp /flowkit:next", log=rel)
            if m or any(x.get("blocking") for x in new):
                row["result"] = "chờ quyết định của bạn" if m or any(x["kind"] == "thiếu quyết định" for x in new) \
                    else "Claude báo sự cố chặn: " + next(x["kind"] for x in new if x.get("blocking"))
                break
            if timed_out:
                add_issue(p, c, "giới hạn", f"Hết {it['max_minutes']} phút cho một lượt", log=rel,
                          need="Tăng phút trong plan đêm, hoặc chia nhỏ task")
            elif code != 0 or res.get("is_error"):
                add_issue(p, c, "môi trường", f"claude -p thoát {code}", detail=(text or out)[-800:], log=rel,
                          need="Xem log; kiểm tra đăng nhập, mạng, quyền")
            if change_progress(c) == before:
                fails += 1
                if fails >= 2:
                    add_issue(p, c, "kẹt", "Hai lượt liền không tiến thêm được", tried=f"{row['attempts']} lượt",
                              need="Xem log và board, gỡ chỗ kẹt rồi đưa vào plan đêm sau", log=rel)
                    row["result"] = "kẹt, đã bỏ qua"
                    break
            else:
                fails = 0
        row["to"] = p.get_change(c.dir.name).status["stage"]
        if reason:
            row["result"] = row["result"] or f"dừng giữa chừng ({reason})"
            break
    if reason:
        add_issue(p, None, "dừng", f"Runner dừng: {reason}")
    write_report(p, d, plan, summary, started, spent, reason, dry)
    event(event="end", reason=reason, spent=spent)
    if caff:
        caff.terminate()
    print(f"\nXong. Báo cáo: {d / 'report.md'}")


def write_report(p, d, plan, summary, started, spent, reason, dry) -> None:
    issues = parse_issues(d)
    lines = [f"# Báo cáo đêm {plan['date']}" + (" (dry run)" if dry else ""), "",
             f"- Chạy từ {started:%H:%M} tới {dt.datetime.now():%H:%M}, chế độ {plan['mode']}",
             f"- Chi phí ước tính: {spent:.2f} USD", f"- Dừng vì: {reason or 'hết việc trong plan'}",
             f"- Sổ vấn đề: {len(issues)} mục (issues.md)", "",
             "| Thay đổi | Từ | Tới | Lượt | USD | Kết quả |", "|---|---|---|---|---|---|"]
    for r in summary:
        lines.append(f"| {r['change']} | {r['from']} | {r.get('to', r['from'])} | {r['attempts']} | {r['cost']:.2f} | {r['result']} |")
    base = git(p.root, "rev-parse", "--abbrev-ref", "HEAD") or "main"
    lines += ["", f"Xem diff từng thay đổi: `git log -p {base}..flowkit/night/{plan['date']}/<id>`"]
    if plan["mode"] == "local" and plan["commit"]:
        lines += ["", "Tài liệu của mỗi thay đổi (plan, tasks, review, status) đã được commit lên nhánh đêm cùng với code. "
                  "Bản ở `.flow/` của dự án gốc là bản làm việc cho board. Trước khi merge hoặc pull nhánh đêm vào nhánh "
                  "đang đứng, chạy `flow.py night tidy` để bỏ bản làm việc giống hệt bản trên nhánh (git chặn merge khi còn "
                  "các file đó). Sửa thêm tài liệu sau đêm thì `flow.py night sync <id>` để chép lại sang nhánh."]
    (d / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def cmd_vendor(a) -> None:
    """Chép flowkit vào repo (.flowkit/) để chạy được trên cloud, nơi không có plugin."""
    p = Project(find_root())
    dst = p.root / (a.dir or ".flowkit")
    for sub in ("scripts", "templates", "commands", "skills", "board", "vendor"):
        if (dst / sub).exists():
            shutil.rmtree(dst / sub)
        shutil.copytree(PLUGIN_ROOT / sub, dst / sub, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    shutil.copy2(PLUGIN_ROOT / "RULES.md", dst / "RULES.md")
    (dst / "README.md").write_text("Bản chép flowkit để chạy trên cloud. Cập nhật: flow.py vendor. Đừng sửa tay.\n", encoding="utf-8")
    print(f"Đã chép flowkit vào {dst}. Commit thư mục này để phiên cloud dùng được.")


# ---------------------------------------------------------------- số đo (P2)

SEGMENTS = [("intent", "Intent"), ("spec", "Spec"), ("wait:spec.md", "Chờ duyệt spec"), ("plan", "Plan"),
            ("wait:plan.md", "Chờ duyệt plan"), ("build", "Build"), ("review", "Review"),
            ("wait:review.md", "Chờ duyệt review"), ("pr", "Mở PR, sửa CI"), ("wait:merge", "Chờ merge")]
SEGMENT_LABEL = dict(SEGMENTS)


def _t(v: str | None) -> "dt.datetime | None":
    try:
        return dt.datetime.fromisoformat(v) if v else None
    except ValueError:
        return None


def _union(iv: list) -> list:
    out = []
    for a, b in sorted(x for x in iv if x[1] > x[0]):
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def _hours(iv: list) -> float:
    return sum((b - a).total_seconds() for a, b in iv) / 3600


def _overlap(a, b, waits: list) -> float:
    return sum(max(0.0, (min(b, y) - max(a, x)).total_seconds()) for x, y in waits) / 3600


def change_events(c: "Change") -> list[dict]:
    """Sự kiện của thay đổi. Thay đổi tạo trước 0.5.0 chưa có nhật ký: dựng lại gần đúng từ history và approvals."""
    evs = c.status.get("events")
    if evs:
        return evs
    out = [{"at": c.status.get("created"), "ev": "created"}]
    for st, h in (c.status.get("history") or {}).items():
        if h.get("start"):
            out.append({"at": h["start"], "ev": "enter", "stage": st})
    for ap in c.status.get("approvals", []):
        st = FILE_STAGE.get(ap["file"])
        req = ap.get("requested") or ((c.status.get("history") or {}).get(st) or {}).get("end")
        if req:
            out.append({"at": req, "ev": "approval_requested", "file": ap["file"]})
        if ap.get("at") and ap["status"] != "pending":
            out.append({"at": ap["at"], "ev": ap["status"], "file": ap["file"]})
    m = (c.status.get("history") or {}).get("merged", {}).get("start")
    if m:
        out.append({"at": m, "ev": "merged"})
    return sorted((e for e in out if e.get("at")), key=lambda e: e["at"])


def change_metrics(c: "Change", until: "dt.datetime | None" = None) -> dict:
    evs = change_events(c)
    end = until or dt.datetime.now().astimezone()
    merged_at = next((_t(e["at"]) for e in evs if e["ev"] == "merged"), None)
    closed_at = _t((c.status.get("closed") or {}).get("at"))
    stop = merged_at or closed_at or end
    # khoảng chờ: người duyệt từng file, và PR chờ merge
    waits: dict[str, list] = {}
    open_req: dict[str, "dt.datetime"] = {}
    pr_open = None
    rejects = 0
    for e in evs:
        t = _t(e["at"])
        if e["ev"] == "approval_requested":
            open_req.setdefault(e["file"], t)
        elif e["ev"] in ("approved", "changes_requested") and e.get("file") in open_req:
            waits.setdefault("wait:" + e["file"], []).append((open_req.pop(e["file"]), t))
            rejects += e["ev"] == "changes_requested"
        elif e["ev"] == "pr_opened" and pr_open is None:
            pr_open = t
    for file, t in open_req.items():
        waits.setdefault("wait:" + file, []).append((t, stop))
    if pr_open:
        waits["wait:merge"] = [(pr_open, merged_at or stop)]
    all_waits = _union([x for v in waits.values() for x in v])
    # thời gian làm ở từng bước = thời gian ở bước trừ phần đang chờ người
    enters = [(_t(e["at"]), e["stage"]) for e in evs if e["ev"] == "enter" and e.get("stage") != "merged"]
    seg = {k: 0.0 for k, _ in SEGMENTS}
    for i, (t, st) in enumerate(enters):
        nxt = enters[i + 1][0] if i + 1 < len(enters) else stop
        if nxt > t and st in seg:
            seg[st] += max(0.0, (nxt - t).total_seconds() / 3600 - _overlap(t, nxt, all_waits))
    for k, v in waits.items():
        seg[k] = seg.get(k, 0.0) + _hours(v)
    created = _t(c.status.get("created"))
    origin = c.status.get("origin") or {}
    detected = _t(origin.get("detected")) if origin.get("type") == "incident" else None
    return {"change": c.dir.name, "title": c.status.get("title"), "lane": c.status.get("lane"), "risk": c.risk,
            "kind": c.status.get("kind"), "stage": c.status.get("stage"), "closed": bool(closed_at),
            "merged_at": merged_at.isoformat() if merged_at else None,
            "lead_h": round((merged_at - created).total_seconds() / 3600, 2) if merged_at and created else None,
            "age_h": round((stop - created).total_seconds() / 3600, 2) if created else None,
            "segments": {k: round(v, 2) for k, v in seg.items() if v > 0.005},
            "waiting_h": round(_hours(all_waits), 2), "rejects": rejects,
            "forced": sum(1 for e in evs if e.get("forced")),
            "incident_h": round((merged_at - detected).total_seconds() / 3600, 2) if merged_at and detected else None}


def reverted_by_git(p: "Project") -> set:
    """SHA bị revert theo commit message chuẩn của git ('This reverts commit <sha>')."""
    log = "\n".join(git(r, "log", "-n", "3000", "--format=%B", "--grep", "This reverts commit")
                    for r in [p.root, *hub_repos(p).values()])
    return set(re.findall(r"This reverts commit ([0-9a-f]{7,40})", log))


def _median(xs: list) -> float | None:
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


def fmt_h(h: float | None) -> str:
    if h is None:
        return "—"
    if h < 1:
        return f"{round(h * 60)} phút"
    return f"{h:.1f} h" if h < 48 else f"{h / 24:.1f} ngày"


def metrics_data(p: "Project", days: int | None = None) -> dict:
    cfg = {"window_days": 30, "lead_time_target_days": None, "revert_rate_max": None, **(p.config.get("metrics") or {})}
    days = days or cfg["window_days"]
    end = dt.datetime.now().astimezone()
    start = end - dt.timedelta(days=days)
    changes = p.all_changes()
    rows = {c.dir.name: change_metrics(c, end) for c in changes}
    git_rev = reverted_by_git(p)
    fixes_of: dict[str, list] = {}
    for c in changes:
        if c.status.get("fixes"):
            fixes_of.setdefault(c.status["fixes"], []).append(c.dir.name)
    for c in changes:
        r = rows[c.dir.name]
        shas = all_commits(c, base=False)
        auto = any(any(s.startswith(g) or g.startswith(s) for g in git_rev) for s in shas)
        r["reverted"] = bool(c.status.get("reverted")) or auto
        r["reverted_auto"] = auto and not c.status.get("reverted")
        r["fixed_by"] = fixes_of.get(c.dir.name, [])
    merged = [r for r in rows.values() if r["merged_at"] and _t(r["merged_at"]) >= start]
    opened = [r for r in rows.values() if not r["merged_at"] and not r["closed"]]
    base_set = merged or opened
    seg_med = {k: _median([r["segments"].get(k, 0.0) for r in base_set]) for k, _ in SEGMENTS}
    seg_med = {k: v for k, v in seg_med.items() if v}
    total = sum(seg_med.values()) or 1
    bottleneck = max(seg_med, key=seg_med.get) if seg_med else None
    lead = _median([r["lead_h"] for r in merged])
    n_rev = sum(r["reverted"] for r in merged)
    n_esc = sum(bool(r["fixed_by"]) for r in merged)
    rate = (n_rev / len(merged)) if merged else None
    inc = [r["incident_h"] for r in merged if r["incident_h"] is not None]
    baseline = read_json(p.dir / "metrics" / "baseline.json")
    target_h = cfg["lead_time_target_days"] * 24 if cfg.get("lead_time_target_days") else None
    verdict = None
    if merged and (baseline or target_h is not None or cfg.get("revert_rate_max") is not None):
        ref_lead = target_h if target_h is not None else (baseline or {}).get("lead_h")
        ref_rate = cfg["revert_rate_max"] if cfg.get("revert_rate_max") is not None else (baseline or {}).get("revert_rate")
        fast = None if ref_lead is None or lead is None else lead <= ref_lead
        worse = None if ref_rate is None or rate is None else rate > ref_rate
        grid = {(True, False): "Đạt tốc độ, revert không tăng: mở rộng sang nhóm khác",
                (True, True): "Đạt tốc độ nhưng revert tăng: thêm test cho các lỗi bị lọt",
                (False, False): "Chưa nhanh hơn, revert không tăng: xem lại có chọn đúng nút thắt không",
                (False, True): "Chậm hơn và revert tăng: quay lại chế độ shadow"}
        verdict = {"fast": fast, "worse": worse, "text": grid.get((fast, worse)) if None not in (fast, worse) else None,
                   "ref_lead_h": ref_lead, "ref_rate": ref_rate, "few": len(merged) < 5}
    return {"days": days, "from": start.isoformat(timespec="minutes"), "to": end.isoformat(timespec="minutes"),
            "merged": len(merged), "open": len(opened), "closed": sum(r["closed"] for r in rows.values()),
            "basis": "merged" if merged else "open",
            "lead_h": lead, "reverted": n_rev, "revert_rate": rate, "escaped": n_esc,
            "segments": [{"id": k, "label": SEGMENT_LABEL[k], "median_h": round(seg_med[k], 2),
                          "share": round(seg_med[k] / total, 3), "wait": k.startswith("wait:")} for k, _ in SEGMENTS if k in seg_med],
            "bottleneck": {"id": bottleneck, "label": SEGMENT_LABEL[bottleneck], "median_h": round(seg_med[bottleneck], 2),
                           "share": round(seg_med[bottleneck] / total, 3)} if bottleneck else None,
            "incidents_fixed": len(inc), "incident_h": _median(inc),
            "targets": {"lead_time_days": cfg.get("lead_time_target_days"), "revert_rate_max": cfg.get("revert_rate_max")},
            "baseline": baseline, "verdict": verdict, "changes": list(rows.values())}


def cmd_metrics(a) -> None:
    p = Project(find_root())
    if a.change:
        r = change_metrics(p.get_change(a.change))
        if a.json:
            print(json.dumps(r, ensure_ascii=False, indent=2))
            return
        print(f"{r['change']} · lane {r['lane']} · rủi ro {r['risk']} · {STAGE_LABEL.get(r['stage'], r['stage'])}")
        print(f"  tổng: {fmt_h(r['lead_h'] if r['lead_h'] is not None else r['age_h'])}"
              f"{'' if r['lead_h'] is not None else ' (chưa merge)'}, trong đó chờ người {fmt_h(r['waiting_h'])}; "
              f"bị yêu cầu sửa {r['rejects']} lần")
        for k, _ in SEGMENTS:
            if k in r["segments"]:
                print(f"  {SEGMENT_LABEL[k]:<18} {fmt_h(r['segments'][k])}")
        return
    m = metrics_data(p, a.days)
    if a.save_baseline:
        if not m["merged"]:
            raise FlowError("Chưa có thay đổi nào merge trong khoảng này: không có gì để làm mốc.")
        b = {"saved": now(), "days": m["days"], "merged": m["merged"], "lead_h": m["lead_h"],
             "revert_rate": m["revert_rate"], "segments": {x["id"]: x["median_h"] for x in m["segments"]},
             "note": a.note or ""}
        write_json(p.dir / "metrics" / "baseline.json", b)
        print(f"Đã lưu mốc vào {p.dir / 'metrics' / 'baseline.json'} (lead time {fmt_h(b['lead_h'])}, "
              f"revert {b['revert_rate']:.0%}). Commit file này để cả nhóm so cùng một mốc.")
        return
    if a.json:
        print(json.dumps(m, ensure_ascii=False, indent=2))
        return
    b, t, v = m["baseline"] or {}, m["targets"], m["verdict"]
    print(f"Số đo {m['days']} ngày (tới {m['to'][:10]}): {m['merged']} merged, {m['open']} đang mở, {m['closed']} đã đóng")
    extra = []
    if b.get("lead_h") is not None:
        extra.append(f"mốc {fmt_h(b['lead_h'])}")
    if t.get("lead_time_days"):
        extra.append(f"mục tiêu {t['lead_time_days']} ngày")
    print(f"  Tốc độ:     lead time median {fmt_h(m['lead_h'])}" + (f" ({', '.join(extra)})" if extra else ""))
    if m["merged"]:
        extra = []
        if b.get("revert_rate") is not None:
            extra.append(f"mốc {b['revert_rate']:.0%}")
        if t.get("revert_rate_max") is not None:
            extra.append(f"trần {t['revert_rate_max']:.0%}")
        print(f"  Chất lượng: revert {m['reverted']}/{m['merged']} = {m['revert_rate']:.0%}"
              + (f" ({', '.join(extra)})" if extra else "") + f"; phải sửa tiếp (fix-forward) {m['escaped']}/{m['merged']}")
    print(f"  Thời gian theo khâu (median, {'thay đổi đã merge' if m['basis'] == 'merged' else 'thay đổi đang mở, chưa có cái nào merge'}):")
    for x in m["segments"]:
        print(f"    {x['label']:<18} {fmt_h(x['median_h']):>10}  {'█' * max(1, round(x['share'] * 30))}")
    if not m["segments"]:
        print("    (chưa đủ dữ liệu thời gian)")
    if m["bottleneck"]:
        bn = m["bottleneck"]
        print(f"  Nút thắt: {bn['label']} (median {fmt_h(bn['median_h'])}, {bn['share']:.0%} tổng)")
    if m["incidents_fixed"]:
        print(f"  Sự cố: {m['incidents_fixed']} đã sửa, phát hiện → merge median {fmt_h(m['incident_h'])}")
    if v:
        if v["text"]:
            print(f"  Kết luận: {v['text']}" + (" (dưới 5 thay đổi: chưa đủ để kết luận chắc)" if v["few"] else ""))
        else:
            print("  Kết luận: thiếu mốc hoặc mục tiêu cho tốc độ hay chất lượng (metrics.* trong config, hoặc --save-baseline)")
    elif m["merged"]:
        print("  Chưa có mốc hay mục tiêu: đặt metrics.lead_time_target_days và metrics.revert_rate_max trong config, "
              "hoặc lưu mốc hiện tại bằng flow.py metrics --save-baseline")


# ---------------------------------------------------------------- eval cho reviewer, shadow (P4)

# Một prompt cho reviewer độc lập: skill reviewing-a-change, shadow-review.md và flow.py eval run dùng chung,
# để kết quả eval nói đúng về reviewer đang chạy thật.
REVIEWER_PROMPT = (
    "Review diff theo hai trục. (A) Đúng spec: với từng tiêu chí nghiệm thu, diff có đáp ứng không, test nào chứng minh. "
    "(B) Chất lượng: lỗi logic, bảo mật, xử lý lỗi, dữ liệu, đặt tên, trùng lặp, vi phạm constitution hay chính sách review. "
    "Không sửa file. Ghi mỗi phát hiện trên một dòng đúng dạng:\n"
    "FINDING: <file>:<dòng> | <chặn|nên sửa|nit> | <lý do và cách sửa>\n"
    "Không có phát hiện nào thì ghi đúng một dòng: FINDING: none")
FINDING_RE = re.compile(r"^\s*[-*]?\s*FINDING:\s*([^\s|:]+)(?::(\d+))?[^|]*\|\s*([^|]*?)\s*\|\s*(.*)$", re.M | re.I)
EVAL_SOURCES = ["revert", "incident", "fix-forward", "review-miss", "review-catch"]


def parse_findings(text: str) -> list[dict]:
    out = []
    for m in FINDING_RE.finditer(text or ""):
        if m.group(1).lower() == "none":
            continue
        out.append({"file": m.group(1).lstrip("./"), "line": int(m.group(2)) if m.group(2) else None,
                    "severity": m.group(3).strip().lower(), "text": m.group(4).strip()})
    return out


def finding_hits(findings: list[dict], where: list[dict], tol: int = 10) -> bool:
    """Reviewer có chỉ ra lỗi không: cùng file (khớp đuôi đường dẫn), dòng lệch không quá `tol`; nit không tính."""
    for f in findings:
        if f["severity"].startswith("nit"):
            continue
        for w in where:
            wf = w["file"].lstrip("./")
            if not (f["file"] == wf or f["file"].endswith("/" + wf) or wf.endswith("/" + f["file"])):
                continue
            if w.get("line") is None or f["line"] is None or abs(f["line"] - w["line"]) <= tol:
                return True
    return False


def evals_dir(p: "Project") -> Path:
    return p.dir / "evals" / "reviewer"


def load_cases(p: "Project") -> list[dict]:
    d = evals_dir(p)
    return [read_json(x) for x in sorted(d.glob("*.json"))] if d.is_dir() else []


def flowkit_version() -> str:
    return (read_json(PLUGIN_ROOT / ".claude-plugin" / "plugin.json", {}) or {}).get("version", "?")


def parse_where(items: list[str]) -> list[dict]:
    out = []
    for x in items or []:
        m = re.match(r"^(.+?)(?::(\d+))?$", x.strip())
        out.append({"file": m.group(1), "line": int(m.group(2)) if m.group(2) else None})
    return out


def eval_prompt(p: "Project", case: dict) -> tuple[str, str]:
    diff = git(p.root, "diff", case["base"], case["head"], "--", ".", ":(exclude).flow", ":(exclude).flowkit")
    if not diff:
        raise FlowError(f"Ca {case['id']}: diff {case['base'][:10]}..{case['head'][:10]} rỗng hoặc không đọc được commit.")
    if len(diff) > 150_000:
        diff = diff[:150_000] + "\n... (cắt bớt)"
    pol_path = next((p.root / x for x in ["REVIEW.md", ".github/REVIEW.md", "docs/REVIEW.md"] if (p.root / x).is_file()), None)
    pol = read_text(pol_path) if pol_path else ""
    prompt = (REVIEWER_PROMPT
              + "\nChỉ dựa vào diff dưới đây: code trong thư mục hiện tại đã khác, đừng đọc nó."
              + (f"\n\nChính sách review của nhóm ({pol_path.name}):\n{pol}" if pol else "")
              + f"\n\nDiff:\n```diff\n{diff}\n```")
    return prompt, hashlib.sha256(pol.encode()).hexdigest()[:12]


def cmd_eval(a) -> None:
    p = Project(find_root())
    d = evals_dir(p)
    if a.action == "add":
        if not a.bug or not a.where:
            raise FlowError("Cần --bug \"<lỗi gì>\" và ít nhất một --where <file[:dòng]>.")
        if not a.confirmed_by:
            raise FlowError("Cần --confirmed-by <người hiểu code đã xác nhận đây là lỗi thật>: eval sai làm hỏng mọi phép so.")
        c = p.get_change(a.change) if a.change else None
        cm = (c.status.get("commits") or {}) if c else {}
        base, head = a.base or cm.get("base"), a.head or cm.get("merge") or cm.get("head")
        if not base or not head:
            raise FlowError("Không biết commit gốc/đầu của diff có lỗi: thêm --base <sha> --head <sha>.")
        for x in (base, head):
            if not git(p.root, "rev-parse", "--verify", f"{x}^{{commit}}"):
                raise FlowError(f"Không thấy commit {x} trong repo.")
        nums = [int(x["id"]) for x in load_cases(p) if str(x.get("id", "")).isdigit()]
        cid = f"{(max(nums) + 1) if nums else 1:03d}"
        case = {"id": cid, "title": a.title or a.bug[:60], "change": c.dir.name if c else None, "source": a.source,
                "base": git(p.root, "rev-parse", base), "head": git(p.root, "rev-parse", head), "bug": a.bug,
                "where": parse_where(a.where), "confirmed_by": a.confirmed_by, "created": now()}
        write_json(d / f"{cid}-{slugify(case['title'])}.json", case)
        print(f"Đã thêm ca eval {cid} ({a.source}). Chạy: flow.py eval run --case {cid}")
        return
    cases = load_cases(p)
    runs = sorted((p.dir / "evals" / "runs").glob("*.json")) if (p.dir / "evals" / "runs").is_dir() else []
    last = read_json(runs[-1]) if runs else None
    if a.action == "list":
        if not cases:
            print("Chưa có ca eval. Nguồn tốt: thay đổi bị revert, sự cố, fix-forward, lỗi review bỏ sót. flow.py eval add ...")
            return
        res = {r["case"]: r for r in (last or {}).get("results", [])}
        for x in cases:
            r = res.get(x["id"])
            mark = "  ?  " if not r else (" bắt " if r["caught"] else " SÓT ")
            print(f"[{mark}] {x['id']} {x['source']:<12} {x['title']}  ({', '.join(w['file'] + (':' + str(w['line']) if w['line'] else '') for w in x['where'])})")
        if last:
            print(f"Lần chạy cuối: {last['at']} · model {last.get('model') or 'mặc định'} · bắt {last['caught']}/{last['total']}")
        return
    # run
    if a.case:
        cases = [x for x in cases if x["id"] == a.case]
    if not cases:
        raise FlowError("Không có ca eval nào để chạy.")
    claude = shutil.which("claude")
    if not claude and not a.dry_run:
        raise FlowError("Không thấy lệnh claude trong PATH.")
    results, spent = [], 0.0
    pol_sha = ""
    for x in cases:
        prompt, pol_sha = eval_prompt(p, x)
        cmd = [claude or "claude", "-p", prompt, "--output-format", "json", "--max-turns", "3"]
        if a.model:
            cmd += ["--model", a.model]
        if a.dry_run:
            print(f"[dry-run] ca {x['id']}: claude -p <prompt {len(prompt)} ký tự> {' '.join(cmd[3:])}")
            print("    " + prompt[:600].replace("\n", "\n    ") + ("\n    ..." if len(prompt) > 600 else ""))
            continue
        r = subprocess.run(cmd, cwd=p.root, capture_output=True, text=True, timeout=a.timeout)
        try:
            res = json.loads(r.stdout.strip().splitlines()[-1]) if r.stdout.strip() else {}
        except ValueError:
            res = {}
        text = str(res.get("result") or "")
        found = parse_findings(text)
        ok = finding_hits(found, x["where"])
        cost = float(res.get("total_cost_usd") or 0)
        spent += cost
        results.append({"case": x["id"], "caught": ok, "findings": found, "cost": cost, "error": r.returncode != 0 or not res})
        print(f"  {x['id']}: {'bắt được' if ok else 'BỎ SÓT'} ({len(found)} phát hiện{', lỗi khi chạy claude' if results[-1]['error'] else ''})")
    if a.dry_run:
        return
    run = {"at": now(), "model": a.model, "prompt_sha": hashlib.sha256(REVIEWER_PROMPT.encode()).hexdigest()[:12],
           "policy_sha": pol_sha, "flowkit": flowkit_version(), "total": len(results),
           "caught": sum(r["caught"] for r in results), "cost": round(spent, 4), "results": results}
    write_json(p.dir / "evals" / "runs" / f"{dt.datetime.now():%Y%m%d-%H%M%S}.json", run)
    print(f"Bắt {run['caught']}/{run['total']} · {spent:.3f} USD")
    if last:
        prev = {r["case"]: r["caught"] for r in last.get("results", [])}
        lost = [r["case"] for r in results if prev.get(r["case"]) and not r["caught"]]
        if lost:
            print(f"  ! Lần trước bắt được mà lần này sót: {', '.join(lost)}. Xem lại thay đổi về luật, skill, model.")
        for k, label in (("model", "model"), ("prompt_sha", "prompt reviewer"), ("policy_sha", "REVIEW.md")):
            if last.get(k) != run[k]:
                print(f"  ({label} khác lần chạy trước)")


def cmd_shadow(a) -> None:
    """So phát hiện của reviewer chạy shadow với lỗi đã biết (ca eval, revert, fix-forward)."""
    p = Project(find_root())
    cases = load_cases(p)
    rows = []
    for c in p.all_changes():
        text = c.doc("shadow-review.md")
        if not text.strip():
            continue
        found = parse_findings(text)
        known = [x for x in cases if x.get("change") == c.dir.name]
        fixed_by = [o.dir.name for o in p.all_changes() if o.status.get("fixes") == c.dir.name]
        rows.append({"change": c.dir.name, "findings": len(found), "known": len(known),
                     "caught": sum(finding_hits(found, x["where"]) for x in known), "fixed_by": fixed_by,
                     "reverted": bool(c.status.get("reverted"))})
    if a.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return
    if not rows:
        print("Chưa có shadow-review.md nào. Bật bằng review.mode = \"shadow\" trong .flow/config.json.")
        return
    for r in rows:
        bad = f", lỗi đã biết {r['known']}: shadow báo trước {r['caught']}" if r["known"] else ""
        later = " · bị revert" if r["reverted"] else ""
        later += f" · sửa tiếp bởi {', '.join(r['fixed_by'])}" if r["fixed_by"] else ""
        print(f"{r['change']}: {r['findings']} phát hiện{bad}{later}")
    k = sum(r["known"] for r in rows)
    if k:
        print(f"Tổng: shadow báo trước {sum(r['caught'] for r in rows)}/{k} lỗi đã biết.")
    unexplained = [r["change"] for r in rows if (r["reverted"] or r["fixed_by"]) and not r["known"]]
    if unexplained:
        print("Có lỗi lọt nhưng chưa thành ca eval (thêm bằng flow.py eval add): " + ", ".join(unexplained))


# ---------------------------------------------------------------- board

# ---------------------------------------------------------------- trang cho người (0.6.0)
# Ba trang HTML nằm trên máy: trang chọn quyết định (choices), review brief, hàng chờ của người.
# Không gửi gì ra ngoài. Đăng lên artifact chỉ qua /flowkit:share do người gõ (xem cmd_share).

Q_HEAD = re.compile(r"^##\s+(Q\d+)\s*[:.]\s*(.+?)\s*$", re.M)
OPT_HEAD = re.compile(r"^###\s+([A-Z])\s*[:.]\s*(.+?)\s*$", re.M)
REC_LINE = re.compile(r"^\s*(?:\*\*)?\s*Đề xuất\s*(?:\*\*)?\s*:\s*(?:\*\*)?\s*([A-Z])\b", re.M | re.I)


def parse_choices(text: str) -> list[dict]:
    """choices.md → [{id, title, body, options:[{key, name, body}], rec, rec_text, hash}]."""
    text = text.replace("\r", "")
    heads = list(Q_HEAD.finditer(text))
    out = []
    for i, m in enumerate(heads):
        block = text[m.end():heads[i + 1].start() if i + 1 < len(heads) else len(text)]
        rec = REC_LINE.search(block)
        rec_at = rec.start() if rec else len(block)
        opts = list(OPT_HEAD.finditer(block[:rec_at]))
        body = block[:opts[0].start()] if opts else block[:rec_at]
        options = []
        for j, o in enumerate(opts):
            end = opts[j + 1].start() if j + 1 < len(opts) else rec_at
            options.append({"key": o.group(1), "name": o.group(2), "body": block[o.end():end].strip()})
        norm = re.sub(r"\s+", " ", m.group(0) + block).strip()
        out.append({"id": m.group(1), "title": m.group(2), "body": body.strip(), "options": options,
                    "rec": rec.group(1) if rec else None, "rec_text": block[rec_at:].strip() if rec else "",
                    "hash": hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]})
    return out


def choices_problems_text(qs: list[dict]) -> list[str]:
    """Lỗi định dạng của choices.md: thiếu câu hỏi, câu hỏi dưới 2 phương án, thiếu dòng Đề xuất."""
    if not qs:
        return ["choices.md chưa có câu hỏi dạng '## Q1: ...'"]
    probs = []
    ids = [q["id"] for q in qs]
    if len(set(ids)) != len(ids):
        probs.append("choices.md có mã câu hỏi trùng nhau")
    for q in qs:
        if len(q["options"]) < 2:
            probs.append(f"{q['id']} cần ít nhất 2 phương án dạng '### A: ...'")
        if not q["rec"]:
            probs.append(f"{q['id']} thiếu dòng 'Đề xuất: <chữ cái>'")
        elif q["rec"] not in {o["key"] for o in q["options"]}:
            probs.append(f"{q['id']} đề xuất {q['rec']} nhưng không có phương án đó")
    return probs


def choice_state(c: "Change") -> dict | None:
    """Trạng thái trang chọn quyết định của thay đổi, None nếu chưa trình (flow.py choices)."""
    rec = c.status.get("choices")
    if not rec:
        return None
    qs = parse_choices(c.doc("choices.md"))
    picks = c.status.get("picks") or {}
    open_, stale = [], []
    for q in qs:
        pk = picks.get(q["id"])
        keys = {o["key"] for o in q["options"]}
        if not pk or pk.get("option") not in keys:
            open_.append(q["id"])
        elif pk.get("hash") != q["hash"]:
            stale.append(q["id"])
            open_.append(q["id"])
    return {"stage": rec.get("stage"), "at": rec.get("at"), "questions": qs, "picks": picks, "open": open_,
            "stale": stale, "format": choices_problems_text(qs)}


def choices_doc_for(stage: str) -> str:
    return "spec.md" if stage == "spec" else "plan.md"


def choice_problems(c: "Change", stage: str) -> list[str]:
    st = choice_state(c)
    if not st or st["stage"] != stage:
        return []
    if st["format"]:
        return st["format"]
    if st["open"]:
        msg = f"chờ người chọn {', '.join(st['open'])} trong choices.md"
        if st["stale"]:
            msg += f" ({', '.join(st['stale'])} đã sửa sau khi chọn, phải chọn lại)"
        return [msg]
    doc = choices_doc_for(stage)
    if not re.search(r"^##\s+Lựa chọn đã chốt", c.doc(doc), re.M | re.I):
        return [f"đã chọn xong nhưng {doc} chưa có mục '## Lựa chọn đã chốt'"]
    return []


def cmd_choices(a) -> None:
    """Claude chạy sau khi viết choices.md: kiểm định dạng, ghi nhận bước, sinh choices.html để người xem."""
    p = Project(find_root())
    c = p.get_change(a.change)
    if not c.doc("choices.md").strip():
        raise FlowError(f"Chưa có {c.dir / 'choices.md'}. Lấy khung: flow.py template choices")
    qs = parse_choices(c.doc("choices.md"))
    probs = choices_problems_text(qs)
    if probs:
        print("choices.md chưa đúng định dạng:")
        for x in probs:
            print(f"  - {x}")
        sys.exit(1)
    stage = c.status["stage"]
    if stage not in ("spec", "plan"):
        raise FlowError(f"Trang chọn quyết định dùng ở bước Spec hoặc Plan; thay đổi đang ở '{stage}'.")
    old = c.status.get("choices")
    if not old or old.get("stage") != stage:
        c.status["choices"] = {"stage": stage, "at": now()}
        c.event("choices", stage=stage, n=len(qs))
        c.save()
    out = write_page(p, "choices", c)
    st = choice_state(c)
    print(f"Đã trình {len(qs)} quyết định. Trang: {out}")
    if st["open"]:
        print(f"Chờ người chọn: {', '.join(st['open'])}. Người chọn trên board (tab Lựa chọn của thay đổi) "
              f"hoặc gõ: ! flow.py pick <Q> <phương án> --change {c.dir.name}  (hoặc --recommended để nhận mọi đề xuất)")
    else:
        print(f"Đã chọn xong. Ghi kết quả vào mục '## Lựa chọn đã chốt' của {choices_doc_for(stage)}.")


def set_pick(p: "Project", change_id: str | None, qid: str | None, option: str | None, by: str | None,
             note: str | None, recommended: bool = False) -> list[str]:
    c = p.get_change(change_id)
    st = choice_state(c)
    if not st:
        raise FlowError(f"{c.dir.name} chưa trình trang chọn quyết định (flow.py choices).")
    if st["format"]:
        raise FlowError("choices.md chưa đúng định dạng: " + "; ".join(st["format"]))
    by = by or p.user()
    picks = c.status.setdefault("picks", {})
    done = []
    targets = [q for q in st["questions"] if q["id"] in st["open"]] if recommended else \
        [q for q in st["questions"] if q["id"].upper() == (qid or "").upper()]
    if not targets:
        raise FlowError("Không còn câu hỏi nào chờ chọn." if recommended else f"Không có câu hỏi {qid} trong choices.md.")
    for q in targets:
        opt = q["rec"] if recommended else (option or "").upper()
        if opt not in {o["key"] for o in q["options"]}:
            raise FlowError(f"{q['id']} không có phương án {opt}. Có: {', '.join(o['key'] for o in q['options'])}")
        picks[q["id"]] = {"option": opt, "by": by, "at": now(), "note": note, "hash": q["hash"],
                          "recommended": q["rec"], "overruled": opt != q["rec"]}
        c.event("picked", q=q["id"], option=opt, overruled=True if opt != q["rec"] else None, by=by)
        done.append(f"{q['id']} → {opt}" + ("" if opt == q["rec"] else f" (khác đề xuất {q['rec']})"))
    c.save()
    write_page(p, "choices", c)
    return done


def cmd_pick(a) -> None:
    p = Project(find_root())
    if not a.recommended and not (a.question and a.option):
        raise FlowError("Cần: flow.py pick <Q> <phương án>, hoặc flow.py pick --recommended")
    for line in set_pick(p, a.change, a.question, a.option, a.by, a.note, a.recommended):
        print(f"Đã chọn {line}")
    c = p.get_change(a.change)
    st = choice_state(c)
    print(f"Còn chờ: {', '.join(st['open'])}" if st["open"] else
          f"Đã chọn xong. Claude ghi vào mục '## Lựa chọn đã chốt' của {choices_doc_for(st['stage'])} rồi đi tiếp.")


SHORTCUT = re.compile(r"\bshortcut:\s*(.+?)\s*(?:\*/|--\}\}|-->)?\s*$", re.I)


def shortcut_notes(c: "Change") -> list[dict]:
    """Comment `shortcut: <giới hạn>, <khi nào nâng cấp>` (dạng của Ponytail) mới thêm trong diff của thay đổi."""
    if c.hub:
        return [{"file": f"{n}/{f}", "line": i, "text": m.group(1)} for n, r, a, b in hub_ranges(c)
                for f, i, line in added_lines(gitb(r, "diff", "--no-ext-diff", "--no-renames", "--no-color", "-U0", a, b).decode("utf-8", "replace"))
                if not f.startswith(OWN_DIRS) and (m := SHORTCUT.search(line))][:50]
    root, base = c.code_root, (c.status.get("commits") or {}).get("base")
    skip = (".flow/", ".flowkit/")
    out: list[dict] = []
    if base:
        f, n = None, 0
        for line in git(root, "diff", "-U0", "--no-color", base).splitlines():
            if line.startswith("+++ "):
                f = line[6:] if line.startswith("+++ b/") else None
            elif line.startswith("@@"):
                m = re.search(r"\+(\d+)", line)
                n = int(m.group(1)) if m else 0
            elif line.startswith("+") and f and not f.startswith(skip):
                m = SHORTCUT.search(line)
                if m:
                    out.append({"file": f, "line": n, "text": m.group(1)})
                n += 1
    for f in git(root, "ls-files", "--others", "--exclude-standard").splitlines():
        if not f or f.startswith(skip):
            continue
        try:
            lines = (root / f).read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError):
            continue
        out += [{"file": f, "line": i, "text": m.group(1)} for i, l in enumerate(lines, 1) if (m := SHORTCUT.search(l))]
    return out[:50]


def brief_facts(c: "Change") -> dict:
    """Phần review brief flow.py tự lấy, không để Claude kể lại: file đổi (+/-), commit, check, tiêu chí nghiệm thu."""
    if c.status.get("facts_final"):
        return {**c.status["facts_final"], "merged": c.status["stage"] == "merged",
                "merged_at": ((c.status.get("history") or {}).get("merged") or {}).get("start")}
    root, base = c.code_root, (c.status.get("commits") or {}).get("base")
    files = []
    if c.hub:
        for n, r, x, y in hub_ranges(c):
            for row in gitb(r, "diff", "--no-ext-diff", "--no-renames", "--numstat", "-z", x, y).decode("utf-8", "replace").split("\0"):
                parts = row.split("\t")
                if len(parts) == 3 and not parts[2].startswith(OWN_DIRS):
                    files.append({"file": f"{n}/{parts[2]}", "add": parts[0], "del": parts[1]})
    elif base:
        for line in git(root, "diff", "--numstat", base).splitlines():
            parts = line.split("\t")
            if len(parts) == 3 and not parts[2].startswith((".flow/", ".flowkit/")):
                files.append({"file": parts[2], "add": parts[0], "del": parts[1]})
    for f in [] if c.hub else git(root, "ls-files", "--others", "--exclude-standard").splitlines():
        if f and not f.startswith((".flow/", ".flowkit/")) and not any(x["file"] == f for x in files):
            files.append({"file": f, "add": "mới", "del": ""})
    commits = []
    if c.hub:
        base = None
        commits = [f"{n}: {l}" for n, r, st in hub_targets(c)
                   for l in git(r, "log", "--oneline", "--no-decorate", "-n", "30", f"{st['head']}..HEAD").splitlines() if l]
    elif base:
        commits = [l for l in git(root, "log", "--oneline", "--no-decorate", "-n", "30", f"{base}..HEAD").splitlines() if l]
    m = re.search(r"^##\s+Tiêu chí nghiệm thu\s*$(.*?)(?=^##\s|\Z)", c.doc("spec.md"), re.M | re.S)
    return {"base": base[:10] if base else None, "files": files, "commits": commits,
            "checks": [{k: v for k, v in ch.items() if k != "tail"} for ch in c.status.get("checks", [])],
            "acceptance": m.group(1).strip() if m else "", "risk": c.risk,
            "risk_review": c.risk_def().get("review", ""), "review_policy": review_policy(c),
            "shortcuts": shortcut_notes(c), "ui": {"files": ui_files(c), "shots": ui_shots(c)},
            "merged": c.status["stage"] == "merged",
            "merged_at": ((c.status.get("history") or {}).get("merged") or {}).get("start")}


def cmd_brief(a) -> None:
    """Sinh brief.html từ brief.md + dữ kiện flow.py tự lấy."""
    p = Project(find_root())
    c = p.get_change(a.change)
    if not c.doc("brief.md").strip():
        raise FlowError(f"Chưa có {c.dir / 'brief.md'}. Lấy khung: flow.py template brief")
    ph = PLACEHOLDER.findall(re.sub(r"`[^`\n]*`", "", c.doc("brief.md")))
    out = write_page(p, "brief", c)
    print(f"Brief: {out}")
    if ph:
        print(f"  brief.md còn {len(ph)} chỗ [[...]] chưa điền")
    if a.open:
        webbrowser.open(out.as_uri())


def human_queue(p: "Project") -> list[dict]:
    """Mọi việc đang chờ NGƯỜI, cũ nhất trước: duyệt, chọn quyết định, phân loại sự cố, merge PR, plan đêm, sổ vấn đề."""
    items = []
    for c in p.all_changes():
        if c.closed:
            continue
        base = {"change": c.dir.name, "title": c.status["title"], "risk": c.risk, "lane": c.status["lane"]}
        tri = c.status.get("triage")
        if tri and not tri.get("decision"):
            items.append({**base, "kind": "triage", "what": "phân loại sự cố: sửa ngay, xếp lịch hay bỏ qua",
                          "since": (c.status.get("origin") or {}).get("detected") or c.status.get("created"),
                          "cmd": f"flow.py triage fix|schedule|dismiss --change {c.dir.name}"})
        for ap in c.status.get("approvals", []):
            if ap["status"] == "pending":
                read = " (đọc brief trước)" if ap["file"] == "review.md" and c.doc("brief.md").strip() else ""
                items.append({**base, "kind": "approval", "file": ap["file"], "what": f"duyệt {ap['file']}{read}",
                              "since": ap.get("requested"), "cmd": f"flow.py approve {ap['file']} --change {c.dir.name}"})
        st = choice_state(c)
        if st and st["open"] and st["stage"] == c.status["stage"] and not st["format"]:
            items.append({**base, "kind": "choice", "what": f"chọn {len(st['open'])} quyết định ({', '.join(st['open'])})",
                          "since": st["at"], "cmd": f"flow.py pick <Q> <phương án> --change {c.dir.name}"})
        if c.status["stage"] == "pr" and c.status.get("pr") and c.status.get("pr_state") != "MERGED":
            since = next((e["at"] for e in reversed(c.status.get("events", [])) if e.get("ev") == "pr_opened"), None)
            items.append({**base, "kind": "pr", "what": "review và merge PR", "url": c.status["pr"],
                          "since": since or (c.status.get("history", {}).get("pr") or {}).get("start"),
                          "cmd": "flow.py pr-sync"})
    n = night_data(p)
    if n and n.get("plan") and not n["plan_ok"] and not n["running"]:
        items.append({"kind": "night", "change": None, "title": f"Plan đêm {n['dir']}", "what": "duyệt plan chạy đêm",
                      "since": n["plan"].get("created"), "cmd": f"flow.py night approve --date {n['dir']}"})
    if n and n.get("issues"):
        iss = n["issues"]
        block = sum(1 for x in iss if x.get("blocking"))
        first = iss[0].get("time", "")
        items.append({"kind": "issues", "change": None, "title": f"Sổ vấn đề {n['dir']}",
                      "what": f"{len(iss)} vấn đề cần xem" + (f", {block} chặn việc" if block else ""),
                      "since": f"{n['dir']}T{first}:00" if re.fullmatch(r"\d\d:\d\d", first) else None,
                      "cmd": f"xem .flow/runs/{n['dir']}/issues.md (tab Runner trên board)"})
    return sorted(items, key=lambda x: x.get("since") or "9999")


def cmd_queue(a) -> None:
    p = Project(find_root())
    q = human_queue(p)
    if a.json:
        print(json.dumps(q, ensure_ascii=False, indent=2))
        return
    if a.html:
        print(write_page(p, "queue"))
        return
    if not q:
        print("Không có việc nào đang chờ người.")
        return
    print(f"{len(q)} việc đang chờ người (cũ nhất trước):")
    for x in q:
        age = _age(x.get("since"))
        print(f"  [{x['kind']}] {x.get('change') or '-'} {x['title']}: {x['what']}" + (f" · chờ {age}" if age else ""))
        print(f"      {x['cmd']}")


def _age(iso: str | None) -> str:
    t = _t(iso)
    if not t:
        return ""
    h = (dt.datetime.now(t.tzinfo) - t).total_seconds() / 3600
    return fmt_h(max(h, 0))


SHARE_KINDS = {"brief": "review brief của một thay đổi", "choices": "trang chọn quyết định của một thay đổi",
               "queue": "hàng chờ của người", "board": "cả board (mọi thay đổi và tài liệu)"}
PAGE_DOCS = {"brief": ["intent.md", "brief.md"], "choices": ["intent.md", "choices.md"]}
# Công cụ đăng ra ngoài máy. Rule ask: người duyệt từng lần đăng. Runner đêm: chặn hẳn (--disallowedTools).
PUBLISH_TOOLS = [f"mcp__claude-artifacts__{t}" for t in
                 ("publish_version", "publish_files", "edit_version", "create_from_type", "copy_file", "upload_asset",
                  "copy_asset")]
PUBLISH_GLOBS = ["mcp__*__publish_version", "mcp__*__publish_files", "mcp__*__edit_version"]


def page_data(p: "Project", page: str, c: "Change | None" = None) -> dict:
    """Dữ liệu tối thiểu cho một trang: chỉ thứ trang đó cần, để khi share không kéo theo cả dự án."""
    data = {"generated": now(), "project": p.config.get("project", p.root.name), "page": page, "live": False,
            "stages": [{"id": s, "label": STAGE_LABEL[s]} for s in STAGES], "risk": {"levels": risk_cfg(p).get("levels", {})}}
    if c is not None:
        ch = {k: c.status.get(k) for k in ("id", "title", "lane", "kind", "stage", "author", "pr", "pr_state", "created",
                                          "updated", "branch", "repos", "repo_state")}
        ch.update({"dir": c.dir.name, "risk": c.risk, "docs": {n: c.doc(n) for n in PAGE_DOCS.get(page, [])}})
        if page == "brief":
            ch["facts"] = brief_facts(c)
        if page == "choices":
            ch["choices"] = choice_state(c)
        data["change"] = ch
    if page == "queue":
        data["queue"] = human_queue(p)
    return data


def render_html(data: dict) -> str:
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return read_text(BOARD_TEMPLATE).replace("/*__FLOW_DATA__*/null", payload)


def write_page(p: "Project", page: str, c: "Change | None" = None, out: Path | None = None) -> Path:
    if out is None:
        out = (c.dir / f"{page}.html") if c is not None else (p.dir / f"{page}.html")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_html(page_data(p, page, c)), encoding="utf-8")
    return out


def cmd_share(a) -> None:
    """Chuẩn bị một trang để NGƯỜI đăng lên artifact (chỉ họ xem được tới khi họ tự share). Không tự đăng gì."""
    p = Project(find_root())
    d = p.dir / "share"
    reg_path = d / "shares.json"
    reg = read_json(reg_path, {}) or {}
    c = p.get_change(a.change) if a.kind in ("brief", "choices") else None
    key = f"{a.kind}-{c.dir.name}" if c else a.kind
    if a.slug or a.url:
        reg[key] = {**reg.get(key, {}), **({"slug": a.slug} if a.slug else {}), **({"url": a.url} if a.url else {}),
                    "at": now()}
        write_json(reg_path, reg)
        print(f"Đã ghi {key}: {reg[key].get('url') or reg[key].get('slug')}")
        return
    ensure_gitignore(p.dir)
    if c is not None:
        need = {"brief": "brief.md", "choices": "choices.md"}[a.kind]
        if not c.doc(need).strip():
            raise FlowError(f"{c.dir.name} chưa có {need}.")
    out = d / f"{key}.html"
    if a.kind == "board":
        data = board_data(p)
        data["live"] = False
        for ch in data["changes"]:
            ch.pop("workdir", None)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render_html(data), encoding="utf-8")
    else:
        write_page(p, a.kind, c, out)
    inside = {
        "brief": "brief.md, intent.md, tiêu chí nghiệm thu trong spec.md, danh sách file đổi (+/-), commit, kết quả check",
        "choices": "choices.md, intent.md, lựa chọn đã ghi (ai chọn, lúc nào)",
        "queue": "tiêu đề các thay đổi đang chờ người, việc cần làm, lệnh flow.py",
        "board": "mọi thay đổi với toàn bộ tài liệu, decision, constitution, practice, số đo, sổ vấn đề đêm",
    }[a.kind]
    print(f"File: {out}")
    print(f"Gồm: {inside}" + (f" của {c.dir.name}" if c else ""))
    print("Không gồm: mã nguồn, diff, nội dung file .env." if a.kind != "board" else "Không gồm: mã nguồn, diff.")
    prev = reg.get(key)
    if prev and prev.get("slug"):
        print(f"Đã đăng trước đây: {prev.get('url') or ''} (slug {prev['slug']}) → đăng lại vào artifact này (cùng URL).")
    else:
        print("Chưa đăng lần nào → tạo artifact mới (chỉ người đăng xem được).")
    print(f"Sau khi đăng: flow.py share {a.kind}" + (f" --change {c.dir.name}" if c else "") + " --slug <slug> --url <url>")


def parse_decision(path: Path) -> dict:
    md = read_text(path)
    title = next((l.lstrip("# ").strip() for l in md.splitlines() if l.startswith("# ")), path.stem)
    def field(name):
        m = re.search(rf"^\s*[-*]?\s*{name}\s*:\s*(.+)$", md, re.I | re.M)
        return m.group(1).strip() if m else ""
    return {"no": path.name[:4], "title": re.sub(r"^\d{4}:\s*", "", title), "status": field("Status") or "proposed",
            "date": field("Date"), "approved_by": field("Approved by") or field("Deciders"),
            "file": str(path.relative_to(path.parents[2])), "md": md}


def facts_or_none(c: "Change") -> dict | None:
    """Một repo con hỏng không được làm sập cả board."""
    try:
        return brief_facts(c)
    except FlowError:
        if not c.hub:
            raise
        return None


def board_data(p: Project) -> dict:
    changes = []
    for c in p.all_changes():
        t = c.tasks()
        changes.append({
            **c.status,
            "dir": c.dir.name,
            "stages": c.stages(),
            "tasks": t,
            "docs": {name: c.doc(name) for name in DOC_FILES},
            "waiting": c.waiting(),
            "next": c.next_step(),
            "claude_waits": being_waited(c),
            "missing": c.artifact_problems(c.status["stage"]),
            "risk": c.risk, "closed": c.status.get("closed"),
            "practices_now": [{"id": x["id"], "name": x["name"], "by_risk": x.get("by_risk")}
                              for x in active_practices(c, c.status["stage"])],
            "choices": choice_state(c),
            "facts": facts_or_none(c) if c.doc("brief.md").strip() and c.status["stage"] in ("review", "pr", "merged") else None,
        })
    decisions = [parse_decision(f) for f in sorted(p.decisions_dir.glob("*.md"))] if p.decisions_dir.is_dir() else []
    tier = p.config.get("tier", "standard")
    lane_names = list(p.config.get("lanes", {}))
    practices = []
    for pr in p.config.get("practices", []):
        practices.append({**pr, "phase": practice_phase(pr), "default": tier_lanes(pr, tier, lane_names)})
    have = {x["id"] for x in practices}
    available = [{**b, "default": tier_lanes(b, tier, lane_names)} for pid, b in template_practices().items() if pid not in have]
    return {
        "generated": now(),
        "project": p.config.get("project", p.root.name),
        "north_star": p.config.get("north_star", ""),
        "stack": p.config.get("stack", {}),
        "repos": p.config.get("repos", []),
        "lanes": p.config.get("lanes", {}),
        "practices": practices,
        "available_practices": available,
        "size": p.config.get("size", "M"), "pace": p.config.get("pace", "balanced"), "tier": tier,
        "paces": PACES, "tiers": TIERS,
        "stages": [{"id": s, "label": STAGE_LABEL[s]} for s in STAGES],
        "phases": [{"id": ph, "label": PHASE_LABEL[ph]} for ph in PHASES],
        "constitution": read_text(p.dir / "constitution.md"),
        "active": p.active_name(),
        "changes": changes,
        "decisions": decisions,
        "night": night_data(p),
        "risk": risk_cfg(p),
        "metrics": metrics_data(p),
        "review_mode": review_mode(p), "pr_engine": pr_engine(p),
        "evals": {"cases": len(load_cases(p))},
        "queue": human_queue(p),
    }


def night_data(p: "Project") -> dict | None:
    if not (p.dir / "runs").is_dir():
        return None
    d = run_dir(p, None, need="")
    plan = read_json(d / "plan.json")
    if plan is None and not (d / "issues.md").exists():
        return None
    if plan is None:
        return {"dir": d.name, "plan": None, "plan_ok": False, "issues": parse_issues(d), "report": read_text(d / "report.md"),
                "running": False, "stopping": False, "last": None}
    events = [json.loads(l) for l in read_text(d / "log.jsonl").splitlines() if l.strip()]
    running = bool(events) and events[-1].get("event") != "end" and any(e.get("event") == "start" for e in events)
    return {"dir": d.name, "plan": plan, "plan_ok": bool(plan.get("approved")) and plan["approved"].get("hash") == plan_hash(plan),
            "issues": parse_issues(d), "report": read_text(d / "report.md"), "running": running,
            "stopping": (d / "STOP").exists(), "last": events[-1] if events else None}


def render_board(p: Project, live: bool) -> str:
    data = board_data(p)
    data["live"] = live
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return read_text(BOARD_TEMPLATE).replace("/*__FLOW_DATA__*/null", payload)


def cmd_board(a) -> None:
    root = find_root()
    p = Project(root)
    if not a.serve:
        out = Path(a.out) if a.out else p.dir / "board.html"
        out.write_text(render_board(p, live=False), encoding="utf-8")
        print(out)
        if a.open:
            webbrowser.open(out.as_uri())
        return

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, code: int, body: str, ctype: str):
            raw = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            proj = Project(root)
            if self.path.startswith("/api/data"):
                d = board_data(proj)
                d["live"] = True
                self._send(200, json.dumps(d, ensure_ascii=False), "application/json; charset=utf-8")
            elif self.path in ("/", "/index.html"):
                self._send(200, render_board(proj, live=True), "text/html; charset=utf-8")
            elif m := re.fullmatch(r"/changes/([^/]+)/ui/([^/?]+)", self.path):
                # ảnh ui-verify: chỉ file ảnh nằm đúng trong .flow/changes/<id>/ui/
                import urllib.parse
                cid, name = (urllib.parse.unquote(x) for x in m.groups())
                f = proj.dir / "changes" / cid / "ui" / name
                ok = ".." not in cid + name and "/" not in cid + name and f.suffix.lower() in IMAGE_EXT and f.is_file()
                if not ok:
                    return self._send(404, "not found", "text/plain")
                raw = f.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", {".jpg": "image/jpeg", ".jpeg": "image/jpeg"}.get(f.suffix.lower(), "image/" + f.suffix.lower()[1:]))
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
            else:
                self._send(404, "not found", "text/plain")

        def do_POST(self):
            # chống trang lạ gửi form vào: chỉ nhận JSON từ chính board
            if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                return self._send(415, "json only", "text/plain")
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                proj = Project(root)
                if self.path == "/api/approve":
                    set_approval(proj, body["change"], body["file"], "approved", body.get("by"), body.get("note"))
                elif self.path == "/api/practice":
                    on = body.get("on")
                    set_practice(proj, body["id"], body["lane"], None if on is None else bool(on))
                elif self.path == "/api/setting":
                    set_setting(proj, body["key"], str(body["value"]))
                elif self.path in ("/api/night/approve", "/api/night/reject", "/api/night/stop"):
                    action = self.path.rsplit("/", 1)[1]
                    cmd_night(argparse.Namespace(action=action, date=body.get("date"), by=body.get("by"),
                                                 note=body.get("note"), json=False))
                elif self.path == "/api/pick":
                    set_pick(proj, body["change"], body.get("q"), body.get("option"), body.get("by"), body.get("note"),
                             bool(body.get("recommended")))
                elif self.path == "/api/triage":
                    cmd_triage(argparse.Namespace(change=body["change"], decision=body["decision"],
                                                  note=body.get("note"), by=body.get("by")))
                elif self.path == "/api/reject":
                    ns = argparse.Namespace(change=body["change"], file=body["file"], by=body.get("by"),
                                            note=body.get("note") or "")
                    cmd_reject(ns)
                else:
                    return self._send(404, "not found", "text/plain")
                self._send(200, json.dumps({"ok": True}), "application/json")
            except (FlowError, KeyError, ValueError) as e:
                self._send(400, json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False), "application/json")

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    print(f"Board: {url}  (Ctrl+C để dừng)", flush=True)
    if a.open:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


# ---------------------------------------------------------------- main

def main() -> None:
    ap = argparse.ArgumentParser(prog="flow.py", description="flowkit: quy trình spec-driven + board")
    # allow_abbrev=False: rule deny so chữ '--force', '--lower'...; viết tắt '--forc' sẽ lách được
    sub = ap.add_subparsers(dest="cmd", required=True, parser_class=lambda **kw: argparse.ArgumentParser(**{**kw, "allow_abbrev": False}))

    s = sub.add_parser("init", help="tạo .flow/ cho dự án")
    s.add_argument("--dir"); s.add_argument("--name"); s.add_argument("--north-star")
    s.add_argument("--force", action="store_true"); s.set_defaults(fn=cmd_init)

    s = sub.add_parser("new", help="tạo thay đổi mới")
    s.add_argument("title"); s.add_argument("--lane", help="mặc định: size trong config"); s.add_argument("--slug")
    s.add_argument("--kind", default="feat", choices=["feat", "fix", "chore", "refactor", "docs"])
    s.add_argument("--branch"); s.add_argument("--repo", action="append")
    s.add_argument("--risk", choices=RISKS, help="mặc định: risk.default trong config"); s.add_argument("--risk-why")
    s.add_argument("--fixes", help="id thay đổi đã merge mà thay đổi này sửa lỗi (fix-forward)")
    s.set_defaults(fn=cmd_new)

    s = sub.add_parser("risk", help="xem hoặc đổi mức rủi ro: exploration | routine | critical (hạ xuống cần --lower)")
    s.add_argument("level", nargs="?", choices=RISKS); s.add_argument("--change"); s.add_argument("--why")
    s.add_argument("--lower", action="store_true", help="NGƯỜI hạ mức rủi ro"); s.add_argument("--by")
    s.set_defaults(fn=cmd_risk)
    s = sub.add_parser("lane", help="đổi lane (hạ xuống cần --lower)")
    s.add_argument("lane"); s.add_argument("--change"); s.add_argument("--lower", action="store_true")
    s.set_defaults(fn=cmd_lane)

    s = sub.add_parser("incident", help="tạo thay đổi từ sự cố production (chờ người phân loại)")
    s.add_argument("title"); s.add_argument("--source", help="link alert, dashboard, ticket")
    s.add_argument("--severity", default="medium", choices=["low", "medium", "high", "critical"])
    s.add_argument("--detected", help="thời điểm phát hiện (ISO), mặc định bây giờ")
    s.add_argument("--fixes", help="id thay đổi nghi gây ra sự cố"); s.add_argument("--lane"); s.add_argument("--risk", choices=RISKS)
    s.set_defaults(fn=cmd_incident)
    s = sub.add_parser("triage", help="NGƯỜI phân loại sự cố: fix | schedule | dismiss")
    s.add_argument("decision", choices=list(TRIAGE)); s.add_argument("--change"); s.add_argument("--note"); s.add_argument("--by")
    s.set_defaults(fn=cmd_triage)

    s = sub.add_parser("link", help="nối thay đổi với ticket, tài liệu, sự cố ở nơi khác")
    s.add_argument("url"); s.add_argument("--kind", default="ticket", choices=["ticket", "doc", "incident", "design", "other"])
    s.add_argument("--note"); s.add_argument("--change"); s.set_defaults(fn=cmd_link)
    s = sub.add_parser("reverted", help="ghi nhận thay đổi đã merge bị revert")
    s.add_argument("--change"); s.add_argument("--commit"); s.add_argument("--note"); s.add_argument("--by")
    s.set_defaults(fn=cmd_reverted)
    s = sub.add_parser("which", help="tìm thay đổi chứa một commit"); s.add_argument("sha"); s.set_defaults(fn=cmd_which)
    s = sub.add_parser("fixes", help="ghi thay đổi này sửa lỗi của thay đổi nào")
    s.add_argument("target"); s.add_argument("--change"); s.set_defaults(fn=cmd_fixes)

    s = sub.add_parser("metrics", help="số đo: thời gian từng khâu, nút thắt, lead time, tỉ lệ revert")
    s.add_argument("--days", type=int); s.add_argument("--change"); s.add_argument("--json", action="store_true")
    s.add_argument("--save-baseline", action="store_true", help="NGƯỜI lưu số đo hiện tại làm mốc"); s.add_argument("--note")
    s.set_defaults(fn=cmd_metrics)

    s = sub.add_parser("eval", help="bộ eval cho reviewer: add | list | run")
    s.add_argument("action", choices=["add", "list", "run"]); s.add_argument("--change"); s.add_argument("--title")
    s.add_argument("--bug"); s.add_argument("--where", action="append", help="file[:dòng] chứa lỗi, lặp được")
    s.add_argument("--source", default="revert", choices=EVAL_SOURCES); s.add_argument("--confirmed-by")
    s.add_argument("--base"); s.add_argument("--head"); s.add_argument("--case"); s.add_argument("--model")
    s.add_argument("--timeout", type=int, default=600); s.add_argument("--dry-run", action="store_true")
    s.set_defaults(fn=cmd_eval)
    s = sub.add_parser("shadow", help="so phát hiện của reviewer shadow với lỗi đã biết")
    s.add_argument("--json", action="store_true"); s.set_defaults(fn=cmd_shadow)

    s = sub.add_parser("use", help="chọn thay đổi đang làm"); s.add_argument("id"); s.set_defaults(fn=cmd_use)
    s = sub.add_parser("list", help="liệt kê thay đổi"); s.set_defaults(fn=cmd_list)

    s = sub.add_parser("path", help="in đường dẫn: thư mục thay đổi, file trong đó, root, constitution, config")
    s.add_argument("what", nargs="?"); s.add_argument("--change"); s.set_defaults(fn=cmd_path)

    s = sub.add_parser("template", help="in template (intent, spec, plan, tasks, review, decision, choices, brief, REVIEW)")
    s.add_argument("name"); s.add_argument("--change"); s.set_defaults(fn=cmd_template)

    s = sub.add_parser("status", help="trạng thái thay đổi")
    s.add_argument("change", nargs="?"); s.add_argument("--json", action="store_true"); s.set_defaults(fn=cmd_status)

    s = sub.add_parser("gate", help="kiểm tra có được làm bước này không (exit 1 nếu bị chặn)")
    s.add_argument("stage", choices=STAGES); s.add_argument("--change"); s.set_defaults(fn=cmd_gate)

    s = sub.add_parser("done", help="đánh dấu xong bước hiện tại (kiểm tra cổng)")
    s.add_argument("stage", nargs="?", choices=STAGES); s.add_argument("--change")
    s.add_argument("--force", action="store_true", help="bỏ qua cổng (chỉ khi người dùng yêu cầu)")
    s.set_defaults(fn=cmd_done)

    for name, fn, h in [("approve", cmd_approve, "NGƯỜI duyệt một file"), ("reject", cmd_reject, "NGƯỜI yêu cầu sửa một file")]:
        s = sub.add_parser(name, help=h)
        s.add_argument("file"); s.add_argument("--change"); s.add_argument("--by")
        s.add_argument("--note", default=None if name == "approve" else "")
        s.set_defaults(fn=fn)

    s = sub.add_parser("wait", help="(Claude chạy nền) chờ người duyệt/chọn rồi thoát để phiên làm tiếp")
    s.add_argument("--change"); s.add_argument("--hours", type=float, default=12); s.set_defaults(fn=cmd_wait)
    s = sub.add_parser("check", help="chạy lệnh check của stack và ghi kết quả")
    s.add_argument("--change"); s.add_argument("--only", nargs="*")
    s.add_argument("--fast", action="store_true", help="chỉ chạy check có \"fast\": true"); s.set_defaults(fn=cmd_check)

    s = sub.add_parser("acceptance", help="test nghiệm thu: liệt kê, trạng thái khoá; --red xác nhận đang đỏ")
    s.add_argument("--change"); s.add_argument("--red", action="store_true"); s.set_defaults(fn=cmd_acceptance)

    s = sub.add_parser("pr", help="gắn link PR (vẫn ở bước PR tới khi merge)")
    s.add_argument("url"); s.add_argument("--change"); s.add_argument("--repo", help="repo con (chỉ ở hub)"); s.set_defaults(fn=cmd_pr)
    s = sub.add_parser("pr-plan", help="(hub) xem trước PR của mọi repo con, chưa đẩy gì")
    s.add_argument("--change"); s.add_argument("--base", action="append", metavar="REPO=NHÁNH", help="đổi nhánh đích của một repo")
    s.add_argument("--take", action="append", metavar="REPO/FILE", help="lấy nguyên cả file vào PR, gồm cả việc dở trong file")
    s.add_argument("--no-take", action="store_true", help="bỏ mọi --take đã đặt"); s.set_defaults(fn=cmd_pr_plan)
    s = sub.add_parser("pr-push", help="(hub) commit, đẩy và mở PR cho mọi repo con theo mã của pr-plan; người dùng phải đồng ý")
    s.add_argument("code"); s.add_argument("--change"); s.set_defaults(fn=cmd_pr_push)
    s = sub.add_parser("repo-add", help="(hub) khai thêm repo con cho thay đổi")
    s.add_argument("name"); s.add_argument("--change"); s.set_defaults(fn=cmd_repo_add)
    s = sub.add_parser("repo-clean", help="(hub) xoá mốc của thay đổi bỏ dở khỏi các repo con")
    s.add_argument("--change", required=True); s.set_defaults(fn=cmd_repo_clean)
    s = sub.add_parser("diff", help="in toàn bộ diff của thay đổi, ở hub gộp mọi repo con")
    s.add_argument("--change"); s.set_defaults(fn=cmd_diff)
    s = sub.add_parser("pr-sync", help="đọc trạng thái PR + CI qua gh; merged thì chuyển sang Merged")
    s.add_argument("--change"); s.set_defaults(fn=cmd_pr_sync)
    s = sub.add_parser("merged", help="NGƯỜI đánh dấu PR đã merge"); s.add_argument("--change"); s.add_argument("--by")
    s.add_argument("--commit", help="merge commit trên nhánh chính"); s.add_argument("--repo", help="repo con (chỉ ở hub)")
    s.set_defaults(fn=cmd_merged)

    s = sub.add_parser("suggest", help="in gợi ý cấu hình để tự dán: deny rule, CI, CODEOWNERS, bảo vệ nhánh, cloud")
    s.add_argument("what", nargs="?", default="all", choices=["all", "settings", "ci", "codeowners", "branch", "cloud", "review"])
    s.set_defaults(fn=cmd_suggest)

    s = sub.add_parser("issue", help="ghi sự cố vào sổ vấn đề (thiếu file, credential, tool lỗi, lệnh bị chặn...)")
    s.add_argument("what"); s.add_argument("--kind", default="khác", help="vd: " + ", ".join(ISSUE_KINDS))
    s.add_argument("--tried"); s.add_argument("--need"); s.add_argument("--change")
    s.add_argument("--by", default="Claude"); s.add_argument("--blocking", action="store_true", help="không làm tiếp được")
    s.set_defaults(fn=cmd_issue)
    s = sub.add_parser("clock", help="thời gian còn lại của lượt chạy (khi chạy trong runner)")
    s.set_defaults(fn=cmd_clock)

    s = sub.add_parser("stop-check", help="(Stop hook) không cho dừng khi task xong mà check fail")
    s.set_defaults(fn=cmd_stop_check)

    s = sub.add_parser("night", help="plan chạy qua đêm: new | add | remove | show | approve | reject | stop | sync | tidy")
    s.add_argument("action", choices=["new", "add", "remove", "show", "approve", "reject", "stop", "sync", "tidy"])
    s.add_argument("change", nargs="?"); s.add_argument("--date")
    s.add_argument("--until", choices=STAGES[1:]); s.add_argument("--minutes", type=int); s.add_argument("--turns", type=int)
    s.add_argument("--mode", choices=["local", "cloud"]); s.add_argument("--hours", type=float)
    s.add_argument("--budget-usd", type=float)
    s.add_argument("--commit", dest="commit", action="store_true", default=None)
    s.add_argument("--no-commit", dest="commit", action="store_false")
    s.add_argument("--replace", action="store_true"); s.add_argument("--by"); s.add_argument("--note")
    s.add_argument("--json", action="store_true"); s.set_defaults(fn=cmd_night)

    s = sub.add_parser("run", help="chạy plan đêm đã duyệt")
    s.add_argument("--date"); s.add_argument("--dry-run", action="store_true"); s.set_defaults(fn=cmd_run)

    s = sub.add_parser("vendor", help="chép flowkit vào repo (.flowkit/) để chạy trên cloud")
    s.add_argument("--dir"); s.set_defaults(fn=cmd_vendor)

    s = sub.add_parser("choices", help="trình choices.md: kiểm định dạng, sinh choices.html, chờ người chọn")
    s.add_argument("--change"); s.set_defaults(fn=cmd_choices)
    s = sub.add_parser("pick", help="NGƯỜI chọn phương án cho một câu hỏi trong choices.md")
    s.add_argument("question", nargs="?"); s.add_argument("option", nargs="?"); s.add_argument("--change")
    s.add_argument("--recommended", action="store_true", help="nhận đề xuất cho mọi câu còn mở")
    s.add_argument("--note"); s.add_argument("--by"); s.set_defaults(fn=cmd_pick)
    s = sub.add_parser("brief", help="sinh brief.html (review brief) từ brief.md")
    s.add_argument("--change"); s.add_argument("--open", action="store_true"); s.set_defaults(fn=cmd_brief)
    s = sub.add_parser("queue", help="mọi việc đang chờ người, cũ nhất trước")
    s.add_argument("--json", action="store_true"); s.add_argument("--html", action="store_true"); s.set_defaults(fn=cmd_queue)
    s = sub.add_parser("share", help="chuẩn bị trang để người đăng lên artifact (không tự đăng)")
    s.add_argument("kind", choices=list(SHARE_KINDS)); s.add_argument("--change")
    s.add_argument("--slug", help="ghi lại artifact đã đăng"); s.add_argument("--url"); s.set_defaults(fn=cmd_share)
    s = sub.add_parser("decide", help="tạo decision record mới")
    s.add_argument("title"); s.add_argument("--change"); s.set_defaults(fn=cmd_decide)

    s = sub.add_parser("doctor", help="chấm checklist SETUP.md: mục nào xong, thiếu, ai làm")
    s.add_argument("--json", action="store_true"); s.set_defaults(fn=cmd_doctor)
    s = sub.add_parser("project-skills", help="tạo khung 3 skill của dự án (conventions, architecture, design) và gắn practice")
    s.add_argument("--prefix", help="tiền tố tên skill, mặc định tên dự án"); s.set_defaults(fn=cmd_project_skills)

    s = sub.add_parser("practices", help="practice đang bật cho bước hoặc pha")
    s.add_argument("stage", nargs="?", choices=sorted(set(STAGES) | set(PHASES)))
    s.add_argument("--change"); s.set_defaults(fn=cmd_practices)

    s = sub.add_parser("practice", help="bật/tắt một practice cho một lane")
    s.add_argument("id"); s.add_argument("--lane", required=True)
    g = s.add_mutually_exclusive_group(required=True)
    g.add_argument("--on", action="store_true"); g.add_argument("--off", action="store_true")
    g.add_argument("--reset", action="store_true", help="về mặc định của tier")
    s.set_defaults(fn=cmd_practice)

    s = sub.add_parser("tier", help="áp bộ practice: light | standard | strict")
    s.add_argument("name", choices=list(TIERS)); s.set_defaults(fn=cmd_tier)

    s = sub.add_parser("set", help="đặt size (lane mặc định) hoặc pace")
    s.add_argument("key", choices=["size", "pace", "project", "north_star"]); s.add_argument("value")
    s.set_defaults(fn=cmd_set)

    s = sub.add_parser("board", help="sinh board HTML, hoặc --serve để chạy board live")
    s.add_argument("--serve", action="store_true"); s.add_argument("--port", type=int, default=4377)
    s.add_argument("--out"); s.add_argument("--open", action="store_true"); s.set_defaults(fn=cmd_board)

    a = ap.parse_args()
    try:
        a.fn(a)
    except FlowError as e:
        print(f"LỖI: {e}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
