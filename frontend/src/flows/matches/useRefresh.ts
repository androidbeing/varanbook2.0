import { useQueryClient } from '@tanstack/vue-query'

const LISTS = ['matches', 'saved', 'waiting', 'sent', 'connected', 'messages', 'match']

/** Reads again whatever shows how two families stand. */
export function useRefresh() {
  const queries = useQueryClient()
  return () => Promise.all(LISTS.map((key) => queries.invalidateQueries({ queryKey: [key] })))
}
