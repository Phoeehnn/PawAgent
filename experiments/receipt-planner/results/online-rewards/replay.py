"""Verify both reward scores for every online generation, using only the standard library."""
import json
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLANNER = HERE.parents[1]
sys.path.insert(0, str(PLANNER))
from audit_preferences import probe
from grpo import PARENT_SHA, load_rows
from reward import reward


def read_json(path):
    return json.loads(path.read_bytes())


def verify_arm(arm, rows, gold, manifest):
    assert (manifest["parent"], manifest["updates"], manifest["seed"]) == (PARENT_SHA, 100, 4317)
    history = {r["step"]: r for r in manifest["steps"]}
    samples = {}
    groups = defaultdict(list)
    transitions = Counter()
    changed_steps = set()
    with (HERE / f"{arm}.jsonl").open(encoding="utf8") as stream:
        for line in stream:
            sample = json.loads(line)
            ticket = sample["ticket"]
            step = sample["step"]
            draw = sample["draw"]
            assert sample["arm"] == arm and 0 <= ticket < len(rows)
            assert (step, draw) not in samples
            raw = sample["completion"]
            receipt = json.loads(rows[ticket]["receipt"])
            original = reward(raw, receipt, json.loads(rows[ticket]["target"]))
            witness = probe(ticket, json.loads(raw), gold[ticket], receipt) if original else None
            counterfactual = float(original and witness is None)
            applied = original if arm == "original" else counterfactual
            assert (original, counterfactual, applied) == (
                sample["original"], sample["counterfactual"], sample["applied"]
            ), (arm, step, draw)
            assert json.dumps(witness, sort_keys=True) == json.dumps(sample["witness"], sort_keys=True)
            transitions[f"{int(original)}->{int(counterfactual)}"] += 1
            if original != counterfactual:
                changed_steps.add(step)
            samples[step, draw] = (ticket, raw)
            groups[step].append(sample)
    assert set(groups) == set(history) == set(range(1, 101))
    for step, group in groups.items():
        assert sorted(s["draw"] for s in group) == [0, 1, 2, 3]
        assert len({s["ticket"] for s in group}) == 1
        assert abs(sum(s["applied"] for s in group) / 4 - history[step]["reward"]) < 1e-6
    summary = dict(records=len(samples), tickets=len({ticket for ticket, _ in samples.values()}),
                   transitions=dict(transitions), changed_steps=len(changed_steps),
                   nonzero_grad=sum(s["grad_norm"] > 0 for s in history.values()))
    return samples, summary


def main():
    with tempfile.TemporaryDirectory() as directory:
        data = Path(directory) / "train.json"
        subprocess.run([sys.executable, str(PLANNER / "generate.py"), "--output", str(data)], check=True)
        rows = load_rows(data)
        gold = [json.loads(chat[2]["content"]) for chat in read_json(data)]
    steps = read_json(HERE / "steps.json")
    samples = {}
    summary = {}
    for arm in ("original", "counterfactual"):
        samples[arm], summary[arm] = verify_arm(arm, rows, gold, steps[arm])
    summary["identical_ticket_and_text_across_arms"] = sum(
        value == samples["counterfactual"][key] for key, value in samples["original"].items()
    )
    assert summary == read_json(HERE / "summary.json")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O so every record is checked.")
    main()
