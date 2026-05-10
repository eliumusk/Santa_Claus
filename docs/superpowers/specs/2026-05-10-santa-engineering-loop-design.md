# Santa Claus 工程实现设计：主 Agent 参与的大循环

日期：2026-05-10  
版本：v0.1 工程实现草案  
目标：把前面的宏观设计落到当前代码怎么演进、main agent 怎么参与、哪些东西先做、哪些东西暂时不做。

## 1. 当前系统实际有什么

当前 Santa v2 还不是完整的科学发现闭环。它已经有一个很薄的任务运行内核，主要做了下面几件事：

```text
用户给一个自然语言任务
  -> Santa Runtime 生成 run_context / resource_manifest / environment_spec
  -> 主 Agent 决定是否启动 EvoMaster worker
  -> EvoMaster worker 训练模型并产出 artifact
  -> Santa scorer 对 submission 评分
  -> Runtime 写 worker_report 和 final_report
```

已有的核心对象是：

```text
TaskBrief：用户自然语言目标
ResourceManifest：当前已知资源，例如 public data、private grading、任务描述
EnvironmentSpec：worker 运行环境，例如 uv 和依赖
WorkerRequest：主 Agent 决定启动的 worker 目标
WorkerReport / ScoreReport：worker 结果、artifact、日志和评分
RunContext：一次运行的上下文
```

这套东西验证了：主 Agent 可以调度 EvoMaster worker 做模型实验、比较结果、启动第二波。但它还没有实现科学闭环。

## 2. 当前还缺什么

和目标系统相比，现在缺的是：

```text
科学工作台：没有统一记录候选对象、真实反馈、模型注册表、每轮决策和历史状态。
候选对象池：当前 benchmark 只有固定 train/test，没有显式 object pool。
外部反馈源：当前 scorer 是一次性评分，不是“选择一批对象 -> 返回 GT -> 更新训练集”的 oracle loop。
候选选择策略：当前 ranking 是主 Agent 手动做的，系统里没有正式的 acquisition policy。
自进化状态：当前经验主要由主 Agent 口头总结或写 markdown，没有结构化影响下一轮行为。
多轮闭环：当前是一波 worker + 汇总，不是 object selection -> oracle feedback -> retrain 的循环。
原生并发编排：当前并发是多个 santa.py 进程，不是一个 run 里管理多个 worker wave。
```

所以你的理解是对的：

```text
科学工作台还没搭好；
Discovery Controller 目前基本是主 Agent 自己在脑子里做；
ranking 和自进化这些子 controller 还没实现；
外部反馈源目前只有 benchmark scorer 的雏形，还不是 oracle 接口。
```

## 3. 工程上先不要把 Discovery Controller 做成大模块

为了避免“决策器承担太多功能”，工程实现上不建议一开始做一个巨大的 `DiscoveryController` 类。

更合理的是：

```text
宏观上：Discovery Controller = 决策层
工程上：先拆成三个小决策函数 / 小组件
```

三个最小子决策是：

```text
Model Decision：选当前 champion model，决定是否启动新模型 worker。
Acquisition Decision：根据预测值、不确定性和约束，选择下一批要验证的对象。
Evolution Decision：根据上一轮结果，更新下一轮模型偏好、ranking 偏好和 worker 偏好。
```

主 Agent 仍然是总指挥。区别是：以前主 Agent 全靠自然语言临场判断；下一阶段它要读写明确的状态文件，并调用这些简单策略函数。这样既保留 main agent 的灵活性，又避免所有逻辑都写死在 prompt 里。

## 4. Stage 1 的最小大循环

Stage 1 要验证的是：Santa Claus 能不能在一个真实 science object pool 上，利用有限 oracle feedback，持续训练更好的模型，并比随机策略更快找到高价值对象。

最小循环如下：

```text
1. 初始化任务
   输入任务说明、候选对象、隐藏标签、初始已知标签数量、每轮 oracle budget。

2. 初始化科学工作台
   建立 object table、evidence table、model registry、decision log。

3. 训练第一波模型
   主 Agent 根据当前 evidence，启动多个 EvoMaster worker 尝试不同 surrogate model。

4. 收集模型结果
   每个 worker 输出模型 artifact、验证指标、对所有未验证对象的 predictions。

5. 选择 champion model
   Model Decision 根据验证指标、稳定性和成本选择当前主模型。

6. 排序并选择下一批对象
   Acquisition Decision 根据 predicted property、uncertainty、diversity、constraints 选出 batch。

7. 查询外部反馈源
   HiddenLabelOracle 返回这些对象的真实标签，模拟实验反馈。

8. 更新科学工作台
   新 evidence 写入 evidence table；object 状态更新为 labeled；decision log 记录本轮选择原因。

9. 自进化更新
   Evolution Decision 更新下一轮偏好，例如优先尝试某类模型、调整 ranking 策略权重。

10. 进入下一轮
   用扩大的 evidence 重新训练或改进模型，重复 3-5 轮。
```

