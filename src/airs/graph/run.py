from airs.graph.build import build_graph

def run_graph(folder: str, resume: bool = True):
    graph = build_graph()
    thread = {"configurable": {"thread_id": folder}}
    state = {"folder": folder, "retries": 0}
    # first leg: runs until the interrupt
    for event in graph.stream(state, thread): pass
    snapshot = graph.get_state(thread)
    pending = snapshot.values.get("pending_review", [])
    if pending and not resume:
        return snapshot.values  # caller decides what to do
    # auto-resume (no human input)
    for event in graph.stream(None, thread): pass
    return graph.get_state(thread).values
