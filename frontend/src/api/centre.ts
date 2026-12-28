import type {
  MemberOverview,
  MemberPage,
  MemberReport,
  PaginatedResponse,
  Profile,
  ProfileStatus,
  StaffNote,
  Today,
} from '@/types'
import client from './client'
import { profilesApi } from './profiles'

/** Servers from before this page answer 404. Remove with them. */
async function ifKnown<T>(answer: Promise<T>): Promise<T | null> {
  try {
    return await answer
  } catch (error: any) {
    if (error?.response?.status === 404) return null
    throw error
  }
}

export interface MembersQuery {
  status?: ProfileStatus
  plan?: 'none'
  search?: string
  page: number
}

const NOBODY: MemberPage = { items: [], total: 0, page: 1, size: 20, pages: 1 }

function fromProfiles(page: PaginatedResponse<Profile>): MemberPage {
  return {
    ...page,
    items: page.items.map((p) => ({
      profile_id: p.id,
      name: p.full_name ?? '',
      date_of_birth: p.date_of_birth,
      city: p.city,
      status: p.status,
      created_at: p.created_at,
    })),
  }
}

export const centreApi = {
  /** Null from an older server, where nothing can wait. */
  today(): Promise<Today | null> {
    return ifKnown(client.get('/centre/today').then((r) => r.data))
  },

  /** An older server neither knows the plans nor filters by them. */
  async members({ plan, ...query }: MembersQuery): Promise<MemberPage> {
    const page = await ifKnown<MemberPage>(
      client.get('/centre/members', { params: { ...query, plan } }).then((r) => r.data),
    )
    if (page) return page
    // It does not know this status either, so nobody can have it.
    if (query.status === 'pending' || query.status === 'declined') return NOBODY
    return fromProfiles(await profilesApi.list({ ...query, size: 20 }))
  },

  /** Null from an older server. */
  member(profileId: string): Promise<MemberOverview | null> {
    return ifKnown(client.get(`/centre/members/${profileId}`).then((r) => r.data))
  },

  addNote(profileId: string, body: string): Promise<StaffNote> {
    return client.post(`/centre/members/${profileId}/notes`, { body }).then((r) => r.data)
  },

  removeNote(noteId: string): Promise<void> {
    return client.delete(`/centre/notes/${noteId}`).then(() => undefined)
  },

  async reports(status: 'open' | 'resolved'): Promise<{ items: MemberReport[]; total: number }> {
    const params = { status, size: 100 }
    const list = await ifKnown(client.get('/safety/reports', { params }).then((r) => r.data))
    return list ?? { items: [], total: 0 }
  },

  settle(reportId: string, note: string): Promise<MemberReport> {
    return client
      .patch(`/safety/reports/${reportId}`, { status: 'resolved', note: note || null })
      .then((r) => r.data)
  },
}
