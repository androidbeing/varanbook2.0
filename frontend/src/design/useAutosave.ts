import { onBeforeUnmount, ref } from 'vue'
import { keepUnsaved, readUnsaved } from '@/plugins/unsaved'

export type SaveState = 'idle' | 'saving' | 'saved' | 'waiting' | 'refused'

const PAUSE = 700
const RETRY = 5000

/**
 * Saves changes a moment after the last one, in the order they were made.
 *
 * Until the server confirms them they stay on this device under `name`. Without
 * a connection it tries again by itself.
 */
export function useAutosave<T extends object>(
  name: string,
  send: (changes: Partial<T>) => Promise<unknown>,
) {
  const state = ref<SaveState>('idle')
  /** Changes from an earlier visit that never reached the server. */
  const unsent = readUnsaved(name) as Partial<T>

  let changes = { ...unsent }
  let timer: ReturnType<typeof setTimeout> | undefined
  let running: Promise<boolean> | undefined

  const isEmpty = () => Object.keys(changes).length === 0

  function later(delay: number) {
    clearTimeout(timer)
    timer = setTimeout(flush, delay)
  }

  function change(part: Partial<T>) {
    changes = { ...changes, ...part }
    keepUnsaved(name, changes)
    later(PAUSE)
  }

  /** Saves now. Returns whether everything has reached the server. */
  function flush(): Promise<boolean> {
    clearTimeout(timer)
    running ??= sendAll().finally(() => (running = undefined))
    return running
  }

  async function sendAll(): Promise<boolean> {
    while (!isEmpty()) {
      const sending = changes
      changes = {}
      state.value = 'saving'
      try {
        await send(sending)
        keepUnsaved(name, changes)
        state.value = 'saved'
      } catch (error: any) {
        changes = { ...sending, ...changes }
        const status = error?.response?.status
        if (status === 400 || status === 422) {
          // Sending the same again cannot help. The next change tries once more.
          keepUnsaved(name, {})
          state.value = 'refused'
        } else {
          state.value = 'waiting'
          later(RETRY)
        }
        return false
      }
    }
    return true
  }

  async function online() {
    // One that began without the connection still fails, so it goes first.
    await running
    await flush()
  }
  window.addEventListener('online', online)
  onBeforeUnmount(async () => {
    window.removeEventListener('online', online)
    await flush()
    clearTimeout(timer)
  })
  if (!isEmpty()) later(0)

  return { state, unsent, change, flush }
}
