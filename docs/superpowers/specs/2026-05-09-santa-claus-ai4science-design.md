# Santa Claus / ai4 调研与系统设计文档

日期：2026-05-09  
阶段：调研期设计文档 v0.1  
定位：面向 AI4Science 的 Agent-driven model factory / scientific discovery loop  
本地材料：`_NeurIPS_2026__DataMaster.pdf`  
本次代码调研临时目录：`/private/tmp/santa_research/`

## 1. 执行摘要

Santa Claus / ai4 不应被定义成单个 AI4Science 模型，也不只是一个 AutoML agent。它更适合被定义成一个“面向科学任务的自动化模型工厂”：给定科学目标、候选对象空间、数据来源、模型资源和实验/仿真反馈，系统能够自动生成候选对象，发现和整理数据，训练或改造垂域 ML/DL 模型，预测性质，排序候选，并把真实反馈写回长期记忆，形成持续迭代闭环。

本次调研的初步结论是：

1. 现有系统没有完整覆盖老师图里的 Santa Claus 闭环。
2. 课题组已有的 EvoMaster / ML-Master / DataMaster 是最合适的主干，不建议从零搭建。
3. 推荐以 EvoMaster 作为工程底座，以 ML-Master / EvoMaster `minimal_kaggle` 作为第一版实验执行和 Kaggle-style 评测框架，以 DataMaster 的 DataTree / Data Pool / Global Memory 作为核心搜索与记忆思想，再吸收 AlphaEvolve 的“生成-评估-演化”机制和 ML-Intern 的 Hugging Face 工具生态。
4. 第一阶段 MVP 可以从 Kaggle / MLE-Bench 风格任务开始，优先选科学属性预测任务，例如 MLE-Bench Lite 的 `nomad2018-predict-transparent-conductors`，再扩展到 Kaggle `NeurIPS Open Polymer Prediction 2025` 或 `BELKA` 这类更 AI4Science 的真实任务。
5. Santa Claus 的潜在研究点不在“再做一个 Kaggle agent”，而在把 object search、data engineering、model factory、oracle feedback 和 domain skill memory 统一到一个可迁移的科学闭环框架中。

## 2. 我们要回答的调研问题

### 2.1 总目标

调研目标是回答一个决策问题：

> 我们能否基于课题组已有 Agent/AutoML 系统，搭建一个 Santa Claus：面向 AI4Science 的自动化垂域模型制造与候选科学对象优化平台？如果能，应该复用哪些组件；如果不能，缺口在哪里，哪些缺口本身可以成为后续研究点？

### 2.2 具体问题

1. Santa Claus 的最小闭环到底优化什么？对象、数据、模型、实验策略，还是四者联合？
2. 哪个现有系统最适合作为主脚手架？EvoMaster、ML-Master、ML-Intern，还是自建？
3. DataMaster 的 tree + pool + memory 能否迁移到 AI4Science？迁移后节点、池和记忆分别是什么？
4. Kaggle / MLE-Bench 是否适合做 MVP？如果适合，哪些任务最像 AI4Science？
5. 系统做出来后，真正的课题创新点是什么？是架构、benchmark、domain memory、active learning、model factory，还是科学案例？

## 3. 老师流程图的系统化理解

老师图里的流程可以抽象为以下闭环：

```text
LLM / Agent
  -> candidate pool of objects
  -> ML model estimates properties
  -> ranking selects refined pool
  -> wet experiment / simulation / high-fidelity oracle produces GT
  -> GT pool trains better ML model
  -> improved ML model feeds the next iteration
  -> LLM receives skill / memory feedback and proposes better candidates
```

这不是普通的“LLM 生成答案”，而是一个科学发现闭环：

- LLM/Agent 负责提出候选对象和策略，不直接充当最终 oracle。
- ML/DL 模型负责快速预测性质，是低成本 surrogate evaluator。
- Ranking 模块负责多目标筛选、约束处理和 batch selection。
- 湿实验、仿真或高精度计算负责提供 expensive but trusted feedback。
- 真实反馈同时训练模型、更新 agent memory，并影响下一轮对象生成。

因此 Santa Claus 的核心对象至少有四类：

