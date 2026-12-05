from airs.agents.legacy_tools import (
    tool_discover_sources, tool_check_accessibility,
    tool_inspect_schema, tool_identify_relationships, tool_test_extraction,
)

def run_legacy_agent(folder: str) -> dict:
    sources = tool_discover_sources(folder)
    findings = []
    for s in sources:
        findings.append(tool_check_accessibility(s))
        findings.append(tool_inspect_schema(s))
        findings.append(tool_test_extraction(s))
        if s.source_type == "sqlite":
            findings.append(tool_identify_relationships(s.file_path))
    return {
        "agent": "legacy",
        "sources": [s.model_dump() for s in sources],
        "findings": [f.model_dump() for f in findings],
    }