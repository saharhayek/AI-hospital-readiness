from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from airs.graph.state import AIRSState
from airs.graph.nodes import node_ingest, node_legacy, node_data, node_standardize, node_halt_check

def legacy_route(state):
    if state.get("halted"): return "halt"
    # if everything was unreadable, skip data and go straight to review
    legacy = state.get("legacy_findings",[])
    all_unreadable = legacy and all(
        f["severity"] == "high" for f in legacy if f["requirement_id"] == "L01"
    )
    return "review" if all_unreadable else "data"

def data_route(state):
    if state.get("halted"): return "halt"
    # if data is severely incomplete, flag for human before FHIR
    severe = sum(1 for f in state.get("data_findings",[])
                 if f["severity"] == "high" and f["requirement_id"] == "D01")
    return "review" if severe >= 2 else "std"

def std_route(state):
    return "halt" if state.get("halted") else "review"

def retry_route(state):
    if state.get("halted"): return "end"
    return "retry" if state.get("errors") and state.get("retries",0) < 3 else "end"

def build_graph():
    g = StateGraph(AIRSState)
    g.add_node("ingest", node_ingest)
    g.add_node("legacy", node_legacy)
    g.add_node("data", node_data)
    g.add_node("std", node_standardize)
    g.add_node("halt_check", node_halt_check)
    g.add_node("review", lambda s: {})  # interrupt point
    g.add_node("retry", lambda s: {"errors": []})  # clear errors, loop back

    g.set_entry_point("ingest")
    g.add_edge("ingest", "legacy")
    g.add_edge("legacy", "halt_check")
    g.add_conditional_edges("halt_check", legacy_route,
                            {"data":"data", "review":"review", "halt":"retry"})
    g.add_conditional_edges("data", data_route,
                            {"std":"std", "review":"review", "halt":"retry"})
    g.add_conditional_edges("std", std_route, {"review":"review","halt":"retry"})
    g.add_conditional_edges("retry", retry_route, {"retry":"legacy","end":END})
    g.add_edge("review", END)
    # human-in-the-loop pause; the checkpointer lets the run resume after the interrupt
    return g.compile(interrupt_before=["review"], checkpointer=MemorySaver())