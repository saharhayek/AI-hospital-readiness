from airs.graph.run import run_graph

def test_graph_end_to_end():
    final = run_graph("data/hospital_corrupted")
    assert "legacy_findings" in final
    assert "data_findings" in final
    assert "std_findings" in final
    assert not final.get("halted")

def test_graph_halts_on_bad_folder(tmp_path):
    final = run_graph(str(tmp_path))  # empty folder
    # no sources, but still shouldn't crash
    assert isinstance(final.get("legacy_findings", []), list)