import csv
import json
import os
import re
import shutil
import statistics
import subprocess
import tempfile
import time
import psutil
from collections import defaultdict
from pathlib import Path

out = Path("results")
revs = ("baseline", "candidate")
values = defaultdict(lambda: defaultdict(list))
errors = []


def build(rev, package, *target):
    cmd = ["cargo", "test", "--locked", "--all-features", "--no-run",
           "--message-format=json-render-diagnostics", "-p", package, *target]
    data = subprocess.check_output(cmd, cwd=rev)
    files = [item["executable"] for item in map(json.loads, data.splitlines())
             if item.get("executable") and item["profile"]["test"]]
    exe, = files
    shutil.copy2(exe, Path(rev, package + ".exe"))


def trial(rev, package, case, i):
    cmd = [str(Path(rev, package + ".exe").resolve()), "--ignored",
           "--nocapture", "--test-threads=1", case]
    p = subprocess.run(cmd, cwd=rev, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       env=dict(os.environ, VELO_MEMORY_REPORT="1"), timeout=180)
    (out / f"{rev}-{case}-{i}.txt").write_bytes(p.stdout)
    log = p.stdout.decode("utf8", "replace")
    if p.returncode or not re.search(r"test result: ok\. [1-9]\d* passed", log):
        raise RuntimeError(log[-1500:])
    return log


def pairs(count):
    for i in range(count):
        for rev in (revs if i % 2 == 0 else revs[::-1]):
            yield i, rev


def measure(rev, mode, i, file):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home, file.with_suffix(".log").open("wb") as log:
        env = dict(os.environ, LOCALAPPDATA=home, APPDATA=home, HOME=home,
                   XDG_DATA_HOME=home, XDG_CONFIG_HOME=home, RUST_BACKTRACE="1",
                   VELO_VISUAL_REVIEW="synthetic", VELO_REVIEW_PASSIVE="1",
                   VELO_REVIEW_CHAT="group", VELO_REVIEW_WIDTH="1140")
        if mode == "photos":
            env["VELO_REVIEW_PHOTOS"] = "1"
        cmd = [str(Path(rev, "velo-gui.exe").resolve()), "--ignored", "--exact",
               "app::desktop_review::synthetic_desktop", "--nocapture"]
        start = time.monotonic()
        child = subprocess.Popen(cmd, cwd=rev, env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            with file.open("w", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(["Sample", "ElapsedMs", "PrivateBytes", "WorkingSet", "CpuMs"])
                for number in range(1, 13):
                    time.sleep(1)
                    if child.poll() is not None:
                        raise RuntimeError(f"{rev} {mode} trial {i} exited {child.returncode}. See {file.stem}.log")
                    process = psutil.Process(child.pid)
                    mem = process.memory_info()
                    private = mem.private if os.name == "nt" else process.memory_full_info().uss
                    cpu = process.cpu_times()
                    writer.writerow([number, (time.monotonic()-start)*1000, private,
                                     mem.rss, (cpu.user + cpu.system)*1000])
        finally:
            child.kill()
            child.wait()


def windows(mode):
    for i, rev in pairs(4):
        file = out / f"{rev}-{mode}-{i}.csv"
        measure(rev, mode, i, file)
        with file.open(encoding="utf-8-sig") as stream:
            rows = list(csv.DictReader(stream))
        if len(rows) != 12:
            raise ValueError("Incomplete window measurements")
        for key in ["PrivateBytes", "WorkingSet"]:
            label = key if os.name == "nt" else {"PrivateBytes": "USS", "WorkingSet": "RSS"}[key]
            values[f"{mode} {label} MiB"][rev].append(int(rows[-1][key]) / 1048576)
        cpu = [float(r["CpuMs"]) for r in rows]
        values[f"{mode} CPU ms through sample 12"][rev].append(cpu[-1])
        values[f"{mode} CPU ms samples 5 to 12"][rev].append(cpu[-1] - cpu[4])


def database():
    names = ["materialize", "reactions per message", "reactions per chat",
             "pages per chat", "batch pages", "attach"]
    for i, rev in pairs(31):
        log = trial(rev, "velo-chat-store", "history_hydration_costs", i)
        if not i:
            continue
        lines = [line for line in log.splitlines() if any(
            label in line for label in ("materialize 1650", "reactions:", "pages:", "attach:"))]
        times = re.findall(r"([0-9.]+)(ns|µs|us|ms|s)\b", " ".join(lines))
        for name, (number, unit) in zip(names, times, strict=True):
            scale = {"ns": 1e-6, "µs": .001, "us": .001, "ms": 1, "s": 1000}
            values[name + " ms"][rev].append(float(number) * scale[unit])


def replay():
    for i, rev in pairs(4):
        trial(rev, "velo-gui", "frame_cost", i)
        for mode in ["attached", "groups", "read", "headless"]:
            log = trial(rev, "velo-daemon", "account_scale_memory_" + mode, i)
            samples = [json.loads(line.split("VELO_MEMORY ", 1)[1])
                       for line in log.splitlines() if "VELO_MEMORY " in line]
            for key in ["peak_bytes", "live_bytes"]:
                values[f"{mode} final {key}"][rev].append(samples[-1][key])


for rev in revs:
    print("Building", rev, flush=True)
    build(rev, "velo-gui", "--bin", "velo")
    if os.name == "nt":
        build(rev, "velo-daemon", "--lib")
        build(rev, "velo-chat-store", "--test", "history_sync")
    # The debug DirectX renderer opens the generated HLSL from its original
    # OUT_DIR at window creation. Keep those files across disk cleanup.
    shaders = {p: p.read_bytes() for p in Path(rev, "target").rglob("*.hlsl")}
    if os.name == "nt" and not any(p.name == "rounded_clip_shaders.hlsl" for p in shaders):
        raise RuntimeError(f"{rev}: missing generated DirectX shader before cleanup")
    if rev == "baseline":
        subprocess.run(["cargo", "clean"], cwd=rev, check=True)
        for path, content in shaders.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            if path.read_bytes() != content:
                raise RuntimeError(f"Failed to restore {path}")

tasks = [replay, database] if os.name == "nt" else []
for task in tasks + [lambda: windows("group"), lambda: windows("photos")]:
    try:
        task()
    except Exception as error:
        errors.append(str(error))
        print(error, flush=True)

(out / "samples.json").write_text(json.dumps(values, indent=2))
platform = "Windows" if os.name == "nt" else "Linux Xvfb"
report = [f"{platform} synthetic debug tests. Positive deltas mean higher values.",
          "Compare only within this runner. Database timings exclude warm-up where applicable.",
          "", "| Metric | n each | 1.8.0 median | 64ec835 median | Delta |",
          "|---|---:|---:|---:|---:|"]
for metric, samples in values.items():
    n = 30 if metric.endswith(" ms") else 4
    if all(len(samples[r]) == n for r in revs):
        a, b = [statistics.median(samples[r]) for r in revs]
        report.append(f"| {metric} | {n} | {a:,.3f} | {b:,.3f} | {b-a:+,.3f} |")
if errors:
    report.append("\nIncomplete run. See job logs for failed measurements.")
summary = "\n".join(report)
(out / "comparison.md").write_text(summary)
with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as stream:
    print(summary, file=stream)
if errors:
    raise SystemExit(1)
