import axios from 'axios';

const api = axios.create({
  baseURL: '/api',
});

export interface CandidateInfo {
  candidate_id: string;
  candidate_name: string;
  resume_text: string;
  resume_file_path: string;
  submitted_at: string;
}

export interface JobDescriptionInfo {
  position_id: string;
  title: string;
  department: string;
  requirements: string[];
  preferred: string[];
  description: string;
}

export interface ScreeningArtifact {
  screening_result: 'pass' | 'fail';
  screening_reason: string;
  job_match_summary: string;
  screened_at: string;
}

export interface InterviewQuestion {
  question: string;
  intent: string;
  difficulty: string;
}

export interface InterviewPlan {
  role: string;
  questions: InterviewQuestion[];
  focus_areas: string[];
  signals_to_watch: string[];
  prepared_at: string;
}

export interface QAEntry {
  question: string;
  answer: string;
  follow_up?: string | null;
  evaluation: string;
}

export interface RoundSummary {
  role: string;
  qa_transcript: QAEntry[];
  questions_asked: number;
  round_summary: string;
  round_findings: string[];
  score?: number | null;
  completed_at: string;
}

export interface CandidateQALog {
  candidate_question: string;
  qa_route: string;
  route_reason: string;
  answer: string;
}

export interface PanelSummary {
  role: string;
  summary: string;
  strengths: string[];
  concerns: string[];
  score: number;
  recommendation: string;
}

export interface ManagerSummary {
  overall_recommendation: string;
  key_strengths: string[];
  key_risks: string[];
  panel_summary: string;
  follow_up_actions: string[];
}

export interface DecisionPacket {
  system_recommendation: string;
  human_approval_status: string;
  candidate_notice: string;
  decided_at?: string | null;
}

export interface CaseDetail {
  case_id: string;
  status: string;
  created_at: string;
  updated_at: string;
  candidate: CandidateInfo;
  job_description: JobDescriptionInfo;
  screening?: ScreeningArtifact | null;
  interview_plans: InterviewPlan[];
  round_summaries: RoundSummary[];
  candidate_qa_log: CandidateQALog[];
  panel_summaries: PanelSummary[];
  manager_summary?: ManagerSummary | null;
  decision?: DecisionPacket | null;
}

export interface SubmitData {
  candidate_name: string;
  position_title: string;
  department: string;
  requirements: string[];
  preferred: string[];
  job_description: string;
  resume_file: File;
}

export const interviewApi = {
  // 投递简历
  submit: async (data: SubmitData) => {
    const formData = new FormData();
    formData.append('candidate_name', data.candidate_name);
    formData.append('position_title', data.position_title);
    formData.append('department', data.department);
    formData.append('requirements', JSON.stringify(data.requirements));
    formData.append('preferred', JSON.stringify(data.preferred));
    formData.append('job_description', data.job_description);
    formData.append('resume_file', data.resume_file);
    return api.post('/submit', formData);
  },

  // Phase 1
  screen: (caseId: string) => api.post(`/cases/${caseId}/screen`),

  // Phase 2
  prepare: (caseId: string) => api.post(`/cases/${caseId}/prepare`),

  // Phase 3
  startInterview: (caseId: string) => api.post(`/cases/${caseId}/interview/start`),
  submitAnswer: (caseId: string, answer: string) =>
    api.post(`/cases/${caseId}/interview/answer`, { answer }),

  // Phase 4
  askQuestion: (caseId: string, question: string) =>
    api.post(`/cases/${caseId}/qa`, { question }),
  endQA: (caseId: string) => api.post(`/cases/${caseId}/qa/end`),

  // Phase 5
  discuss: (caseId: string) => api.post(`/cases/${caseId}/discuss`),

  // Phase 6
  generateDecision: (caseId: string) => api.post(`/cases/${caseId}/decision`),
  approve: (caseId: string, approved: boolean) =>
    api.post(`/cases/${caseId}/approve`, { approved }),
  notify: (caseId: string) => api.post(`/cases/${caseId}/notify`),

  // 查询
  listCases: () => api.get('/cases'),
  getCase: (caseId: string) => api.get(`/cases/${caseId}`),
  getStatus: (caseId: string) => api.get(`/cases/${caseId}/status`),
};
