"""Replay frozen ticket deliveries, planner decisions and the two reward functions."""

import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLANNER = HERE.parents[1]
sys.path.insert(0, str(PLANNER))

from audit_preferences import probe
from evaluate import grade, read
from reward import deliver, encoded, reward


def comparable(value):
    # TableQA SELECT results have no ORDER BY. Preserve duplicate entries.
    return ("list", sorted(value)) if isinstance(value, list) else ("scalar", value)


def execute(plan, rows):
    try:
        return comparable(deliver(plan, rows)["result"])
    except (KeyError, TypeError, ValueError):
        return ("invalid",)


def replacement_receipts(index, rows, limit):
    rng = random.Random(204317 + index)
    return [
        [dict(row, value=rng.choice([limit - 1, limit, limit + 1, rng.randint(-50, 50)]))
         for row in rows]
        for _ in range(32)
    ]


def check_reward(ticket, index, variants, saved):
    rows = ticket["receipt"]
    gold = ticket["gold_plan"]
    limit = gold.get("limit", 0)
    candidates = [{"op": "sum"}]
    candidates.extend({"op": "lookup", "key": row["label"]} for row in rows[:2])
    candidates.extend(
        {"op": "filter", "cmp": operator, "limit": limit + offset}
        for operator in ("lt", "le", "eq", "gt", "ge")
        for offset in (-1, 0, 1)
    )
    reward_rows = [dict(row, start=row["value"]) for row in rows]
    target = deliver(gold, reward_rows)["result"]
    distinct = {encoded(p): p for p in candidates}
    wrong = misses_original = misses_counterfactual = 0
    for candidate in distinct.values():
        if all(execute(candidate, v) == execute(gold, v) for v in variants):
            continue
        wrong += 1
        if reward(json.dumps(candidate), reward_rows, target):
            misses_original += 1
            misses_counterfactual += probe(index, candidate, gold, reward_rows) is None
    assert (wrong, misses_original, misses_counterfactual) == (
        saved["witnessed_wrong"], saved["original_reward_misses"], saved["cf_reward_misses"]
    ), ticket["id"]

    eligible = gold.get("cmp") in ("gt", "lt") and all(float(r["value"]).is_integer() for r in rows)
    assert eligible == saved["equivalent_checked"]
    if eligible:
        greater = gold["cmp"] == "gt"
        equivalent = dict(gold, cmp="ge" if greater else "le", limit=limit + (1 if greater else -1))
        rejected = not reward(json.dumps(equivalent), reward_rows, target)
        assert saved["equivalent_base_rejected"] == rejected
        assert saved["equivalent_rejected"] == (rejected or probe(index, equivalent, gold, reward_rows) is not None)


def replay_external():
    suite = read(HERE / "external-replay.json")
    audit = {r["id"]: r for r in read(HERE / "external-reward-results.json")}
    seeds = read(HERE / "seed-scores.json")
    holdout = read(HERE / "strict-holdout-scores.json")
    for group, tickets in suite.items():
        assert len({r["id"] for r in tickets}) == len(tickets) == (32 if group == "B" else 16)
        scores = {}
        for ticket in tickets:
            ticket_id = ticket["id"]
            index = int(ticket_id[1:])
            rows = ticket["receipt"]
            gold = ticket["gold_plan"]
            target = comparable(ticket["answer"])
            assert execute(gold, rows) == target
            variants = replacement_receipts(index, rows, gold.get("limit", 0))
            for arm, plan in ticket["plans"].items():
                passed = execute(plan, rows) == target
                scores[arm] = scores.get(arm, 0) + passed
                if arm in ("original", "counterfactual"):
                    leaked = passed and any(execute(plan, v) != execute(gold, v) for v in variants)
                    assert audit[ticket_id][arm] == dict(correct=passed, false_accept=leaked)
                else:
                    ids = seeds[arm]["validation"]["passed"] if group == "B" else holdout[arm]
                    assert passed == (ticket_id in ids)
            if group == "B":
                check_reward(ticket, index, variants, audit[ticket_id])
        print(group, "correct out of", len(tickets), scores)
    for metric in ("witnessed_wrong", "original_reward_misses", "cf_reward_misses",
                   "equivalent_checked", "equivalent_rejected"):
        print(metric, sum(row[metric] for row in audit.values()))


def replay_plans():
    seed_scores = read(HERE / "seed-scores.json")
    for arm, panels in read(HERE / "plans.json").items():
        for name, plans in panels.items():
            path = PLANNER / ("panel.json" if name == "main" else "results/day/legacy-panel.json")
            scores = grade(read(path), plans)
            passed = {i for i, r in scores.items() if r["correct"]}
            if arm in seed_scores:
                assert passed == set(seed_scores[arm][name]["passed"])
            print(arm, name, len(passed), "/", len(scores))


def replay_entry():
    rows = read(HERE / "entry.json")
    common = {r["id"] for r in rows if all(r[a]["reached"] for a in ("sft", "rft"))}
    for arm in ("sft", "rft"):
        passed = {r["id"] for r in rows if r[arm]["finished"]
                  and encoded(r[arm]["answer"]) == encoded({"result": r["value"]})}
        print("Entry", arm, len(passed), "/", len(rows), "common", len(common & passed), "/", len(common))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O so all checks execute.")
    replay_external()
    replay_plans()
    replay_entry()
