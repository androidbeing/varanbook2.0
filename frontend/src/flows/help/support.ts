export const SUPPORT = 'support@varanbook.in'

/** A link that opens a new email to Varanbook. */
export const writeTo = (subject: string, body = '') =>
  `mailto:${SUPPORT}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`
