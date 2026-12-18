import { http } from '@/services/http'
import type { AnalyticsSummary, Page } from '@/types/api'

export type AccessRole = 'admin' | 'reviewer'
export type UserStatus = 'active' | 'disabled'
export interface AdminUser { id: string; name: string; email: string; status: UserStatus; created_at: string; last_seen_at: string | null; roles: string[] }
export interface AdminUserDetail extends AdminUser {
  goals: { role_slug: string; hours_per_week: number; created_at: string }[]
  counts: { assessments_completed: number; study_sessions: number; tutor_conversations: number }
  tokens: Record<'study_content' | 'tutor', { input: number; output: number }>
}
export interface LearnerPerformance {
  user: AdminUserDetail; summary: AnalyticsSummary
  attempts: { attempt_id: string; kind: 'assessment' | 'diagnostic'; skill: string; status: string; started_at: string; questions: number; score: number | null }[]
}
export interface Submission {
  user_id: string; name: string; email: string; skill_id: string; skill: string; title: string; submitted_at: string | null
  link: string; note: string; decisions: string; challenges: string; learnings: string
}
export type Scope = 'role' | 'skill'
export type Tab = 'readiness' | 'proficiency' | 'improvement' | 'engagement'
export interface RankRow {
  user_id: string; name: string; email: string; status: UserStatus; rank: number | null; similar: boolean; why: string | null; value: number | null
  confidence?: number; assessments?: number; study_sessions?: number; change?: number | null; critical_gaps?: string[]; from?: number; to?: number
}
export interface Ranking { scope: Scope; title: string; tab: Tab; days: number; calculated_at: string; learners: number; items: RankRow[] }
export interface Comparison {
  learners: { user_id: string; name: string; status: UserStatus; active_days: number; assessments: number; study_sessions: number }[]
  skills: { skill_id: string; skill: string; cells: Record<string, { proficiency: number; confidence: number; assessments: number; enough: boolean; change: number | null } | null> }[]
  findings: string[]; days: number
}
export type SkillStatus = 'active' | 'proposed' | 'deprecated'
export interface AdminSkill {
  skill_id: string; slug: string; name: string; description: string; category: string; difficulty: number; estimated_hours: number; aliases: string[]
  status: SkillStatus; questions: number; prerequisites: { skill_id: string; name: string; min_proficiency: number }[]
}
export type SkillInput = Pick<AdminSkill, 'name' | 'description' | 'category' | 'difficulty' | 'estimated_hours' | 'aliases' | 'status'>
export interface Requirement { skill_id: string; target_level: number; importance: number; critical: boolean }
export interface AdminRole { slug: string; title: string; description: string; status: 'active' | 'archived'; learners: number; requirements: (Requirement & { skill: string })[] }
export interface AdminQuestion {
  id: string; skill: string; concept: string; question_text: string; question_type: string; difficulty: number; status: string; source: string; version: number
  answered: number; correct_rate: number | null; flag: 'rarely_correct' | 'almost_always_correct' | null
}
export interface AdminQuestionDetail extends AdminQuestion { subtopic: string; options: string[]; correct: number[]; explanation: string; code_snippet: string | null }
export interface AuditEntry { id: number; actor_id: string | null; actor_name: string | null; action: string; entity: string; entity_id: string | null; details: Record<string, unknown>; created_at: string }

const A = '/api/v1/admin'
const q = (o: Record<string, string | number | boolean | undefined | null>) => {
  const p = new URLSearchParams()
  for (const [k, v] of Object.entries(o)) if (v !== undefined && v !== null && v !== '' && v !== false) p.set(k, String(v))
  const s = p.toString()
  return s ? `?${s}` : ''
}
const id = encodeURIComponent
type Sig = { signal?: AbortSignal }

