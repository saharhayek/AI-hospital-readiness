import time, json
from pathlib import Path
from airs.eval.arch_a_rules import detect_rules
from airs.eval.arch_b_single import detect_single_llm
from airs.eval.arch_c_agents import detect_three_agents
from airs.eval.score import ground_truth, pr_scores

FOLDERS = ["data/hospital_corrupted", "data/hospital_b_corrupted"]

archs = {"A_rules_only": detect_rules,
         "B_single_llm": detect_single_llm,
         "C_three_agents": detect_three_agents}

all_results = {}
for folder in FOLDERS:
    truth = ground_truth(folder)
    per_arch = {}
    for name, fn in archs.items():
        t0 = time.perf_counter()
        issues = fn(folder)
        dt = time.perf_counter() - t0
        per_arch[name] = {**pr_scores(issues, truth),
                          "latency_sec": round(dt, 2),
                          "detected_count": len(issues),
                          "ground_truth_size": len(truth)}
        print(folder, name, per_arch[name])
    all_results[folder] = per_arch

Path("benchmarks").mkdir(exist_ok=True)
(Path("benchmarks") / "results.json").write_text(json.dumps(all_results, indent=2))
