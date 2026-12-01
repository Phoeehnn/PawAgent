---
base_model: Qwen/Qwen2.5-1.5B-Instruct
library_name: peft
---

# Receipt planner LoRA

SFT on 256 synthetic Chinese receipt tasks. Rank 8, alpha 16, dropout 0.05 on q_proj and v_proj. AdamW at 0.0001, FP32 SDPA, batch size 1, accumulation 8, gradient norm cap 1.0. Two epochs, 64 updates on one Tesla T4. Only assistant response tokens enter the loss. Base revision, generation and inference procedures are in [README](README.md).

| Frozen planner panel | Base | SFT 4309 | SFT 4310 | SFT 4311 | 4309 + GRPO |
|---|---:|---:|---:|---:|---:|
| Executed result correct on answerable tasks | 48/80 | 53/80 | 51/80 | 53/80 | 54/80 |
| Correct abstention mode | 6/16 | 8/16 | 7/16 | 8/16 | 8/16 |
| Wrong execution on negative tasks | 10/16 | 5/16 | 5/16 | 5/16 | 5/16 |
| Exact plan | 53/96 | 60/96 | 57/96 | 61/96 | 61/96 |

The comparison reuses the same frozen rule outputs and model requests. These scores measure planning given a valid receipt. They do not measure tool availability or upstream routing.

After 100 GRPO steps from 4309, exact execution on Z49 changed from a single-row lookup to a quantity-equals-nine filter. One answer improved and none regressed on this panel. All three SFT seeds lost Z67 relative to the base model. Z64 illustrates an execution-only reward limitation: on this receipt a filter can return the same ordered labels as the intended sort. Seed 4311 selected the correct sort while 4309 and its GRPO continuation still selected a filter. The shared held-out panel measures variation across training seeds on the same questions. The GRPO result comes from one training run. [Per-ticket plans and results](results/paired.md)
