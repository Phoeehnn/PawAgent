"""Rescore archived first deliveries without account credentials or model access."""
import json
from pathlib import Path


ARMS = ("before", "after")
EXPECTED_COUNTS = {"求和": (6, 3, 6), "普通": (6, 3, 3), "字段修订": (6, 0, 5)}


def correct(case, arm):
    record = case[arm]
    if record["finish"] != "stop" or record["error"] is not None:
        return False
    if case["group"] == "字段修订" and not case["shared_stages"][-1]["ok"]:
        return False
    try:
        answer = json.loads(record["delivery"])
    except (TypeError, ValueError):
        return False
    # Preserve JSON types and list order while ignoring object-key order and spacing.
    return json.dumps(answer, sort_keys=True) == json.dumps(case["expected"], sort_keys=True)


def main():
    bundle = json.loads(Path(__file__).with_name("records.json").read_text(encoding="utf-8"))
    cases = bundle["cases"]
    if bundle["format_version"] != 1 or len(cases) != 18 or len({c["id"] for c in cases}) != 18:
        raise ValueError("Unexpected format or incomplete case list")
    gains, losses = [], []
    scores = {}
    for case in cases:
        before, after = (correct(case, arm) for arm in ARMS)
        scores[case["id"]] = (before, after)
        if after and not before:
            gains.append(case["id"])
        if before and not after:
            losses.append(case["id"])
        print(f"{case['id']}  {case['group']}  {int(before)} -> {int(after)}")
    for group, expected in EXPECTED_COUNTS.items():
        subset = [scores[c["id"]] for c in cases if c["group"] == group]
        observed = (len(subset), sum(x for x, _ in subset), sum(y for _, y in subset))
        if observed != expected:
            raise ValueError(f"{group} totals changed: {observed} != {expected}")
        n, before, after = observed
        print(f"{group}  {before}/{n} -> {after}/{n}")

    ordinary = [c for c in cases if c["group"] == "普通"]
    for arm in ARMS:
        mistakes = [c["id"] for c in ordinary if c[arm]["tool_calls"]]
        total = sum(len(c[arm]["tool_calls"]) for c in ordinary)
        if set(mistakes) != {"T08", "T09", "T11"} or total != 3:
            raise ValueError(f"{arm} ordinary-call ledger changed")
        print(f"{arm} 普通单误调用 {len(mistakes)}/{len(ordinary)}  {total} 次  {' '.join(mistakes)}")
    if set(gains) != {"T01", "T03", "T05", "V01", "V02", "V03", "V04", "V05"} or losses:
        raise ValueError("Paired changes differ from the recorded benchmark")
    print("进步", " ".join(gains), "  退步", " ".join(losses) or "无")


if __name__ == "__main__":
    main()