1. `Object`：分子、材料、蛋白、基因序列、实验方案、模型 recipe 等。
2. `Data`：原始数据、外部数据、清洗规则、特征工程、增强数据。
3. `Model`：CNN、Transformer、GNN、Diffusion、RF/XGBoost、foundation model adapter 等。
4. `Oracle`：Kaggle grader、validation split、仿真器、湿实验、人类专家或高精度计算。

## 4. 现有系统调研结论

### 4.1 课题组内部系统

#### EvoMaster

调研材料：`https://github.com/sjtu-sai-agents/EvoMaster`，本地 clone：`/private/tmp/santa_research/EvoMaster`。

EvoMaster 是最适合作为 Santa Claus 主工程底座的系统。它已经提供了：

- 三层架构：`Playground -> Exp -> Agent`。
- Agent 层：LLM、Session、ToolRegistry、SkillRegistry、ContextManager。
- 环境层：local / docker session。
- 工具层：builtin tools、MCP tools、custom tools。
- 多智能体编排：每个 agent 可有独立 LLM、prompt、tools、context。
- Playground 机制：适合把 Santa Claus 做成一个新 playground。
- `minimal_kaggle` 示例：已经有 Draft / Debug / Improve / Research / Knowledge Promotion / Metric agents。

代码观察：

- `evomaster/core/playground.py` 支持统一初始化 session、agents、tools、trajectory。
- `playground/minimal_kaggle/core/playground.py` 已经实现 Kaggle 自动化循环，包括初始代码、调试、研究新方向、改进、保存 best submission。
- `configs/minimal_kaggle/*.yaml` 已有多 agent 配置范式。
- `docs/architecture.md` 明确把 EvoMaster 定位为 scientific experiment agent framework。

对 Santa Claus 的意义：

- 推荐直接新增 `playground/santa_claus/`，而不是另起框架。
- Santa Claus 的 `ObjectGeneratorAgent`、`DataAgent`、`ModelAgent`、`RankerAgent`、`OracleAgent`、`MemoryAgent` 都可以继承 EvoMaster 的 agent/config/tool/session 机制。
- 如果需要并行探索候选对象或模型 recipe，EvoMaster 的 Playground 层可以承载调度。

局限：

- 当前 EvoMaster 更像通用 agent 框架，尚未原生支持 object pool、model registry、active learning oracle。
- `minimal_kaggle` 是线性 workflow，不是完整 tree search。
- 科学对象表示、合法性校验、仿真工具和模型注册需要另做。

#### ML-Master / ML-Master 2.0

调研材料：`https://github.com/sjtu-sai-agents/ML-Master`，论文 `arXiv:2506.16499`、`arXiv:2601.10402`，本地 clone：`/private/tmp/santa_research/ML-Master`。

ML-Master 是最接近“自动制造 ML 解法”的系统。它的重要机制包括：

- MCTS/UCT 式 solution tree。
- Node 记录 plan、code、execution result、metric、analysis、bug 状态。
- Draft / Debug / Improve 三类节点阶段。
- 每个节点执行代码并解析指标。
- `fetch_child_memory()`、`fetch_parent_memory()` 将已有尝试总结成 memory，提示下一轮生成不同方案。
- 支持并行 search；`main_mcts.py` 中用 `ThreadPoolExecutor` 并行扩展节点。
- 面向 MLE-Bench/Kaggle 的 `submission.csv` 评测循环。

代码观察：

- `search/node.py`：Node 是 solution tree 核心数据结构。
- `search/mcts_node.py`：实现 visits、total_reward、UCT、children memory。
- `agent/mcts_agent.py`：实现 draft、debug、improve、parse execution、selection、backpropagation。
- `main_mcts.py`：负责运行 search、interpreter、并行调度和保存 journal。

对 Santa Claus 的意义：

- ML-Master 的 MCTS tree 可升级为 `SantaTree`。
- 原来的 Node 里存 code/metric；Santa Claus 的节点应该存 object/data/model/oracle decision。
- 原来的 reward 是 Kaggle metric 改进；Santa Claus 的 reward 可以是多目标 property gain、validity、novelty、uncertainty、cost-adjusted improvement。
- ML-Master 已经有 Kaggle/MLE-Bench 经验，适合作为 MVP 的评测起点。

局限：

- 原生目标是 ML engineering，不是 AI4Science scientific object loop。
- 主要优化代码方案，不显式管理 candidate objects、data pools、model registry。
- 对外部数据发现和长期 reusable memory 的组织不如 DataMaster 系统化。

