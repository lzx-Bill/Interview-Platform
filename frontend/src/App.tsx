import { useEffect, useRef, useState } from 'react';
import ResumeSubmit from './components/ResumeSubmit';
import InterviewChat from './components/InterviewChat';
import PanelResult from './components/PanelResult';
import { interviewApi, type CaseDetail } from './services/api';

type Phase =
  | 'submit'
  | 'screening'
  | 'preparing'
  | 'interviewing'
  | 'qa'
  | 'discussing'
  | 'decision'
  | 'done';

interface ChatMessage {
  role: 'interviewer' | 'candidate' | 'system';
  content: string;
  label?: string;
}

const stageItems: Array<{ key: Phase; title: string; short: string }> = [
  { key: 'submit', title: '资料提交', short: '提交' },
  { key: 'screening', title: '资格审核', short: '审核' },
  { key: 'preparing', title: '面试准备', short: '准备' },
  { key: 'interviewing', title: '结构化面试', short: '面试' },
  { key: 'qa', title: '候选人问答', short: '问答' },
  { key: 'discussing', title: '内部评审', short: '评审' },
  { key: 'decision', title: '结果确认', short: '确认' },
  { key: 'done', title: '流程完成', short: '完成' },
];

const statusLabels: Record<string, string> = {
  submitted: '资料已提交，等待资格审核',
  screening_in_progress: '正在进行资格审核',
  screening_passed: '资格审核通过，等待面试准备',
  screening_failed: '资格审核未通过',
  prep_in_progress: '面试组正在准备提问方案',
  prep_completed: '面试准备完成，可开始正式面试',
  interview_tech: '技术面试进行中',
  interview_biz: '业务面试进行中',
  interview_hr: 'HR 面试进行中',
  candidate_qa: '候选人问答环节进行中',
  panel_discussion: '面试官正在内部评审',
  awaiting_human_approval: '等待招聘决策确认',
  finalized: '结果已确认，待通知候选人',
  notified: '候选人已收到结果通知',
};

function phaseFromStatus(status?: string): Phase {
  switch (status) {
    case 'screening_in_progress':
      return 'screening';
    case 'screening_failed':
      return 'screening';
    case 'screening_passed':
      return 'preparing';
    case 'prep_in_progress':
    case 'prep_completed':
      return 'preparing';
    case 'interview_tech':
    case 'interview_biz':
    case 'interview_hr':
      return 'interviewing';
    case 'candidate_qa':
      return 'qa';
    case 'panel_discussion':
      return 'discussing';
    case 'awaiting_human_approval':
      return 'decision';
    case 'finalized':
    case 'notified':
      return 'done';
    case 'submitted':
      return 'screening';
    default:
      return 'submit';
  }
}

function getStageIndex(phase: Phase) {
  return stageItems.findIndex((item) => item.key === phase);
}

function formatRole(role?: string) {
  if (!role) return '-';
  if (role === 'tech') return '技术面试官';
  if (role === 'biz') return '业务面试官';
  if (role === 'hr') return 'HR 面试官';
  return role;
}

function formatRecommendation(value?: string) {
  if (!value) return '-';
  if (value === 'recommend') return '建议录用';
  if (value === 'reject') return '建议淘汰';
  if (value === 'hold') return '建议保留';
  if (value === 'approved') return '已批准';
  if (value === 'rejected') return '已拒绝';
  if (value === 'pending') return '待审批';
  return value;
}

function getErrorMessage(error: unknown) {
  if (typeof error === 'object' && error && 'response' in error) {
    const response = (error as { response?: { data?: { detail?: string; error?: string } } }).response;
    return response?.data?.detail || response?.data?.error || '请求失败';
  }
  if (error instanceof Error) {
    return error.message;
  }
  return '请求失败';
}

function truncate(text: string, limit: number) {
  if (!text) return '暂无内容';
  return text.length > limit ? `${text.slice(0, limit)}...` : text;
}

