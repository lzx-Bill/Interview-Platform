import { type CaseDetail } from '../services/api';

type Phase = 'discussing' | 'decision' | 'done';

interface Props {
  phase: Phase;
  caseData: CaseDetail | null;
}

function getResultTone(caseData: CaseDetail | null) {
  if (caseData?.decision?.human_approval_status === 'approved') return 'success';
  if (caseData?.decision?.human_approval_status === 'rejected') return 'danger';
  return 'neutral';
}

export default function PanelResult({ phase, caseData }: Props) {
  const resultTone = getResultTone(caseData);

  return (
    <section className="panel-surface result-surface">
      {phase === 'discussing' && (
        <>
          <div className="content-intro">
            <p className="section-kicker">内部评审</p>
            <h3 className="content-title">招聘团队正在完成独立评审</h3>
            <p className="content-copy">
              结构化面试和候选人问答已经结束。接下来由面试官基于全部记录形成内部意见，并由招聘侧完成最终判断。
            </p>
          </div>
          <div className="notice-block neutral">
            <strong>候选人视角说明</strong>
            <p>此阶段不会向候选人公开内部讨论内容、评分细节或录用建议。完整评审信息仅展示在右侧内部观察席。</p>
          </div>
        </>
      )}

      {phase === 'decision' && (
        <>
          <div className="content-intro">
            <p className="section-kicker">结果确认</p>
            <h3 className="content-title">评审已结束，正在形成最终结果</h3>
            <p className="content-copy">
              内部评审结论已沉淀，当前正在完成招聘决策与结果确认。候选人侧仅保留状态提示，不展示内部建议与审批动作。
            </p>
          </div>
          <div className="candidate-summary-grid">
            <div className="summary-card">
              <span>已完成轮次</span>
              <strong>{caseData?.round_summaries.length || 0}</strong>
            </div>
            <div className="summary-card">
              <span>候选人问答</span>
              <strong>{caseData?.candidate_qa_log.length || 0}</strong>
            </div>
            <div className="summary-card">
              <span>状态</span>
              <strong>等待确认</strong>
            </div>
          </div>
        </>
      )}

      {phase === 'done' && (
        <>
          <div className="content-intro">
            <p className="section-kicker">流程完成</p>
            <h3 className="content-title">候选人结果已确认并发出通知</h3>
            <p className="content-copy">
              模拟面试全流程已经闭环。左侧保留候选人可见结果，右侧仍可查看完整内部评审上下文以支持复盘与校准。
            </p>
          </div>
          <div className={`notice-block ${resultTone}`}>
            <strong>
              {caseData?.decision?.human_approval_status === 'approved'
                ? '结果：录用通过'
                : caseData?.decision?.human_approval_status === 'rejected'
                ? '结果：未通过'
                : '结果：已通知候选人'}
            </strong>
            <p>{caseData?.decision?.candidate_notice || '候选人通知文案暂未生成。'}</p>
          </div>
        </>
      )}
    </section>
  );
}