#### DataMaster

调研材料：根目录 `_NeurIPS_2026__DataMaster.pdf`。匿名仓库 URL 在当前环境无法解析/clone，因此本次主要基于论文 PDF 阅读。

DataMaster 是 Santa Claus 最重要的思想来源之一。它把“数据状态”作为优化对象，核心组件是：

- `DataTree`：树结构组织数据工程分支。
- `Red Node`：搜索和引入外部数据，扩展 Data Pool。
- `Black Node`：选择、清洗、转换、组合数据，生成可执行 DataLoader，并通过下游训练反馈评估。
- `Data Pool`：共享候选外部数据源，供不同分支复用。
- `Global Memory`：记录节点产物、失败尝试、成功经验、训练结果和可复用发现。
- UCB-like scheduling：在有限预算下平衡探索和利用。

论文结果显示 DataMaster 在 MLE-Bench Lite 和 PostTrainBench 上都优于基线；关键不是单纯“搜数据”，而是把外部数据发现、数据清洗、训练反馈和跨分支记忆合成闭环。

对 Santa Claus 的迁移建议：

```text
DataMaster                  Santa Claus
------------------------------------------------------------
DataTree                    SantaTree
Red data node               Object/Data exploration node
Black data node             Model/Data/Object exploitation node
Data Pool                   Object Pool + Data Pool
Global Memory               Scientific Memory + Skill Memory
Fixed algorithm             Model Factory / Model Recipe Pool
Downstream evaluation       Oracle / property evaluator / wet-lab feedback
```

DataMaster 的局限也提示 Santa Claus 的创新空间：

- DataMaster 主要优化数据，不主动生成科学对象。
- DataMaster 固定 learning algorithm，而 Santa Claus 需要同时制造/选择模型。
- DataMaster 的 oracle 是 downstream training metric；Santa Claus 需要兼容仿真、湿实验、主动学习和多目标 ranking。

### 4.2 外部系统

#### ML-Intern

调研材料：`https://github.com/huggingface/ml-intern`，本地 clone：`/private/tmp/santa_research/ml-intern`。

ML-Intern 是 Hugging Face 生态里的 ML coding agent。README 把它定位为能自主研究、编写和发布 ML 相关代码，并深度访问 HF docs、papers、datasets、cloud compute 的 agent。

代码观察：

- `agent/core/tools.py` 里有统一 `ToolRouter`，整合 built-in tools 和 MCP tools。
- 内置工具包括 HF datasets inspection、HF repo file/git、HF jobs、papers、web search、research、sandbox、GitHub examples。
- `agent/tools/dataset_tools.py` 使用 Hugging Face datasets-server 并行拉取 dataset validity、splits、schema、sample rows、parquet 信息。
- `agent/tools/sandbox_tool.py` 支持 HF Space sandbox、bash/read/write/edit 等执行环境。
- Session 可自动上传 trace 到 HF dataset，便于轨迹分析。

对 Santa Claus 的意义：

- 适合借鉴 HF 数据/模型/论文工具层。
- 如果 Santa Claus 要搜索 Hugging Face 上的 scientific datasets/models，ML-Intern 的工具设计很有价值。
- 可借鉴 private trace dataset 机制，记录每次 scientific run 的 trajectory。

局限：

- 它更像“ML 工程实习生”，不是闭环科学发现系统。
- 没有显式 object pool、实验 oracle、active learning tree。
- 与课题组已有 EvoMaster 生态相比，不适合作为主框架。

#### AlphaEvolve

调研材料：DeepMind AlphaEvolve blog 和 PDF，`https://deepmind.google/discover/blog/alphaevolve-a-gemini-powered-coding-agent-for-designing-advanced-algorithms/`。

AlphaEvolve 的核心是：LLM 生成程序修改，自动 evaluator 打分，程序数据库保留高分候选，并通过演化搜索不断改进算法。它的直接目标是算法发现和优化，不是 AI4Science model factory。

对 Santa Claus 的意义：

