"""端到端测试脚本 — 用测试数据走一遍完整面试流程"""

import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.models.schemas import CandidatePacket, JobDescription
from backend.workflows.interview_workflow import InterviewWorkflow


async def main():
    print("=" * 60)
    print("  AI 面试平台 — 端到端测试")
    print("=" * 60)

    # 准备测试数据
    resume_text = open("tests/test_resume.txt", encoding="utf-8").read()

    candidate = CandidatePacket(
        candidate_name="张三",
        resume_text=resume_text,
    )

    jd = JobDescription(
        title="高级后端工程师",
        department="技术部",
        requirements=[
            "5年以上后端开发经验",
            "精通 Python 或 Go",
            "熟悉分布式系统设计",
            "有大规模系统开发经验",
        ],
        preferred=[
            "有 AI/ML 相关经验",
            "有开源贡献",
            "有架构设计经验",
        ],
        description="负责核心业务系统的后端架构设计与开发，参与分布式系统建设。",
    )

    # Phase 1: 简历筛选
    print("\n📋 Phase 1: 简历筛选")
    print("-" * 40)
    wf = InterviewWorkflow.create_new(candidate, jd)
    print(f"案例ID: {wf.case.case_id}")

    result = await wf.run_screening()
    print(f"筛选结果: {result['result']}")
    print(f"原因: {result['reason'][:200]}")

    if result["result"] != "pass":
        print("\n❌ 简历未通过筛选，流程结束。")
        return

    # Phase 2: 并行准备
    print("\n📝 Phase 2: 面试官并行准备")
    print("-" * 40)
    prep_result = await wf.run_preparation()
    for plan in prep_result["plans"]:
        print(f"  {plan['role'].upper()}: {plan['questions_count']} 个问题, 重点: {', '.join(plan['focus_areas'][:2])}")

    # Phase 3: 顺序面试（自动回答）
    print("\n🎤 Phase 3: 顺序面试")
    print("-" * 40)

    start_result = await wf.start_interview()
    print(f"当前轮次: {start_result['current_round'].upper()} ({start_result['round_index']}/{start_result['total_rounds']})")
    print(f"面试官: {start_result['message'][:200]}")

    # 自动回答循环
    auto_answers = [
        "我在字节跳动负责推荐系统核心服务，使用Python和Go开发，日均处理10亿+请求。我主导了微服务架构重构，将单体应用拆分为20+微服务。",
        "我对系统设计有比较深入的理解。面对高并发场景，我通常会从缓存策略、数据库优化、异步处理几个方面综合考虑。",
        "我设计的分布式缓存方案采用多级缓存架构，本地缓存+Redis集群+数据库三级，通过一致性哈希分片，实现了99.99%可用性。",
        "在业务理解方面，我认为技术服务于业务。在美团时我负责订单状态机模块，深入理解了外卖场景的复杂业务逻辑。",
        "我善于跨团队沟通，在推荐系统项目中需要与算法、前端、产品团队紧密协作。",
        "我重视代码质量和团队效率，推动了自动化测试框架建设，将测试覆盖率从45%提升到85%。",
        "我选择贵公司是因为对技术文化的认同。我希望能在更大的平台上发挥架构能力。",
        "我的职业规划是在3-5年内成长为技术架构师，带领团队构建高可用分布式系统。",
        "我的期望薪资根据市场水平和岗位要求来定，更看重发展空间和技术挑战。",
    ]
    answer_idx = 0

    while True:
        if answer_idx >= len(auto_answers):
            answer_idx = 0

        answer = auto_answers[answer_idx]
        answer_idx += 1

        print(f"\n👤 候选人: {answer[:80]}...")
        result = await wf.submit_answer(answer)

        if result.get("all_rounds_completed"):
            print(f"\n✅ 所有面试轮次结束")
            print(f"总结: {result.get('round_summary', '')[:200]}")
            break
        elif result.get("round_completed"):
            print(f"✅ 轮次结束 → 进入 {result['current_round'].upper()}")
            print(f"面试官: {result['message'][:150]}...")
        else:
            print(f"🤖 {result.get('current_round', '').upper()}: {result['message'][:150]}...")

    # Phase 4: 候选人 QA
    print("\n❓ Phase 4: 候选人 QA")
    print("-" * 40)

    qa_questions = [
        "贵公司的技术栈主要是什么？",
        "团队目前有多少人？",
    ]
    for q in qa_questions:
        print(f"👤 候选人: {q}")
        qa_result = await wf.handle_candidate_qa(q)
        print(f"🤖 [{qa_result['route'].upper()}]: {qa_result['answer'][:200]}")

    end_qa = await wf.end_candidate_qa()
    print(f"\n{end_qa['message']}")

    # Phase 5: 面试官讨论
    print("\n💬 Phase 5: 面试官内部讨论 (Group Chat)")
    print("-" * 40)
    discuss_result = await wf.run_panel_discussion()

    for ps in discuss_result["panel_summaries"]:
        print(f"  {ps['role'].upper()}: 评分 {ps['score']}, 建议 {ps['recommendation']}")
        print(f"    {ps['summary'][:150]}")

    ms = discuss_result["manager_summary"]
    print(f"\n  Manager 总结: {ms['recommendation']}")
    print(f"    {ms['summary'][:200]}")

    # Phase 6: 决策
    print("\n📊 Phase 6: 最终决策")
    print("-" * 40)
    decision_result = await wf.run_decision()
    print(f"系统推荐: {decision_result['system_recommendation']}")
    print(f"通知文本: {decision_result['candidate_notice'][:200]}")

    # 人工审批
    print("\n✋ 人工审批: 批准录用")
    approve_result = await wf.approve(True)
    print(f"审批状态: {approve_result}")

    # 通知候选人
    notify_result = await wf.notify_candidate()
    print(f"通知候选人: {notify_result}")

    print("\n" + "=" * 60)
    print("  ✅ 完整面试流程测试完成！")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