这个循环里，main agent 的作用不是写死每一步算法，而是：

```text
读科学工作台；
决定启动哪些 worker；
解释为什么选择这些方向；
在策略函数结果不合理时进行 human-in-the-loop 修正；
每轮结束后总结下一轮该怎么变。
```

## 5. 科学工作台初步怎么设计

第一版不要上复杂数据库，先用一个 run directory 里的清晰文件来实现。这样容易调试，也容易让主 Agent 阅读。

建议目录：

```text
runs/santa_science/<run_id>/
  mission.json
  workspace/
    objects.csv
    evidence.csv
    models.jsonl
    predictions/
      <model_id>.csv
    decisions.jsonl
    policy_state.json
  workers/
    <worker_id>/
      worker_request.json
      worker_report.json
      artifacts/
  oracle/
    oracle_config.json
    private_labels.csv        # 只允许 orchestrator 读取，不给 worker
    queries.jsonl
  reports/
    round_<n>.md
    final_report.md
```

各文件含义：

```text
mission.json：任务说明，例如 object 类型、property、budget、metric。
objects.csv：候选对象池，每行一个 object。
evidence.csv：已经通过 oracle 或初始数据获得的 GT。
models.jsonl：每个模型的 recipe、训练数据版本、性能和 artifact。
predictions/<model_id>.csv：模型对候选对象的预测值和 uncertainty。
decisions.jsonl：每轮做了什么决策，为什么。
policy_state.json：下一轮的偏好，例如模型家族权重、ranking 策略权重。
queries.jsonl：每次向 oracle 查询了哪些对象、返回了什么。
```

### 5.1 objects.csv

最小字段：

```text
object_id
representation
source
status              # unlabeled / labeled / selected / invalid
metadata_json
```

对小分子任务：

```text
object_id = molecule id
representation = SMILES
metadata = scaffold, source dataset, split 等
```

对 BGC 任务：

```text
object_id = BGC id
representation = path 或 compact id
metadata = genome, contig, ORF list, domains, antiSMASH class 等
```

### 5.2 evidence.csv

最小字段：

```text
object_id
property_name
value
source              # initial_seed / hidden_label_oracle / benchmark / expert / wet_lab
round
cost
confidence
metadata_json
```

这个表就是 GT pool 的工程形态。

### 5.3 models.jsonl

最小字段：

```text
model_id
round
worker_id
model_family        # rf / xgboost / gnn / esm2 / evo2 / ensemble
train_evidence_hash
metric
metric_name
artifact_path
prediction_path
status              # challenger / champion / archived / failed
notes
```

这就是 Model Pool / Model Registry 的最小实现。

### 5.4 predictions/<model_id>.csv

最小字段：

```text
object_id
predicted_value
uncertainty
metadata_json
```

ranking 只读这个文件和 objects/evidence 状态，不关心底层模型是 XGBoost、GNN、ESM2 还是 Evo2。

### 5.5 policy_state.json

最小字段：

```json
{
  "round": 2,
  "preferred_model_families": {"xgboost": 1.0, "gnn": 0.8, "esm2": 0.5},
  "acquisition_weights": {"predicted_value": 0.6, "uncertainty": 0.3, "diversity": 0.1},
  "avoid": ["model_family:too_slow_example"],
  "notes": ["char/text analogy: simple baseline was strong; try robust classical baseline first"]
}
```

这不是最终 skill，只是让上一轮经验能真实影响下一轮行为。

## 6. 外部反馈源第一版怎么设计

外部反馈源先不要做复杂。第一版只做 `HiddenLabelOracle`。

它的定义是：

```text
系统有一份完整 label 文件，但 worker 看不到。
每一轮 Discovery Controller 选择一批 object_id。
HiddenLabelOracle 根据 object_id 返回这些对象的真实 label。
返回结果写入 evidence.csv。
```

这模拟的是“实验很贵，只能每轮测一小批”。

### 6.1 HiddenLabelOracle 输入输出

输入：

```text
query_id
round
object_ids
property_name
budget
```

输出：

```text
query_id
object_id
property_name
value
cost
confidence
source = hidden_label_oracle
```

### 6.2 数据隔离原则

