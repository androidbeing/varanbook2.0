import type { AddedMember, BulkCheck, NewMember } from '@/types'
import client from './client'
import { profilesApi } from './profiles'

interface BulkResult {
  rows: { row: number; status: 'created' | 'skipped' | 'error' }[]
}

function asForm(file: Blob, name: string): FormData {
  const form = new FormData()
  form.append('file', file, name)
  return form
}
const headers = { 'Content-Type': 'multipart/form-data' }

export const addingApi = {
  async add(person: NewMember): Promise<AddedMember> {
    const { data } = await client.post('/users/onboard', { ...person, join_step: 0 })
    // Older servers do not name the profile. Remove with them.
    const profile_id = data.profile_id ?? (await findProfile(data.user.id, person.full_name))
    return { profile_id, temp_password: data.temp_password }
  },

  /** Null from an older server, which cannot check. */
  async check(file: File): Promise<BulkCheck | null> {
    try {
      const form = asForm(file, file.name)
      return (await client.post('/users/onboard/bulk/check', form, { headers })).data
    } catch (error: any) {
      if ([404, 405].includes(error?.response?.status)) return null
      throw error
    }
  },

  addMany(csv: string): Promise<BulkResult> {
    const form = asForm(new Blob([csv], { type: 'text/csv' }), 'members.csv')
    return client.post('/users/onboard/bulk', form, { headers }).then((r) => r.data)
  },
}

async function findProfile(accountId: string, name: string): Promise<string | null> {
  const found = await profilesApi.list({ search: name, size: 100 }).catch(() => null)
  return found?.items.find((profile) => profile.user_id === accountId)?.id ?? null
}