- AlphaEvolve 证明“LLM generator + automated evaluator + evolutionary database”能在科学/工程问题中产生非平凡改进。
- Santa Claus 可以把这种机制从“算法代码”推广到“科学对象、数据、模型 recipe、实验方案”。
- AlphaEvolve 特别适合指导 `ObjectEvolutionAgent` 和 `ModelRecipeEvolutionAgent` 的设计。

局限：

- 没有公开完整可复用工程代码。
- 依赖高质量、自动化、低噪声 evaluator；AI4Science 中 evaluator 往往昂贵且噪声大。
- 原任务多为代码/算法优化，科学对象合法性和实验约束需要另做。

#### AIDE / MLE-Bench / MLEvolve / RD-Agent

相关来源：

- AIDE: `https://github.com/WecoAI/aideml`
- MLE-Bench: `https://github.com/openai/mle-bench`
- MLEvolve: `https://github.com/InternScience/MLEvolve`
- RD-Agent: `https://github.com/microsoft/RD-Agent`

这些系统共同说明了 ML agent 的一个成熟方向：自动写代码、运行实验、根据 metric 改进，在 Kaggle/MLE-Bench 上竞争。它们对 Santa Claus 有三点启发：

1. Kaggle-style benchmark 是快速验证 agentic ML loop 的现实起点。
2. 单纯代码改进会很快变成“谁更会刷榜”；Santa Claus 必须加入科学对象、数据和实验反馈，才能区别于 AutoML agent。
3. MLE-Bench 的固定 grader、prepared splits 和 competition metadata 很适合作为 MVP 的稳定评测环境。

#### AI Scientist / AI Scientist-v2

相关来源：Sakana AI 的 AI Scientist 系列，尤其是 agentic tree search for scientific discovery 方向。

启发：

- 自动科学研究系统强调 hypothesis、experiment、paper/report 的闭环。
- Santa Claus 可以吸收“自动实验计划和报告”能力，但定位应更偏 model factory 和 AI4Science object/property optimization，而不是自动写论文。

#### Chemistry / self-driving lab agents

相关系统包括 ChemCrow、Coscientist、A-Lab 等。这些系统说明 LLM + 工具 + 实验平台已经能在化学/材料场景中执行部分闭环。

启发：

- Santa Claus 后期要兼容湿实验和机器人实验室，必须把 oracle abstraction 设计好。
- 前期不建议直接接湿实验，应该先以 Kaggle grader、simulation、held-out labels 做 cheap oracle。

## 5. 项目对比矩阵

| 系统 | 主目标 | 可复用程度 | 适合复用的部分 | 主要缺口 |
|---|---|---:|---|---|
| EvoMaster | 通用 agentic science framework | 高 | Playground/Exp/Agent 三层架构，multi-agent，tools，skills，session，docker/local | 缺 object/model/oracle 原生抽象 |
| ML-Master | 自动 ML engineering / MLE-Bench | 高 | MCTS solution tree，execution-feedback loop，Kaggle/MLE 经验 | 偏代码，不显式管理科学对象和数据池 |
| DataMaster | 自主数据工程 | 高 | DataTree，Data Pool，Global Memory，红/黑节点，UCB 调度 | 优化数据为主，不联合生成对象和模型 |
| ML-Intern | HF 生态 ML coding agent | 中 | HF dataset/model/paper/job/sandbox tools，trace 上传 | 不适合作为主闭环框架 |
| AlphaEvolve | LLM 演化算法发现 | 中 | generator-evaluator-database，演化搜索思想 | 代码不可直接复用；scientific oracle 更复杂 |
| AIDE/MLEvolve/RD-Agent | Kaggle/MLE 自动工程 | 中 | baseline comparison，MVP benchmark 设计 | 容易停留在刷 Kaggle 代码 |
| AI Scientist 系列 | 自动科学研究流程 | 中 | hypothesis/experiment/report tree | 与模型工厂定位不同 |
| Coscientist/ChemCrow/A-Lab | 化学/材料实验 agent | 低-中 | 工具接入、实验 oracle 抽象 | 湿实验接入成本高，早期不适合 |

结论：主线应是“EvoMaster + ML-Master + DataMaster”，外部系统作为工具和机制借鉴。

## 6. 推荐系统架构

### 6.1 总体架构

