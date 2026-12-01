"""Train-only rollout gate followed by optional 100-step GRPO from the archived SFT adapter."""
import argparse
import hashlib
import json
import math
import random
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reward import deliver, reward

PARENT_SHA = "9136a5e6fdc9812aea6402c116e0fa90d9e731fee7277020137f3a655c2541c7"
TRAIN_SHA = "2522062aef0a71ca8841f5f69d271937a032a6f40933b0d7f497459e3ae823d6"

def load_rows(path):
    data = path.read_bytes()
    assert hashlib.sha256(data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")).hexdigest() == TRAIN_SHA
    rows = []
    for i, chat in enumerate(json.loads(data)):
        receipt = json.loads(chat[1]["content"].rsplit("\n工具回执：", 1)[1])
        plan = json.loads(chat[2]["content"])
        target = deliver(plan, receipt)["result"]
        assert reward(chat[2]["content"], receipt, target) == 1 and reward("{}", receipt, target) == 0
        rows.append(dict(prompt=chat[:2], ticket=i, family=plan["op"], receipt=json.dumps(receipt), target=json.dumps(target)))
    return rows

def business(completions, receipt, target, **kwargs):
    return [reward(c[0]["content"], json.loads(r), json.loads(t))
            for c, r, t in zip(completions, receipt, target, strict=True)]

def main():
    import torch
    from datasets import Dataset
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer, set_seed
    from trl import GRPOConfig, GRPOTrainer

    parser = argparse.ArgumentParser()
    for key in ("base", "parent", "out", "data"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--train-tickets", type=Path, help="Optional frozen training-prompt subset; smoke sampling stays unchanged.")
    args = parser.parse_args()
    assert hashlib.sha256((args.parent / "adapter_model.safetensors").read_bytes()).hexdigest() == PARENT_SHA
    rows = load_rows(args.data)
    args.out.mkdir(parents=True, exist_ok=True)
    set_seed(4312)
    tok = AutoTokenizer.from_pretrained(args.base, padding_side="left")
    base = AutoModelForCausalLM.from_pretrained(args.base, torch_dtype=torch.float32, attn_implementation="sdpa")
    model = PeftModel.from_pretrained(base, args.parent, is_trainable=True).to("cuda:0")
    model.eval()
    groups = defaultdict(list)
    for row in rows:
        groups[row["family"]].append(row)
    rng = random.Random(4312)
    mixed = []
    smoke = []
    # Five families, four distinct prompts per family, four real sampled plans per prompt.
    with torch.inference_mode():
        for family in sorted(groups):
            for row in rng.sample(groups[family], 4):
                x = tok.apply_chat_template(row["prompt"], tokenize=True, add_generation_prompt=True, return_tensors="pt").to("cuda:0")
                y = model.generate(x, attention_mask=torch.ones_like(x), do_sample=True, temperature=0.8, top_p=0.95, top_k=0,
                                   max_new_tokens=128, num_return_sequences=4, pad_token_id=tok.pad_token_id)
                replies = tok.batch_decode(y[:, x.shape[1]:], skip_special_tokens=True)
                scores = [reward(s, json.loads(row["receipt"]), json.loads(row["target"])) for s in replies]
                if min(scores) < max(scores):
                    mixed.append(family)
                smoke.append(dict(ticket=row["ticket"], family=family, replies=replies, rewards=scores))
    passed = len(mixed) >= 4 and len(set(mixed)) >= 2
    (args.out / "smoke.json").write_text(json.dumps(dict(groups=smoke, mixed=len(mixed), families=sorted(set(mixed)), passed=passed), ensure_ascii=False))
    print("smoke gate", passed, "mixed groups", len(mixed), sorted(set(mixed)), flush=True)
    if not passed:
        return
    if args.train_tickets:
        ids = json.loads(args.train_tickets.read_text("utf8"))
        assert ids == sorted(set(ids)) and all(type(i) is int and 0 <= i < len(rows) for i in ids) and ids
        rows = [rows[i] for i in ids]
    set_seed(4312)
    model.config.use_cache = False
    model.train()
    model.gradient_checkpointing_disable()
    model.enable_input_require_grads()
    training = GRPOConfig(output_dir=str(args.out / "state"), max_steps=100, seed=4312, data_seed=4312,
                          learning_rate=2e-6, lr_scheduler_type="constant", per_device_train_batch_size=1,
                          gradient_accumulation_steps=4, num_generations=4, max_prompt_length=2048, max_completion_length=128,
                          temperature=0.8, top_p=0.95, top_k=0, beta=0.0, fp16=False, bf16=False, tf32=False,
                          gradient_checkpointing=False,
                          remove_unused_columns=False, report_to="none", logging_steps=1, save_strategy="no")
    trainer = GRPOTrainer(model=model, args=training, train_dataset=Dataset.from_list(rows), processing_class=tok, reward_funcs=business)
    trainable = {n: p for n, p in model.named_parameters() if p.requires_grad}
    assert trainable and all("lora_" in n for n in trainable)
    before = {n: p.detach().cpu().clone() for n, p in trainable.items()}
    trainer.train()
    delta = max((p.detach().cpu() - before[n]).abs().max().item() for n, p in trainable.items())
    assert trainer.state.global_step == 100 and math.isfinite(delta) and delta > 0
    model.save_pretrained(args.out / "adapter")
    (args.out / "manifest.json").write_text(json.dumps(dict(seed=4312, updates=100, parent=PARENT_SHA, max_weight_change=delta,
                                                             history=trainer.state.log_history), allow_nan=False))

if __name__ == "__main__":
    main()
