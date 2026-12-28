import type { PaginatedResponse } from '@/types'
import client from './client'
import { ifKnown } from './ifKnown'

export type PairPlace = 'waiting' | 'accepted' | 'meeting' | 'fixed'
export interface PairPerson {
  profile_id: string
  name: string
}
export interface Pair {
  id: string
  sender: PairPerson
  recipient: PairPerson
  place: PairPlace
  note: string | null
  created_at: string
  updated_at: string
}
/** An older server knows only the first two places, and can change nothing. */
export type PairPage = PaginatedResponse<Pair> & { isOld?: boolean }

const OLD_STATUS: Partial<Record<PairPlace, string>> = { waiting: 'shortlisted', accepted: 'accepted' }

export const pairsApi = {
  async list(place: PairPlace, page: number): Promise<PairPage> {
    const params = { page, size: 10 }
    const known = await ifKnown<PairPage>(
      client.get('/centre/interests', { params: { ...params, place } }).then((r) => r.data),
    )
    if (known) return known

    const status = OLD_STATUS[place]
    if (!status) return { items: [], total: 0, page: 1, size: 10, pages: 1, isOld: true }
    const { data } = await client.get('/shortlists/admin/pairs', { params: { ...params, status } })
    const person = (p: { id: string; full_name: string | null }): PairPerson => ({
      profile_id: p.id,
      name: p.full_name ?? '',
    })
    return {
      ...data,
      isOld: true,
      items: data.items.map((pair: any) => ({
        ...pair,
        place,
        note: null, // the one it has is from the family
        sender: person(pair.from_profile),
        recipient: person(pair.to_profile),
      })),
    }
  },

  move(id: string, place: PairPlace, note: string): Promise<void> {
    return client.put(`/centre/interests/${id}/place`, { place, note: note || null }).then(() => undefined)
  },
}
