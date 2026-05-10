## 1. Santa Claus 是什么

Santa Claus 是一个**AI4(AI4Science) pipeline**；也就是，面向 AI4Science 模型训练的自演进闭环 agentic workflow。它的目标用一句话概括可以是：

> 给定一个科学模型的训练目标，Santa Claus 自动组织候选对象、数据、模型和验证反馈，在有限验证预算下持续训练更好的科学模型，并用这个模型筛选下一批更有价值的科学对象。

这里的“科学对象”可以是分子、材料、蛋白序列、BGC、聚合物、实验方案等。

图中的核心自演进闭环可以表达为：

```Plain
提出候选对象
  -> LLM （orchestrator） 调度 ML model （tool）提出候选对象
  -> 通过湿实验获得更可信的反馈源验证
  -> 把验证结果加入真实证据池
  -> 训练或替换更好的 ML model
  -> 更新 LLM 的 skill 库 / 经验库
  -> 用更好的模型继续筛选下一批对象
```

这个闭环是 Santa Claus 的核心。EvoMaster、DataMaster、ML-Master 都可以成为其中的执行器或子系统。

## 2. 为什么已有系统还不够

已有系统已经解决了若干局部问题，但还没有覆盖完整的科学发现闭环。

**ML-Master** 主要回答：给定一个明确的 ML 任务，如何自动写出更好的训练代码？

它搜索的核心对象是 `solution code`。

**DataMaster** 主要回答：给定一个 ML 任务，如何自动搜索、清洗、组合更有用的数据？

它搜索的核心对象是 `data state`。

**EvoMaster** 提供的是：一个能组织 agent、工具、环境和实验轨迹的通用执行框架。

这些能力都很重要，但 AI4Science 的问题通常更开放：

- 科学目标不一定是规整的 Kaggle 任务；
- 候选对象空间巨大；
- 数据来源复杂且不一定干净；
- 模型选择开放，可能需要传统 ML、深度模型、foundation model 或规则系统结合；
- 真实反馈昂贵、慢，并且可能有噪声；
- 系统需要决定下一步看哪些对象、训什么模型、补什么数据、问哪个反馈源。

因此 Santa Claus 并不是另一个ML-Master。它要解决的是如何围绕科学对象组织一个持续改进的 object-model-feedback 闭环。

## 3. 用 BGC Discovery 直观理解这个系统

以 BGC discovery 为例。我们希望从大量基因组中发现可能具有新颖功能或潜在活性的 biosynthetic gene clusters。

这个问题很难被简化成“训练一个分类模型”，因为它同时包含多个开放选择：

```Plain
Object：什么算一个候选 BGC？是 gene cluster、ORF set、DNA sequence，还是 domain graph？
Data：使用 MIBiG、antiSMASH、public genome annotation，还是文献和专家知识？
Model：使用 handcrafted BGC features、ESM2 protein embedding、Evo2 DNA embedding、graph model，还是 ensemble？
Feedback：用已知 annotation、专家判断、高置信规则，还是湿实验？
Policy：下一轮应该验证最可能活跃的 BGC，还是最不确定、最有新颖性的 BGC？
```

Santa Claus 对这个问题建立一个闭环系统：

```Plain
构建 BGC candidate pool；
训练一个初始 surrogate model，例如 handcrafted features + XGBoost；
预测所有候选 BGC 的 novelty/activity/class probability 和 uncertainty；
ranking/acquisition 策略选择一批最值得验证的 BGC；
oracle 返回更可信反馈，可以是 MIBiG annotation、known activity、专家判断或实验结果；
新反馈进入 Scientific Workspace；
系统重新训练模型，或者用 ESM2/Evo2/graph model 替换原来的 champion model；
下一轮用更好的模型和更新后的策略继续选择候选 BGC。
```

这样，Evo2、ESM2、规则特征、图模型都只是可替换的 surrogate model candidates。Santa Claus 系统真正维护的是 BGC 对象空间、证据、模型和下一步决策之间的闭环。

## 4. 系统总体结构

为了让系统容易理解，Santa Claus 可以被描述为：

```Plain
Mission Spec
  -> Scientific Workspace
  -> Discovery Controller
  -> Agent Workforce
  -> Oracle
  -> Scientific Workspace updated
```

这是一次科学发现循环中的五个角色：

