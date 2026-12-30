import type { StaffMember, StaffPerson } from '@/types'
import client from './client'
import { ifKnown } from './ifKnown'

export interface Invited {
  name: string
  phone?: string | null
  email?: string | null
  /** For the link. */
  token?: string
  /** An older server makes a password instead. */
  password?: string
}

/** An older server can only invite by email. */
export class NeedsEmail extends Error {}

/** The staff of the own centre, or of any centre for the platform's admin. */
export function staffApi(centreId?: string) {
  const base = centreId ? `/admin/tenants/${centreId}/staff` : '/centre/staff'
  const read = ({ data }: { data: { staff: StaffMember; token: string } }): Invited => ({
    name: data.staff.full_name,
    phone: data.staff.phone,
    email: data.staff.email,
    token: data.token,
  })
  return {
    /** Null from an older server. */
    list(): Promise<{ items: StaffMember[]; most: number } | null> {
      return ifKnown(client.get(base).then((r) => r.data))
    },

    async invite(person: StaffPerson): Promise<Invited> {
      const invited = await ifKnown(client.post(base, person).then(read))
      if (invited) return invited
      if (!person.email) throw new NeedsEmail()
      const { data } = await client.post('/users/admin', { ...person, tenant_id: centreId })
      return { name: person.full_name, ...person, password: data.temp_password }
    },

    inviteAgain(id: string): Promise<Invited> {
      return client.post(`${base}/${id}/invitation`).then(read)
    },

    turn(id: string, on: boolean): Promise<StaffMember> {
      return client.patch(`${base}/${id}`, { is_active: on }).then((r) => r.data)
    },
  }
}