export default function App() {
  const [caseId, setCaseId] = useState<string>('');
  const [phase, setPhase] = useState<Phase>('submit');
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([]);
  const [caseData, setCaseData] = useState<CaseDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [statusText, setStatusText] = useState('等待简历投递');
  const [appError, setAppError] = useState('');
  const [observerOpen, setObserverOpen] = useState(false);
  const [observerTab, setObserverTab] = useState<'overview' | 'interview' | 'review'>('overview');
  const [dockPosition, setDockPosition] = useState({
    x: typeof window !== 'undefined' ? Math.max(16, window.innerWidth - 210) : 16,
    y: typeof window !== 'undefined' ? Math.max(140, window.innerHeight / 2 - 90) : 200,
  });
  const dockDragRef = useRef<{ offsetX: number; offsetY: number } | null>(null);

  const refreshCaseData = async (targetCaseId: string = caseId) => {
    if (!targetCaseId) return;
    try {
      const res = await interviewApi.getCase(targetCaseId);
      const nextCase = res.data as CaseDetail;
      setCaseData(nextCase);
      setPhase(phaseFromStatus(nextCase.status));
      setStatusText(statusLabels[nextCase.status] || '流程进行中');
      setAppError('');
    } catch (error) {
      setAppError(`案例信息同步失败：${getErrorMessage(error)}`);
    }
  };

  useEffect(() => {
    if (!caseId) return;

    void refreshCaseData(caseId);
    const timer = window.setInterval(() => {
      void refreshCaseData(caseId);
    }, 8000);

    return () => window.clearInterval(timer);
  }, [caseId]);

  useEffect(() => {
    const handlePointerMove = (event: PointerEvent) => {
      if (!dockDragRef.current) return;
      const nextX = Math.min(Math.max(12, event.clientX - dockDragRef.current.offsetX), window.innerWidth - 196);
      const nextY = Math.min(Math.max(88, event.clientY - dockDragRef.current.offsetY), window.innerHeight - 156);
      setDockPosition({ x: nextX, y: nextY });
    };

    const handlePointerUp = () => {
      dockDragRef.current = null;
    };

    window.addEventListener('pointermove', handlePointerMove);
    window.addEventListener('pointerup', handlePointerUp);
    return () => {
      window.removeEventListener('pointermove', handlePointerMove);
      window.removeEventListener('pointerup', handlePointerUp);
    };
  }, []);

  const handleDiscuss = async () => {
    if (!caseId) return;
    setLoading(true);
    try {
      const res = await interviewApi.discuss(caseId);
      if (res.data?.error) {
        setAppError(`内部评审未完成：${res.data.error}`);
        return;
      }
      setPhase('decision');
      setStatusText('内部评审完成，等待生成决策建议');
      await refreshCaseData(caseId);
    } catch (error) {
      setAppError(`内部评审失败：${getErrorMessage(error)}`);
    } finally {
      setLoading(false);
    }
  };

  const handleGenerateDecision = async () => {
    if (!caseId) return;
    setLoading(true);
    try {
      const res = await interviewApi.generateDecision(caseId);
      if (res.data?.error) {
        setAppError(`决策生成失败：${res.data.error}`);
        return;
      }
      setStatusText('决策建议已生成，等待人工确认');
      await refreshCaseData(caseId);
    } catch (error) {
      setAppError(`决策生成失败：${getErrorMessage(error)}`);
    } finally {
      setLoading(false);
    }
  };

  const handleApproveDecision = async (approved: boolean) => {
    if (!caseId) return;
    setLoading(true);
    try {
      const approveRes = await interviewApi.approve(caseId, approved);
      if (approveRes.data?.error) {
        setAppError(`审批失败：${approveRes.data.error}`);
        return;
      }
      const notifyRes = await interviewApi.notify(caseId);
      if (notifyRes.data?.error) {
        setAppError(`通知候选人失败：${notifyRes.data.error}`);
        return;
      }
      setPhase('done');
      setStatusText(approved ? '录用结果已确认并通知候选人' : '未录用结果已确认并通知候选人');
      await refreshCaseData(caseId);
    } catch (error) {
      setAppError(`审批失败：${getErrorMessage(error)}`);
    } finally {
      setLoading(false);
    }
  };

  const activeStageIndex = getStageIndex(phase);
  const observerUpdateCount = (caseData?.round_summaries.length || 0) + (caseData?.candidate_qa_log.length || 0);

  const observerContent = !caseData ? (
    <div className="observer-empty panel-surface">
      <h3>等待案例创建</h3>
      <p>提交简历后，这里会持续展示资格审核结论、面试准备计划、轮次总结、候选人 QA 路由与最终评审信息。</p>
    </div>
  ) : (
    <div className="observer-stack">
      <div className="observer-tabbar">
        <button className={`observer-tab${observerTab === 'overview' ? ' active' : ''}`} onClick={() => setObserverTab('overview')}>
          总览
        </button>
        <button className={`observer-tab${observerTab === 'interview' ? ' active' : ''}`} onClick={() => setObserverTab('interview')}>
          面试过程
        </button>
        <button className={`observer-tab${observerTab === 'review' ? ' active' : ''}`} onClick={() => setObserverTab('review')}>
          评审结论
        </button>
      </div>

      {observerTab === 'overview' && (
        <>
          <section className="panel-surface observer-card">
            <h3>案例总览</h3>
            <div className="overview-grid">
              <div>
                <span>候选人</span>
                <strong>{caseData.candidate.candidate_name || '-'}</strong>
              </div>
              <div>
                <span>岗位</span>
                <strong>{caseData.job_description.title || '-'}</strong>
              </div>
              <div>
                <span>部门</span>
                <strong>{caseData.job_description.department || '未填写'}</strong>
              </div>
              <div>
                <span>状态</span>
                <strong>{statusLabels[caseData.status] || caseData.status}</strong>
              </div>
            </div>
            <div className="observer-resume">
              <span className="mini-label">简历摘要</span>
              <p>{truncate(caseData.candidate.resume_text, 260)}</p>
            </div>
          </section>

          {caseData.screening && (
            <section className="panel-surface observer-card">
              <div className="observer-section-title">
                <h3>资格审核记录</h3>
                <span className={`status-chip ${caseData.screening.screening_result === 'pass' ? 'success' : 'danger'}`}>
                  {caseData.screening.screening_result === 'pass' ? '通过' : '未通过'}
                </span>
              </div>
              <p className="observer-paragraph">{caseData.screening.screening_reason || '暂无审核说明'}</p>
              <div className="info-block">
                <span className="mini-label">岗位匹配摘要</span>
                <p>{caseData.screening.job_match_summary || '暂无匹配摘要'}</p>
              </div>
            </section>
          )}

          {caseData.interview_plans.length > 0 && (
            <section className="panel-surface observer-card">
              <h3>面试准备方案</h3>
              <div className="observer-list-stack">
                {caseData.interview_plans.map((plan) => (
                  <article className="compact-card" key={plan.role}>
                    <div className="observer-section-title">
                      <strong>{formatRole(plan.role)}</strong>
                      <span>{plan.questions.length} 个问题</span>
                    </div>
                    <p>{plan.focus_areas.length > 0 ? `关注：${plan.focus_areas.join(' / ')}` : '暂无重点关注项'}</p>
                    {plan.questions.length > 0 && (
                      <ul className="compact-list">
                        {plan.questions.slice(0, 3).map((question, index) => (
                          <li key={`${plan.role}-${index}`}>{question.question}</li>
                        ))}
                      </ul>
                    )}
                  </article>
                ))}
              </div>
            </section>
          )}
        </>
      )}

      {observerTab === 'interview' && (
        <>
          {caseData.round_summaries.length > 0 && (
            <section className="panel-surface observer-card">
              <h3>轮次复盘</h3>
              <div className="timeline-list">
                {caseData.round_summaries.map((summary) => (
                  <article className="timeline-item" key={`${summary.role}-${summary.completed_at}`}>
                    <div className="timeline-marker" />
                    <div className="timeline-content">
                      <div className="observer-section-title">
                        <strong>{formatRole(summary.role)}</strong>
                        <span className="score-chip">{summary.score ?? '-'} / 10</span>
                      </div>
                      <p>{summary.round_summary || '暂无轮次总结'}</p>
                      {summary.round_findings.length > 0 && (
                        <ul className="compact-list">
                          {summary.round_findings.map((finding, index) => (
                            <li key={`${summary.role}-finding-${index}`}>{finding}</li>
                          ))}
                        </ul>
                      )}
                    </div>
                  </article>
                ))}
              </div>
            </section>
          )}

          {caseData.candidate_qa_log.length > 0 && (
            <section className="panel-surface observer-card">
              <h3>候选人 QA 路由</h3>
              <div className="timeline-list compact">
                {caseData.candidate_qa_log.map((entry, index) => (
                  <article className="timeline-item" key={`${entry.qa_route}-${index}`}>
                    <div className="timeline-marker" />
                    <div className="timeline-content">
                      <div className="observer-section-title">
                        <strong>{entry.candidate_question}</strong>
                        <span>{entry.qa_route.toUpperCase()}</span>
                      </div>
                      <p>{entry.answer}</p>
                      {entry.route_reason && <small>{entry.route_reason}</small>}
                    </div>
                  </article>
                ))}
              </div>
            </section>
          )}
        </>
      )}

      {observerTab === 'review' && (
        <>
          {(caseData.panel_summaries.length > 0 || caseData.manager_summary) && (
            <section className="panel-surface observer-card">
              <h3>内部评审结论</h3>
              {caseData.panel_summaries.length > 0 && (
                <div className="observer-list-grid">
                  {caseData.panel_summaries.map((item) => (
                    <article className="compact-card" key={item.role}>
                      <div className="observer-section-title">
                        <strong>{formatRole(item.role)}</strong>
                        <span className="score-chip">{item.score} / 10</span>
                      </div>
                      <p>{item.summary}</p>
                      <div className="dual-meta">
                        <span>{formatRecommendation(item.recommendation)}</span>
                        <span>{item.strengths.length} 项优势</span>
                      </div>
                    </article>
                  ))}
                </div>
              )}
              {caseData.manager_summary && (
                <div className="info-block emphasize">
                  <div className="observer-section-title">
                    <strong>Manager 总结</strong>
                    <span>{formatRecommendation(caseData.manager_summary.overall_recommendation)}</span>
                  </div>
                  <p>{caseData.manager_summary.panel_summary || '暂无总结'}</p>
                  {caseData.manager_summary.key_strengths.length > 0 && (
                    <p><span className="mini-label">核心优势</span>{caseData.manager_summary.key_strengths.join(' / ')}</p>
                  )}
                  {caseData.manager_summary.key_risks.length > 0 && (
                    <p><span className="mini-label">主要风险</span>{caseData.manager_summary.key_risks.join(' / ')}</p>
                  )}
                </div>
              )}
            </section>
          )}

          {caseData.decision && (
            <section className="panel-surface observer-card">
              <h3>最终决策包</h3>
              <div className="decision-grid">
                <div>
                  <span>系统建议</span>
                  <strong>{formatRecommendation(caseData.decision.system_recommendation)}</strong>
                </div>
                <div>
                  <span>人工状态</span>
                  <strong>{formatRecommendation(caseData.decision.human_approval_status)}</strong>
                </div>
              </div>
              <div className="info-block">
                <span className="mini-label">候选人通知文案</span>
                <p>{caseData.decision.candidate_notice || '暂无通知内容'}</p>
              </div>
            </section>
          )}

          {(phase === 'discussing' || phase === 'decision' || phase === 'done') && (
            <section className="panel-surface observer-card control-deck">
              <div className="observer-section-title">
                <h3>内部操作台</h3>
                <span>仅限观察席使用</span>
              </div>
              {phase === 'discussing' && (
                <button className="btn btn-primary" onClick={handleDiscuss} disabled={loading}>
                  启动内部评审
                </button>
              )}
              {phase === 'decision' && !caseData.decision && (
                <button className="btn btn-primary" onClick={handleGenerateDecision} disabled={loading}>
                  生成决策建议
                </button>
              )}
              {phase === 'decision' && caseData.decision && caseData.decision.human_approval_status === 'pending' && (
                <div className="button-row">
                  <button className="btn btn-primary" onClick={() => handleApproveDecision(true)} disabled={loading}>
                    批准录用
                  </button>
                  <button className="btn btn-secondary" onClick={() => handleApproveDecision(false)} disabled={loading}>
                    拒绝录用
                  </button>
                </div>
              )}
              {phase === 'done' && (
                <p className="observer-note">流程已结束，候选人通知已发出。当前界面保留完整评审上下文，便于复盘。</p>
              )}
            </section>
          )}
        </>
      )}
    </div>
  );

  const handleDockPointerDown = (event: React.PointerEvent<HTMLDivElement>) => {
    dockDragRef.current = {
      offsetX: event.clientX - dockPosition.x,
      offsetY: event.clientY - dockPosition.y,
    };
  };

  return (
    <div className="app-shell single-screen-shell">
      <header className="page-hero compact-hero animate-rise">
        <div className="hero-compact-row">
          <div className="brand-cluster">
            <p className="eyebrow">TalentFlow Interview Suite</p>
            <h1 className="hero-title compact-title">模拟面试控制台</h1>
          </div>
          <div className="header-status-row">
            <div className="header-pill">
              <span>案例</span>
              <strong>{caseId || '尚未创建'}</strong>
            </div>
            <div className="header-pill">
              <span>状态</span>
              <strong>{statusText}</strong>
            </div>
            <div className="header-pill hide-on-narrow">
              <span>候选人</span>
              <strong>{caseData?.candidate.candidate_name || '待提交'}</strong>
            </div>
            <button className="observer-entry" onClick={() => setObserverOpen(true)}>
              打开观察席
            </button>
          </div>
        </div>

        <ol className="stage-track compact-track" aria-label="流程阶段">
          {stageItems.map((item, index) => {
            const completed = index < activeStageIndex;
            const active = index === activeStageIndex;
            return (
              <li
                key={item.key}
                className={`stage-item${completed ? ' completed' : ''}${active ? ' active' : ''}`}
              >
                <span className="stage-dot">{index + 1}</span>
                <div>
                  <strong>{item.title}</strong>
                  <span>{item.short}</span>
                </div>
              </li>
            );
          })}
        </ol>
      </header>

      {appError && <div className="global-alert">{appError}</div>}

      <main className="workspace-grid single-pane-workspace">
        <section className="candidate-stage animate-rise">
          {phase !== 'submit' && phase !== 'interviewing' && phase !== 'qa' && (
            <div className="section-head compact-section-head">
              <div>
                <p className="section-kicker">候选人视角</p>
                <h2 className="section-title">正式模拟面试主空间</h2>
              </div>
              <p className="section-copy">此区域仅保留候选人可感知的信息，不展示内部筛选理由、面试官准备清单或评审讨论内容。</p>
            </div>
          )}

          {phase === 'submit' && (
            <ResumeSubmit
              onSubmitted={(id) => {
                setCaseId(id);
                setCaseData(null);
                setChatMessages([]);
                setAppError('');
                setPhase('screening');
                setStatusText('资料已提交，等待资格审核');
                void refreshCaseData(id);
              }}
              setLoading={setLoading}
            />
          )}

          {(phase === 'screening' || phase === 'preparing' || phase === 'interviewing' || phase === 'qa') && (
            <InterviewChat
              caseId={caseId}
              phase={phase}
              caseStatus={caseData?.status}
              setPhase={setPhase}
              chatMessages={chatMessages}
              setChatMessages={setChatMessages}
              setStatusText={setStatusText}
              loading={loading}
              setLoading={setLoading}
              onCaseRefresh={refreshCaseData}
            />
          )}

          {(phase === 'discussing' || phase === 'decision' || phase === 'done') && (
            <PanelResult phase={phase} caseData={caseData} />
          )}
        </section>
      </main>

      <aside className="observer-dock" style={{ left: `${dockPosition.x}px`, top: `${dockPosition.y}px` }}>
        <div className="observer-dock-handle" onPointerDown={handleDockPointerDown}>
          拖动观察席
        </div>
        <button className="observer-dock-button" onClick={() => setObserverOpen(true)}>
          <span className="observer-dock-kicker">观察席</span>
          <strong>{caseData ? '查看完整内部视角' : '等待案例创建'}</strong>
          <small>{caseData ? `${observerUpdateCount} 条过程记录` : '资格审核、准备方案与评审结论会在这里汇总'}</small>
        </button>
      </aside>

      {observerOpen && (
        <div className="observer-modal-backdrop" onClick={() => setObserverOpen(false)}>
          <aside className="observer-modal" onClick={(event) => event.stopPropagation()}>
            <div className="observer-modal-head">
              <div>
                <p className="section-kicker">上帝视角</p>
                <h2 className="section-title">内部观察席</h2>
              </div>
              <div className="observer-modal-actions">
                <span className="observer-tag">候选人不可见</span>
                <button className="observer-close" onClick={() => setObserverOpen(false)}>
                  关闭
                </button>
              </div>
            </div>
            <div className="observer-modal-body">{observerContent}</div>
          </aside>
        </div>
      )}

      {loading && (
        <div className="loading-overlay">
          <div className="loading-card">
            <div className="spinner" />
            <p>流程协调中，请稍候...</p>
          </div>
        </div>
      )}
    </div>
  );
}