很重要：

```text
private_labels.csv 只能由 orchestrator / oracle 读取。
EvoMaster worker 只能看到当前 evidence.csv 和 candidate objects，不能看到未查询对象的真实标签。
```

这保证 active-learning loop 有意义。否则 worker 直接看到所有 label，就变成普通监督学习，不再是有限 oracle budget 问题。

### 6.3 后续 oracle 类型

后面可以逐步替换：

```text
BenchmarkOracle：本地 benchmark grader。
DatabaseOracle：查已有数据库 annotation。
SimulationOracle：调用 DFT / docking / folding 等计算。
HumanOracle：人工专家审核。
WetLabOracle：真实实验队列。
```

但工程接口保持一致：

```text
query(object_ids) -> evidence rows
```

## 7. Ranking 第一版怎么设计

Ranking 在工程上叫 acquisition policy，属于决策层，但第一版可以只是几个简单函数。

输入：

```text
objects.csv
current evidence.csv
champion predictions.csv
policy_state.json
batch_size
```

输出：

```text
selected object_ids
selection_score
selection_reason
```

第一版实现三种策略就够：

```text
random：随机选择，作为 baseline。
greedy：选择 predicted_value 最高的对象。
hybrid：predicted_value + uncertainty + diversity 的加权分数。
```

hybrid 分数可以先简单写成：

```text
score = w1 * normalized_predicted_value
      + w2 * normalized_uncertainty
      + w3 * diversity_bonus
```

BGC 任务中，之后可以再加入：

```text
novelty
antiSMASH class diversity
genome/source diversity
experimental feasibility
safety constraints
```

## 8. 自进化第一版怎么设计

第一版自进化不要做复杂 skill 系统，只做“行为偏好更新”。

每轮结束后，主 Agent 或简单脚本读取：

```text
本轮哪个模型表现最好；
本轮 ranking 选出的对象反馈如何；
本轮 worker 是否超时或失败；
本轮 oracle 返回的信息是否支持原假设。
```

然后更新 `policy_state.json`。

例子：

```text
如果 xgboost 连续两轮优于 gnn，则提高 xgboost family 权重；
如果 greedy 选出的对象太同质，则提高 diversity 权重；
如果 uncertainty 高的对象带来较大模型提升，则提高 uncertainty 权重；
如果某 worker 经常超时，则降低该方向优先级；
如果某类对象命中率低，则下一轮减少该类对象。
```

这就是现阶段最实际的自进化：不是“写一张经验卡”，而是让经验改变下一轮的 model choice、ranking choice 和 worker choice。

稳定经验以后再沉淀为：

```text
model recipe
ranking heuristic
data cleaning rule
worker prompt
skill/tool
```

## 9. Worker 输出协议需要怎么改

当前 EvoMaster worker 主要输出：

```text
best_solution/best_solution.py
best_submission/submission.csv
```

对于 science closed-loop，需要扩展 worker contract。每个 model worker 应该输出：

```text
artifacts/model_artifact/              # 可选，模型文件或训练脚本
artifacts/predictions.csv              # 对候选对象的预测
artifacts/metrics.json                 # validation / CV / held-in evidence 指标
artifacts/model_card.json              # 模型 family、特征、训练数据版本、适用范围、失败风险
best_solution/best_solution.py         # 可复现训练和预测的代码
```

其中 `predictions.csv` 是最关键的，因为 ranking 要用它选下一批对象。

最小 `metrics.json`：

```json
{
  "metric_name": "roc_auc",
  "validation_metric": 0.73,
  "train_evidence_count": 200,
  "runtime_seconds": 120,
  "notes": "Morgan fingerprint + XGBoost baseline"
}
```

最小 `model_card.json`：

```json
{
  "model_family": "xgboost",
  "features": "Morgan fingerprint",
  "trained_on_round": 2,
  "prediction_path": "artifacts/predictions.csv",
  "limitations": ["uncalibrated uncertainty"]
}
```

## 10. 主 Agent 在整个循环里的位置

主 Agent 仍然非常重要，但不应该承担所有隐式状态。

它每轮做：

```text
1. 阅读 Scientific Workspace 摘要；
2. 根据 policy_state 和上一轮结果，决定启动哪些 worker；
3. 给 worker 写明确目标，例如“训练一个基于 Morgan fingerprint 的 baseline”或“尝试 ESM2 embedding”；
4. 收集 worker 输出；
5. 调用或检查 Model Decision 选择 champion；
6. 调用或检查 Acquisition Decision 选择下一批对象；
7. 调用 Oracle 更新 evidence；
8. 写 round report；
9. 更新 policy_state 或提出 human-in-the-loop 问题；
10. 进入下一轮。
```

