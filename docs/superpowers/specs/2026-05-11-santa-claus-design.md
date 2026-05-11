# Santa Claus 设计文档

日期：2026-05-11  
目标：面向 AI4Science 的结构化模型训练与反馈迭代系统

## 1. 系统目标

Santa Claus 不是替代 Claude Code 的新 agent。Claude Code 仍然是主 agent。Santa Claus 提供一套轻量协议，让主 agent 的科研动作可记录、可检查、可复现。

系统要解决的问题是：

```text
给定一个科学建模目标，主 agent 如何明确对象、数据、模型、评测和反馈，逐步训练出可复现的模型，并记录每一步为什么做、做了什么、结果如何。
```

第一阶段不追求全自动科研。第一阶段只要求做到：

- 每个关键动作有记录；
- 训练和评测边界清楚；
- 模型产物可复现；
- 隐藏标签和反馈数据不会泄漏到训练过程；
- 后续 agent 能读 run directory 接着做。

## 2. 核心概念

### 2.1 主 agent

主 agent 通常是 Claude Code。它负责：

- 理解用户目标；
- 判断下一步动作；
- 写代码或调用 worker；
- 读取结果；
- 更新结构化状态；
- 向人类汇报。

### 2.2 行动树

行动树记录主 agent 的每个非平凡科研动作。

一个动作必须经过：

```text
propose -> select -> start -> execute -> complete/fail
```

每个动作节点保存：

```text
node_id
parent_id
round
action_type
hypothesis
score and reason
artifacts
metrics
cost
reward
notes
input_state_hash
output_state_hash
```

行动树不是复杂算法。它首先是实验账本。未来可以在它上面加入更复杂的调度策略。

### 2.3 工作区

工作区是 run 的结构化状态。主 agent 不应只依赖聊天记录。

```text
runs/<run_id>/
  mission.json
  workspace/
    objects.csv
    evidence.csv
    action_outputs.jsonl
    models.jsonl
    policy_state.json
    predictions/
  tree/
    events.jsonl
    nodes/<node_id>/
      node.json
      proposal.json
      result.json
  feedback/
    queries.jsonl
    evaluations.jsonl
  workers/
  artifacts/
```

默认不创建 `wiki/`、`scientific_context/` 或 markdown run log。需要人类报告时再写。

### 2.4 反馈源

反馈源指比当前训练数据或当前模型更可信的信息来源。常见反馈源包括：

- benchmark test label；
- hidden label file；
- 专家标注；
- 仿真或计算结果；
- 湿实验结果；
- 数据库高置信注释。

反馈源不等于训练数据。训练过程不能直接读取隐藏反馈。需要读取反馈时，必须记录成动作：

- `EVALUATE_MODEL`：用 benchmark、grader 或隐藏标签给已有预测打分；
- `GET_FEEDBACK`：为选中的对象揭示新标签或新证据，并写入 `workspace/evidence.csv`。

所有反馈读取记录在：

```text
feedback/queries.jsonl
feedback/evaluations.jsonl
```

## 3. 动作类型

```text
CLARIFY_GOAL      澄清目标、标签、约束、成功标准
DEFINE_OBJECT     定义对象 id、表示、目标属性、合法标签
SEARCH_DATA       查找、下载、检查或验证数据
BUILD_FEATURES    构建预处理、特征、embedding、split
TRAIN_MODEL       只用允许训练数据训练或改进模型
PREDICT_POOL      为候选对象写预测或提交文件
EVALUATE_MODEL    用 benchmark、grader 或隐藏标签评测预测
ACQUIRE_OBJECTS   选择下一批需要反馈的对象
GET_FEEDBACK      为选中对象获取标签或证据
ASK_HUMAN         询问阻塞性问题
UPDATE_POLICY     更新模型、动作或选择策略偏好
PROMOTE_SKILL     保存可复用且已验证的工具或经验
```

如果对象、标签、split、指标、反馈源或泄漏边界不清楚，不能直接训练模型，应先使用：

```text
CLARIFY_GOAL
DEFINE_OBJECT
SEARCH_DATA
ASK_HUMAN
```

## 4. 标准流程

### 4.1 初始化

```bash
python -m santa_core.cli init runs/<run_id> --overwrite
```

然后读取：

