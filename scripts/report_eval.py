import json
from pathlib import Path

r = json.loads(Path("benchmarks/results.json").read_text())
folders = list(r)
lines = ["# AIRS evaluation"]

# one table per folder
for folder, archs in r.items():
    size = next(iter(archs.values()))["ground_truth_size"]
    lines += ["", f"## {folder}",
              f"Ground truth: {size} injected issues.",
              "",
              "| Architecture | Precision | Recall | F1 | TP/FP/FN | Latency |",
              "|---|---|---|---|---|---|"]
    for name, m in archs.items():
        lines.append(f"| {name} | {m['precision']} | {m['recall']} | {m['f1']} | "
                     f"{m['tp']}/{m['fp']}/{m['fn']} | {m['latency_sec']}s |")

# generalization gap: first folder (development set) minus second folder (unseen hospital)
if len(folders) >= 2:
    a, b = folders[0], folders[1]
    lines += ["", "## Generalization gap",
              f"Recall on `{a}` minus recall on `{b}`. Positive = worse on the second hospital; 0 = generalizes.",
              "",
              f"| Architecture | Recall A | Recall B | Δ recall (A − B) | Δ F1 (A − B) |",
              "|---|---|---|---|---|"]
    for name in r[a]:
        if name not in r[b]:
            continue
        ra, rb = r[a][name]["recall"], r[b][name]["recall"]
        fa, fb = r[a][name]["f1"], r[b][name]["f1"]
        lines.append(f"| {name} | {ra} | {rb} | {ra - rb:+.3f} | {fa - fb:+.3f} |")

Path("benchmarks/report.md").write_text("\n".join(lines), encoding="utf-8")
print("Open benchmarks/report.md")
