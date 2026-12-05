from airs.agents import run_legacy_agent, run_data_agent, run_standardization_agent
from airs.agents.scoring import score

def run_all(folder: str, use_llm: bool = False, on_step=None) -> dict:
    """Run the three agents. `on_step(name)` (optional) is called before each one, so a UI can
    show progress: "legacy", "data", "standardization", then "llm" when use_llm is on."""
    step = on_step or (lambda name: None)
    step("legacy")
    legacy = run_legacy_agent(folder)
    step("data")
    data = run_data_agent(folder)
    step("standardization")
    std = run_standardization_agent(folder)
    findings = legacy["findings"] + data["findings"] + std["findings"]
    scores = score(findings)

    llm = {}
    if use_llm:
        step("llm")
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
        "scores": scores,
        "agents": {"legacy": legacy, "data": data, "standardization": std},
        "findings": findings,
        "llm": llm,
    }