```text
Santa Claus Playground (EvoMaster)

Input:
  - scientific task spec
  - object representation and constraints
  - target properties / metrics
  - available datasets and search policy
  - model budget and oracle budget

Core loop:
  1. Object/Data Exploration
  2. Model/Data Exploitation
  3. Property Estimation
  4. Ranking / Batch Selection
  5. Oracle Evaluation
  6. Model Training / Updating
  7. Memory & Skill Promotion

Outputs:
  - ranked candidate objects
  - trained domain models
  - curated datasets
  - experiment recommendations
  - reproducible trajectories
  - reusable domain skills
```

### 6.2 核心组件

#### SantaTree

SantaTree 是系统的搜索骨架，综合 ML-Master 的 MCTS 和 DataMaster 的 DataTree。

建议节点类型：

| 节点类型 | 作用 | 输出 | 评估方式 |
|---|---|---|---|
| `ObjectExploreNode` | 生成新候选对象或搜索对象空间 | object candidates | validity、novelty、predicted property |
| `DataExploreNode` | 搜索外部数据源 | dataset manifests | relevance、license、schema compatibility |
| `ModelDraftNode` | 生成初始模型/训练 recipe | trainable model code/config | validation metric、runtime |
| `ModelImproveNode` | 改进模型或训练策略 | improved model artifact | metric gain、stability |
| `DataExploitNode` | 清洗、组合、增强数据 | executable dataloader/data state | downstream performance |
| `RankNode` | 多目标排序和 batch selection | refined object batch | acquisition score |
| `OracleNode` | 调用真实反馈 | labels/properties | cost、quality、noise |
| `SkillPromoteNode` | 把经验压缩成长期规则 | domain skill/memory | reuse value |

第一版不需要一次实现所有节点。MVP 可以只做：`DataExploreNode`、`ModelDraftNode`、`ModelImproveNode`、`RankNode`、`OracleNode`。

#### Pools

Santa Claus 至少需要四个 pool：

1. `ObjectPool`：候选对象及其表示、来源、合法性、embedding、预测性质、真实性质、uncertainty。
2. `DataPool`：外部数据、原始数据、清洗版本、schema、license、质量评估、可用 dataloader。
3. `ModelPool`：模型代码、checkpoint、训练 config、性能、适用 domain、失败原因。
4. `ExperimentPool`：仿真/湿实验/验证任务、预算、状态、结果、噪声估计。

这些 pool 是跨分支共享状态，等价于 DataMaster Data Pool 的泛化版本。

#### Global Scientific Memory

建议把 memory 分成三层：

1. `Trace Memory`：每个节点的输入、输出、工具调用、代码、日志、metric。
2. `Finding Memory`：从 trace 中抽取的可复用发现，例如“某类 fingerprint 对 polymer Tg 有帮助”。
3. `Skill Memory`：稳定、可迁移的 domain skill，例如“分子性质预测默认 baseline recipe”“外部数据许可检查流程”“材料 composition featurization 模板”。

这对应 ML-Master 的 node memory、DataMaster 的 Global Memory 和 EvoMaster 的 skill system。

#### Domain Adapter

Santa Claus 必须通过 adapter 支持不同 AI4Science 垂域，否则会变成硬编码 demo。

建议接口：

```python
class DomainAdapter:
    domain_name: str
    object_schema: dict
    target_properties: list[str]

    def parse_object(self, raw: str) -> ObjectRecord: ...
    def validate_object(self, obj: ObjectRecord) -> ValidationResult: ...
    def featurize(self, objects: list[ObjectRecord]) -> FeatureTable: ...
    def build_baseline_model(self, task_spec) -> ModelRecipe: ...
    def score_predictions(self, y_true, y_pred) -> dict: ...
    def acquisition_score(self, obj, predictions, uncertainty, constraints) -> float: ...
```

第一版可实现 `TabularKaggleAdapter` 和 `MoleculeOrMaterialAdapter`。

#### Oracle Abstraction

统一 oracle 接口非常重要：

```python
class Oracle:
    name: str
    cost_model: dict
    latency_model: dict

    def submit(self, batch: list[ObjectRecord] | ModelArtifact | DataState) -> OracleJob: ...
    def collect(self, job_id: str) -> OracleResult: ...
    def quality_report(self, result: OracleResult) -> dict: ...
```

MVP 的 oracle 可以是：

- local validation split；
- MLE-Bench grader；
- Kaggle public leaderboard/local prepared split；
- held-out labels from MoleculeNet/TDC/Matbench；
- cheap simulation stub。

