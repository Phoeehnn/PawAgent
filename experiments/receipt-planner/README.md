# 中文工单回执计划器

给定中文工单和一张工具回执，规划器输出求和、取值、筛选、排序、澄清或退回的 JSON 计划。宿主执行计划，按最终交付精确判分。例如，一道题要求按余额排序，即使模型错误地做了筛选，只要恰好返回相同的编号，原表上的交付仍然会得满分。保留操作、参数和选中行，就能追查这个满分是怎样得来的。[执行器与奖励](reward.py) · [逐题实例 Z64](results/paired.md)

## 后训练对照结果

模型为 Qwen2.5-1.5B-Instruct。SFT 使用 256 道合成工单，各次后续训练都从同一份 SFT 4309 权重出发。96 题规划卷含 80 道可答题、16 道应澄清或退回的题。固定入口对其中 38 题使用规则，58 题请求模型。同一张卷后续用于回归，各组都用本机 Q4 基座、相同的请求和执行器。[卷面与金标](panel.json) · [训练配置](ADAPTER.md)

| 实验 | 训练时控制什么 | 冻结记录给出的结果 |
| :--- | :--- | :--- |
| **三种子 LoRA SFT** | 固定 256 道工单和 64 次更新，改变训练种子 | 基座可答题 **48/80**，4309、4310、4311 分别 **53、51、53/80**。应澄清或退回时错误执行从 **10/16** 降至三个种子各 **5/16**。正确选择弃权方式从 **6/16** 变为 **8、7、8/16**。[三种子逐题对照](results/paired.md) |
| **DPO 同题偏好** | 对每题采样 8 次，在 2,048 条生成中找到 129 道既有正确又有错误计划的题，各保留一对。参考适配器在 33 次更新中保持冻结 | SFT 与 DPO 的可答题均为 **53/80**，正确澄清或退回分别为 **8/16、7/16**。可以从任一偏好对追溯到采样的具体计划和错误类型。[偏好来源与两卷结果](results/day/) · [复现步骤](dpo-reproduction.md) |
| **GRPO 题池消融** | 固定父权重、每组 4 条在线生成和 100 步预算，比较全部 256 题与前述 129 道有对有错的题 | 种子 4312、4314 的非零梯度步分别从 **35 到 42、34 到 41**。同一 96 题上两组分别从 **62 到 63、63 到 63**。逐步曲线同时列出零奖励方差组数和生成长度。[步级日志与训练曲线](results/evidence/) |
| **RFT 执行结果选题** | 每组各用 219 道题、更新 55 步。对照组随机选题，RFT 选至少采到一次正确计划的题。正确采样去重后与原金标相同 | 96 题上，种子 4315 从 **62 到 66**，4 进 0 退，新增 Z33、Z34、Z50、Z80。种子 4316 从 **62 到 63**，5 进 4 退。[各卷逐题结果](results/validation/seed-scores.json) |

