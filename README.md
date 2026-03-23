# AI 面试平台

基于 **AutoGen (MAF)** + **DeepSeek** + **FastAPI** + **React** 的多 Agent 面试流程平台。

## 架构概览

```
候选人 → 简历筛选 → 并行准备 → 顺序面试 → QA环节 → 面试官讨论 → 人工审批 → 通知
         (单Agent)   (Concurrent)  (Sequential)  (Handoff)  (GroupChat)  (Human)
```

### 核心 Agent

| Agent | 职责 | 编排模式 |
|---|---|---|
| RecruitingScreeningAgent | 简历初筛 | 单 Agent |
| TechPrepAgent / BizPrepAgent / HRPrepAgent | 并行准备面试问题 | Concurrent |
| TechInterviewAgent / BizInterviewAgent / HRInterviewAgent | 按顺序与候选人面试 | Sequential |
| QARouterAgent | 路由候选人提问 | Handoff |
| TechPanelAgent / BizPanelAgent / HRPanelAgent / ManagerAgent | 内部讨论评审 | Group Chat |
| RecruitingDecisionAgent | 生成最终决策 | Sequential + Human Approval |

## 快速开始

### 后端

```bash
cd Interview-Platform
pip install -r requirements.txt
cp .env.example .env
# 编辑 .env 填入你的 DeepSeek API Key
python -m backend.main
```

### 前端

```bash
cd frontend
npm install
npm run dev
```

访问 http://localhost:5173

## API 端点

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | /api/submit | 投递简历 |
| POST | /api/cases/{id}/screen | 简历筛选 |
| POST | /api/cases/{id}/prepare | 面试准备 |
| POST | /api/cases/{id}/interview/start | 开始面试 |
| POST | /api/cases/{id}/interview/answer | 提交回答 |
| POST | /api/cases/{id}/qa | 候选人提问 |
| POST | /api/cases/{id}/qa/end | 结束QA |
| POST | /api/cases/{id}/discuss | 面试官讨论 |
| POST | /api/cases/{id}/decision | 生成决策 |
| POST | /api/cases/{id}/approve | 人工审批 |
| POST | /api/cases/{id}/notify | 通知候选人 |
| GET  | /api/cases | 列出所有案例 |
| GET  | /api/cases/{id} | 案例详情 |

## 技术栈

- **Agent 框架**: AutoGen (autogen-agentchat)
- **LLM**: DeepSeek (OpenAI 兼容接口)
- **后端**: FastAPI + Uvicorn
- **前端**: React + TypeScript + Vite
- **数据存储**: JSON 文件
