import type { IconName } from '@/design/icons'
import type { UserRole } from '@/types'

export interface MenuItem {
  /** A key under `nav` in src/locales. */
  label: string
  icon: IconName
  to: string
}

/**
 * What each role sees in the main menu.
 */
export const menus: Record<UserRole, MenuItem[]> = {
  member: [
    { label: 'home', icon: 'home', to: '/home' },
    { label: 'matches', icon: 'search', to: '/profiles' },
    { label: 'interests', icon: 'heart', to: '/my-interests' },
    { label: 'profile', icon: 'user', to: '/my-profile' },
  ],
  admin: [
    { label: 'today', icon: 'today', to: '/today' },
    { label: 'members', icon: 'people', to: '/members' },
    { label: 'interests', icon: 'heart', to: '/interests' },
    { label: 'payments', icon: 'pay', to: '/payments' },
    { label: 'reports', icon: 'flag', to: '/reports' },
    { label: 'settings', icon: 'settings', to: '/settings' },
  ],
  super_admin: [
    { label: 'overview', icon: 'today', to: '/dashboard' },
    { label: 'centres', icon: 'building', to: '/admin/tenants' },
    { label: 'plans', icon: 'plan', to: '/admin/plans' },
    { label: 'activity', icon: 'clock', to: '/admin/activity' },
  ],
}
