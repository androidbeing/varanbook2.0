import type {
  InterestAllowance,
  Match,
  MatchInterest,
  MatchPage,
  Message,
  SavedMatch,
  ShortlistEntry,
} from '@/types'
import client from './client'
import { ifKnown } from './ifKnown'
import { profilesApi } from './profiles'
import { shortlistApi } from './shortlist'

type Value = string | number | boolean | string[] | undefined
export type MatchesQuery = Record<string, Value> & { search?: string; page: number; size: number }

// A list is sent as a=1&a=2, which is how the server reads it.
const paramsSerializer = { indexes: null }

function asInterest(entry: ShortlistEntry | undefined, sent: boolean): MatchInterest | null {
  return entry ? { ...entry, sent } : null
}

async function fromProfiles({ search, page, size }: MatchesQuery): Promise<MatchPage> {
  const [list, sent] = await Promise.all([
    profilesApi.list({ search, page, size }),
    shortlistApi.sent(),
  ])
  return {
    ...list,
    basic: true,
    items: list.items.map((profile) => ({
      profile,
      fit: [],
      interest: asInterest(sent.items.find((i) => i.to_profile_id === profile.id), true),
    })),
  }
}

async function fromProfile(id: string): Promise<Match> {
  const [profile, sent, received] = await Promise.all([
    profilesApi.get(id),
    shortlistApi.sent(),
    shortlistApi.receivedInterests(1, 100),
  ])
  const theirs = received.items.find((i) => i.profile.id === id)
  const mine = asInterest(sent.items.find((i) => i.to_profile_id === id), true)
  return {
    profile,
    fit: [],
    interest:
      theirs && mine?.status !== 'accepted' && theirs.status !== 'rejected'
        ? { ...theirs, id: theirs.shortlist_id, sent: false }
        : mine,
  }
}

export const matchesApi = {
  async list(query: MatchesQuery): Promise<MatchPage> {
    const page = await ifKnown<MatchPage>(
      client.get('/matches', { params: query, paramsSerializer }).then((r) => r.data),
    )
    return page ?? fromProfiles(query)
  },

  async get(profileId: string): Promise<Match> {
    const match = await ifKnown<Match>(client.get(`/matches/${profileId}`).then((r) => r.data))
    // Whoever cannot be found is not found by the older address either.
    return match ?? fromProfile(profileId)
  },

  /** Null from an older server, which says so only when an interest is sent. */
  allowance(): Promise<InterestAllowance | null> {
    return ifKnown(client.get('/matches/allowance').then((r) => r.data))
  },

  /** What happened lately, the newest first. Null from an older server. */
  messages(): Promise<Message[] | null> {
    return ifKnown(client.get('/messages').then((r) => r.data))
  },

  /** Null from an older server. */
  saved(): Promise<SavedMatch[] | null> {
    return ifKnown(client.get('/saved').then((r) => r.data))
  },

  setSaved(profileId: string, saved: boolean): Promise<void> {
    const path = `/saved/${profileId}`
    return (saved ? client.put(path) : client.delete(path)).then(() => undefined)
  },

  report(profileId: string, reason: string, details: string): Promise<void> {
    return client
      .post('/safety/reports', { profile_id: profileId, reason, details: details || null })
      .then(() => undefined)
  },

  block(profileId: string): Promise<void> {
    return client.post('/safety/blocks', { profile_id: profileId }).then(() => undefined)
  },
}