**Mission Spec**：这次科学任务是什么。  
**Scientific Workspace**：系统当前知道什么。即**记住世界。**  
**Discovery Controller**：系统下一步怎么决策。即**预测世界**。  
**Agent Workforce**：谁来执行这些决策。即**改变下一步行动**。  
**Oracle**：谁来给出更可信反馈。

其中，`Mission Spec` 是输入；`Scientific Workspace` 是共享状态；`Discovery Controller` 是决策中心；`Agent Workforce` 是执行层；`Oracle` 是外部反馈源。

### 4.1 Mission Spec：定义这次科学任务

Mission Spec 是系统输入。它描述这次任务的目标和边界，进入系统后成为 Scientific Workspace 的任务上下文。

它回答：

```Plain
我们研究什么对象？
希望优化或预测什么性质？
有哪些约束？
候选对象从哪里来？
什么反馈可以被视为更可信？
预算是多少？
成功标准是什么？
```

例如，BGC discovery 的 Mission Spec 可以写成：

```Plain
Object: BGC / gene cluster / ORF sequence set
Property: novelty / activity / biosynthetic class membership
Candidate source: MIBiG, antiSMASH-annotated genomes, public genome databases
Oracle: held-out annotation, known activity, expert review, later wet-lab result
Budget: each round can verify only a small batch of candidates
Goal: under limited oracle budget, discover higher-value BGC candidates and improve the property estimator
```

### 4.2 Scientific Workspace：系统当前知道什么

Scientific Workspace 是 Santa Claus 的共享科学工作区。它记录系统到目前为止知道的一切，并为下一步决策提供上下文。

它初步包含四类状态。

第一类是对象状态：

```Plain
有哪些候选对象；
对象来自哪里；
对象是否合法；
对象是否新颖；
对象是否已经被选择过；
对象当前的预测性质和不确定性。
```

第二类是证据状态：

```Plain
哪些对象已经获得更可信反馈；
反馈来自哪个 oracle；
反馈的置信度、成本和时间；
这些反馈是否可以用于训练。
```

第三类是模型状态：

```Plain
当前有哪些 surrogate models；
哪个是 champion model；
哪些是 challenger models；
每个模型用了什么数据、特征和训练 recipe；
模型在 validation / oracle feedback 上表现如何；
模型 artifact 存在哪里。
```

第四类是运行状态：

```Plain
每一轮系统做了什么决定；
启动了哪些 worker；
哪些方向成功或失败；
哪些假设被支持或推翻。
```

Scientific Workspace 是系统“记住世界”的方式。没有它，系统每一轮都会像重新开始，无法积累对象、证据、模型和策略经验。

例如，在 BGC 任务中，Scientific Workspace 可能包含：

```Plain
Candidate BGCs: DNA sequence, ORF sequences, domains, gene order, source genome
Evidence: known MIBiG labels, activity annotation, expert review, experimental feedback
Models: handcrafted-feature model, ESM2 model, Evo2 model, graph model, ensemble
History: which BGCs were selected, which models worked, which oracle sources were noisy
```

### 4.3 Discovery Controller：系统下一步怎么决策

Discovery Controller 是 Santa Claus 的决策中心。它读取 Scientific Workspace，决定下一步应该做什么。

它不是单一 ranking 函数，而是一组闭环决策能力，整体上我们拆成三个子决策器

```Plain
是否扩展候选对象；
是否搜索或清洗新数据；
是否训练新的 surrogate model；
是否替换 champion model；
如何预测所有候选对象；
如何 ranking 并选择下一批对象；
应该把哪些对象交给 oracle；
下一轮应该更偏 exploration 还是 exploitation；
哪些经验应该改变后续行为。
```

#### Model Controller

决定训什么模型、是否替换 champion、如何比较 challenger。

例如在 BGC discovery 中：

```Plain
第一轮可以先训练 handcrafted BGC features + XGBoost；
如果效果不足，启动 ESM2 worker 提取 ORF protein embeddings；
如果 DNA long-context signal 重要，启动 Evo2 worker；
如果多个模型互补，训练 ensemble；
如果 challenger model 在 oracle feedback 上优于 champion，则替换 champion。
```

#### Ranking Controller

它决定如何 ranking、选择哪些对象交给 oracle。

BGC discovery 中，一个 ranking 策略可能综合：

```Plain
predicted activity：模型认为它可能有活性；
novelty：它和已知 BGC 差异较大；
uncertainty：模型不确定，验证后可能提升模型；
diversity：这一批候选不要全是同一类；
cost：验证这个 BGC 的实验或计算成本；
safety / feasibility：是否适合当前阶段验证。
```

