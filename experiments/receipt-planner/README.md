# 中文工单回执计划器

[逐生成双奖励复跑](results/online-rewards/)公开两臂的原始生成、实际训练奖励和逐步复算脚本。[跨种子与外部表复验](results/validation/)收录等步数 RFT 对照和独立错误计划审计。

[SFT、DPO、GRPO 两卷对照与奖励审计](results/day/README.md)包含 2,048 条训练采样、129 个偏好对和改变 GRPO 提示池的单因素实验。[复现步骤](dpo-reproduction.md)

给定中文请求和一张工具回执，计划器生成求和、取值、筛选、排序、澄清或交还计划。宿主执行 JSON 计划，按交付值精确判分。本实验固定上游回执，测量计划器组件。完整 Agent 另外受到路由、工具调用和超时影响。

## 复算 4309

在本目录执行 `python evaluate.py`。只需要 Python 标准库。程序把 `reference.json` 中的历史输出重新送入执行器，按 `panel.json` 冻结答案判分。原卷 80 道可答题由 48 道正确提升到 53 道，16 道负例中正确澄清或交还由 6 道升到 8 道。38 道由冻结规则处理，其余 58 道送模型。复算使用已有输出，重新采样请使用下述入口。

## 生成和训练

1. `python generate.py --output train.json` 生成 256 个三消息样本。Windows 原文件 SHA-256 为 `2522062aef0a71ca8841f5f69d271937a032a6f40933b0d7f497459e3ae823d6`（CRLF）。第三条消息是训练标签。
2. 准备基座 [Qwen2.5-1.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct/tree/989aa7980e4cf806f80c7fef2b1adb7bc71aa306)，使用 CUDA PyTorch。4309 环境为 torch 2.11.0+cu130、transformers 4.55.4、peft 0.17.1。
3. `python train.py --base /path/to/pinned-base --data train.json --out run-4309 --seed 4309`。输出目录须为新目录。模型、训练配置及原成绩见 [适配器说明](ADAPTER.md)。保持输入和配置相同可更换训练种子。
4. 用 llama.cpp b12844 的 `convert_lora_to_gguf.py --base /path/to/pinned-base --outtype f16 --outfile adapter.gguf run-4309/adapter` 转换适配器。
5. 运行 `llama-server -m base-q4_k_m.gguf --alias dev40 --host 127.0.0.1 --port 18977 --api-key local-only -ngl 0 -c 4096 -np 1 -t 4 --jinja --lora adapter.gguf`，随后执行 `python evaluate.py --port 18977 --output run-scores.json`。关闭适配器时移去 `--lora adapter.gguf`。原 Q4_K_M 文件 SHA-256 为 `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e`。

每个工单保存实际计划、最终值、计划精确匹配和交付判定。原冻结请求保留四例提示、参数约束、确定性解码和 128 token 输出上限。训练仅使用生成的训练文件，评测卷已公开，可用于复核和跨种子配对。

[逐题结果](results/paired.md)包括每个训练种子的进退、误执行和实际交付。每个版本的预测文件以题号为键，可用 `python compare.py --candidate results/4310.json --candidate results/4311.json --output pairs.md` 重新执行计划并生成 SFT 配对报告。[SFT 训练记录](results/sft-manifests.json)保留版本和权重指纹。

## GRPO 奖励与复验

新自然工单的最终入口复核固定上游模型与工具，配对比较 SFT 与 RFT，同时记录真实规划请求、工具执行和最终交付。结果页汇集同一规划器的 SFT、DPO、GRPO、RFT 组件对照及逐题可复算记录。[后训练成果与自然工单配对](results/evidence/README.md)

使用同一基座、TRL 0.22.2、Transformers 4.55.4 和 PEFT 0.17.1。在单个可见 CUDA 设备上运行 `python grpo.py --base /path/to/pinned-base --parent /path/to/archived-4309/adapter --data train.json --out grpo-run`。程序校验 4309 原训练权重和训练语料的 SHA-256。复验原 GRPO 作业须使用哈希匹配的原始 PEFT 权重。

每类操作从训练集固定抽 4 题，每题采样 4 条计划。宿主执行计划，交付值完全正确得 1 分，其余得 0 分。20 个题组中至少 4 组同时出现 0 分和 1 分，并覆盖至少两类操作，才从 4309 开始优化。保留每条生成文本和奖励。训练时仅模型可见的两条消息组成提示，参考交付只传给评分函数。

正式训练沿用 256 条训练语料，随机种子 4312，100 个优化步，每组 4 条生成，恒定学习率 0.000002，温度 0.8，top-p 0.95，最多 128 个输出 token，KL 系数为 0。训练阶段采样自由文本，冻结卷推理使用与 SFT 相同的 Schema。用上文同一转换和评测流程对最终适配器评分。

[冒烟记录](results/grpo-smoke.json)中有 8/20 组出现组内奖励差异，覆盖 4 类操作。第一次训练在第一个反向传播时因梯度检查点失去梯度，完成 0 个优化步。调整梯度配置后，从原 4309 重启，同一随机种子的冒烟生成与原记录逐字节一致。[训练日志](results/grpo-manifest.json)记录了 100 步，其中 35 步梯度范数大于零。

复算全部五个版本时运行 `python compare.py --candidate results/4310.json --candidate results/4311.json --candidate results/grpo.json --output pairs.md`。4309 经 GRPO 后，可答交付从 53/80 到 54/80，新增正确 Z49，零退步；16 道负例的交付正误逐题一致。最终 GRPO 适配器的 PEFT 权重 SHA-256 为 `126150824862d63c21065290b22ca0872403605b24aa13f4e2ca6b15a38896ee`，本机冻结评测加载的 GGUF 为 `c35ecffe98a1560d1a575f7bf962426b47933c126cf040857e3ab280101ece48`。