所以当前设想是：

```text
短期：Discovery Controller 由 main agent + 小策略函数共同承担。
中期：把 Model / Acquisition / Evolution 决策逐步模块化。
长期：主 Agent 更像总导演，策略模块和 worker 更专业化。
```

## 11. BGC discovery 中这些东西怎么对应

BGC 任务里：

```text
objects.csv：每个候选 BGC，一行一个 object。
evidence.csv：已知 annotation、activity、专家反馈或实验反馈。
models.jsonl：handcrafted model、ESM2 model、Evo2 model、graph model 等。
predictions.csv：每个模型对所有未验证 BGC 的 novelty/activity 预测。
ranking：综合 predicted activity、novelty、uncertainty、diversity、cost 选下一批 BGC。
oracle：初期是 held-out annotation 或 known label，后期是专家或湿实验。
policy_state：记录 ESM2/Evo2/handcrafted 哪些方向有效，ranking 权重如何变化。
```

例子：

```text
Round 1:
  初始 evidence 只有 200 个已知 BGC。
  worker A 训练 handcrafted + XGBoost。
  worker B 尝试 ESM2 ORF embedding。
  XGBoost 暂时更稳，成为 champion。
  ranking 选择 50 个高 predicted novelty + 高 uncertainty 的 BGC。
  oracle 返回这 50 个 BGC 的 held-out annotation。

Round 2:
  evidence 增加到 250。
  ESM2 在新增 evidence 上表现更好，替换 champion。
  policy_state 提高 protein-level model 权重。
  ranking 发现上一轮对象太同质，加入 class diversity。
  继续查询下一批。
```

这就是 Santa Claus 想要验证的大循环。

## 12. 最小实现顺序

建议按下面顺序做，不要一次性实现完整系统。

### Step 1：实现文件版科学工作台

新增对象：

```text
mission.json
workspace/objects.csv
workspace/evidence.csv
workspace/models.jsonl
workspace/decisions.jsonl
workspace/policy_state.json
```

目标：让主 Agent 和脚本都能读写同一个状态。

### Step 2：实现 HiddenLabelOracle

新增：

```text
oracle/private_labels.csv
oracle/queries.jsonl
query(object_ids) -> evidence rows
```

目标：跑通有限 oracle budget。

### Step 3：实现最小 acquisition policy

新增：

```text
random
greedy
hybrid
```

目标：让系统能自动选择下一批对象，而不是主 Agent 手动挑。

### Step 4：扩展 worker 输出协议

要求 EvoMaster worker 输出：

```text
predictions.csv
metrics.json
model_card.json
best_solution.py
```

目标：让 worker 产物能被 ranking 和 model registry 使用。

### Step 5：实现一轮 loop runner

先不用全自动多轮。先跑：

```text
train workers -> collect models -> rank batch -> query oracle -> update workspace
```

目标：一轮闭环可复现。

### Step 6：实现 3-5 轮 main-agent loop

让主 Agent 在每轮之间读 report 和 policy_state，决定下一波 worker 方向。

目标：验证自进化是否真的改变下一轮行为。

## 13. Stage 1 推荐实验任务

第一阶段不建议直接 BGC full task。建议先做小分子或材料 active learning。

原因：

```text
对象明确；
label 现成；
hidden-label oracle 容易构造；
模型可以从传统 ML 到 GNN 逐步扩展；
能清楚比较 random / greedy / hybrid acquisition；
失败原因更容易定位。
```

目标不是刷最高分，而是验证：

```text
有限 oracle budget 下，系统是否比 random 更快找到 top objects；
模型是否随 evidence 增加变好；
main agent 是否能合理启动下一波 worker；
policy_state 是否改变下一轮选择。
```

跑通后再进入 BGC-mini。

## 14. 工程边界总结

当前代码已经有：

```text
薄 Runtime；
EvoMaster worker 启动；
task pack / resource manifest；
环境准备；
benchmark scoring；
worker report。
```

下一阶段需要补：

```text
科学工作台文件结构；
object/evidence/model/prediction 状态；
HiddenLabelOracle；
acquisition policy；
worker 输出 predictions/metrics/model_card；
多轮 loop runner；
policy_state 驱动的轻量自进化。
```

实现原则：

```text
先文件，后数据库；
先 hidden-label oracle，后真实实验；
先简单 ranking，后复杂 acquisition；
先 main agent + 小策略函数，后完整 controller；
先 molecule/material，后 BGC-mini。
```