后期再接 DFT、molecular docking、protein folding、湿实验或 Bohrium。

## 7. Kaggle / MVP 是否适合

结论：适合，但要谨慎选择任务和评测方式。

### 7.1 为什么 Kaggle 适合 MVP

1. 有清晰 task spec、数据、metric、submission 格式。
2. 可以快速验证 Agent 生成代码、训练模型、评估、改进的闭环。
3. MLE-Bench 已经把 Kaggle 任务整理成可本地评测的 benchmark，避免依赖 live leaderboard。
4. 课题组已有 ML-Master / EvoMaster minimal_kaggle 基础。
5. 一些 Kaggle 任务确实属于 AI4Science，例如材料性质、分子-蛋白相互作用、医学图像/信号、生物序列等。

### 7.2 Kaggle 的局限

1. 很多比赛不是 AI4Science，只是通用 ML 工程。
2. Live Kaggle 受账号、规则、外部数据许可、提交次数限制影响。
3. 公开 leaderboard 容易引入数据泄漏或过拟合问题。
4. Kaggle 任务通常优化预测模型，不一定需要生成新科学对象。
5. 如果只做 Kaggle，Santa Claus 会被看成 ML-Master 的延伸，而不是新的 AI4Science model factory。

因此 MVP 应采用“双层验证”：

- 第一层：Kaggle/MLE-Bench 跑通工程闭环。
- 第二层：AI4Science object/property task 跑通对象生成、预测、ranking、oracle feedback。

### 7.3 推荐 MVP 任务

| 优先级 | 任务 | 来源 | 优点 | 风险 | 建议用途 |
|---:|---|---|---|---|---|
| 1 | `nomad2018-predict-transparent-conductors` | MLE-Bench Lite / Kaggle | 材料科学，数据很小，适合快速跑通 | 任务较老，object generation 弱 | 第一个 smoke test |
| 2 | `NeurIPS Open Polymer Prediction 2025` | Kaggle | 聚合物多性质预测，AI4Science 味道强 | 数据/规则需确认，可能较大 | 第一版正式 science demo |
| 3 | BELKA / Predict New Medicines | Kaggle | 小分子-蛋白结合，真实药物发现 | 数据巨大，计算压力大 | 第二阶段大规模 demo |
| 4 | HMS Harmful Brain Activity | Kaggle / MLE-Bench | 医学信号，评测成熟 | 不涉及对象生成 | 测试复杂模型训练 |
| 5 | Matbench task | Matbench | 材料属性预测标准 benchmark | 不是 Kaggle submission | 科学 benchmark 补充 |
| 6 | MoleculeNet/TDC | OGB/TDC | 分子性质、ADMET、药物发现标准任务 | 需要自建评测包装 | object generation + active learning MVP |

我的建议路径：

```text
MVP-0: EvoMaster minimal_kaggle 跑通自带 detecting-insults demo，验证环境。
MVP-1: 接入 MLE-Bench Lite 的 NOMAD 任务，验证 science-like Kaggle 闭环。
MVP-2: 接入 Open Polymer 或 MoleculeNet/TDC，加入 object pool + data/model pool。
MVP-3: 加入 candidate generation + active learning oracle，真正接近老师图。
```

## 8. Santa Claus MVP 设计

### 8.1 MVP 目标

第一版 MVP 不追求直接接湿实验，而是验证完整闭环：

```text
Agent proposes model/data/object strategy
  -> train/evaluate model
  -> estimate property or leaderboard score
  -> rank/select next candidates or recipes
  -> local oracle returns ground truth / validation score
  -> memory records what worked
  -> next iteration improves
```

### 8.2 MVP 范围

包含：

- EvoMaster playground：`santa_claus`。
- 一个 science-like Kaggle adapter：先 NOMAD，再 Open Polymer。
- 一个 `SantaTree` 简化实现：支持 model/data recipe nodes。
- `DataPool` 和 `ModelPool` 的本地 JSON/SQLite 存储。
- `GlobalMemory` 的 node record + promoted findings。
- 本地 evaluator：validation split 或 MLE-Bench grader。
- 训练脚本产物和 best model 保存。

暂不包含：

