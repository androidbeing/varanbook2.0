import type { ListedMember } from '@/types'

const COLUMNS = ['full_name', 'phone', 'email', 'gender'] as const

const cell = (text: string | null) => `"${(text ?? '').replace(/"/g, '""')}"`

/** The members as the server reads them, if needed with a note for each. */
export function toCsv(members: ListedMember[], note?: (member: ListedMember) => string): string {
  const lines = members.map((member) =>
    [...COLUMNS.map((column) => member[column]), ...(note ? [note(member)] : [])].map(cell).join(','),
  )
  return [[...COLUMNS, ...(note ? ['what_to_fix'] : [])].join(','), ...lines, ''].join('\r\n')
}

export function download(csv: string, name: string) {
  // Excel reads Tamil letters only after this mark.
  const url = URL.createObjectURL(new Blob(['\ufeff', csv], { type: 'text/csv' }))
  const link = document.createElement('a')
  link.href = url
  link.download = name
  link.click()
  URL.revokeObjectURL(url)
}

export const SAMPLE =
  'full_name,phone,email,gender\r\nAnitha K,9876543210,anitha@example.com,female\r\nRaj M,9876543211,,male\r\n'
