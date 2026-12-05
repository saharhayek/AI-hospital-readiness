from airs.eval.arch_a_rules import detect_rules
from airs.eval.arch_c_agents import detect_three_agents
from airs.eval.score import ground_truth, pr_scores

def test_rules_detect_something():
    s = pr_scores(detect_rules("data/hospital_corrupted"),
                  ground_truth("data/hospital_corrupted"))
    assert s["tp"] > 0

def test_three_agents_match_or_beat_rules_on_recall():
    folder = "data/hospital_corrupted"; truth = ground_truth(folder)
    a = pr_scores(detect_rules(folder), truth)
    c = pr_scores(detect_three_agents(folder), truth)
    assert c["recall"] >= a["recall"]