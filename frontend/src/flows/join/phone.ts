/** The number as the server wants it, or null. Ten digits are taken as Indian. */
export function toPhone(typed: string): string | null {
  const digits = typed.replace(/[\s\-()]/g, '')
  const phone = /^0?[6-9]\d{9}$/.test(digits) ? `+91${digits.slice(-10)}` : digits
  return /^\+[1-9]\d{6,14}$/.test(phone) ? phone : null
}
