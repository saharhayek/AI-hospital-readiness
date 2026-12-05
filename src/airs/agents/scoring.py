ALL_APPLICABLE = {
    "L01","L02","L04","L05",
    "D01","D02","D03","D04","D06",
    "S02","S03","S06",
}

def score(findings: list[dict]) -> dict:
    by_req = {}
    for f in findings:
        rid = f["requirement_id"]
        passed = f["severity"] == "low"
        # worst wins — any failure keeps the requirement as failed
        if rid not in by_req or (by_req[rid] and not passed):
            by_req[rid] = passed
    assessed = set(by_req.keys()) & ALL_APPLICABLE
    passed_count = sum(1 for r in assessed if by_req[r])
    coverage = len(assessed) / len(ALL_APPLICABLE) * 100
    readiness = (passed_count / len(assessed) * 100) if assessed else 0.0
    return {
        "readiness_pct": round(readiness, 1),
        "coverage_pct": round(coverage, 1),
        "requirements_assessed": f"{len(assessed)}/{len(ALL_APPLICABLE)}",
        "requirements_passed": f"{passed_count}/{len(assessed)}" if assessed else "0/0",
        "per_requirement": {r: ("passed" if p else "failed") for r, p in by_req.items()},
    }