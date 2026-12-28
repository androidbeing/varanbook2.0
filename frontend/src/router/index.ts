import { createRouter, createWebHistory, type RouteLocationNormalized } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

/** Who is signed in may still be loading when a page is opened by its address. */
async function isCentreStaff(): Promise<boolean> {
  const auth = useAuthStore()
  if (!auth.user) await auth.fetchMe()
  return auth.user?.role === 'admin'
}
const forStaff = async () => (await isCentreStaff()) || { name: 'dashboard' }
/** Sends staff from a page of members to their own. */
const staffTo =
  (path: (to: RouteLocationNormalized) => string) => async (to: RouteLocationNormalized) =>
    (await isCentreStaff()) ? path(to) : true

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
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
      path: '/privacy-policy',
      name: 'privacy-policy',
      component: () => import('@/views/PrivacyPolicyView.vue'),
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
          component: () => import('@/views/DashboardView.vue'),
          beforeEnter: staffTo(() => '/today'),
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
        {
          path: 'profiles',
          name: 'profiles',
          component: () => import('@/views/ProfilesView.vue'),
          beforeEnter: staffTo(() => '/members'),
        },
        {
          path: 'profiles/:id',
          name: 'profile-detail',
          component: () => import('@/views/ProfileDetailView.vue'),
          props: true,
          beforeEnter: staffTo((to) => `/members/${to.params.id}`),
        },
        {
          path: 'shortlisted',
          name: 'shortlisted',
          component: () => import('@/views/ShortlistedView.vue'),
        },
        {
          path: 'my-interests',
          name: 'my-interests',
          component: () => import('@/views/MyInterestsView.vue'),
        },
        {
          path: 'my-profile',
          name: 'my-profile',
          component: () => import('@/views/MyProfileView.vue'),
        },
        {
          path: 'admin/profile',
          name: 'admin-profile',
          component: () => import('@/views/AdminProfileView.vue'),
        },
        {
          path: 'admin/tenants',
          name: 'tenants',
          component: () => import('@/views/TenantsView.vue'),
        },
        {
          path: 'admin/tenants/new',
          name: 'create-tenant',
          component: () => import('@/views/CreateTenantView.vue'),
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
        {
          path: 'admin/shortlists',
          name: 'admin-shortlists',
          component: () => import('@/views/AdminShortlistsView.vue'),
          meta: { adminOnly: true },
        },
        {
          path: 'admin/membership',
          name: 'admin-membership',
          component: () => import('@/views/AdminMembershipView.vue'),
          meta: { adminOnly: true },
        },
        {
          path: 'membership',
          name: 'membership',
          component: () => import('@/views/MembershipPlansView.vue'),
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
