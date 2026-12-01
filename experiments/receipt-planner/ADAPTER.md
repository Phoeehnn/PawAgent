---
base_model: Qwen/Qwen2.5-1.5B-Instruct
library_name: peft
---

# Receipt planner LoRA

SFT on 256 synthetic Chinese receipt tasks. Rank 8, alpha 16, dropout 0.05 on q_proj and v_proj. AdamW at 0.0001, FP32 SDPA, batch size 1, accumulation 8, gradient norm cap 1.0. Two epochs, 64 updates on one Tesla T4. Only assistant response tokens enter the loss. Base revision, generation and inference procedures are in [README](README.md).

| Frozen planner panel | Base | SFT seed 4309 |
|---|---:|---:|
| Executed result correct on answerable tasks | 48/80 | 53/80 |
| Correct abstention mode | 6/16 | 8/16 |

The comparison reuses the same frozen rule outputs and model requests. These scores measure planning given a valid receipt. They do not measure tool availability or upstream routing.