- 真实湿实验。
- 大规模分布式训练。
- 完整分子生成模型。
- 多机器人实验室调度。
- 完整 UI。

### 8.3 MVP 数据流

```text
TaskSpec
  -> DomainAdapter loads data and metric
  -> DataAgent previews/searches/reuses external data
  -> ModelAgent drafts model recipe
  -> Executor trains and evaluates
  -> Evaluator writes score and diagnostics
  -> SantaTree scheduler chooses next node
  -> MemoryAgent promotes reusable findings
  -> final outputs: best model, best data state, ranked candidates, report
```

### 8.4 MVP 成功标准

工程成功：

- 能在一个 Kaggle/MLE-Bench style task 上自动完成 3-5 轮迭代。
- 每一轮都保存可复现的 code/config/data manifest/metric。
- 能从失败节点继续，而不是完全重来。
- 至少能比较不同数据/模型 recipe。

研究成功：

- 相比初始 baseline 有稳定提升。
- memory 对后续节点有可观察贡献。
- 能展示 DataMaster/ML-Master 机制如何泛化到 AI4Science。
- 能形成一张系统架构图和一组 case study。

## 9. 复用决策

### 9.1 推荐方案

推荐方案是：

> 以 EvoMaster 为主框架，新建 Santa Claus playground；复用 ML-Master 的 MCTS/metric/execution 经验，迁移 DataMaster 的 tree/pool/memory 抽象，借鉴 ML-Intern 的 HF 工具层和 AlphaEvolve 的演化式 generator-evaluator-database 思想。

### 9.2 为什么不是直接用 ML-Intern

ML-Intern 工具生态强，但主抽象是单 agent coding session。Santa Claus 需要长期 search tree、pool、oracle、model registry 和 domain adapter。把这些塞进 ML-Intern 成本较高，也不利于和课题组已有工作合流。

### 9.3 为什么不是直接用 ML-Master

ML-Master 对 MLE-Bench 很强，但它的核心对象是 solution code。Santa Claus 的核心对象更广：object、data、model、oracle feedback。可以借它的树搜索和执行反馈，但不应把系统限制成 code node。

### 9.4 为什么 EvoMaster 是主骨架

EvoMaster 更像框架而不是单任务系统。它已经支持 playground、multi-agent、tool、skill、session、MCP、docker/local。这些正是 Santa Claus 需要扩展的基础设施。

## 10. 建议的目录结构

```text
Santa_Claus/
  docs/
    superpowers/specs/2026-05-09-santa-claus-ai4science-design.md
    research/
      systems_matrix.md
      kaggle_mvp_tasks.md
  santa_claus/
    core/
      tree.py
      scheduler.py
      records.py
      memory.py
      pools.py
      registry.py
    adapters/
      base.py
      kaggle.py
      nomad.py
      polymer.py
      molecule.py
    agents/
      object_agent.py
      data_agent.py
      model_agent.py
      ranker_agent.py
      oracle_agent.py
      memory_agent.py
    oracles/
      base.py
      local_validation.py
      mlebench.py
      kaggle.py
    playground/
      santa_playground.py
    prompts/
      object_explore.txt
      data_explore.txt
      model_draft.txt
      model_improve.txt
      rank.txt
      memory_promote.txt
  configs/
    santa_claus/
      nomad_mvp.yaml
      polymer_mvp.yaml
```

如果直接放进 EvoMaster，可对应为：

```text
EvoMaster/playground/santa_claus/
EvoMaster/configs/santa_claus/
```

## 11. 关键研究创新点

### 11.1 从 AutoML 到 AI4Science Model Factory

ML-Master 优化 ML solution，DataMaster 优化 data state。Santa Claus 可以提出更一般的问题：

> 给定科学任务和反馈预算，agent 如何联合优化对象、数据、模型和实验策略，从而持续生产垂域模型和候选科学发现？

### 11.2 Generalized Scientific Search Tree

把 DataTree/MCTS 扩展为多类型科学节点：object、data、model、oracle、skill。每类节点有不同成本、反馈延迟和 reward 传播方式。

### 11.3 Domain Skill Memory

不仅记录节点结果，还把跨任务可复用知识提升为 domain skills。例如：材料性质预测的 featurization 经验、分子数据清洗经验、蛋白序列模型 baseline recipe。

### 11.4 Multi-oracle Active Learning

