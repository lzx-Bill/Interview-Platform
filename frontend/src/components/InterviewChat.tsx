import { useState, useRef, useEffect, Dispatch, SetStateAction } from 'react';
import { interviewApi } from '../services/api';

type Phase = 'screening' | 'preparing' | 'interviewing' | 'qa';

interface ChatMessage {
  role: 'interviewer' | 'candidate' | 'system';
  content: string;
  label?: string;
}

interface Props {
  caseId: string;
  phase: Phase;
  caseStatus?: string;
  setPhase: (p: any) => void;
  chatMessages: ChatMessage[];
  setChatMessages: Dispatch<SetStateAction<ChatMessage[]>>;
  setStatusText: (s: string) => void;
  loading: boolean;
  setLoading: (v: boolean) => void;
  onCaseRefresh: (caseId?: string) => Promise<void> | void;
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

function sanitizeMessage(message: string) {
  return message.replace('[ROUND_COMPLETE]', '').trim();
}

export default function InterviewChat({
  caseId,
  phase,
  caseStatus,
  setPhase,
  chatMessages,
  setChatMessages,
  setStatusText,
  loading,
  setLoading,
  onCaseRefresh,
}: Props) {
  const [input, setInput] = useState('');
  const [inviteVisible, setInviteVisible] = useState(false);
  const chatEndRef = useRef<HTMLDivElement>(null);
  const hasInterviewStarted = chatMessages.some((msg) => msg.role === 'interviewer');
  const isLiveInterviewPhase = phase === 'interviewing' || phase === 'qa';
  const shouldShowActionCard =
    phase === 'screening' || phase === 'preparing' || (phase === 'interviewing' && !hasInterviewStarted);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [chatMessages]);

  useEffect(() => {
    if (phase === 'preparing') {
      setInviteVisible(true);
    }
  }, [phase]);

  const addMsg = (msg: ChatMessage) => {
    setChatMessages((prev: ChatMessage[]) => [...prev, msg]);
  };

  const stageMeta = {
    screening: {
      title: '资格审核',
      description: '系统将结合岗位要求与简历内容完成基础资格审核。候选人侧只接收审核结果，不展示内部判断依据。',
      primaryLabel: '启动资格审核',
    },
    preparing: {
      title: '面试准备',
      description: '资格审核通过后，将向候选人发出正式面试邀请。接受邀请后，系统会完成准备并接入面试官。',
      primaryLabel: '接受面试邀请',
    },
    interviewing: {
      title: '结构化面试',
      description: '面试官会按顺序提出问题，并基于回答进行简短追问与评价。请据实作答，保持表达完整。',
      primaryLabel: '开始正式面试',
    },
    qa: {
      title: '候选人问答',
      description: '结构化面试结束后，候选人可以向招聘团队提问。系统会根据问题内容路由给对应角色回答。',
      primaryLabel: '发送问题',
    },
  };

  const handleScreen = async () => {
    setLoading(true);
    addMsg({ role: 'system', content: '资格审核已启动，请稍候。' });
    try {
      const res = await interviewApi.screen(caseId);
      const d = res.data;
      if (d.error) {
        addMsg({ role: 'system', content: `资格审核未完成：${d.error}` });
        return;
      }
      await onCaseRefresh(caseId);
      if (d.result === 'pass') {
        addMsg({
          role: 'system',
          content: '资格审核已通过。您的资料已进入正式面试准备阶段，请稍候。',
        });
        setPhase('preparing');
        setStatusText('资格审核通过，正在准备面试');
      } else {
        addMsg({
          role: 'system',
          content: '资格审核已完成。很遗憾，本次申请暂未进入后续面试流程。',
        });
        setStatusText('资格审核未通过');
      }
    } catch (error) {
      addMsg({ role: 'system', content: `资格审核失败：${getErrorMessage(error)}` });
    } finally {
      setLoading(false);
    }
  };

  const handlePrepare = async () => {
    setLoading(true);
    addMsg({ role: 'system', content: '面试组正在生成结构化提问方案。' });
    try {
      const res = await interviewApi.prepare(caseId);
      const d = res.data;
      if (d.error) {
        addMsg({ role: 'system', content: `面试准备失败：${d.error}` });
        return;
      }
      await onCaseRefresh(caseId);
      addMsg({ role: 'system', content: '面试组已完成准备，接下来将进入正式结构化面试。' });
      setPhase('interviewing');
      setStatusText('面试准备完成，可开始面试');
    } catch (error) {
      addMsg({ role: 'system', content: `面试准备失败：${getErrorMessage(error)}` });
    } finally {
      setLoading(false);
    }
  };

