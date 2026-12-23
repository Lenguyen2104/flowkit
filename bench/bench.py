#!/usr/bin/env python3
"""Đo flowkit so với prompt thường trên cùng một việc.

Cách A: `claude -p "<intent>"`, không nạp flowkit.
Cách B: flowkit, chạy bằng runner đêm (`flow.py run`) tới trước bước PR. Ở cổng cần người, script đóng vai người:
duyệt mọi file đang chờ và chọn theo đề xuất (`pick --recommended`), rồi chạy đêm tiếp.
Chấm: chạy test của chính lượt đó, rồi chép test ẩn (tasks/<id>/hidden) vào và chạy.

Dùng:  python3 bench.py --tasks S M --arms A B --reps 2 --out <thư mục> [--cap 20] [--model opus] [--fake <claude giả>]
Báo cáo: <out>/report.md, số liệu thô: <out>/results.jsonl
"""
import argparse, glob, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

BENCH = Path(__file__).resolve().parent
FLOWKIT = BENCH.parent
FLOW = [sys.executable, str(FLOWKIT / "scripts" / "flow.py")]
EXTRA_A = ("\n\nLàm trong repo này: viết code và test, chạy `node --test` tới khi xanh. "
           "Không push, không mở pull request.")


def sh(cmd, cwd, env=None, timeout=None, check=False):
    r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout)
    if check and r.returncode != 0:
        raise RuntimeError(f"{cmd} → {r.returncode}\n{r.stdout}\n{r.stderr}")
    return r


def git(cwd, *a):
    return sh(["git", *a], cwd).stdout.strip()


def last_json(text):
    for line in reversed(text.strip().splitlines()):
        try:
            return json.loads(line)
        except ValueError:
            continue
    return {}


def usage_of(res):
    """Gộp token từ kết quả `claude -p --output-format json`. Ưu tiên modelUsage (có cả sub-agent và model phụ)."""
    out = {"in": 0, "out": 0, "cache_read": 0, "cache_write": 0}
    mu = res.get("modelUsage") or {}
    if mu:
        for m in mu.values():
            out["in"] += m.get("inputTokens", 0); out["out"] += m.get("outputTokens", 0)
            out["cache_read"] += m.get("cacheReadInputTokens", 0); out["cache_write"] += m.get("cacheCreationInputTokens", 0)
    else:
        u = res.get("usage") or {}
        out = {"in": u.get("input_tokens", 0), "out": u.get("output_tokens", 0),
               "cache_read": u.get("cache_read_input_tokens", 0), "cache_write": u.get("cache_creation_input_tokens", 0)}
    return out


def add_metrics(acc, res):
    acc["cost"] += float(res.get("total_cost_usd") or 0)
    acc["turns"] += int(res.get("num_turns") or 0)
    acc["seconds"] += (res.get("duration_ms") or 0) / 1000
    for k, v in usage_of(res).items():
        acc[k] += v
    acc["sessions"] += 1


def new_metrics():
    return {"cost": 0.0, "turns": 0, "seconds": 0.0, "in": 0, "out": 0, "cache_read": 0, "cache_write": 0, "sessions": 0}


def setup_project(task, d):
    if d.exists():
        shutil.rmtree(d)
    shutil.copytree(BENCH / "tasks" / task / "project", d)
    git(d, "init", "-q", "-b", "main")
    git(d, "config", "user.name", "bench"); git(d, "config", "user.email", "bench@example.com")
    git(d, "add", "-A"); git(d, "commit", "-qm", "init")


def run_a(task, meta, d, claude, model, log):
    prompt = (BENCH / "tasks" / task / "intent.md").read_text(encoding="utf-8") + EXTRA_A
    cmd = [claude, "-p", prompt, "--permission-mode", "auto", "--output-format", "json", "--max-turns", "150",
           "--max-budget-usd", str(meta["budget_a"])]
    if model:
        cmd += ["--model", model]
    t0 = time.time()
    try:
        r = sh(cmd, d, timeout=45 * 60)
        out, note = r.stdout, ("" if r.returncode == 0 else f"exit {r.returncode}")
    except subprocess.TimeoutExpired as e:
        out, note = (e.stdout or b"").decode() if isinstance(e.stdout, bytes) else (e.stdout or ""), "quá 45 phút"
    log.write_text(out, encoding="utf-8")
    m = new_metrics()
    add_metrics(m, last_json(out))
    m["wall"] = time.time() - t0
    return d, m, {"note": note or "xong", "nights": 0, "stage": None}


