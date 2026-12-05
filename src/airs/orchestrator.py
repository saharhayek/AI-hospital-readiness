from airs.graph.run import run_graph
from airs.scoring import score

def run_all(folder: str, use_llm: bool = False) -> dict:
    final = run_graph(folder, resume=True)
    findings = (final.get("legacy_findings", []) +
                final.get("data_findings", []) +
                final.get("std_findings", []))

    llm = {}
    if use_llm:
        from airs.llm.jobs import explain_finding, rank_fixes
        # explanations only for failing findings to save time
        for f in findings:
            if f["severity"] != "low":
                e = explain_finding(f)
                if e:
                    f["explanation"] = e.model_dump()
        r = rank_fixes(findings)
        llm["ranking"] = r.model_dump() if r else None

    return {
        "folder": folder,
        "scores": score(findings),
        "findings": findings,
        "pending_review": final.get("pending_review", []),
        "errors": final.get("errors", []),
        "halted": final.get("halted", False),
        "llm": llm,
    }
