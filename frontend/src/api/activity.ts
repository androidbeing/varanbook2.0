import type { Activity, PaginatedResponse } from '@/types'
import client from './client'
import { ifKnown } from './ifKnown'

export const activityApi = {
  /** Null from an older server. */
  list(query: { page: number; days: number; centre_id?: string }): Promise<PaginatedResponse<Activity> | null> {
    return ifKnown(client.get('/admin/activity', { params: { size: 20, ...query } }).then((r) => r.data))
  },
}
