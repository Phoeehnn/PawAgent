# 中文工单离线评分与结果索引

[项目结果总表](结果总表.md) 汇集冻结版本、各组首答成绩、逐题进退和审阅包证据位置。运行 `python eval/offline/engineering_score.py` 可从 [工程实验逐题投影](engineering.json) 重算 LoRA、工具执行入口和普通单直答的交付对照。投影中的 source、native、host、calls 与 path_ok 用于区分模型计划、实际调用及宿主执行。

在仓库根目录运行以下命令即可从首次交付复算。脚本仅使用 Python 3.10+ 标准库，读取同目录的 JSON。运行不需要 Key、模型服务或原工作区。

```sh
python eval/offline/score.py
python eval/offline/score.py --suite stock
```

输出包含每组的分母、通过数、中止数、逐题进步和退步。默认运行三个题组，`--suite` 接受 `memory`、`long`、`stock`；`--data-dir` 可指向同结构的数据副本。对照使用同一批题，缺少任一组记录会报错。首次交付计入中止；`completed_pairs` 仅比较两边都完成的记录。

## 可复算的三个题组

| 题组 | 条件与样本 | 首轮结果 | 评分方法 |
|---|---|---|---|
| [记忆与 Skills](memory.json) | 12 道留出题 × 4 组，G0 均关、G1 仅记忆、G2 均开、G3 仅技能 | 4、7、10、7 / 12，G3 有 3 次未完成 | 对照预置资源可用性。直接比较期望与交付 JSON |
| [长程任务](long.json) | 4 类共 16 道 × 最近历史、普通摘要、三层组合；上限 3,200 字节 | 整题 0、2、6 / 16，文件合格 0、8、11 / 16。三层组有 3 次技术中止 | 汇总存档的逐题验收裁决，包括文件、交接与轨迹。待审字段由单一评估者在隐藏策略名后复核，程序不重新进行语义裁判 |
| [库存与普通工单](stock.json) | 同一 Luna、同一工具，两版各首次回答 32 道独立 AI 新题，16 道库存、16 道普通 | 基线 22/32，候选 24/32。双方均完成的 31 对为 22/31 和 23/31。库存交付 9/16→8/16；普通单实际调用任意 Skill 为 11/16→1/16 | 精确比对交付，同时按工单分别统计推荐与成功调用。候选在早期某卷的对照基线曾获 29/32 |

对精确 JSON 评分，数组顺序和字段类型参与判分，对象键顺序可变化。试验运行中的中断保留首次结果；中断前实际发生的工具调用仍计入调用数。`target` 为库存单，`control` 为普通单；每组的 `target_recommended`、`target_invoked` 统计命中库存 Skill 的工单数，`any_recommended`、`any_invoked` 统计涉及任意 Skill 的工单数。完整题库和逐题答案已用于回归，不应再次作为独立盲题。

## 顺着一条真实交付检查

[两张合成工单样例](example-tickets.json) 保留了题面、表格和返回字段。按 ID 在 `stock.json` 中查金标准、两版交付及 Skill 记录。

- **P9C3**：面包袋款号 K31 有 50 个，扣去老单 1 个、印歪 3 个，余 46 个，能满足 42 个的需求。基线列入 K31，候选漏掉它。
- **V3G7**：维修回执需先按取件日，再按同日回执号升序。候选排对了 Y09 和 Y22；两版都曾收到库存 Skill 的推荐，只有基线实际调用了它。

## 其他阶段的入口

下面列出完整审阅包中 `.bear/evaluation/` 下的相对目录名。公开 JSON 为去除会话标识、机器路径和计费明细的评分投影；语义复核原稿、完整冻结清单和真实调用留在审阅包中。

| 阶段 | 原始材料 | 解读 |
|---|---|---|
| 资源准备和四组消融 | `cold-warm-v1`、`cold-warm-v2`、`results-v1` | 对应公开的记忆与 Skills 留出题 |
| 初期学习与窗口 | `skill-transfer-v1`、`window-debug-v1`、`natural-blind-v1` | 自然语言窗口题 0/4→4/4；同卷中文跨会话题两版均 3/3 |
| 检索 | `retrieval-precision-v1`、`offline-routing-v1`、`weighted-routing-v1`、`intent-routing-v1` | 一套 36 道新单中意图规则将目标命中从 0/14 提至 6/14，目标误召保持 2/22。这组只测推荐 |
| 离线设计及两轮四题预试 | `longrun-offline-v1`、`transfer-offline-v2`、`longrun-repair-plan-v2`、`formal-revision-v1`、`longrun-luna-pilot-v1`、`formal-revision-v2` | 验证正式入口、计费、恢复和验收；与后续留出题分开计数 |
| 正式长程、真实学习 | `field-evidence-v3` | 另 16 道题中，真实 Luna 从合成反馈抽取和维护候选，复核后发布至实验目录，目标召回 9/12→12/12，交付 11/16→10/16 |
| 算术工具及独立库存盲测 | `stock-learning-v4`、`stock-delivery-v5`、`stock-intent-v6`、`stock-binding-v7` | 五条件实验中，旧目录 17/32、旧目录加工具 24/32、修订目录加同一工具 29/32。其后三套独立卷，各自的同卷对照为 21→24、24→24、22→24 / 32 |

长程实验同时修改原文保留、授权表、提示和校验。计划的 32 个压力点中 28 次完成折叠，成功提交的授权行 168/168 与原文一致；同输入下用中性草稿配合确定性保留也得到 168/168。正式题衡量整个方案的交付效果。公开基准数字另见 [GAIA/HLE 来源与口径](../../wiki/评测部分.md)。

## 原始记录指纹

来自同一份完整审阅包时，可用 SHA-256 核对以下来源文件。路径从包根算起。

| 原始记录 | SHA-256 |
|---|---|
| `.bear/evaluation/results-v1/trials.json` | `d51ffff8130050a107e0705bdbee6bdfc8ee3e7da198459e49076939dded80d2` |
| `.bear/evaluation/field-evidence-v3/semantic-results.json` | `4d8f5578d57dab5da13507b604a4e9f170b5370f6b291c46542a32ec61e11ec0` |
| `.bear/evaluation/stock-binding-v7/results.json` | `9aa7ae71c2da9930076f5874853a819d9eaa9107701fe985d3c41bd0ae58898b` |
| `.bear/evaluation/stock-binding-v7/panel/tickets.json` | `d5206c1abf657a7f6a1a88884ec101fad05ddcb872bee2c0acb2a9bbe08dec44` |
| `.bear/evaluation/stock-binding-v7/panel/oracle.json` | `81ae32b5da9e1ac2e3faf6220c462f4df6fa14eaff35d4198ef4265a3d05838f` |
