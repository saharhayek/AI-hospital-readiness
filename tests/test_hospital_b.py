from airs.orchestrator import run_all
from airs.eval.score import ground_truth, pr_scores
from airs.eval.arch_c_agents import detect_three_agents

def test_hospital_b_runs():
    r = run_all("data/hospital_b_corrupted")
    assert r["scores"]["coverage_pct"] > 0

def test_hospital_b_recall_reasonable():
    truth = ground_truth("data/hospital_b_corrupted")
    s = pr_scores(detect_three_agents("data/hospital_b_corrupted"), truth)
    assert s["recall"] >= 0.8