**外部表上的迁移。** 中文 TableQA 官方验证集按表取一问，在 1,197 张表中有 63 张符合查询语言与回执长度要求，按预定次序取 32 张组成 B 卷。评测给定列映射，比较读回执后的规划结果。相对随机续训，RFT 两种子分别为 21→19、18→20 道正确。另行冻结的 16 张表同时隔离表 ID 和去掉槽位值的问句模板，四组都答对相同的 **8/16** 道。[外部表逐题复算](results/validation/) · [16 表留出记录](results/validation/strict-holdout-scores.json) · [TableQA 与 When2Call 开发诊断](../../eval/offline/结果总表.md#外部任务诊断)

## 反事实奖励与在线采样

1. **用变值回执识别碰巧算对的计划。** 在 696 个计划变异中，原表上误获满分的 20 个错计划全部找到反例，90 个等价条件全部通过。在外部 B 卷上，另用独立扰动识别了 543 个已知错误计划。原表判分放过 54 个，增加反事实验算后放过 0 个，7 个已知等价整数条件均获接受。[变异反例](results/evidence/counterfactual.json) · [外部表逐表审计](results/validation/external-reward-results.json)
2. **将两种奖励分别用于训练。** 首轮种子 4317 的两组共享 SFT 父权重、题池和 100 步训练预算。原表奖励组与反事实奖励组在 96 题回归卷分别答对 61、65 题，在 32 题旧卷答对 27、29 题，在 32 张外部表上答对 20、17 题。[组件预测](results/validation/plans.json) · [外部表执行结果](results/validation/)
3. **检查同一条生成到底有没有改分。** 增加逐条记录后独立复跑种子 4317。每组 100 步，每步采样 4 次，两种评分函数读取完全相同的生成原文，仅该组指定的分数进入优化。每组 288 条同时得 1 分，112 条同时得 0 分，两组合计 **0/800** 次改分。两组相同步骤、相同采样位置的工单和原文在 **400/400** 个位置相同。这次复跑中，反事实检查没有给优化器增加新的奖惩信号。[逐条生成与奖励](results/online-rewards/) · [训练回调](results/online-rewards/train.py)

## 从规划器到完整 Agent

四张新卷均由独立 AI 作者出题。逐题记录工具是否返回回执、规划模型是否收到请求，以及用户收到的首次交付。E、F、J 各自在同一张卷内配对。最后一组将修复后的入口固定，只替换规划器。[E、F、J 首答记录](results/evidence/) · [修后同入口配对](results/validation/entry.json)

| 新工单 | 同题比较 | 整单通过 | 实际请求规划模型的工单 |
| :--- | :--- | :--- | :--- |
| E · 32 题 | SFT / 混合题池 GRPO | 各 **18/32** | 各 4 道 |
| F · 32 题 | SFT / RFT | 各 **1/32** | 两组均为 0 道 |
| J · 32 题，六种公式写法 | 固定 RFT，修复表头行标识与终答格式 | **1/32 → 14/32**，修后 32 道格式均合格。16 道额外调用本地模型生成终答 | 0 → 5 道 |
| 修后同入口 · 24 题 | SFT / RFT，共用工具、输出上限和终答重试策略 | 各 **7/24** | 两边共同到达 3 道，各答对 **2/3** |

### 从仓库根目录复算

以下命令使用 Python 标准库。第一条重判基座与 SFT 4309，第二条重放 E/F/J、RFT 首个种子和奖励变异，第三条复核跨种子、外部表和修后入口，第四条重新给 800 次在线生成打分，并核对 200 条步级日志。

```bash
python experiments/receipt-planner/evaluate.py
python experiments/receipt-planner/results/evidence/replay.py
python experiments/receipt-planner/results/validation/replay.py
python experiments/receipt-planner/results/online-rewards/replay.py
```

## 复算 4309

在本目录执行 `python evaluate.py`，程序把 `reference.json` 中的历史计划重新送入执行器，按 `panel.json` 中的冻结答案分别统计可答题和应澄清或退回的题。要从模型重新生成计划，使用下节的本地服务入口。

## 生成和训练

1. `python generate.py --output train.json` 生成 256 个三消息样本。Windows 原文件 SHA-256 为 `2522062aef0a71ca8841f5f69d271937a032a6f40933b0d7f497459e3ae823d6`（CRLF）。第三条消息是训练标签。
2. 准备基座 [Qwen2.5-1.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct/tree/989aa7980e4cf806f80c7fef2b1adb7bc71aa306)，使用 CUDA PyTorch。4309 环境为 torch 2.11.0+cu130、transformers 4.55.4、peft 0.17.1。
3. `python train.py --base /path/to/pinned-base --data train.json --out run-4309 --seed 4309`。输出目录须为新目录。模型、训练配置及原成绩见 [适配器说明](ADAPTER.md)。保持输入和配置相同可更换训练种子。
4. 用 llama.cpp b12844 的 `convert_lora_to_gguf.py --base /path/to/pinned-base --outtype f16 --outfile adapter.gguf run-4309/adapter` 转换适配器。
5. 运行 `llama-server -m base-q4_k_m.gguf --alias dev40 --host 127.0.0.1 --port 18977 --api-key local-only -ngl 0 -c 4096 -np 1 -t 4 --jinja --lora adapter.gguf`，随后执行 `python evaluate.py --port 18977 --output run-scores.json`。关闭适配器时移去 `--lora adapter.gguf`。原 Q4_K_M 文件 SHA-256 为 `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e`。

每个工单保存实际计划、最终值、计划精确匹配和交付判定。原冻结请求保留四例提示、参数约束、确定性解码和 128 token 输出上限。训练仅使用生成的训练文件，评测卷已公开，可用于复核和跨种子配对。

[逐题结果](results/paired.md)包括每个训练种子的进退、误执行和实际交付。每个版本的预测文件以题号为键，可用 `python compare.py --candidate results/4310.json --candidate results/4311.json --output pairs.md` 重新执行计划并生成 SFT 配对报告。[SFT 训练记录](results/sft-manifests.json)保留版本和权重指纹。

## GRPO 奖励与复验

使用同一基座、TRL 0.22.2、Transformers 4.55.4 和 PEFT 0.17.1。在单个可见 CUDA 设备上运行 `python grpo.py --base /path/to/pinned-base --parent /path/to/archived-4309/adapter --data train.json --out grpo-run`。程序校验 4309 原训练权重和训练语料的 SHA-256。复验原 GRPO 作业须使用哈希匹配的原始 PEFT 权重。

每类操作从训练集固定抽 4 题，每题采样 4 条计划。宿主执行计划，交付值完全正确得 1 分，其余得 0 分。20 个题组中至少 4 组同时出现 0 分和 1 分，并覆盖至少两类操作，才从 4309 开始优化。保留每条生成文本和奖励。训练时仅模型可见的两条消息组成提示，参考交付只传给评分函数。

正式训练沿用 256 条训练语料，随机种子 4312，100 个优化步，每组 4 条生成，恒定学习率 0.000002，温度 0.8，top-p 0.95，最多 128 个输出 token，KL 系数为 0。训练阶段采样自由文本，冻结卷推理使用与 SFT 相同的 Schema。用上文同一转换和评测流程对最终适配器评分。

[冒烟记录](results/grpo-smoke.json)中有 8/20 组出现组内奖励差异，覆盖 4 类操作。第一次训练在第一个反向传播时因梯度检查点失去梯度，完成 0 个优化步。调整梯度配置后，从原 4309 重启，同一随机种子的冒烟生成与原记录逐字节一致。[训练日志](results/grpo-manifest.json)记录了 100 步，其中 35 步梯度范数大于零。

复算全部五个版本时运行 `python compare.py --candidate results/4310.json --candidate results/4311.json --candidate results/grpo.json --output pairs.md`。4309 经 GRPO 后，可答交付从 53/80 到 54/80，新增正确 Z49，零退步；16 道负例的交付正误逐题一致。最终 GRPO 适配器的 PEFT 权重 SHA-256 为 `126150824862d63c21065290b22ca0872403605b24aa13f4e2ca6b15a38896ee`，本机冻结评测加载的 GGUF 为 `c35ecffe98a1560d1a575f7bf962426b47933c126cf040857e3ab280101ece48`。

