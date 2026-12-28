/**
 * What someone typed and the server has not confirmed yet, kept on this device
 * so that a lost connection or a closed page does not lose it.
 */
const PREFIX = 'unsaved:'

export function readUnsaved(name: string): Record<string, unknown> {
  try {
    return JSON.parse(localStorage.getItem(PREFIX + name) ?? '{}')
  } catch {
    return {}
  }
}

export function keepUnsaved(name: string, changes: object) {
  if (Object.keys(changes).length) {
    localStorage.setItem(PREFIX + name, JSON.stringify(changes))
  } else {
    localStorage.removeItem(PREFIX + name)
  }
}

/** For signing out: the next person on this device must not find it. */
export function forgetUnsaved() {
  Object.keys(localStorage)
    .filter((key) => key.startsWith(PREFIX))
    .forEach((key) => localStorage.removeItem(key))
}
