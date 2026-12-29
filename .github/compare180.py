import csv
import json
import os
import re
import shutil
import statistics
import subprocess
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


def windows(mode):
    for i, rev in pairs(4):
        file = out / f"{rev}-{mode}-{i}.csv"
        cmd = f"./{rev}/docs/measure-window.ps1 -Fixture ./{rev}/velo-gui.exe -Mode {mode} | Export-Csv {file}"
        subprocess.run(["pwsh", "-NoProfile", "-Command", "$ErrorActionPreference='Stop'; " + cmd],
                       check=True, timeout=60)
        with file.open(encoding="utf-8-sig") as stream:
            rows = list(csv.DictReader(stream))
        if len(rows) != 12:
            raise ValueError("Incomplete window measurements")
        for key in ["PrivateBytes", "WorkingSet", "PeakWorkingSet"]:
            values[f"{mode} {key} MiB"][rev].append(int(rows[-1][key]) / 1048576)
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
    build(rev, "velo-daemon", "--lib")
    build(rev, "velo-chat-store", "--test", "history_sync")
    subprocess.run(["cargo", "clean"], cwd=rev, check=True)

for task in [replay, database, lambda: windows("group"), lambda: windows("photos")]:
    try:
        task()
    except Exception as error:
        errors.append(str(error))
        print(error, flush=True)

(out / "samples.json").write_text(json.dumps(values, indent=2))
report = ["Windows synthetic debug tests. Positive deltas mean higher values.",
          "Database timings exclude one warm-up per revision. Frame allocation logs are in the artifact.",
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
