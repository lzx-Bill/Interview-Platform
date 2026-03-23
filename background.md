我有一个这样的流程,关于面试流程有一个面试者(user), 一个招聘部门, 一个面试部门首先面试者再招聘部门投递简历, 招聘部门存在一个agent,它首先会检查简历的内容,是否满足招聘条件, 如果不满足, 则通知面试者面试失败, 如果满足条件,则将见里发送到面试部门,并且通知面试者准备面试面试部门存在3个agent, 一个是技术agent,一个是业务agent,一个是hr agent,他们首先同时去查看招聘部门发过来的简历,然后分析,根据各自的领域知识,怎对简历,想好接下来要对面试提出的问题,然后就是面试者按照顺序,和面试官一个一个review, 例如首先和技术 agent进行沟通,技术agent提出它的问题,然后面试者回复,接着技术agent review 面试者的回答,然后继续提问,直达将自己准备好的问题全部问完,然后交给下一个agent,,当所有agent都提问完之后,来到面试者的QA环节,面试者可以自由提问,然后系统需要决定,这个问题要不要回答,交给哪个agent来回答,QA环节结束之后,进入到面试官agent 讨论环节,它们在一个group中(这时候会拉入一个manager agent)发表在自己的想法,总结刚刚的面试内容并给出自己的评分,最后由manager agent总结收尾,并决定是否聘用, 结果给到招聘部门.由招聘部门将结果给到面试者,整个流程到此结束

**先给一个必要提醒：**你这个场景属于**招聘/面试流程**。从系统设计角度可以做，但我强烈建议把 **“筛选结果、评分、是否录用”** 都设计成 **人类审批（human-in-the-loop）** 的决策辅助，而不是纯自动裁决；尤其首轮筛简历和最终录用，建议由招聘部门/面试官人工确认后再对外发结果。MAF 的 workflows 本身就支持 **human-in-the-loop**、外部请求/响应和 checkpointing，这和这种高风险流程是契合的。

***

# 结论先行

你描述的这条流程，**非常适合用 MAF 做成“分阶段、多模式编排”的平台化工作流**，而不是简单地让多个 agent 自己乱聊。  
从 MAF 官方能力来看，你可以组合使用：