def run_b(task, meta, d, claude, model, log, fake):
    F = lambda *a, check=True: sh([*FLOW, *a], d, check=check)
    F("init", "--name", "shop")
    cfgp = d / ".flow" / "config.json"
    cfg = json.loads(cfgp.read_text(encoding="utf-8"))
    cfg["stack"]["checks"] = [{"name": "test", "cmd": "node --test", "fast": True}]
    if model:
        cfg["night"]["model"] = model
    cfgp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    F("new", meta["title"], "--lane", meta["lane"], "--kind", meta["kind"])
    cid = json.loads(F("status", "--json").stdout)["change"]
    shutil.copy(BENCH / "tasks" / task / "intent.md", F("path", "intent.md").stdout.strip())
    F("done", "intent")
    git(d, "add", "-A"); git(d, "commit", "-qm", "flowkit init + intent")

    env = {**os.environ, "PATH": f"{BENCH / 'bin'}:{os.environ['PATH']}", "BENCH_REAL_CLAUDE": fake or claude,
           "BENCH_PLUGIN_DIR": str(FLOWKIT)}
    t0, spent, nights, note, lines = time.time(), 0.0, 0, "", []
    for n in range(1, 7):
        left = meta["budget_b"] - spent
        if left < 0.05:
            note = "hết ngân sách"; break
        date = f"2030-01-{n:02d}"
        F("night", "new", "--date", date, "--hours", "1.5", "--budget-usd", f"{left:.2f}")
        F("night", "add", cid, "--date", date, "--until", "pr", "--minutes", "45", "--turns", "150")
        F("night", "approve", "--date", date)
        st0 = json.loads(F("status", "--json").stdout)["stage"]
        r = sh([*FLOW, "run", "--date", date], d, env=env, timeout=100 * 60)
        lines.append(f"--- đêm {date}\n{r.stdout}\n{r.stderr}")
        nights = n
        spent = sum(float(last_json(Path(f).read_text(encoding="utf-8")).get("total_cost_usd") or 0)
                    for f in glob.glob(str(d / ".flow" / "runs" / "*" / "logs" / "*.json")))
        s = json.loads(F("status", "--json").stdout)
        if s["stage"] in ("pr", "merged"):
            break
        acted = []
        for ap in s["approvals"]:
            if ap["status"] == "pending":
                F("approve", ap["file"], "--by", "bench", "--note", "phép đo: tự duyệt")
                acted.append(f"duyệt {ap['file']}")
        if s.get("choices_open"):
            F("pick", "--recommended", "--by", "bench")
            acted.append("chọn theo đề xuất")
        lines.append("script đóng vai người: " + (", ".join(acted) or "không có gì để làm"))
        if not acted and s["stage"] == st0:
            note = f"kẹt ở {s['stage']}"; break
    log.write_text("\n".join(lines), encoding="utf-8")
    m = new_metrics()
    for f in sorted(glob.glob(str(d / ".flow" / "runs" / "*" / "logs" / "*.json"))):
        add_metrics(m, last_json(Path(f).read_text(encoding="utf-8")))
    m["wall"] = time.time() - t0
    stage = json.loads(F("status", "--json").stdout)["stage"]
    wt = d / ".flow" / "worktrees" / cid
    return (wt if wt.is_dir() else d), m, {"note": note or ("tới " + stage), "nights": nights, "stage": stage}


def tap_counts(out):
    p = re.search(r"^# pass (\d+)", out, re.M); f = re.search(r"^# fail (\d+)", out, re.M)
    return int(p.group(1)) if p else 0, int(f.group(1)) if f else 0


def grade(task, code, base):
    own = sh(["node", "--test", "--test-reporter=tap"], code, timeout=300)
    own_pass, own_fail = tap_counts(own.stdout)
    hid_dir = code / "test" / "hidden"
    hid_dir.mkdir(parents=True, exist_ok=True)
    for f in (BENCH / "tasks" / task / "hidden").glob("*.js"):
        shutil.copy(f, hid_dir / f.name)
    hid = sh(["node", "--test", "--test-reporter=tap", "test/hidden/*.test.js"], code, timeout=300)
    hp, hf = tap_counts(hid.stdout)
    shutil.rmtree(hid_dir)
    src = tst = 0
    rows = git(code, "diff", "--numstat", base).splitlines()
    untracked = git(code, "ls-files", "--others", "--exclude-standard").splitlines()
    for row in rows:
        a, _, f = row.split("\t")
        if a == "-" or f.startswith((".flow/", ".flowkit/")):
            continue
        if f.startswith(("test/", "tests/")) or ".test." in f:
            tst += int(a)
        elif f.startswith("src/"):
            src += int(a)
    for f in untracked:
        if f.startswith((".flow/", ".flowkit/")) or not f.endswith((".js", ".mjs")):
            continue
        n = len((code / f).read_text(encoding="utf-8", errors="ignore").splitlines())
        if f.startswith(("test/", "tests/")) or ".test." in f:
            tst += n
        elif f.startswith("src/"):
            src += n
    expected = json.loads((BENCH / "tasks" / task / "task.json").read_text(encoding="utf-8")).get("hidden_tests", 0)
    return {"own_green": own.returncode == 0, "own_tests": own_pass + own_fail, "hidden_pass": hp,
            "hidden_total": max(hp + hf, expected), "src_added": src, "test_added": tst}


