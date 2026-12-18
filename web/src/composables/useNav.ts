import { BookOpen, BarChart3, Bot, Briefcase, ClipboardCheck, FileQuestion, FolderCheck, History, LayoutDashboard, Map, Network, ScrollText, Trophy, Users, Wrench } from 'lucide-vue-next'
import type { Component } from 'vue'

export interface NavItem { name: string; label: string; icon: Component; keywords: string }
export const NAV: NavItem[] = [
  { name: 'dashboard', label: 'Dashboard', icon: LayoutDashboard, keywords: 'home overview readiness' },
  { name: 'skills', label: 'Skill Explorer', icon: Network, keywords: 'graph prerequisites proficiency' },
  { name: 'roadmap', label: 'Roadmap', icon: Map, keywords: 'plan milestones career goal replan' },
  { name: 'assessments', label: 'Assess & Learn', icon: ClipboardCheck, keywords: 'assessments quiz test exam diagnostic study topic flashcards content' },
  { name: 'tutor', label: 'AI Tutor', icon: Bot, keywords: 'chat ask help' },
  { name: 'history', label: 'Content History', icon: History, keywords: 'saved sessions generated content continue resume previous study guides' },
  { name: 'analytics', label: 'Analytics', icon: BarChart3, keywords: 'charts progress trends' },
]

export const ADMIN_NAV: (NavItem & { roles: string[] })[] = [
  { name: 'admin-users', label: 'Users', icon: Users, keywords: 'admin accounts disable delete roles', roles: ['admin'] },
  { name: 'admin-performance', label: 'Compare learners', icon: Trophy, keywords: 'admin reviewer performance ranking better compare', roles: ['admin', 'reviewer'] },
  { name: 'admin-submissions', label: 'Submitted projects', icon: FolderCheck, keywords: 'admin reviewer practical task submissions work', roles: ['admin', 'reviewer'] },
  { name: 'admin-skills', label: 'Manage skills', icon: Wrench, keywords: 'admin reviewer catalogue prerequisites', roles: ['admin', 'reviewer'] },
  { name: 'admin-roles', label: 'Career roles', icon: Briefcase, keywords: 'admin reviewer job requirements', roles: ['admin', 'reviewer'] },
  { name: 'admin-courses', label: 'Courses', icon: BookOpen, keywords: 'admin reviewer modules curriculum lessons', roles: ['admin', 'reviewer'] },
  // { name: 'admin-questions', label: 'Questions', icon: FileQuestion, keywords: 'admin reviewer moderation retire', roles: ['admin', 'reviewer'] },
  { name: 'admin-audit', label: 'Audit log', icon: ScrollText, keywords: 'admin history changes', roles: ['admin'] },
]
export const adminNav = (roles: string[] | null) => ADMIN_NAV.filter((n) => n.roles.some((r) => roles?.includes(r)))

