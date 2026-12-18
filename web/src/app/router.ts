import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

declare module 'vue-router' {
  /** `roles`: the page is shown only to holders of one of these access roles (the server enforces the same rule). */
  interface RouteMeta { public?: boolean; signedInToo?: boolean; title?: string; layout?: 'auth' | 'app'; roles?: ('admin' | 'reviewer')[] }
}

// Route-level code splitting: each page is its own chunk.
export const routes: RouteRecordRaw[] = [
  { path: '/login', name: 'login', component: () => import('@/pages/LoginPage.vue'), meta: { public: true, layout: 'auth', title: 'Sign in' } },
  { path: '/register', name: 'register', component: () => import('@/pages/RegisterPage.vue'), meta: { public: true, layout: 'auth', title: 'Create account' } },
  { path: '/forgot-password', name: 'forgot-password', component: () => import('@/pages/ForgotPasswordPage.vue'), meta: { public: true, layout: 'auth', title: 'Forgot password' } },
  { path: '/reset-password', name: 'reset-password', component: () => import('@/pages/ResetPasswordPage.vue'), meta: { public: true, signedInToo: true, layout: 'auth', title: 'Set a new password' } },
  { path: '/', name: 'dashboard', component: () => import('@/pages/DashboardPage.vue'), meta: { title: 'Dashboard' } },
  { path: '/skills', name: 'skills', component: () => import('@/pages/SkillsPage.vue'), meta: { title: 'Skill Explorer' } },
  { path: '/roadmap', name: 'roadmap', component: () => import('@/pages/RoadmapPage.vue'), meta: { title: 'Roadmap' } },
  { path: '/assessments', name: 'assessments', component: () => import('@/pages/AssessmentsPage.vue'), meta: { title: 'Assess & Learn' } },
  { path: '/assessments/:id', name: 'assessment-run', component: () => import('@/pages/AssessmentRunPage.vue'), meta: { title: 'Quiz' } },
  // old Diagnostic Study addresses
  { path: '/study', redirect: (to) => (typeof to.query.session === 'string' ? { name: 'assessment-run', params: { id: to.query.session }, query: {} } : { name: 'assessments', query: to.query }) },
  { path: '/study/learn', redirect: (to) => ({ name: 'assessments', query: typeof to.query.topic === 'string' ? { topic: to.query.topic } : {} }) },
  { path: '/study/learn/:id', name: 'study-learn', component: () => import('@/pages/StudyWorkspacePage.vue'), meta: { title: 'Study workspace' } },
  { path: '/tutor', name: 'tutor', component: () => import('@/pages/TutorPage.vue'), meta: { title: 'AI Tutor' } },
  { path: '/history', name: 'history', component: () => import('@/pages/HistoryPage.vue'), meta: { title: 'Content History' } },
  { path: '/history/:id', redirect: (to) => ({ name: 'study-learn', params: { id: to.params.id }, query: to.query }) },   // saved content opens in the workspace
  { path: '/analytics', name: 'analytics', component: () => import('@/pages/AnalyticsPage.vue'), meta: { title: 'Analytics' } },
  { path: '/admin', redirect: { name: 'admin-skills' } },
  { path: '/admin/users', name: 'admin-users', component: () => import('@/pages/admin/AdminUsersPage.vue'), meta: { title: 'Users', roles: ['admin'] } },
  { path: '/admin/users/:id', name: 'admin-user', component: () => import('@/pages/admin/AdminUserPage.vue'), meta: { title: 'User', roles: ['admin'] } },
  { path: '/admin/performance', name: 'admin-performance', component: () => import('@/pages/admin/AdminPerformancePage.vue'), meta: { title: 'Compare learners', roles: ['admin', 'reviewer'] } },
  { path: '/admin/performance/:id', name: 'admin-learner', component: () => import('@/pages/admin/AdminLearnerPage.vue'), meta: { title: 'Learner performance', roles: ['admin', 'reviewer'] } },
  { path: '/admin/submissions', name: 'admin-submissions', component: () => import('@/pages/admin/AdminSubmissionsPage.vue'), meta: { title: 'Submitted projects', roles: ['admin', 'reviewer'] } },
  { path: '/admin/skills', name: 'admin-skills', component: () => import('@/pages/admin/AdminSkillsPage.vue'), meta: { title: 'Manage skills', roles: ['admin', 'reviewer'] } },
  { path: '/admin/career-roles', name: 'admin-roles', component: () => import('@/pages/admin/AdminRolesPage.vue'), meta: { title: 'Career roles', roles: ['admin', 'reviewer'] } },
  { path: '/admin/courses', name: 'admin-courses', component: () => import('@/pages/admin/AdminCoursesPage.vue'), meta: { title: 'Courses', roles: ['admin', 'reviewer'] } },
  // { path: '/admin/questions', name: 'admin-questions', component: () => import('@/pages/admin/AdminQuestionsPage.vue'), meta: { title: 'Questions', roles: ['admin', 'reviewer'] } },
  { path: '/admin/audit', name: 'admin-audit', component: () => import('@/pages/admin/AdminAuditPage.vue'), meta: { title: 'Audit log', roles: ['admin'] } },
  { path: '/:pathMatch(.*)*', name: 'not-found', component: () => import('@/pages/NotFoundPage.vue'), meta: { title: 'Not found' } },
]

export function createAppRouter(history = createWebHistory()) {
  const router = createRouter({ history, routes, scrollBehavior: () => ({ top: 0 }) })
  router.beforeEach(async (to) => {
    const auth = useAuthStore()
    if (!to.meta.public && !auth.isAuthenticated) return { name: 'login', query: { redirect: to.fullPath } }
    if (to.meta.public && !to.meta.signedInToo && auth.isAuthenticated) return { name: 'dashboard' }
    if (to.meta.roles) {
      await auth.loadRoles(true)
      if (!to.meta.roles.some((r) => auth.roles?.includes(r))) return { name: 'dashboard' }
    }
  })
  router.afterEach((to) => { document.title = `${to.meta.title ?? 'LearnAI'} · LearnAI` })
  return router
}
