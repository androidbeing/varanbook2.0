import { createRouter, createWebHistory, type RouteLocationNormalized } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import type { UserRole } from '@/types'

/** Who is signed in may still be loading when a page is opened by its address. */
async function role(): Promise<UserRole | undefined> {
  const auth = useAuthStore()
  if (!auth.user) await auth.fetchMe()
  return auth.user?.role
}
const HOMES: Partial<Record<UserRole, string>> = { admin: '/today', member: '/home' }
const forStaff = async () => (await role()) === 'admin' || { name: 'dashboard' }
const forPlatform = async () => (await role()) === 'super_admin' || { name: 'dashboard' }
/** For a page of members. Staff have their own for the same purpose. */
const forMembers = (staffPage: (to: RouteLocationNormalized) => string) => async (to: RouteLocationNormalized) => {
  const who = await role()
  return who === 'member' || (who === 'admin' ? staffPage(to) : { name: 'dashboard' })
}

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  scrollBehavior(to, from, saved) {
    if (saved) return saved
    // Beside the list of matches, only the open person changes.
    const besideList = to.name === 'profiles' && from.name === 'profiles' && window.innerWidth > 960
    return to.path === from.path || besideList ? false : { top: 0 }
  },
  routes: [
    {
      path: '/',
      name: 'landing',
      component: () => import('@/views/LandingView.vue'),
      meta: { public: true },
    },
    {
      path: '/login',
      name: 'login',
      component: () => import('@/flows/join/SignIn.vue'),
      meta: { public: true },
    },
    {
      path: '/forgot-password',
      name: 'forgot-password',
      component: () => import('@/views/ForgotPasswordView.vue'),
      meta: { public: true },
    },
    {
      path: '/reset-password',
      name: 'reset-password',
      component: () => import('@/views/ResetPasswordView.vue'),
      meta: { public: true },
    },
    {
      path: '/invitation',
      name: 'invitation',
      component: () => import('@/flows/staff/InvitationPage.vue'),
      meta: { public: true },
    },
    {
      path: '/privacy-policy',
      name: 'privacy-policy',
      component: () => import('@/views/PrivacyPolicyView.vue'),
      meta: { public: true },
    },
    {
      path: '/delete-account',
      name: 'delete-account',
      component: () => import('@/flows/help/DeleteAccount.vue'),
      meta: { public: true },
    },
    {
      path: '/child-safety',
      name: 'child-safety',
      component: () => import('@/flows/help/ChildSafety.vue'),
      meta: { public: true },
    },
    {
      path: '/join',
      name: 'welcome',
      component: () => import('@/flows/join/WelcomePage.vue'),
      meta: { public: true },
    },
    {
      path: '/join/:slug',
      name: 'join',
      component: () => import('@/flows/join/JoinCentre.vue'),
      props: true,
      meta: { public: true },
    },
    {
      // After signing in: on to what waits for this person.
      path: '/start',
      name: 'start',
      component: () => import('@/flows/join/StartPage.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/profile-steps/:step([1-5])',
      name: 'profile-steps',
      component: () => import('@/flows/join/ProfileSteps.vue'),
      props: (route) => ({ step: Number(route.params.step) }),
      meta: { requiresAuth: true },
    },
    {
      // The same steps, filled in by the centre's staff.
      path: '/members/:id/steps/:step([1-5])',
      name: 'member-steps',
      component: () => import('@/flows/join/ProfileSteps.vue'),
      props: (route) => ({ id: route.params.id, step: Number(route.params.step) }),
      beforeEnter: forStaff,
      meta: { requiresAuth: true },
    },
    {
      path: '/profile-sent',
      name: 'profile-sent',
      component: () => import('@/flows/join/ProfileSent.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/',
      component: () => import('@/layouts/AppLayout.vue'),
      meta: { requiresAuth: true },
      children: [
        {
          path: 'dashboard',
          name: 'dashboard',
          component: () => import('@/flows/admin/OverviewPage.vue'),
          beforeEnter: async () => HOMES[(await role()) ?? 'super_admin'] ?? true,
          meta: { redesigned: true },
        },
        {
          path: 'home',
          name: 'home',
          component: () => import('@/flows/matches/HomePage.vue'),
          beforeEnter: forMembers(() => '/today'),
          meta: { redesigned: true },
        },
        {
          path: 'today',
          name: 'today',
          component: () => import('@/flows/today/TodayPage.vue'),
          beforeEnter: forStaff,
          meta: { redesigned: true },
        },
        {
          path: 'centre-setup',
          name: 'centre-setup',
          component: () => import('@/flows/today/SetupPage.vue'),
          beforeEnter: forStaff,
          meta: { redesigned: true },
        },
        {
          path: 'members',
          name: 'members',
          component: () => import('@/flows/today/MembersPage.vue'),
          beforeEnter: forStaff,
          meta: { redesigned: true },
        },
        {
          path: 'members/add',
          name: 'add-member',
          component: () => import('@/flows/adding/AddMember.vue'),
          beforeEnter: forStaff,
          meta: { redesigned: true },
        },
        {
          path: 'members/import',
          name: 'import-members',
          component: () => import('@/flows/adding/ImportMembers.vue'),
          beforeEnter: forStaff,
          meta: { redesigned: true },
        },
        {
          path: 'members/:id',
          name: 'member',
          component: () => import('@/flows/today/MemberPage.vue'),
          props: true,
          beforeEnter: forStaff,
          meta: { redesigned: true },
        },
        {
          path: 'reports',
          name: 'reports',
          component: () => import('@/flows/today/ReportsPage.vue'),
          beforeEnter: forStaff,
          meta: { redesigned: true },
        },
        { path: 'profiles/saved', redirect: '/my-interests?tab=saved' },
        {
          // With somebody's id, that person is open too.
          path: 'profiles/:id?',
          name: 'profiles',
          component: () => import('@/flows/matches/MatchesPage.vue'),
          props: true,
          beforeEnter: forMembers(({ params }) => (params.id ? `/members/${params.id}` : '/members')),
          meta: { redesigned: true },
        },
        { path: 'shortlisted', redirect: '/my-interests' },
        {
          path: 'my-interests',
          name: 'my-interests',
          component: () => import('@/flows/matches/InterestsPage.vue'),
          beforeEnter: forMembers(() => '/interests'),
          meta: { redesigned: true },
        },
        {
          path: 'my-interests/:id',
          name: 'connection',
          component: () => import('@/flows/matches/ConnectionPage.vue'),
          props: true,
          beforeEnter: forMembers(({ params }) => `/members/${params.id}`),
          meta: { redesigned: true },
        },
        {
          path: 'messages',
          name: 'messages',
          component: () => import('@/flows/matches/MessagesPage.vue'),
          beforeEnter: forMembers(() => '/today'),
          meta: { redesigned: true },
        },
        {
          path: 'my-profile',
          name: 'my-profile',
          component: () => import('@/views/MyProfileView.vue'),
        },
        { path: 'admin/profile', redirect: '/settings' },
        {
          path: 'settings/:part?',
          name: 'settings',
          component: () => import('@/flows/settings/SettingsPage.vue'),
          props: true,
          beforeEnter: forStaff,
          meta: { redesigned: true },
        },
        {
          path: 'admin/tenants',
          name: 'centres',
          component: () => import('@/flows/admin/CentresPage.vue'),
          beforeEnter: forPlatform,
          meta: { redesigned: true },
        },
        {
          path: 'admin/tenants/new',
          name: 'new-centre',
          component: () => import('@/flows/admin/NewCentre.vue'),
          beforeEnter: forPlatform,
          meta: { redesigned: true },
        },
        {
          path: 'admin/tenants/:id',
          name: 'centre',
          component: () => import('@/flows/admin/CentrePage.vue'),
          props: true,
          beforeEnter: forPlatform,
          meta: { redesigned: true },
        },
        {
          path: 'admin/tenants/:id/details',
          name: 'centre-details',
          component: () => import('@/flows/admin/ChangeDetails.vue'),
          props: true,
          beforeEnter: forPlatform,
          meta: { redesigned: true },
        },
        {
          path: 'admin/tenants/:id/package',
          name: 'centre-package',
          component: () => import('@/flows/admin/ChangePackage.vue'),
          props: true,
          beforeEnter: forPlatform,
          meta: { redesigned: true },
        },
        {
          path: 'admin/tenants/:id/staff',
          name: 'centre-staff',
          component: () => import('@/flows/admin/InviteStaff.vue'),
          props: true,
          beforeEnter: forPlatform,
          meta: { redesigned: true },
        },
        {
          path: 'admin/tenants/:id/turn-off',
          name: 'turn-off-centre',
          component: () => import('@/flows/admin/TurnOffCentre.vue'),
          props: true,
          beforeEnter: forPlatform,
          meta: { redesigned: true },
        },
        {
          path: 'admin/plans',
          name: 'plans',
          component: () => import('@/flows/admin/PlansPage.vue'),
          beforeEnter: forPlatform,
          meta: { redesigned: true },
        },
        {
          path: 'admin/plans/:id',
          name: 'plan',
          component: () => import('@/flows/admin/PlanPage.vue'),
          props: true,
          beforeEnter: forPlatform,
          meta: { redesigned: true },
        },
        {
          path: 'admin/activity',
          name: 'activity',
          component: () => import('@/flows/admin/ActivityPage.vue'),
          beforeEnter: forPlatform,
          meta: { redesigned: true },
        },
        {
          path: 'admin/onboard-members',
          name: 'onboard-members',
          component: () => import('@/views/OnboardMembersView.vue'),
          meta: { adminOnly: true },
        },
        {
          path: 'admin/approvals',
          // The address in emails and bookmarks from before the member pages.
          redirect: '/members?show=pending',
        },
        { path: 'admin/shortlists', redirect: '/interests' },
        {
          path: 'interests',
          name: 'pairs',
          component: () => import('@/flows/pairs/PairsPage.vue'),
          beforeEnter: forStaff,
          meta: { redesigned: true },
        },
        { path: 'admin/membership', redirect: '/payments' },
        {
          path: 'payments',
          name: 'payments',
          component: () => import('@/flows/payments/PaymentsPage.vue'),
          beforeEnter: forStaff,
          meta: { redesigned: true },
        },
        {
          path: 'payments/prices',
          name: 'prices',
          component: () => import('@/flows/payments/PricesPage.vue'),
          beforeEnter: forStaff,
          meta: { redesigned: true },
        },
        {
          path: 'payments/cash',
          name: 'cash-payment',
          component: () => import('@/flows/payments/CashPayment.vue'),
          beforeEnter: forStaff,
          meta: { redesigned: true },
        },
        {
          path: 'payments/:id',
          name: 'payment',
          component: () => import('@/flows/payments/CheckPayment.vue'),
          props: true,
          beforeEnter: forStaff,
          meta: { redesigned: true },
        },
        {
          path: 'membership',
          name: 'membership',
          component: () => import('@/flows/payments/MyPlan.vue'),
          beforeEnter: forMembers(() => '/payments'),
          meta: { redesigned: true },
        },
        {
          path: 'membership/plans',
          name: 'choose-plan',
          component: () => import('@/flows/payments/ChoosePlan.vue'),
          beforeEnter: forMembers(() => '/payments/prices'),
          meta: { redesigned: true },
        },
        {
          path: 'membership/pay/:id',
          name: 'pay',
          component: () => import('@/flows/payments/PayPage.vue'),
          props: true,
          beforeEnter: forMembers(() => '/payments'),
          meta: { redesigned: true },
        },
        {
          path: 'change-password',
          name: 'change-password',
          component: () => import('@/views/ChangePasswordView.vue'),
          // Fills the page itself, in the new look.
          meta: { redesigned: true },
        },
      ],
    },
    {
      path: '/:pathMatch(.*)*',
      name: 'not-found',
      component: () => import('@/views/NotFoundView.vue'),
      meta: { public: true },
    },
  ],
})

// Navigation guard
router.beforeEach((to) => {
  const auth = useAuthStore()

  // Authenticated users visiting landing or login → go to what waits for them
  if ((to.name === 'landing' || to.name === 'login') && auth.isAuthenticated) {
    return { name: 'start' }
  }

  // Protected routes require auth → redirect to landing
  if (to.meta.requiresAuth && !auth.isAuthenticated) {
    return { name: 'landing' }
  }
})

export default router