*   **Sequential**：固定顺序的阶段流转（投递 → 筛选 → 面试1 → 面试2 → 面试3 → QA → 讨论 → 结果回传）。
*   **Concurrent**：技术 / 业务 / HR 三个 agent 同时读取简历并准备问题。
*   **Handoff**：当一个 agent 面试结束后，把控制权正式交给下一个 agent；或者 QA 阶段由路由 agent 决定转交给哪个专业 agent 回答。官方明确说 handoff 是 **控制权转移**，接手 agent 获得任务所有权。
*   **Group Chat / Magentic**：三位面试官 agent + manager agent 在一个讨论组里总结、讨论、收敛结论。Group Chat 是共享会话、中心协调；Magentic 是 manager agent 动态协调多个 specialist。
*   **A2A（可选）**：只有当“招聘部门”和“面试部门”是两个独立系统/服务时，再考虑跨服务 Agent-to-Agent 协议。A2A 更适合跨团队、跨框架、长任务和标准化互通。 [\[AI Adoptio...Recording \| Video\]](https://oworkspace-my.sharepoint.com/personal/like5_oocl_com/_layouts/15/viewer.aspx?sourcedoc={28baf9af-7b7f-42b5-870a-fb6f7b157b1d})

**一句话归纳：**

> 你的流程不是“单一通信方式”能搞定的，而是一个 **Sequential 主链路 + Concurrent 准备阶段 + Handoff 轮转 + Group Chat/Magentic 总结 +（按需）A2A 跨部门集成** 的组合式系统。

***

# 一、把你的业务流程拆成 6 个阶段

***

## Phase 1：候选人投递 → 招聘部门筛选

### 业务含义

*   候选人提交简历
*   招聘部门 agent 读取简历
*   判断是否基本满足招聘条件
*   不满足则回绝；满足则进入面试部门

### 最适合的 MAF 方式

**单 agent + tools** 或 **小型 sequential workflow**

### 为什么

这一阶段本质是**固定规则的筛选和通知**，不需要多个 specialist 讨论。  
MAF 官方建议：如果任务步骤比较明确，适合 workflow；如果单 agent 足够，不需要上多 agent 复杂度。Azure Architecture Center 也明确建议在多 agent 前先评估是否真的需要多 agent，因为多 agent 会增加协调开销、延迟和失败模式。

### 我对你的建议

*   **不要一开始就让多个面试 agent 介入筛简历**
*   这里用一个 `RecruitingScreeningAgent` 足够
*   输出一个结构化结果包：

```json
{
  "candidate_id": "...",
  "resume_packet": "...",
  "screening_result": "pass|fail",
  "screening_reason": "...",
  "job_match_summary": "...",
  "approval_required": true
}
```

### 通信方式

这一步主要不是 agent-to-agent 通信，而是：

*   用户 → screening agent
*   screening agent → workflow state / artifact
*   workflow → candidate notification / interview department routing

***

## Phase 2：简历通过后 → 面试部门 3 个 agent 并行准备

### 业务含义

*   技术 agent、业务 agent、HR agent 同时看简历
*   各自基于领域知识分析
*   各自生成问题清单 / 面试计划

### 最适合的 MAF 方式

**Concurrent orchestration**

### 为什么

这正是并行 fan-out 的典型场景：  
官方文档明确说 Concurrent 是 agents parallel execution。

### 建议的通信方式

这里**不建议** 3 个 agent 互相直接聊天。更好的做法是：

1.  编排器把同一份 `resume_packet` 广播给 3 个 agent
2.  3 个 agent 并行产出各自 artifacts
3.  编排器聚合结果

### 建议 artifacts

```json
{
  "tech_interview_plan": {...},
  "biz_interview_plan": {...},
  "hr_interview_plan": {...}
}
```

### 为什么不用 group chat？

因为这个阶段的目标不是“讨论”，而是**各自独立准备**。  
并行准备比先开讨论会更高效，也更可控。这个判断是我的设计建议；其底层依据是 MAF 已提供 concurrent 和 group chat 两种不同编排模式。

***

## Phase 3：正式面试（按顺序一轮一轮问）

### 业务含义

*   技术 agent 先问完整轮
*   再交给业务 agent
*   再交给 HR agent
*   每个 agent 在自己轮次中可以多轮提问、追问、评审回答

### 最适合的 MAF 方式

这里有两个可选方案，我给你明确推荐顺序：

### 方案 A（推荐）：**Sequential 主流程**

固定顺序：Tech → Biz → HR  
因为你的顺序是明确的，不需要动态路由。  
MAF 官方说 Sequential 是 pipeline，每个 agent 的输出按顺序传给下一个，而且完整历史可以传递。

#### 适用条件

*   轮次顺序固定
*   每个 agent 都要上场
*   不需要 agent 自己决定下一位是谁

### 方案 B（次选）：**Handoff**

如果你希望是“技术 agent 结束后自己决定把控制权交给业务 agent”，那就可以用 handoff。  
官方明确说 handoff 是 agent 按上下文把控制权交给下一个 agent，并且整段 conversation 被移交。

#### 适用条件

*   不是固定顺序，而是 agent 根据面试情况决定下一位
*   需要显式的“任务所有权转移”

### 我给你的结论

**你这个场景更适合：Sequential + 每轮内部保留自己的多轮对话状态。**  
因为顺序已经固定，用 handoff 并不会带来明显收益，反而让控制流更复杂。

### 这一阶段的通信设计

推荐把“公共上下文”和“本轮局部状态”分开：

#### 公共上下文（所有后续 agent 可见）

*   简历
*   招聘部门筛选结论
*   各 agent 的准备计划
*   前一轮面试摘要（不是全部原始历史也可以）

#### 本轮局部状态（当前 agent 独享）

*   当前剩余问题
*   当前轮追问记录
*   当前轮临时判断

***

## Phase 4：候选人 QA 环节（自由提问）

### 业务含义

*   候选人自由提问
*   系统判断是否回答
*   如果回答，决定交给哪个 agent 回答
*   某些问题可能不宜回答，或者需要统一答复口径

### 最适合的 MAF 方式

**Router Agent + Handoff**  
或者 **Manager Agent + Agent-as-Tools**

### 为什么

这个阶段最核心的问题是：

> “这个问题该不该答？该由谁答？”

这就不是固定顺序了，而是**动态路由**。  
官方 handoff 文档明确适用于 dynamic delegation：根据上下文把控制权交给具备相应专长的 agent。

### 我建议的具体设计

加一个 `QARouterAgent`：

*   判断问题类别（技术 / 业务 / HR / 不回答）
*   若决定回答，则 handoff 给相应 specialist
*   若问题敏感或不在回答范围，则返回统一答复模板

### 为什么不是 group chat？

因为 QA 目标是**快速选正确的人回答**，不是让一群 agent 先开会。  
所以这里更像 **triage + routing**。

***

## Phase 5：面试官内部讨论（3 位面试官 + manager）

### 业务含义

*   三位面试官 agent 发表看法
*   总结刚才面试内容
*   给出自己的评价/分项结论
*   manager agent 收敛总结，形成最终建议

### 最适合的 MAF 方式

这里有两个都合适：

### 方案 A：**Group Chat**

官方定义是：agents 在一个 shared conversation 里协作。  
GitHub orchestration 说明中也明确对比：

*   Group Chat：**centralized orchestration**
*   Handoff：**decentralized routing**。

### 方案 B：**Magentic**

如果你希望 manager agent 更主动、更智能地决定谁先发言、是否继续追问、是否要求补充总结，那就用 Magentic。官方说 Magentic 是 **manager agent dynamically coordinates specialized agents**。

### 我给你的建议

**讨论环节优先用 Magentic；如果你想更简单、规则更固定，就用 Group Chat。**

### 通信方式

*   这是典型的**共享上下文 + 中央协调**
*   三个 interviewer agent 在同一讨论上下文中发言
*   manager 收束为统一输出

### 讨论环节输出

这里我建议把最终结果做成结构化 artifacts，而不是只保留自然语言聊天记录：

```json
{
  "tech_summary": {...},
  "biz_summary": {...},
  "hr_summary": {...},
  "panel_summary": {...},
  "final_recommendation": "recommend|hold|reject",
  "human_approval_required": true
}
```

***

## Phase 6：结果回招聘部门 → 通知候选人

### 业务含义

*   manager 最终建议发回招聘部门
*   招聘部门确认后给候选人结果

### 最适合的 MAF 方式

**Sequential 尾段 + human approval**

### 为什么

这一步本质是流程收尾与外发通知，不需要多 agent 讨论。  
更重要的是：  
**结果发给候选人前必须有人工审批。**  
这部分我把它作为设计建议，而不是官方文档原话；但官方 workflows 确实支持 human-in-the-loop / request-response / checkpointing。

***

# 二、把整个流程映射成一张“通信模式图”

## 推荐映射

```text
Candidate
  -> RecruitingScreeningAgent
  -> (pass?) -> InterviewWorkflow

InterviewWorkflow:
  1. Concurrent Prep
     ├─ TechPrepAgent
     ├─ BizPrepAgent
     └─ HRPrepAgent

  2. Sequential Interview
     ├─ TechInterviewAgent
     ├─ BizInterviewAgent
     └─ HRInterviewAgent

  3. QA Routing
     └─ QARouterAgent
          ├─ handoff -> TechInterviewAgent
          ├─ handoff -> BizInterviewAgent
          ├─ handoff -> HRInterviewAgent
          └─ refuse/skip

  4. Panel Discussion
     ├─ TechAgent
     ├─ BizAgent
     ├─ HRAgent
     └─ ManagerAgent (Group Chat / Magentic)

  5. Final Result
     -> RecruitingDeptApproval
     -> Candidate Notification
```

***

# 三、如果“招聘部门”和“面试部门”真的是两个系统，怎么通信？

如果你只是做**同一个平台内部的多 agent 工作流**，我建议：

*   部门之间不要一开始就上 A2A
*   直接用同一个 MAF workflow + shared state/artifacts 就够了。官方 workflows 就是为这种图式流程和多 agent orchestration 设计的。

但如果你的组织架构是：

*   招聘部门系统 = 独立服务
*   面试部门系统 = 另一套独立服务
*   两边可能用不同框架 / 不同 runtime

那就可以考虑 **A2A**。  
官方说明 A2A 支持：

*   agent discovery via agent cards
*   message-based communication
*   long-running tasks
*   cross-platform interoperability。

内部会议转录也指出，A2A 更适合**跨团队、跨框架、多轮、长任务**；而简单无状态调用更适合 MCP。该结论来自会议转录，不是我臆测。 [\[AI Adoptio...Recording \| Video\]](https://oworkspace-my.sharepoint.com/personal/like5_oocl_com/_layouts/15/viewer.aspx?sourcedoc={28baf9af-7b7f-42b5-870a-fb6f7b157b1d})

### 所以你的决策可以这样定

*   **单平台内：Workflow + artifacts**
*   **跨部门独立系统：A2A**
*   **简单查询/工具访问：MCP / tools**

***

# 四、我对这个系统的最终设计建议

## 推荐的编排组合（直接给结论）

### 1. 招聘初筛

*   `RecruitingScreeningAgent`
*   模式：Single Agent / Small Sequential

### 2. 三位面试官准备问题

*   `TechPrepAgent + BizPrepAgent + HRPrepAgent`
*   模式：Concurrent

### 3. 正式轮面

*   `TechInterviewAgent -> BizInterviewAgent -> HRInterviewAgent`
*   模式：Sequential（优于 Handoff）

### 4. 候选人 QA

*   `QARouterAgent`
*   模式：Handoff / dynamic routing

### 5. 面试官内部讨论

*   `TechAgent + BizAgent + HRAgent + ManagerAgent`
*   模式：Magentic（优先）或 Group Chat

### 6. 发结果

*   `RecruitingResultAgent`
*   模式：Sequential + Human Approval

***

# 五、风险点（这部分很重要）

## 1) 不要把“评分”和“录用”设计成纯自动裁决

你原描述里有“各 agent 给评分，manager 决定是否聘用”。  
从系统工程上可以表示为“recommendation”，但**最终录用**建议必须人类审批。  
这不是官方文档逐字规定，而是我基于招聘场景给你的必要风险控制建议。

## 2) QA 阶段必须有“可不回答”的策略

因为候选人可能问：

*   敏感政策
*   内部机密
*   不适合由某位面试官回答的问题

所以 `QARouterAgent` 不应只做“由谁答”，还要做“是否答”。

## 3) 讨论阶段不要只保留自然语言聊天

必须落结构化 artifacts，否则后续招聘部门接收结果会不可控。  
MAF workflows 的强项就是把 agent、functions、executors 放在显式流程里做可控编排。

***

# 六、最简一句话判断

**你的流程最合适的 MAF 落法是：**

> **Concurrent（准备） + Sequential（轮面） + Handoff（QA 路由） + Magentic/Group Chat（面试官讨论） + Human Approval（最终结果）**。

如果你愿意，我下一条可以直接把这个流程整理成一份**MAF 视角的系统设计草图**：包括  
**agent 列表、阶段状态机、输入输出 artifacts、以及每个阶段该选哪种 orchestration pattern**。









下面给你一份 **MAF（Microsoft Agent Framework）视角的系统设计草图**。  
我会把它写成**可落地的架构初稿**，但会明确区分两类内容：

*   **基于官方/内部资料可验证的事实**：会附引用。
*   **针对你这个面试场景的设计建议**：我会明确标记为“建议”，不把建议伪装成官方结论。

***

# 面试流程多 Agent 系统设计草图（MAF 视角）

## 1. 设计目标

### 1.1 目标

构建一个基于 **MAF Workflows + 多 Agent 编排** 的面试流程系统，覆盖以下主链路：

1.  候选人投递简历
2.  招聘部门筛选
3.  面试部门多角色（技术 / 业务 / HR）并行准备
4.  候选人与各面试官 agent 按顺序面试
5.  候选人 QA 环节的动态路由回答
6.  面试官内部讨论与总结
7.  招聘部门接收结论并通知候选人

MAF 官方将能力分成 **Agents** 与 **Workflows**：

*   Agent 适合开放式、会话式、自主工具调用；
*   Workflow 适合**显式定义执行路径**、组合多个 agent / function / human interaction 的多步骤过程。你的面试流程明显更适合后者。

### 1.2 设计原则

**建议**采用以下原则：

*   **Workflow First**：用 workflow 定义主流程，不要让 agent 自由漫游。
*   **Artifacts First**：每阶段输出结构化产物，而不是只保留聊天记录。
*   **Human Approval Required**：涉及筛选结果、最终录用建议、对外通知的步骤，建议强制人工审批。
*   **Pattern by Stage**：不同阶段使用不同 orchestration pattern，而不是一把梭。

***

## 2. MAF 能力映射到你的业务流程

MAF 官方内建了多种多 Agent orchestration pattern：

*   **Sequential**：按顺序执行
*   **Concurrent**：并行执行
*   **Handoff**：agent 之间基于上下文转交控制权
*   **Group Chat**：多个 agent 在共享会话中协作
*   **Magentic**：由 manager agent 动态协调多个 specialist agent

### 对你的流程的推荐映射（设计建议）

| 业务阶段          | 推荐模式                           | 原因                   |
| ------------- | ------------------------------ | -------------------- |
| 简历初筛          | 单 Agent / 小型 Sequential        | 规则明确，不需要一开始就多 agent  |
| 技术/业务/HR 准备问题 | Concurrent                     | 三个角色并行读取简历、独立准备问题    |
| 按顺序正式面试       | Sequential                     | 顺序固定：Tech → Biz → HR |
| 候选人 QA        | Handoff / Router               | 根据问题内容动态决定由谁回答       |
| 面试官内部讨论       | Magentic（优先）/ Group Chat       | manager 负责协调收敛       |
| 结果回传招聘部门      | Sequential + Human-in-the-loop | 需要流程收口与对外输出控制        |

并行准备阶段和顺序面试阶段的划分，与 MAF 官方对 concurrent / sequential 的定义是一致的。Sequential 模式下完整会话历史可以传递给后续 agent；Concurrent 模式支持并行处理后汇总。

***

## 3. 总体架构草图

```text
Candidate Portal / Recruiter Console
            |
            v
+------------------------------------------------------+
|                InterviewWorkflow (MAF)               |
|                                                      |
|  Phase 1: Resume Screening                           |
|    - RecruitingScreeningAgent                        |
|                                                      |
|  Phase 2: Parallel Interview Preparation             |
|    - TechPrepAgent                                   |
|    - BizPrepAgent                                    |
|    - HRPrepAgent                                     |
|                                                      |
|  Phase 3: Sequential Interview                       |
|    - TechInterviewAgent                              |
|    - BizInterviewAgent                               |
|    - HRInterviewAgent                                |
|                                                      |
|  Phase 4: Candidate QA Routing                       |
|    - QARouterAgent                                   |
|    - handoff -> Tech/Biz/HR Agent                    |
|                                                      |
|  Phase 5: Panel Discussion                           |
|    - TechPanelAgent                                  |
|    - BizPanelAgent                                   |
|    - HRPanelAgent                                    |
|    - ManagerAgent                                    |
|                                                      |
|  Phase 6: Finalization                               |
|    - RecruitingDecisionAgent                         |
|    - Human Approval Gate                             |
+------------------------------------------------------+
            |
            v
Recruiting Dept / Candidate Notification
```

MAF Workflows 的核心概念包括 **Executors、Edges、Events、Checkpointing、Multi-Agent Orchestration**。也就是说，这个流程的本质不是“让 agent 自己互相发网络消息”，而是**通过 workflow runtime 组织执行单元和消息流**。

***

## 4. Agent 列表与职责定义

***

### 4.1 RecruitingScreeningAgent

**职责：**

*   读取简历
*   按招聘条件进行初筛
*   输出通过 / 不通过建议与原因摘要
*   若通过，则生成 `candidate_packet`

**建议输出 artifacts：**

```json
{
  "candidate_id": "CAND-001",
  "screening_result": "pass|fail",
  "screening_reason": "...",
  "candidate_packet": {
    "resume_text": "...",
    "resume_structured": {...},
    "job_requirements_match": {...}
  }
}
```

**设计建议：**

*   这一阶段建议只做**规则筛选 + 摘要提炼**，不要做最终裁决。
*   如果系统需要跨系统将候选人资料发给面试部门，可在此阶段形成稳定的结构化 `candidate_packet`。

***

### 4.2 TechPrepAgent / BizPrepAgent / HRPrepAgent

**职责：**

*   并行读取同一个 `candidate_packet`
*   基于各自领域知识形成问题清单
*   输出面试计划与重点观察点

**为什么用 Concurrent：**  
Concurrent orchestration 适合多个 agents 并行执行。你的三个准备 agent 没有先后依赖，天然适合并行 fan-out。

**建议输出 artifacts：**

```json
{
  "tech_interview_plan": {
    "questions": [...],
    "focus_areas": [...],
    "signals_to_watch": [...]
  },
  "biz_interview_plan": {...},
  "hr_interview_plan": {...}
}
```

***

### 4.3 TechInterviewAgent / BizInterviewAgent / HRInterviewAgent

**职责：**

*   与候选人进行多轮问答
*   基于预先准备的问题与候选人回答动态追问
*   在本轮结束后产出一轮总结

**推荐模式：Sequential**
因为你的流程明确要求“按顺序一个一个 review”，所以**顺序固定**，更适合 Sequential pipeline，而不是先天上 handoff。官方 Sequential 文档明确说明完整历史会传给后续 agent。

**建议每轮输出 artifacts：**

```json
{
  "round": "tech",
  "qa_transcript": [...],
  "question_coverage": {
    "asked": [...],
    "unasked": [...]
  },
  "round_summary": "...",
  "round_findings": [...]
}
```

**设计建议：**

*   每个 interview agent 应有**本轮局部状态**（剩余问题、追问记录）。
*   但后续 agent 至少能读取前一轮的**结构化摘要**，不一定非要读取全部原始对话。

***

### 4.4 QARouterAgent

**职责：**

*   接收候选人自由提问
*   判断问题类别（技术 / 业务 / HR / 不回答）
*   决定是否回答、由谁回答

**推荐模式：Handoff**
官方 handoff 文档明确说明：

*   agent 可以根据上下文把控制权交给另一个 agent；
*   handoff 适合 dynamic delegation；
*   receiving agent 接收完整上下文并获得任务所有权。

**建议输出 artifacts：**

```json
{
  "candidate_question": "...",
  "qa_route": "tech|biz|hr|decline",
  "reason": "...",
  "answer": "..."
}
```

**设计建议：**

*   这里应内置“**不回答**”路径。
*   比如涉及保密、敏感政策、超出面试官职责的问题，应返回统一答复。

***

### 4.5 TechPanelAgent / BizPanelAgent / HRPanelAgent / ManagerAgent

**职责：**

*   总结本轮面试观察
*   各自给出分项评价和建议
*   manager agent 负责归纳、冲突消解、形成最终推荐

**推荐模式：Magentic（优先）或 Group Chat**

*   Group Chat：多个 agent 在共享 conversation 中协作。
*   Magentic：由 manager agent 动态协调多个 specialized agents。

**建议输出 artifacts：**

```json
{
  "tech_panel_summary": {...},
  "biz_panel_summary": {...},
  "hr_panel_summary": {...},
  "manager_summary": {
    "overall_recommendation": "recommend|hold|reject",
    "key_risks": [...],
    "key_strengths": [...],
    "follow_up_actions": [...]
  }
}
```

**设计建议：**

*   这里的 `overall_recommendation` 应理解为**系统建议**，不是自动决定。
*   manager agent 的职责是**收敛共识**，而不是替代真实招聘决策人。

***

### 4.6 RecruitingDecisionAgent

**职责：**

*   接收 manager summary
*   生成对招聘部门的结果包
*   触发人工审批
*   对候选人输出最终通知文本

**建议输出 artifacts：**

```json
{
  "decision_packet": {
    "system_recommendation": "recommend|hold|reject",
    "human_approval_status": "pending|approved|rejected",
    "candidate_notice_template": "..."
  }
}
```

***

## 5. 状态机设计草图

建议使用一个显式状态机，而不是只靠聊天历史隐式推进。  
MAF workflows 本身支持 checkpointing、request/response、human interaction，这使得显式状态机设计很自然。

### 建议状态定义

```text
submitted
 -> screening_in_progress
 -> screening_passed / screening_failed
 -> prep_in_progress
 -> prep_completed
 -> interview_tech
 -> interview_biz
 -> interview_hr
 -> candidate_qa
 -> panel_discussion
 -> awaiting_human_approval
 -> finalized
 -> notified

any_state -> failed
any_state -> aborted
```

### 说明

*   `screening_failed` 后可直接进入通知流程
*   `awaiting_human_approval` 是关键闸门
*   `failed` / `aborted` 应可恢复或重试

***

## 6. 通信方式设计（MAF 视角）

这是你前面一直在问的重点，我这里把“通信”落成系统设计。

***

### 6.1 编排层通信（主流）

**绝大多数 agent 协作应通过 Workflow runtime 完成**：

*   Executions 由 workflow 驱动
*   Edges 定义流向
*   Events 提供观测
*   结构化 artifacts 作为显式交换载体

**这意味着：**

*   准备阶段：不是 3 个 agent 互相聊天，而是 workflow 广播同一个输入，再汇总输出
*   面试阶段：不是 agent 直接点对点发消息，而是 workflow 顺序调用并传递上下文
*   讨论阶段：通过共享 conversation 或 manager orchestration 协调

***

### 6.2 Handoff 通信（局部使用）

QA 阶段适合使用 handoff：

*   RouterAgent 决定转给谁
*   接手 agent 获得控制权
*   保留会话历史与上下文

**建议：**

*   handoff 仅用于**动态路由**环节，不要泛滥使用。
*   固定顺序流程仍优先用 sequential。

***

### 6.3 Workflow-as-Agent（可选扩展）

MAF 还支持把一个 workflow 包装成一个 agent，用统一 Agent API 对外暴露。这样可以把整条面试流程封装成：

```text
InterviewWorkflowAgent
```

然后由更大的招聘平台统一调用。官方文档明确列出了 workflow-as-agent 的统一接口、组合性、session management 与 streaming support。

**适用场景（建议）：**

*   当你要把“完整面试流程”封装成一个可复用能力时
*   当更上层还有“校招平台 agent / HC 管理 agent / offer agent”等系统要调用它时

***

### 6.4 A2A（仅当跨系统）

如果招聘部门和面试部门是两个真正独立的系统 / 团队 / runtime，可考虑 A2A：

*   A2A 支持 agent discovery、messages、tasks、cross-platform interoperability。
*   内部会议转录也明确指出，A2A 更适合跨团队、跨框架、多轮、长任务；MCP 更适合简单无状态调用。该点来自会议转录，不是推测。 [\[AI Adoptio...Recording \| Video\]](https://oworkspace-my.sharepoint.com/personal/like5_oocl_com/_layouts/15/viewer.aspx?sourcedoc={28baf9af-7b7f-42b5-870a-fb6f7b157b1d})

**建议：**

*   **单平台 MVP 不要优先上 A2A**
*   先做同一个 MAF workflow 内的协作
*   只有真的存在跨服务边界时再引入 A2A

***

## 7. 数据与 artifacts 设计

建议每阶段都产生机器可读 artifacts，而不是依赖自然语言上下文“猜”。

### 顶层 Case 数据

```json
{
  "case_id": "INT-20260320-001",
  "candidate_id": "CAND-001",
  "position_id": "POS-001",
  "status": "prep_completed",
  "current_phase": "interview_tech"
}
```

### 核心 artifacts 列表

```text
resume_packet.json
screening_result.json
tech_interview_plan.json
biz_interview_plan.json
hr_interview_plan.json
tech_round_summary.json
biz_round_summary.json
hr_round_summary.json
candidate_qa_log.json
panel_discussion_summary.json
decision_packet.json
candidate_notification.md
```

### 为什么这样设计

**建议理由：**

*   好做 checkpoint / resume
*   好做审计
*   好做人工审批
*   好做跨阶段最小上下文传递

而 MAF workflow 官方强调的 checkpointing / external integration / human interaction，正适合这种阶段产物化的设计。

***

## 8. 风险控制与治理建议

这里是**设计建议**，不是官方文档逐字结论，但我认为是这个场景必须保留的控制点。

### 8.1 不要让系统自动做最终录用决定

建议把 manager 输出设计成：

*   `system_recommendation`
*   `confidence`
*   `reasons`

而不是直接“录用/不录用”生效。  
最终结果必须经过招聘部门人工确认。

### 8.2 QA 阶段必须支持“拒答”

候选人会问很多超出技术/HR职责范围的问题。  
因此 RouterAgent 必须有：

*   `route_to_agent`
*   `decline_to_answer`
    两种路径。

### 8.3 讨论环节必须产出结构化摘要

否则招聘部门无法稳定消费结果。  
不要只保留一段 group chat transcript。

### 8.4 建议保留可追踪审计信息

例如：

```json
{
  "who_generated": "TechPanelAgent",
  "when": "...",
  "source_artifacts": [...],
  "approval_required": true
}
```

***

## 9. 一页式最终结论

### 推荐的 MAF 架构组合

```text
Resume Screening        -> Single Agent / Small Sequential
Parallel Preparation    -> Concurrent
Ordered Interview       -> Sequential
Candidate QA            -> Handoff (via QARouterAgent)
Panel Discussion        -> Magentic / Group Chat
Final Result            -> Sequential + Human Approval
Cross-System Boundary   -> A2A (only if needed)
```

### 推荐的核心 Agent 清单

*   RecruitingScreeningAgent
*   TechPrepAgent / BizPrepAgent / HRPrepAgent
*   TechInterviewAgent / BizInterviewAgent / HRInterviewAgent
*   QARouterAgent
*   TechPanelAgent / BizPanelAgent / HRPanelAgent
*   ManagerAgent
*   RecruitingDecisionAgent

### 推荐的关键控制点

*   Human approval before final external notification
*   Structured artifacts per phase
*   Explicit workflow state machine
*   Handoff only where dynamic routing is truly needed

***

如果你愿意，我下一条可以直接继续输出 **“这个系统的状态机 + artifacts schema + 每个 agent 的输入输出契约（JSON 草案）”**，这样就已经接近可实施设计文档了。