#### Evolution Controller

决定哪些经验改变下一轮行为，比如 worker 偏好、数据源偏好、ranking 策略偏好。

例如：

```Plain
如果 ESM2 worker 多轮优于 handcrafted features，后续优先尝试 protein-level representation；
如果 Evo2 对某类任务有明显贡献，后续类似任务优先启动 DNA foundation model worker；
如果 greedy top-k 选出的 BGC 太同质，下一轮 ranking 增加 diversity；
如果某个 oracle 来源噪声大，后续降低它的权重；
如果某个数据源反复带来污染，后续避开它；
如果某个模型 recipe 多轮有效，沉淀为可复用 recipe 或 skill。
```

当然未来这个部分会包含策略层自进化、知识层自进化等。

### 4.4 Agent Workforce：谁来执行这些决策

Agent Workforce 是执行层。它负责把 Discovery Controller 的决策变成实际行动。

它可以包括：

```Plain
Main Agent：读写 Scientific Workspace，制定下一步计划，分配 worker，汇总结果；
Model workers：调用 EvoMaster / ML-Master 训练不同 surrogate models；
Data workers：调用 DataMaster-style 方法搜索、清洗和组合数据；
Domain workers：解析对象、生成候选、做合法性和新颖性检查、构造特征或 embedding；
Evaluation workers：运行验证、评估结果、整理报告。
```

Agent Workforce 的关键是可替换。我们可以把某些 worker 换成 DataMaster。只要它们读写同一个 Scientific Workspace，并接受 Discovery Controller 分配的目标，就能接入系统。

在 BGC discovery 中，Agent Workforce 可能这样工作：

```Plain
Domain worker 从 genome database 中解析 BGC candidates；
Data worker 整理 MIBiG / antiSMASH / annotation 数据；
Model worker 训练 handcrafted baseline；
另一个 Model worker 训练 ESM2 embedding classifier；
另一个 Model worker 尝试 Evo2 DNA representation；
Evaluation worker 对比它们在 held-out annotation / oracle feedback 上的表现；
Main Agent 决定是否替换 champion model，并启动下一轮 ranking。
```

### 4.5 Oracle：更可信的反馈来源

Oracle 是 Santa Claus 连接真实世界的反馈接口。它指的是比当前训出来的model 更可信的评价来源。

Oracle 不一定是湿实验。不同阶段可以是：

```Plain
工程阶段：held-out labels、本地 benchmark grader；
分子任务：已有实验性质标签；
材料任务：DFT、Matbench label、实验测量；
蛋白/BGC 任务：已知功能注释、数据库标签、高置信规则、专家判断；
成熟阶段：真实湿实验、机器人实验室、人类专家。
```

可以这样理解：

```Plain
Surrogate model 是便宜但可能不准的预测器；
Oracle 是昂贵但更可信的反馈源；
Discovery Controller 决定哪些对象值得花 oracle budget。
```

当系统成熟后，可以把 oracle 换成 DFT、docking、湿实验或专家反馈。

## 5. Roadmap

### Stage 0：Agentic model-experiment MVP

状态：在mle-bench-lite上跑通简单任务，已经初步完成。

目标：证明主 Agent 能并发调度 EvoMaster worker，完成模型实验、比较、总结和多轮模型训练及优化。

### Stage 1: Science closed-loop MVP

目标：证明 Santa Claus 的核心闭环。

最小内容：

```Plain
Mission Spec
Scientific Workspace
candidate object pool
held-out oracle
surrogate model replacement
ranking / acquisition
3-5 轮 feedback loop
```

### Stage 2：Model Factory 扩展

目标：证明系统可以自动制造多种垂域模型。

加入：

```Plain
foundation model embedding worker
GNN / sequence model worker
uncertainty model
ensemble
模型替换策略
```

### Stage 3：DataMaster 融合

目标：或许外部数据搜索和数据状态优化能改善科学闭环。

加入方式：以skill或者将EvoMaster替换为datamaster？

### Stage 4：BGC-mini / Protein / Materials case study

目标：证明系统能迁移到更复杂的真实 AI4Science 任务。

候选：

```Plain
BGC-mini discovery
protein function/activity prediction
polymer property optimization
materials property active learning
```

### Stage 5: Real oracle / human-in-the-loop

目标：接入真实科研反馈。

包括：

```Plain
DFT / docking / simulation
专家审核
湿实验接口
异步实验队列
```

