# DPO 与提示池消融的复现步骤

使用原始 4309 的 PEFT 权重、相同版本的 FP32 基座和冻结执行器。模型、权重指纹、软件版本和 Q4 服务命令见 [原训练说明](README.md)。命令在本目录运行。采样、偏好训练和 GRPO 都只需要训练题。测试卷只在最终部署评分时使用。

1. `python generate.py --output train.json` 生成输入；`python test_preferences.py` 复核分类边界。原始模型、训练集和冻结卷的指纹见 [冻结记录](results/day/freeze.json)。
2. 用两张卡时分别设置一个可见 GPU，各运行 `python preferences.py --base BASE --parent ADAPTER4309 --data train.json --out pool --rank R --world 2`，R 分别取 0 和 1。每题先后生成两组，每组四条。复算已发布结果可直接把 `results/day` 作为样本目录。
3. `python audit_preferences.py --data train.json --samples results/day --out audit.json` 重算奖励与偏好统计。样本中的 ticket 是原打乱后训练文件的零起始行号，block 和文件内四条输出的位置确定采样编号。原样本、生成文本、错误类型和每题保留的偏好对均保存在该目录。
4. 在单个可见 GPU 上，先用 `python dpo.py --base BASE --parent ADAPTER4309 --data train.json --samples results/day --out run --phase smoke` 独立做一个优化步。转 GGUF、用 Q4 基座加载做一次技术请求。确认返回合法计划后另启新进程，将同一命令的 phase 改为 train。两个阶段都从同一个原始 4309 开始。使用 TRL DPOTrainer，参考适配器独立冻结。训练脚本校验初始 log-prob、训练前后参考与策略权重、步数与重载后 logits。
5. 消融臂把 `pair-index.json` 每个记录的 ticket 按升序保存为整数数组 `selected.json`，按原 GRPO 入口附加 `--train-tickets selected.json`。G=4 和 100 步继承旧设置。训练时按当前策略重新采样；偏好文件只决定题号。
6. 每个候选使用相同 Q4 基座和同一 adapter GGUF 启动本机服务。分别运行 `python evaluate.py --plans-output new-main.json` 和 `python evaluate.py --legacy --plans-output new-legacy.json`，将首次输出与相应候选文件核对。复算发布表使用 `python day_report.py --mixed --output paired.md`。技术失败单列，规则路径保留在全体分母。
