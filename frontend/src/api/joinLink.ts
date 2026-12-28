import client from './client'

export interface JoinLink {
  enabled: boolean
  /** The centre's part of the address. */
  join_url_slug: string
}

export const joinLinkApi = {
  get(): Promise<JoinLink> {
    return client.get('/self-registration/status').then((r) => r.data)
  },
  set(enabled: boolean): Promise<JoinLink> {
    return client.put('/self-registration/status', { enabled }).then((r) => r.data)
  },
}
