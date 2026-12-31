import csv
import os
import random
from collections import defaultdict
from pathlib import Path
from statistics import median

root = Path("results")
rng = random.Random(11625)
groups = defaultdict(list)
all_rows = []
profiles = []
for runner in range(1, 6):
    with (root / f"pairs-{runner}.csv").open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 300
    for row in rows:
        assert int(row["runner"]) == runner and row["verified"] == "true"
        assert int(row["records"]) == 5_000_000
        groups[row["scenario"], runner].append(row)
    all_rows.extend(rows)
    with (root / f"resources-{runner}.csv").open(encoding="utf-8-sig") as f:
        resources = list(csv.DictReader(f))
    assert sorted(r["engine"] for r in resources) == ["blood", "rust"]
    profiles.extend(resources)

def save(name, rows):
    with (root / name).open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

def interval(values):
    draws = sorted(median(rng.choices(values, k=len(values))) for _ in range(20000))
    return round(draws[500], 3), round(draws[19499], 3)

assert len(groups) == 50
save("all-pairs.csv", all_rows)
save("all-resources.csv", profiles)
details = []
overall = []
report = [
    "# Rust DLL vs Blood DLL",
    "Five Windows jobs, 30 paired trials per scenario per job. All counts matched.",
    "Positive percentages favor Blood. Gain per pair = 100 x (Rust time / Blood time - 1).",
    "The summary gives each runner equal weight. The 95% bootstrap intervals resample five runner medians, so treat them as exploratory.",
    "per-runner.csv instead resamples 30 paired gains within each runner. Both use 20,000 draws.",
    "",
    "| Scenario | Median gain | 95% interval | Runners favoring Blood |",
    "|---|---:|---:|---:|",
]
for name in sorted({k[0] for k in groups}):
    estimates = []
    for runner in range(1, 6):
        rows = groups[name, runner]
        assert len(rows) == 30 and {int(r["pair"]) for r in rows} == set(range(30))
        assert sum(r["first"] == "rust" for r in rows) == 15
        rust = [int(r["rust_ns"]) for r in rows]
        blood = [int(r["blood_ns"]) for r in rows]
        gains = [100 * (a / b - 1) for a, b in zip(rust, blood)]
        estimates.append(median(gains))
        lo, hi = interval(gains)
        details.append(dict(scenario=name, runner=runner, rust_ms=median(rust)/1e6,
                            blood_ms=median(blood)/1e6, paired_gain_pct=median(gains),
                            low95=lo, high95=hi, blood_wins=sum(x > 0 for x in gains)))
    lo, hi = interval(estimates)
    gain = median(estimates)
    wins = sum(x > 0 for x in estimates)
    overall.append(dict(scenario=name, median_gain_pct=gain, low95=lo, high95=hi, blood_wins=wins))
    report.append(f"| {name} | {gain:+.2f}% | {lo:+.2f}% to {hi:+.2f}% | {wins}/5 |")

save("per-runner.csv", details)
save("summary.csv", overall)
report += [
    "",
    "## Separate resource measurements",
    "Each process loads both DLLs and exercises one for 30 combined passes. CPU seconds and peak working set include setup and verification.",
    "These are whole-process figures. They cannot isolate DLL memory.",
    "",
    "| Engine | Median CPU seconds | Median peak MiB |",
    "|---|---:|---:|",
]
for engine in ["rust", "blood"]:
    rows = [r for r in profiles if r["engine"] == engine]
    cpu = median(float(r["cpu_seconds"]) for r in rows)
    peak = median(int(r["peak_bytes"]) for r in rows) / 1048576
    report.append(f"| {engine} | {cpu:.3f} | {peak:.2f} |")
report += [
    "",
    "## Reproduction",
    "The source folder includes the workflow and both implementations. Use the pinned compilers and run host.exe with a runner ID from 1 to 5.",
    "Data seed 8675309 is fixed. The runner ID changes the scenario and pair order. Six warmups precede each set of measurements.",
    "Packed records use 3 bytes. The other scenarios use 25 bytes with a day number and 20 bytes of text. The scanner recognizes the eight emoji in the generator.",
    "Run python results/source/summary.py from the parent of results/ to repeat this analysis.",
]
summary = "\n".join(report)
(root / "summary.md").write_text(summary, encoding="utf8")
if "GITHUB_STEP_SUMMARY" in os.environ:
    Path(os.environ["GITHUB_STEP_SUMMARY"]).write_text(summary, encoding="utf8")
print(summary)
