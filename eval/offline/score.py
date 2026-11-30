"""Recompute paired first-attempt results from public, offline evaluation records."""
import argparse
import json
from pathlib import Path


ARMS = {
    "memory": ("G0", "G1", "G2", "G3"),
    "long": ("recent", "plain", "three"),
    "stock": ("baseline", "candidate"),
}
CONTRAST = {"memory": ("G0", "G2"), "long": ("plain", "three"), "stock": ARMS["stock"]}


def exact(expected, answer):
    # JSON object order is immaterial; array order and JSON types are scored.
    return json.dumps(expected, sort_keys=True, allow_nan=False) == json.dumps(answer, sort_keys=True, allow_nan=False)


def flag(value):
    if type(value) is not bool:
        raise ValueError("expected a JSON boolean")
    return value


def paired(outcomes, ids, before, after):
    return {
        "pairs": len(ids),
        "gain": [cid for cid in ids if outcomes[cid][after] and not outcomes[cid][before]],
        "loss": [cid for cid in ids if outcomes[cid][before] and not outcomes[cid][after]],
    }


def score(suite, cases):
    arms = ARMS[suite]
    totals = {arm: {"cases": 0, "correct": 0, "incomplete": 0} for arm in arms}
    outcomes = {}
    complete_pairs = []
    before, after = CONTRAST[suite]
    if not isinstance(cases, list) or not cases:
        raise ValueError("expected a nonempty list of paired cases")
    for case in cases:
        cid, trials = case["id"], case["trials"]
        if not isinstance(cid, str) or not cid or cid in outcomes or set(trials) != set(arms):
            raise ValueError(f"invalid case ID or unpaired trials: {cid!r}")
        outcomes[cid] = {}
        completed = {}
        for arm in arms:
            trial, counts = trials[arm], totals[arm]
            if suite == "long":
                verdict = trial["verdict"]
                if verdict not in ("pass", "fail", "technical_failure"):
                    raise ValueError(f"unknown adjudicated verdict: {verdict!r}")
                done, ok = verdict != "technical_failure", verdict == "pass"
                for field in ("file_ok", "handoff_ok"):
                    counts[field] = counts.get(field, 0) + flag(trial[field])
            else:
                done = flag(trial["completed"])
                ok = done and exact(case["expected"], trial["answer"])
            counts["cases"] += 1
            counts["incomplete"] += not done
            counts["correct"] += ok
            completed[arm], outcomes[cid][arm] = done, ok
            if suite == "stock":
                kind = case["kind"]
                if kind not in ("target", "control"):
                    raise ValueError(f"unknown stock stratum: {kind!r}")
                for field in ("recommended", "invoked"):
                    names = trial[field]
                    if not isinstance(names, list) or not all(isinstance(s, str) for s in names):
                        raise ValueError(f"{field} must be a list of Skill names")
                group = counts.setdefault(kind, {"cases": 0, "correct": 0, "target_recommended": 0,
                                                  "any_recommended": 0, "target_invoked": 0, "any_invoked": 0})
                group["cases"] += 1
                group["correct"] += ok
                for field in ("recommended", "invoked"):
                    group["target_" + field] += "reserve-stock" in trial[field]
                    group["any_" + field] += bool(trial[field])
        if completed[before] and completed[after]:
            complete_pairs.append(cid)
    return {"arms": totals, "contrast": [before, after],
            "first_attempts": paired(outcomes, outcomes, before, after),
            "completed_pairs": paired(outcomes, complete_pairs, before, after)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=tuple(ARMS) + ("all",), default="all")
    parser.add_argument("--data-dir", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    suites = ARMS if args.suite == "all" else (args.suite,)
    try:
        result = {}
        for suite in suites:
            path = args.data_dir / (suite + ".json")
            result[suite] = score(suite, json.loads(path.read_text(encoding="utf-8-sig")))
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.exit(2, f"Cannot score {path}: {exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