export const adminApi = {
  users: (p: { q?: string; role?: string; status?: string; offset?: number; limit?: number }, s: Sig = {}) => http<Page<AdminUser>>(`${A}/users${q(p)}`, s),
  user: (u: string, s: Sig = {}) => http<AdminUserDetail>(`${A}/users/${id(u)}`, s),
  setStatus: (u: string, status: UserStatus) => http<AdminUserDetail>(`${A}/users/${id(u)}`, { method: 'PATCH', body: { status } }),
  setRole: (u: string, role: AccessRole, held: boolean) => http<AdminUserDetail>(`${A}/users/${id(u)}/roles/${role}`, { method: held ? 'PUT' : 'DELETE' }),
  revokeSessions: (u: string) => http<void>(`${A}/users/${id(u)}/revoke-sessions`, { method: 'POST' }),
  deleteUser: (u: string, confirm_email: string) => http<void>(`${A}/users/${id(u)}`, { method: 'DELETE', body: { confirm_email } }),
  performance: (u: string, s: Sig = {}) => http<LearnerPerformance>(`${A}/users/${id(u)}/performance`, s),
  ranking: (p: { scope: Scope; id: string; tab: Tab; days: number; include_disabled?: boolean }, s: Sig = {}) => http<Ranking>(`${A}/performance${q(p)}`, s),
  compare: (users: string[], days: number, role?: string, s: Sig = {}) => {
    const p = new URLSearchParams({ days: String(days) })
    users.forEach((u) => p.append('users', u))
    if (role) p.set('role', role)
    return http<Comparison>(`${A}/performance/compare?${p}`, s)
  },
  skills: (p: { q?: string; status?: string; offset?: number; limit?: number }, s: Sig = {}) => http<Page<AdminSkill>>(`${A}/skills${q(p)}`, s),
  createSkill: (b: SkillInput) => http<AdminSkill>(`${A}/skills`, { method: 'POST', body: b }),
  updateSkill: (k: string, b: Partial<SkillInput>) => http<AdminSkill>(`${A}/skills/${id(k)}`, { method: 'PATCH', body: b }),
  deleteSkill: (k: string) => http<void>(`${A}/skills/${id(k)}`, { method: 'DELETE' }),
  mergeSkill: (k: string, into: string) => http<AdminSkill>(`${A}/skills/${id(k)}/merge`, { method: 'POST', body: { into } }),
  setPrerequisite: (k: string, p: string, min_proficiency: number) => http<void>(`${A}/skills/${id(k)}/prerequisites/${id(p)}`, { method: 'PUT', body: { min_proficiency } }),
  removePrerequisite: (k: string, p: string) => http<void>(`${A}/skills/${id(k)}/prerequisites/${id(p)}`, { method: 'DELETE' }),
  roles: (s: Sig = {}) => http<{ items: AdminRole[] }>(`${A}/career-roles`, s),
  createRole: (b: { title: string; description: string; requirements: Requirement[] }) => http<AdminRole>(`${A}/career-roles`, { method: 'POST', body: b }),
  updateRole: (slug: string, b: { title?: string; description?: string; status?: 'active' | 'archived'; requirements?: Requirement[] }) =>
    http<AdminRole>(`${A}/career-roles/${id(slug)}`, { method: 'PATCH', body: b }),
  deleteRole: (slug: string) => http<{ result: 'deleted' | 'archived' }>(`${A}/career-roles/${id(slug)}`, { method: 'DELETE' }),
  questions: (p: { skill_id?: string; status?: string; source?: string; difficulty?: string; q?: string; flagged?: boolean; offset?: number; limit?: number }, s: Sig = {}) =>
    http<Page<AdminQuestion>>(`${A}/questions${q(p)}`, s),
  question: (k: string, s: Sig = {}) => http<AdminQuestionDetail>(`${A}/questions/${id(k)}`, s),
  updateQuestion: (k: string, b: Record<string, unknown>) => http<AdminQuestionDetail>(`${A}/questions/${id(k)}`, { method: 'PATCH', body: b }),
  bulkStatus: (ids: string[], status: 'validated' | 'deprecated') => http<{ updated: number; failed: { id: string; reason: string }[] }>(`${A}/questions/bulk-status`, { method: 'POST', body: { ids, status } }),
  audit: (p: { action?: string; offset?: number; limit?: number }, s: Sig = {}) => http<Page<AuditEntry>>(`${A}/audit${q(p)}`, s),
}

export interface AdminModule { key: string | null; title: string; topics: string[]; concepts: string[]; questions?: number }
export interface AdminCourse { skill_slug: string; skill_name: string; customised: boolean; has_default: boolean; modules: AdminModule[] }
export const courseAdminApi = {
  list: (s: { signal?: AbortSignal } = {}) => http<{ items: AdminCourse[] }>('/api/v1/admin/courses', s),
  concepts: (slug: string, s: { signal?: AbortSignal } = {}) => http<{ items: { name: string; questions: number }[] }>(`/api/v1/admin/courses/${encodeURIComponent(slug)}/concepts`, s),
  save: (slug: string, modules: AdminModule[]) => http<AdminCourse>(`/api/v1/admin/courses/${encodeURIComponent(slug)}`, { method: 'PUT', body: { modules } }),
  reset: (slug: string) => http<{ result: 'reset' | 'deleted' }>(`/api/v1/admin/courses/${encodeURIComponent(slug)}`, { method: 'DELETE' }),
}

export const submissionApi = {
  list: (offset: number, limit: number, s: { signal?: AbortSignal } = {}) => http<Page<Submission>>(`/api/v1/admin/submissions?offset=${offset}&limit=${limit}`, s),
}

export interface AccessRequest { user_id: string; name: string; email: string; account_created_at: string; requested_at: string }
export const accessApi = {
  list: (s: { signal?: AbortSignal } = {}) => http<{ items: AccessRequest[] }>('/api/v1/admin/access-requests', s),
  decide: (userId: string, decision: 'approve' | 'decline') => http<null>(`/api/v1/admin/access-requests/${userId}/${decision}`, { method: 'POST' }),
}