  const handleAcceptInvite = async () => {
    setLoading(true);
    try {
      if (caseStatus !== 'prep_completed') {
        const prepareRes = await interviewApi.prepare(caseId);
        const prepareData = prepareRes.data;
        if (prepareData.error) {
          addMsg({ role: 'system', content: `面试准备失败：${prepareData.error}` });
          return;
        }
        await onCaseRefresh(caseId);
      }

      setInviteVisible(false);
      addMsg({ role: 'system', content: '面试邀请已接受，正在为你接入本场面试。' });
      setPhase('interviewing');
      setStatusText('面试准备完成，正在接入面试官');

      const startRes = await interviewApi.startInterview(caseId);
      const startData = startRes.data;
      if (startData.error) {
        addMsg({ role: 'system', content: `面试启动失败：${startData.error}` });
        return;
      }

      await onCaseRefresh(caseId);
      addMsg({
        role: 'system',
        content: `正式面试开始。当前进入第 ${startData.round_index}/${startData.total_rounds} 轮，由 ${startData.current_round.toUpperCase()} 面试官主持。`,
      });
      addMsg({
        role: 'interviewer',
        content: sanitizeMessage(startData.message),
        label: startData.current_round.toUpperCase(),
      });
      setStatusText(`${startData.current_round.toUpperCase()} 面试进行中`);
    } catch (error) {
      addMsg({ role: 'system', content: `面试邀请处理失败：${getErrorMessage(error)}` });
    } finally {
      setLoading(false);
    }
  };

  const handleStartInterview = async () => {
    setLoading(true);
    try {
      const res = await interviewApi.startInterview(caseId);
      const d = res.data;
      if (d.error) {
        addMsg({ role: 'system', content: `面试启动失败：${d.error}` });
        return;
      }
      await onCaseRefresh(caseId);
      addMsg({
        role: 'system',
        content: `正式面试开始。当前进入第 ${d.round_index}/${d.total_rounds} 轮，由 ${d.current_round.toUpperCase()} 面试官主持。`,
      });
      addMsg({ role: 'interviewer', content: sanitizeMessage(d.message), label: d.current_round.toUpperCase() });
      setStatusText(`${d.current_round.toUpperCase()} 面试进行中`);
    } catch (error) {
      addMsg({ role: 'system', content: `面试启动失败：${getErrorMessage(error)}` });
    } finally {
      setLoading(false);
    }
  };

  const handleSubmitAnswer = async () => {
    if (!input.trim()) return;
    const answer = input.trim();
    setInput('');
    addMsg({ role: 'candidate', content: answer });
    setLoading(true);

    try {
      const res = await interviewApi.submitAnswer(caseId, answer);
      const d = res.data;
      if (d.error) {
        addMsg({ role: 'system', content: `回答提交失败：${d.error}` });
        return;
      }
      await onCaseRefresh(caseId);

      if (d.all_rounds_completed) {
        addMsg({ role: 'system', content: '结构化面试已完成。接下来进入候选人问答环节。' });
        addMsg({ role: 'system', content: d.message });
        setPhase('qa');
        setStatusText('候选人问答环节进行中');
      } else if (d.round_completed) {
        addMsg({
          role: 'system',
          content: `当前轮次已结束。即将进入第 ${d.round_index}/${d.total_rounds} 轮，由 ${d.current_round.toUpperCase()} 面试官继续。`,
        });
        addMsg({ role: 'interviewer', content: sanitizeMessage(d.message), label: d.current_round.toUpperCase() });
        setStatusText(`${d.current_round.toUpperCase()} 面试进行中`);
      } else {
        addMsg({ role: 'interviewer', content: sanitizeMessage(d.message), label: d.current_round?.toUpperCase() });
      }
    } catch (error) {
      addMsg({ role: 'system', content: `回答提交失败：${getErrorMessage(error)}` });
    } finally {
      setLoading(false);
    }
  };

  const handleQA = async () => {
    if (!input.trim()) return;
    const question = input.trim();
    setInput('');
    addMsg({ role: 'candidate', content: question });
    setLoading(true);

    try {
      const res = await interviewApi.askQuestion(caseId, question);
      const d = res.data;
      if (d.error) {
        addMsg({ role: 'system', content: `问答处理失败：${d.error}` });
        return;
      }
      await onCaseRefresh(caseId);
      addMsg({
        role: 'interviewer',
        content: d.answer,
        label: d.route === 'decline' ? '招聘团队' : d.route.toUpperCase(),
      });
    } catch (error) {
      addMsg({ role: 'system', content: `问答处理失败：${getErrorMessage(error)}` });
    } finally {
      setLoading(false);
    }
  };

