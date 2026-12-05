import json
from pathlib import Path
from airs.eval.contract import to_set

def ground_truth(folder):
    m = json.loads((Path(folder)/"error_manifest.json").read_text())
    return {(e["id"], e["source"]) for e in m["injected"]}

def pr_scores(detected, truth):
    d = to_set(detected)
    tp = len(d & truth); fp = len(d - truth); fn = len(truth - d)
    precision = tp / (tp + fp) if (tp+fp) else 0.0
    recall = tp / (tp + fn) if (tp+fn) else 0.0
    f1 = 2*precision*recall/(precision+recall) if (precision+recall) else 0.0
    return {"tp":tp,"fp":fp,"fn":fn,
            "precision":round(precision,3),"recall":round(recall,3),"f1":round(f1,3)}