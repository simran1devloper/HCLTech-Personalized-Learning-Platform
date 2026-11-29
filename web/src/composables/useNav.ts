import { BarChart3, BookOpenCheck, Bot, Briefcase, ClipboardCheck, /* FileQuestion, */ History, LayoutDashboard, Map, Network, ScrollText, Trophy, Users, Wrench } from 'lucide-vue-next'
import type { Component } from 'vue'

export interface NavItem { name: string; label: string; icon: Component; keywords: string }
export const NAV: NavItem[] = [
  { name: 'dashboard', label: 'Dashboard', icon: LayoutDashboard, keywords: 'home overview readiness' },
  { name: 'skills', label: 'Skill Explorer', icon: Network, keywords: 'graph prerequisites proficiency' },
  { name: 'roadmap', label: 'Roadmap', icon: Map, keywords: 'plan milestones career goal replan' },
  { name: 'assessments', label: 'Assessments', icon: ClipboardCheck, keywords: 'quiz test exam history' },
  { name: 'study', label: 'Diagnostic Study', icon: BookOpenCheck, keywords: 'topic quiz flashcards content' },
  { name: 'tutor', label: 'AI Tutor', icon: Bot, keywords: 'chat ask help' },
  { name: 'history', label: 'Content History', icon: History, keywords: 'saved sessions generated content continue resume previous study guides' },
  { name: 'analytics', label: 'Analytics', icon: BarChart3, keywords: 'charts progress trends' },
]

export const ADMIN_NAV: (NavItem & { roles: string[] })[] = [
  { name: 'admin-users', label: 'Users', icon: Users, keywords: 'admin accounts disable delete roles', roles: ['admin'] },
  { name: 'admin-performance', label: 'Compare learners', icon: Trophy, keywords: 'admin performance ranking better', roles: ['admin'] },
  { name: 'admin-skills', label: 'Manage skills', icon: Wrench, keywords: 'admin reviewer catalogue prerequisites', roles: ['admin', 'reviewer'] },
  { name: 'admin-roles', label: 'Career roles', icon: Briefcase, keywords: 'admin reviewer job requirements', roles: ['admin', 'reviewer'] },
  // Questions screen hidden for now. To restore: uncomment this entry, the FileQuestion import and the route in app/router.ts.
  // { name: 'admin-questions', label: 'Questions', icon: FileQuestion, keywords: 'admin reviewer moderation retire', roles: ['admin', 'reviewer'] },
  { name: 'admin-audit', label: 'Audit log', icon: ScrollText, keywords: 'admin history changes', roles: ['admin'] },
]
export const adminNav = (roles: string[] | null) => ADMIN_NAV.filter((n) => n.roles.some((r) => roles?.includes(r)))

