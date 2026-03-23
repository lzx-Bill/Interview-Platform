import { useState, useRef } from 'react';
import { interviewApi, SubmitData } from '../services/api';

interface Props {
  onSubmitted: (caseId: string) => void;
  setLoading: (v: boolean) => void;
}

export default function ResumeSubmit({ onSubmitted, setLoading }: Props) {
  const [candidateName, setCandidateName] = useState('');
  const [positionTitle, setPositionTitle] = useState('');
  const [department, setDepartment] = useState('');
  const [requirements, setRequirements] = useState('');
  const [preferred, setPreferred] = useState('');
  const [jobDescription, setJobDescription] = useState('');
  const [selectedFileName, setSelectedFileName] = useState('');
  const [errorMessage, setErrorMessage] = useState('');
  const fileRef = useRef<HTMLInputElement>(null);

  const handleSubmit = async () => {
    const file = fileRef.current?.files?.[0];
    if (!file || !candidateName || !positionTitle) {
      setErrorMessage('请完整填写候选人姓名、应聘职位，并上传简历文件后再提交。');
      return;
    }

    setLoading(true);
    setErrorMessage('');
    try {
      const data: SubmitData = {
        candidate_name: candidateName,
        position_title: positionTitle,
        department,
        requirements: requirements
          .split('\n')
          .map((s) => s.trim())
          .filter(Boolean),
        preferred: preferred
          .split('\n')
          .map((s) => s.trim())
          .filter(Boolean),
        job_description: jobDescription,
        resume_file: file,
      };
      const res = await interviewApi.submit(data);
      onSubmitted(res.data.case_id);
    } catch (e: any) {
      setErrorMessage(`提交失败：${e.response?.data?.detail || e.message}`);
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="panel-surface form-surface compact-form-surface">
      <div className="content-intro">
        <p className="section-kicker">第一步</p>
        <h3 className="content-title">提交候选人资料并创建面试案例</h3>
        <p className="content-copy">
          请提供候选人资料、岗位描述和简历文件。系统会基于这些信息进行资格审核，并组织后续的结构化面试流程。
        </p>
      </div>

      <div className="info-strip">
        <span>支持 PDF / DOCX / TXT / Markdown</span>
        <span>岗位要求与加分项建议逐条输入，便于面试官自动生成评估重点</span>
      </div>

      {errorMessage && <div className="inline-alert">{errorMessage}</div>}

      <div className="form-grid submit-grid">
        <div className="field-group">
          <label htmlFor="candidateName">候选人姓名</label>
          <input
            id="candidateName"
            className="input-shell"
            value={candidateName}
            onChange={(e) => setCandidateName(e.target.value)}
            placeholder="请输入候选人姓名"
          />
        </div>

        <div className="field-group">
          <label htmlFor="positionTitle">应聘职位</label>
          <input
            id="positionTitle"
            className="input-shell"
            value={positionTitle}
            onChange={(e) => setPositionTitle(e.target.value)}
            placeholder="例如：高级 Python 工程师"
          />
        </div>

        <div className="field-group">
          <label htmlFor="department">所属部门</label>
          <input
            id="department"
            className="input-shell"
            value={department}
            onChange={(e) => setDepartment(e.target.value)}
            placeholder="例如：平台研发部"
          />
        </div>

        <div className="field-group">
          <label htmlFor="requirements">岗位要求</label>
          <textarea
            id="requirements"
            className="textarea-shell"
            value={requirements}
            onChange={(e) => setRequirements(e.target.value)}
            placeholder={'3 年以上 Python 开发经验\n熟悉分布式系统\n具备 API 设计经验'}
          />
          <small>每行一条，便于模型提炼核心硬性要求。</small>
        </div>

        <div className="field-group">
          <label htmlFor="preferred">加分项</label>
          <textarea
            id="preferred"
            className="textarea-shell"
            value={preferred}
            onChange={(e) => setPreferred(e.target.value)}
            placeholder={'有多角色协同项目经验\n有高并发系统经验\n有开源贡献'}
          />
          <small>每行一条，用于面试准备阶段生成延伸追问。</small>
        </div>

        <div className="field-group">
          <label htmlFor="jobDescription">职位说明</label>
          <textarea
            id="jobDescription"
            className="textarea-shell"
            value={jobDescription}
            onChange={(e) => setJobDescription(e.target.value)}
            placeholder="请填写岗位职责、业务背景、团队协作方式和期望产出。"
          />
        </div>

        <div className="field-group span-all">
          <label htmlFor="resumeFile">上传简历文件</label>
          <label className="file-picker" htmlFor="resumeFile">
            <span className="file-picker-title">选择文件</span>
            <span className="file-picker-name">{selectedFileName || '尚未选择任何文件'}</span>
          </label>
          <input
            id="resumeFile"
            type="file"
            ref={fileRef}
            className="visually-hidden"
            accept=".pdf,.docx,.doc,.txt,.md"
            onChange={(e) => setSelectedFileName(e.target.files?.[0]?.name || '')}
          />
        </div>
      </div>

      <div className="panel-footer">
        <button className="btn btn-primary" onClick={handleSubmit}>
          创建面试案例
        </button>
        <p>提交后将进入资格审核，系统会在右侧内部观察席同步展示审核依据与后续准备过程。</p>
      </div>
    </section>
  );
}
