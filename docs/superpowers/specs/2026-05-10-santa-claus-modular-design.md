当前阶段：MVP-0 已验证 Agent 调度多个 EvoMaster worker 做模型实验；下一阶段要验证真正的 AI4Science 闭环。
1. Santa Claus是什么
Santa Claus 是一个面向 AI4Science 的 模型训练系统。
简单来说：给定一个科学目标，系统能够自己组织候选对象、数据、模型和验证反馈，持续训练更好的性质预测模型，并用这个模型去筛选下一批更值得验证的科学对象。
这里的“科学对象”可以是分子、材料、蛋白序列、BGC等。
提出候选对象
  -> 用 ML model 快速预测性质
  -> 根据预测结果和不确定性排序
  -> 选择一批对象去做更可信的验证
  -> 把验证结果加入真实数据池
  -> 训练或替换更好的 ML model
  -> 用更好的模型继续筛选下一批对象
这个闭环是 Santa Claus 的核心。EvoMaster、DataMaster、ML-Master 都可以成为这个闭环中的执行器或子系统，但它们不是 Santa Claus 的全部。

2. 为什么已有系统还不够
现在已有的系统大致解决了几个局部问题。
ML-Master 解决的是：
给定一个 ML 任务，如何自动写出更好的训练代码？
它搜索的是 solution code。
DataMaster 解决的是：
给定一个 ML 任务，如何自动搜索、清洗、组合更有用的数据？
它搜索的是 data state。
EvoMaster 提供的是：
一个能启动不同 agent、工具和执行环境的通用实验框架。
这些都很重要，但我们的任务的问题是：
科学目标本身通常不是一个规整的 Kaggle 任务。
对象空间巨大，模型选择开放，数据来源复杂，真实反馈昂贵。至于数据规整的放在huggingface上任君下载，想都不要想
系统需要同时决定：看哪些对象、用哪些数据、训什么模型、问哪个 oracle、下一轮怎么探索。
这里的Oracle可以理解为：比当前 ML model 更昂贵可信的反馈来源。
ML model 是便宜的预测器，负责快速估计性质；Oracle 是更可信的评价者，负责告诉系统某个候选对象到底怎么样。
Oracle 不一定是湿实验。不同阶段可以有不同 oracle：
工程阶段：held-out labels、本地 benchmark grader
分子任务：已有实验性质标签
材料任务：DFT、Matbench label、实验测量
蛋白/BGC 任务：已知功能注释、数据库标签、高置信规则、专家判断
成熟阶段：真实湿实验、机器人实验室、人类专家
所以 oracle 是一种角色，不是一种固定工具。
例如“发现新型 BGC”并不能简单理解成“训练一个分类模型”。它可能需要：
从 genome/BGC 数据库构造 candidate pool；
用 antiSMASH/MIBiG 信息做初始特征；
用 ESM2 表示 ORF 蛋白序列；
用 Evo2 表示 DNA 序列；
训练多个 activity/novelty surrogate model；
根据 novelty、uncertainty、cost 选择下一批候选；
再通过数据库标签、专家判断或实验结果获得反馈。

因此 Santa Claus 的核心不是“自动训练模型”，而是“围绕科学对象组织一个能持续改进的模型-验证-再选择闭环”。

3.  Santa Claus 的核心抽象
从第一性原理看，Santa Claus 只需要抓住三个核心抽象。
3.1 Scientific State：系统知道什么
系统首先要维护一个不断演化的科学状态。它是系统决策的依据。
这个状态里有三类核心信息：
Candidate Objects：有哪些候选科学对象，它们来自哪里，是否合法，是否新颖；
Evidence / GT：哪些对象已经被更可信来源验证过，结果是什么，成本是多少；
Models：当前有哪些性质预测模型，它们用什么数据训练，表现如何，适合什么对象。
这三类信息应该被放在同一个“科学状态”里理解，而不是拆成互不相干的小模块。因为在科学闭环里，对象、证据和模型是互相定义的：
没有对象，就没有要预测的目标；
没有 GT，就无法训练或校正模型；
没有模型，就无法在巨大对象空间中做低成本筛选。
3.2 Surrogate Model：系统如何低成本判断
ML model 在 Santa Claus 中是一个可替换的 surrogate evaluator。
它的作用是：
输入一批科学对象；
输出这些对象的性质预测。
底层可以是任何机器学习模型或者大模型+小模型。
新的模型训练出来后，如果它能更好地预测目标性质，能帮助 ranking 做出更好的下一步选择，就成为当前 champion model；其他模型成为 challenger 或历史模型。