```text
runs/<run_id>/mission.json
runs/<run_id>/workspace/
runs/<run_id>/tree/events.jsonl
```

### 4.2 记录动作

```bash
python -m santa_core.cli propose runs/<run_id> \
  --parent <parent_node_id> \
  --round <round_id> \
  --type <ACTION_TYPE> \
  --hypothesis "<what this action tests or changes>" \
  --score <0_to_1> \
  --score-component expected_value=<number> \
  --score-component cost=<number> \
  --score-reason "<why this action is worth doing>" \
  --expected-output <path>
```

```bash
python -m santa_core.cli select runs/<run_id> <node_id> \
  --score <0_to_1> \
  --reason "<why this node is selected now>"
```

```bash
python -m santa_core.cli start runs/<run_id> <node_id>
```

执行动作后：

```bash
python -m santa_core.cli complete runs/<run_id> <node_id> \
  --artifact <path> \
  --metric <key=value> \
  --cost <key=value> \
  --reward <number> \
  --notes "<short result>"
```

失败时：

```bash
python -m santa_core.cli fail runs/<run_id> <node_id> \
  --reason "<why it failed>"
```

### 4.3 父节点和轮次

- 第一个动作使用 `--parent root`。
- 依赖前一步的动作必须把前一步 node id 作为 parent。
- 每个动作都必须设置 `--round`。
- 失败动作也必须记录。

## 5. 数据安全规则

### 5.1 训练动作

`TRAIN_MODEL` 只能读取：

- public train data；
- 当前 `workspace/evidence.csv`；
- 明确允许的公开特征和公开元数据。

`TRAIN_MODEL` 不能读取：

- hidden labels；
- benchmark test labels；
- private gold submissions；
- 人类未公开标注；
- 实验结果文件。

### 5.2 预测动作

`PREDICT_POOL` 只负责生成预测：

```text
workspace/predictions/<model_id>.csv
artifacts/submission.csv
```

预测动作不能读取隐藏反馈。

### 5.3 评测动作

`EVALUATE_MODEL` 可以读取 benchmark、grader 或隐藏标签，但只能用于打分，不得反向污染训练数据。

完成 `EVALUATE_MODEL` 时，系统写入：

```text
feedback/evaluations.jsonl
workspace/action_outputs.jsonl
```

### 5.4 获取反馈动作

`GET_FEEDBACK` 为选中的对象获取新标签或新证据，并把结果写入：

```text
workspace/evidence.csv
feedback/queries.jsonl
```

之后的新训练可以使用已经进入 `workspace/evidence.csv` 的反馈。

## 6. Worker 接入

EvoMaster、DataMaster、本地脚本、notebook 都只是执行器。它们不是状态来源。

每个 worker 必须对应一个 action node。

推荐 worker 输出：

```text
artifacts/metrics.json
artifacts/model_card.json
artifacts/submission.csv
workspace/predictions/<model_id>.csv
可复现脚本
```

训练出模型后，追加一行到：

```text
workspace/models.jsonl
```

最小字段：

```json
{
  "model_id": "...",
  "action_node": "act_000004",
  "type": "...",
  "artifacts": ["..."],
  "metrics_ref": "artifacts/metrics.json"
}
```

## 7. 运行完成检查

主 agent 汇报完成前必须检查：

```bash
python -m santa_core.cli list runs/<run_id>
```

并确认：

- 没有 `running` 节点；
- 关键 artifact 路径存在；
- 训练和评测是分开的动作；
- 读取隐藏反馈时 `feedback/` 有记录；
- 模型已写入 `workspace/models.jsonl`；
- 需要后续选择或分析时，预测已写入 `workspace/predictions/`。

## 8. 最小可行实验

一个合格的最小实验应包含：

```text
DEFINE_OBJECT
SEARCH_DATA
BUILD_FEATURES
TRAIN_MODEL
PREDICT_POOL 或 EVALUATE_MODEL
```

如果任务是主动选择对象获取反馈，还应包含：

```text
ACQUIRE_OBJECTS
GET_FEEDBACK
TRAIN_MODEL
EVALUATE_MODEL
```

评估标准不是单次分数，而是：

- 是否遵守数据边界；
- 是否能复现；
- 是否记录了动作、成本和结果；
- 新反馈是否能进入下一轮训练；
- 后续 agent 是否能只读 run directory 接着做。
