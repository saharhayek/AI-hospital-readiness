from airs.agents import run_legacy_agent, run_data_agent, run_standardization_agent
from airs.ingestion import discover_sources

def node_ingest(state):
    sources = discover_sources(state["folder"])
    return {"sources": [s.model_dump() for s in sources]}

def node_legacy(state):
    try:
        r = run_legacy_agent(state["folder"])
        return {"legacy_findings": r["findings"]}
    except Exception as e:
        return {"errors": [f"legacy: {e}"], "retries": state.get("retries",0)+1}

def node_data(state):
    # skip sources the legacy agent marked unreadable
    unreadable = {f["source_id"] for f in state.get("legacy_findings",[])
                  if f["requirement_id"] == "L01" and f["severity"] == "high"}
    if unreadable:
        pending = [{"reason":"skipped_unreadable","sources":list(unreadable)}]
        try:
            r = run_data_agent(state["folder"])
            return {"data_findings": r["findings"], "pending_review": pending}
        except Exception as e:
            return {"errors":[f"data: {e}"], "retries": state.get("retries",0)+1}
    try:
        r = run_data_agent(state["folder"])
        return {"data_findings": r["findings"]}
    except Exception as e:
        return {"errors":[f"data: {e}"], "retries": state.get("retries",0)+1}

def node_standardize(state):
    try:
        r = run_standardization_agent(state["folder"])
        # queue low-confidence mappings for human review
        pending = []
        for res in r.get("resources_emitted",[]):
            if not res.get("valid", True):
                pending.append({"reason":"fhir_invalid","detail":res})
        return {"std_findings": r["findings"], "pending_review": pending}
    except Exception as e:
        return {"errors":[f"std: {e}"], "retries": state.get("retries",0)+1}

def node_halt_check(state):
    if state.get("retries",0) >= 3 or len(state.get("errors",[])) >= 5:
        return {"halted": True}
    return {}