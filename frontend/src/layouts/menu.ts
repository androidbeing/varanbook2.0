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
 *
 * The addresses still open the present screens. Each flow changes its own line
 * when it replaces them.
 */
export const menus: Record<UserRole, MenuItem[]> = {
  member: [
    { label: 'home', icon: 'home', to: '/dashboard' },
    { label: 'matches', icon: 'search', to: '/profiles' },
    { label: 'interests', icon: 'heart', to: '/my-interests' },
    { label: 'profile', icon: 'user', to: '/my-profile' },
  ],
  admin: [
    { label: 'today', icon: 'today', to: '/dashboard' },
    { label: 'members', icon: 'people', to: '/profiles' },
    { label: 'approvals', icon: 'check', to: '/admin/approvals' },
    { label: 'addMembers', icon: 'plus', to: '/admin/onboard-members' },
    { label: 'interests', icon: 'heart', to: '/admin/shortlists' },
    { label: 'payments', icon: 'pay', to: '/admin/membership' },
    { label: 'settings', icon: 'settings', to: '/admin/profile' },
  ],
  super_admin: [
    { label: 'overview', icon: 'today', to: '/dashboard' },
    { label: 'centres', icon: 'building', to: '/admin/tenants' },
  ],
}