3.3 Closed-loop Policy：系统下一步做什么
Santa Claus 最重要的智能体现在下一步决策上：
下一批候选对象从哪里来？
下一轮应该训练什么模型？
应该用现有模型筛选，还是先补数据？
应该查询哪些对象的真实反馈？
oracle budget 应该花在 exploitation 还是 exploration 上？
这可以被看成一个 policy。这个 policy 不只是一个固定 ranking 函数，而是主 Agent、ranking 策略、worker 实验结果和历史反馈共同形成的决策过程。
因此 Santa Claus 的核心是这三个东西构成的闭环：
Scientific State
      ↓
Surrogate Model predicts properties
      ↓
Closed-loop Policy selects next actions
      ↓
Oracle returns new evidence
      ↓
Scientific State is updated
      ↓
Surrogate Model is retrained or replaced
4. 宏观架构
基于上面的三个抽象，Santa Claus 可以设计成四层架构。
Layer 1: Domain Contract
Layer 2: Scientific State
Layer 3: Closed-loop Learning Engine
Layer 4: Agentic Execution Fabric
4.1 Layer 1: Domain Contract
Domain Contract 是每个科学任务接入系统时必须说明的“任务契约”。
它回答的是：
我们研究什么对象？
想优化什么性质？
有哪些约束？
候选对象从哪里来？
什么反馈可以被视作 oracle？
成功标准是什么？
预算是多少？
例如：BGC 任务的 contract 可能是：
Object: gene cluster / ORF sequence set
Property: novelty / target activity / class membership
Oracle: MIBiG annotation、known label、专家判断、后续实验
Goal: limited query budget 下发现高价值 BGC candidates
Domain Contract 的价值在于：它把“科学问题如何进入系统”标准化。

4.2 Layer 2:Scientific State
Scientific State 是系统的共享世界状态。所有 worker 和主 Agent 都围绕它读写。
它包括：
Object state：候选对象、来源、合法性、新颖性、选择历史；
Evidence state：oracle 返回的 GT、置信度、成本、时间；
Model state：模型 recipe、训练数据版本、性能、artifact、适用范围；
Run state：每轮决策、实验结果、失败原因。
DataMaster 的 Data Pool、ML-Master 的 solution tree、EvoMaster 的 trajectory，都可以被统一理解为 Scientific State 的不同视角。
这一层的设计目标不是做复杂数据库，而是保证所有决策都有上下文、有出处、可复现。

4.3 Layer 3: Closed-loop Learning Engine
这一层是 Santa Claus 的算法核心。
它每一轮做五件事：
1. Expand：扩展或更新候选对象和数据；
2. Train：训练或改进 surrogate models；
3. Estimate：用当前模型预测 candidate properties 和 uncertainty；
4. Select：根据目标、约束、uncertainty、cost 选择下一批对象；
5. Verify：调用 oracle 获取更可信反馈，并更新 Scientific State。
4.4 Layer 4:Agentic Execution Fabric
这一层负责把上面的闭环真正执行起来。
它由一个主 Agent 和多个专项 worker 组成：
Main Agent：理解任务、决定下一步、分配 worker、比较结果、向人汇报；
Model workers：调用 EvoMaster / ML-Master 训练不同模型；
Data workers：调用 DataMaster-style 方法搜索和清洗数据；
Domain workers：生成对象、做合法性检查、构造特征或 embedding；
Evaluation workers：运行 oracle、评估结果、整理报告。
例如，在 BGC 任务中，主 Agent 可能第一轮先让 worker 做 handcrafted BGC features；第二轮发现效果不够，再启动 ESM2 embedding worker；第三轮再尝试 Evo2 DNA embedding。系统顶层不需要预先绑定某个模型。