统一 cheap surrogate、validation split、仿真、高精度计算、湿实验、人类专家。研究不同 oracle 成本和噪声下的 batch selection。

### 11.5 SantaBench

构建专门评估 AI4Science model factory 的 benchmark。它不同于 MLE-Bench，只看 Kaggle 分数；也不同于单个 AI4Science benchmark，只看最终模型性能。SantaBench 应评估：

- 模型性能提升；
- 数据发现质量；
- 候选对象有效性；
- oracle budget efficiency；
- memory reuse；
- 跨任务迁移。

## 12. 风险与约束

### 12.1 数据泄漏和规则风险

Kaggle 外部数据使用规则复杂。DataAgent 必须记录 source、license、competition rule compatibility，避免把 forbidden data 加入训练。

### 12.2 过度 Kaggle 化

如果只优化 leaderboard，Santa Claus 会变成 ML-Master/DataMaster 的组合，而不是新的 AI4Science 系统。必须尽早加入 object pool 和 active learning oracle。

### 12.3 Oracle 成本和噪声

真实 AI4Science oracle 可能昂贵、慢、有噪声。调度器需要 cost-aware reward，而不是只看 metric。

### 12.4 安全与伦理

药物、病原体、化学合成等方向可能有双用途风险。第一阶段建议选择材料/聚合物/公开分子性质预测，避免敏感生成任务。

### 12.5 工程复杂度

一次实现完整系统风险很高。应分阶段：先 Kaggle/MLE-Bench，后 object generation，最后 wet-lab/simulation。

## 13. 下一步建议

### 13.1 立即可做

1. 把 EvoMaster 作为 git submodule 或直接在其框架内新建 `santa_claus` playground。
2. 跑通 `minimal_kaggle` 自带 demo，确认本地 LLM/API/session 环境。
3. 接入 MLE-Bench Lite 的 `nomad2018-predict-transparent-conductors`。
4. 设计 `TaskSpec`、`NodeRecord`、`DataPoolRecord`、`ModelPoolRecord`、`MemoryRecord` 的最小 schema。
5. 写一个不依赖 LLM 的 baseline loop，确保 evaluator 和 artifact 保存先可用。

### 13.2 接下来调研需要补充

1. DataMaster 代码：当前匿名 URL 无法访问，需要向组内拿内部仓库或确认路径。
2. ML-Master 2.0 最新实现是否已经迁移到 EvoMaster playground 中；如果是，应优先复用 EvoMaster 版本。
3. Open Polymer / BELKA 的数据规模、规则、外部数据许可、Kaggle API 下载可行性。
4. 组内是否已有材料/分子/蛋白垂域模型脚手架或 datasets。
5. 是否能使用 Bohrium 或其他科学计算平台作为未来 oracle。

## 14. 资料来源

本次调研阅读/检查了以下材料：

- DataMaster 本地 PDF：`_NeurIPS_2026__DataMaster.pdf`
- EvoMaster GitHub: https://github.com/sjtu-sai-agents/EvoMaster
- ML-Master GitHub: https://github.com/sjtu-sai-agents/ML-Master
- ML-Master paper: https://arxiv.org/abs/2506.16499
- ML-Master 2.0 paper: https://arxiv.org/abs/2601.10402
- EvoMaster paper: https://arxiv.org/abs/2604.17406
- ML-Intern GitHub: https://github.com/huggingface/ml-intern
- AlphaEvolve blog/PDF: https://deepmind.google/discover/blog/alphaevolve-a-gemini-powered-coding-agent-for-designing-advanced-algorithms/
- MLE-Bench GitHub: https://github.com/openai/mle-bench
- AIDE GitHub: https://github.com/WecoAI/aideml
- MLEvolve GitHub: https://github.com/InternScience/MLEvolve
- RD-Agent GitHub: https://github.com/microsoft/RD-Agent
- Kaggle NeurIPS Open Polymer Prediction 2025: https://www.kaggle.com/competitions/neurips-open-polymer-prediction-2025
- Therapeutics Data Commons: https://tdcommons.ai/overview/
- FAIR Chemistry / Open Catalyst ecosystem: https://fair-chem.github.io/
- Matbench: https://matbench.materialsproject.org/
- Open Graph Benchmark: https://ogb.stanford.edu/