  const handleEndQA = async () => {
    setLoading(true);
    try {
      const res = await interviewApi.endQA(caseId);
      if (res.data?.error) {
        addMsg({ role: 'system', content: `结束问答失败：${res.data.error}` });
        return;
      }
      await onCaseRefresh(caseId);
      addMsg({ role: 'system', content: '候选人问答已结束。招聘团队将进入独立评审阶段。' });
      setPhase('discussing');
      setStatusText('内部评审进行中');
    } catch (error) {
      addMsg({ role: 'system', content: `结束问答失败：${getErrorMessage(error)}` });
    } finally {
      setLoading(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      if (phase === 'interviewing') handleSubmitAnswer();
      else if (phase === 'qa') handleQA();
    }
  };

  return (
    <section className="panel-surface interview-surface">
      <div className="interview-top-stack">
        {isLiveInterviewPhase ? (
          <div className="stage-inline-bar">
            <div>
              <span className="stage-inline-kicker">候选人视角</span>
              <strong>{stageMeta[phase].title}</strong>
              <p>{stageMeta[phase].description}</p>
            </div>
            <span className="stage-inline-badge">仅显示对外流程信息</span>
          </div>
        ) : (
          <>
            <div className="content-intro">
              <p className="section-kicker">{stageMeta[phase].title}</p>
              <h3 className="content-title">{stageMeta[phase].title}</h3>
              <p className="content-copy">{stageMeta[phase].description}</p>
            </div>

            <div className="info-strip">
              <span>候选人可见</span>
              <span>系统不会在此区域展示内部评审或招聘侧讨论信息</span>
            </div>
          </>
        )}

        {phase === 'screening' && caseStatus === 'screening_failed' ? (
          <div className="notice-block danger">
            <strong>资格审核未通过</strong>
            <p>本次流程已在资格审核阶段结束。内部审核依据仅保留在观察席中，不会在候选人视角显示。</p>
          </div>
        ) : shouldShowActionCard ? (
          <div className="candidate-action-card">
            <div>
              <strong>{stageMeta[phase].title}</strong>
              <p>{stageMeta[phase].description}</p>
            </div>
            {phase === 'screening' && (
              <button className="btn btn-primary" onClick={handleScreen} disabled={loading}>
                {stageMeta[phase].primaryLabel}
              </button>
            )}
            {phase === 'preparing' && (
              <div className="button-row">
                <button className="btn btn-primary" onClick={handleAcceptInvite} disabled={loading}>
                  接受邀请并开始面试
                </button>
                <button className="btn btn-secondary" onClick={() => setInviteVisible(true)} disabled={loading}>
                  查看邀请说明
                </button>
              </div>
            )}
            {phase === 'interviewing' && !hasInterviewStarted && (
              <button className="btn btn-primary" onClick={handleStartInterview} disabled={loading}>
                {stageMeta[phase].primaryLabel}
              </button>
            )}
          </div>
        ) : null}

        {phase === 'preparing' && inviteVisible && (
          <div className="invite-modal-shell">
            <div className="invite-modal-card">
              <p className="section-kicker">正式邀请</p>
              <h4>你已通过资格审核，是否开始本场面试？</h4>
              <p>
                接受邀请后，系统将完成面试准备并按顺序接入技术、业务与 HR 面试官。整个过程会保留正式记录，并在右侧内部观察席同步形成复盘材料。
              </p>
              <div className="invite-meta">
                <span>候选人视角仅展示对外流程信息</span>
                <span>内部准备与评审内容不在此区域公开</span>
              </div>
              <div className="button-row">
                <button className="btn btn-primary" onClick={handleAcceptInvite} disabled={loading}>
                  接受邀请并开始面试
                </button>
                <button className="btn btn-secondary" onClick={() => setInviteVisible(false)} disabled={loading}>
                  稍后开始
                </button>
              </div>
            </div>
          </div>
        )}
      </div>

      <div className="chat-thread">
        {chatMessages.length === 0 ? (
          <div className="empty-chat-state">
            <h4>流程待启动</h4>
            <p>启动当前阶段后，正式面试内容会按时间顺序记录在这里。</p>
          </div>
        ) : (
          chatMessages.map((msg, index) => (
            <article key={`${msg.role}-${index}`} className={`message-card ${msg.role}`}>
              <div className="message-head">
                <span>
                  {msg.role === 'interviewer' && `面试官 ${msg.label || ''}`}
                  {msg.role === 'candidate' && '候选人'}
                  {msg.role === 'system' && '系统通知'}
                </span>
              </div>
              <p>{msg.content}</p>
            </article>
          ))
        )}
        <div ref={chatEndRef} />
      </div>

      {(phase === 'interviewing' || phase === 'qa') && (
        <div className="composer-card">
          <label htmlFor="candidateInput">
            {phase === 'qa' ? '向招聘团队提问' : '输入你的正式回答'}
          </label>
          <textarea
            id="candidateInput"
            className="textarea-shell compose-box"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={phase === 'qa' ? '请输入你希望了解的问题' : '请结合真实经历作答，支持换行输入'}
            disabled={loading}
          />
          <div className="composer-footer">
            <small>{phase === 'qa' ? '系统将根据问题内容路由给对应角色回答。' : '按 Enter 发送，Shift + Enter 换行。'}</small>
            <div className="button-row">
              <button
                className="btn btn-primary"
                onClick={phase === 'qa' ? handleQA : handleSubmitAnswer}
                disabled={loading || !input.trim()}
              >
                {phase === 'qa' ? '发送问题' : '提交回答'}
              </button>
              {phase === 'qa' && (
                <button className="btn btn-secondary" onClick={handleEndQA} disabled={loading}>
                  结束问答
                </button>
              )}
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