5.  以BGC discovery 为例介绍这套架构
以 BGC discovery 为例，Santa Claus 大致的顶层设计是：
BGC 是 object；
novelty/activity/class 是 property；
Evo2、ESM2、handcrafted features、graph model 都是 surrogate model candidates；
MIBiG annotation、known activity、专家判断或湿实验是 oracle；
ranking 决定哪些 BGC 值得进一步验证。
这样系统就具备开放性：
如果 handcrafted features 已经足够，系统可以先用简单模型；
如果 protein-level signal 更重要，系统可以引入 ESM2；
如果 long DNA context 更重要，系统可以引入 Evo2；
如果 gene order/domain relation 更重要，系统可以尝试图模型；
如果多个模型互补，系统可以训练 ensemble。
模型越强，只是替换了 surrogate model；候选池、oracle、ranking、Scientific State 不需要推倒重来。
这就是 Santa Claus 和普通“训练一个 BGC 模型”的区别。
6.  下一阶段应该验证什么
现在 detecting-insults MVP-0 已经说明：主 Agent 可以调度多个 EvoMaster worker 做模型实验、比较结果并启动第二波。
但它还没有证明 Santa Claus 的核心命题，因为它没有真正的 scientific object pool，也没有多轮 oracle feedback。
所以下一阶段不应继续单纯 Kaggle 刷分，也不应马上冲完整 BGC 大任务。更合理的目标是：
找一个小型但真实的 science active-learning 任务，验证 object -> surrogate model -> ranking -> oracle -> retraining 的闭环。
推荐任务形态：
Object: molecule 或 material
Initial GT: 少量已知 label
Candidate Pool: 大量未查询对象
Oracle: hidden labels 模拟实验反馈
Models: RF/XGBoost/GNN/foundation embedding worker
Goal: 有限 oracle budget 下，比 random 更快找到高价值对象，并训练出更好的 property estimator

成功标准不是单一分数，而是四件事：

1. 同样 oracle budget 下，是否比 random selection 更快发现 top objects；
2. oracle 返回的新 GT 是否让模型持续变好；
3. EvoMaster worker 训练出的 challenger model 是否能替换 champion；
4. 主 Agent 是否能解释每轮为什么选这些对象、为什么换模型。

这个任务足够便宜、可复现，又比 Kaggle 更接近老师图。跑通之后，再进入 BGC-mini。

7. 分阶段路线图
Stage 0：Agentic model-experiment MVP
状态：已经初步完成。
目标：证明主 Agent 能并发调度 EvoMaster worker，完成模型实验、比较、总结和第二波探索。
Stage 1：Science closed-loop MVP
目标：证明 Santa Claus 的核心闭环。
最小内容：
Domain Contract
Scientific State
candidate object pool
held-out oracle
surrogate model replacement
ranking / acquisition
3-5 轮 feedback loop
Stage 2：Model Factory 扩展
目标：证明系统可以自动制造多种垂域模型。
加入：
foundation model embedding worker
GNN / sequence model worker
uncertainty model
ensemble
模型替换策略
Stage 3：DataMaster 融合
目标：证明外部数据搜索和数据状态优化能改善科学闭环。
加入：
外部数据检索
数据清洗与版本管理
数据质量评估
数据使用效果归因
Stage 4：BGC-mini / Protein / Materials case study
目标：证明系统能迁移到更复杂的真实 AI4Science 任务。
候选：
BGC-mini discovery
protein function/activity prediction
polymer property optimization
materials property active learning
Stage 5：Real oracle / human-in-the-loop
目标：接入真实科研反馈。
包括：
DFT / docking / simulation
专家审核
湿实验接口
异步实验队列
8. 我们近期真正需要做的事
近期不应该先做一堆复杂工程功能，而应该围绕 Stage 1 做最小闭环。
具体来说，只需要先回答一个问题：
Santa Claus 能不能在一个真实 science object pool 上，利用有限 oracle feedback，持续训练更好的模型，并比随机策略更快找到高价值对象？
如果这个问题能回答“是”，系统才真正从 ML-Master/DataMaster 的延伸，变成 AI4Science scientific discovery loop。
因此下一步建议：
1. 选一个小型 molecule/material active-learning 数据集；
2. 定义 Domain Contract：object、property、oracle、budget、metric；
3. 用当前 Codex + EvoMaster 机制训练多个 surrogate model；
4. 实现最小 ranking 和 held-out oracle；
5. 跑 3-5 轮闭环；
6. 再讨论是否进入 BGC-mini。
这条路线既不会把系统过早工程化，也不会过早陷入 BGC 的复杂性。