def report(out):
    rows = [json.loads(l) for l in (out / "results.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    L = ["# Phép đo flowkit so với prompt thường", "",
         "A = prompt thường (`claude -p`, không flowkit). B = flowkit (runner tới trước PR; script tự duyệt và chọn theo đề xuất).",
         "Token gồm cả sub-agent (modelUsage). Test ẩn: agent không thấy khi làm.", "",
         "| Việc | Cách | Lần | USD | Lượt | Token ra | Token vào (gồm cache) | Phút | Test ẩn | Test của nó | Dòng src / test | Ghi chú |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        m, g = r["metrics"], r["grade"]
        tin = m["in"] + m["cache_read"] + m["cache_write"]
        L.append(f"| {r['task']} | {r['arm']} | {r['rep']} | {m['cost']:.2f} | {m['turns']} | {m['out']:,} | {tin:,} | "
                 f"{m['wall'] / 60:.1f} | {g['hidden_pass']}/{g['hidden_total']} | {'xanh' if g['own_green'] else 'ĐỎ'} ({g['own_tests']}) | "
                 f"{g['src_added']} / {g['test_added']} | {r['info']['note']} |")
    L += ["", "## Trung bình", "", "| Việc | Cách | Số lần | USD | Lượt | Token ra | Phút | Test ẩn đạt | B/A chi phí |", "|---|---|---|---|---|---|---|---|---|"]
    avg = {}
    for (t, a) in sorted({(r["task"], r["arm"]) for r in rows}):
        rs = [r for r in rows if r["task"] == t and r["arm"] == a]
        n = len(rs)
        cost = sum(r["metrics"]["cost"] for r in rs) / n
        avg[(t, a)] = cost
        hp = sum(r["grade"]["hidden_pass"] for r in rs); ht = sum(r["grade"]["hidden_total"] for r in rs) or 1
        ratio = f"{cost / avg[(t, 'A')]:.1f}×" if a == "B" and avg.get((t, "A")) else ""
        L.append(f"| {t} | {a} | {n} | {cost:.2f} | {sum(r['metrics']['turns'] for r in rs) / n:.0f} | "
                 f"{sum(r['metrics']['out'] for r in rs) / n:,.0f} | {sum(r['metrics']['wall'] for r in rs) / n / 60:.1f} | "
                 f"{100 * hp / ht:.0f}% | {ratio} |")
    (out / "report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    return out / "report.md"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tasks", nargs="+", default=["S", "M"]); ap.add_argument("--arms", nargs="+", default=["A", "B"])
    ap.add_argument("--reps", type=int, default=2); ap.add_argument("--out", required=True)
    ap.add_argument("--cap", type=float, default=20.0, help="trần tổng USD; vượt thì không chạy lượt mới")
    ap.add_argument("--model"); ap.add_argument("--fake", help="đường dẫn claude giả (thử script, không tốn tiền)")
    ap.add_argument("--report-only", action="store_true")
    a = ap.parse_args()
    out = Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    if a.report_only:
        print(report(out)); return
    claude = a.fake or shutil.which("claude")
    if not claude:
        sys.exit("không thấy claude")
    res_file = out / "results.jsonl"
    total = sum(json.loads(l)["metrics"]["cost"] for l in res_file.read_text().splitlines() if l.strip()) if res_file.exists() else 0.0
    for rep in range(1, a.reps + 1):
        for task in a.tasks:
            meta = json.loads((BENCH / "tasks" / task / "task.json").read_text(encoding="utf-8"))
            for arm in a.arms:
                key = f"{task}-{arm}-{rep}"
                if res_file.exists() and any(json.loads(l).get("key") == key for l in res_file.read_text().splitlines() if l.strip()):
                    print(f"{key}: đã có, bỏ qua"); continue
                need = meta["budget_a" if arm == "A" else "budget_b"]
                if total + need > a.cap:
                    print(f"{key}: dừng, trần tổng {a.cap} USD (đã tiêu {total:.2f}, lượt này tới {need})"); continue
                d = out / "runs" / key
                setup_project(task, d)
                log = out / "logs" / f"{key}.txt"; log.parent.mkdir(exist_ok=True)
                print(f"{key}: chạy…", flush=True)
                if arm == "A":
                    code, m, info = run_a(task, meta, d, claude, a.model, log)
                    base = git(d, "rev-list", "--max-parents=0", "HEAD")
                else:
                    code, m, info = run_b(task, meta, d, claude, a.model, log, a.fake)
                    base = git(d, "rev-list", "--max-parents=0", "HEAD")
                g = grade(task, code, base)
                total += m["cost"]
                row = {"key": key, "task": task, "arm": arm, "rep": rep, "metrics": m, "grade": g, "info": info,
                       "code": str(code), "time": time.strftime("%Y-%m-%d %H:%M")}
                with res_file.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
                print(f"{key}: {m['cost']:.2f} USD, {m['turns']} lượt, test ẩn {g['hidden_pass']}/{g['hidden_total']}, {info['note']}", flush=True)
    print(report(out))


if __name__ == "__main__":
    main()
