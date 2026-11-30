/** The same rules the server applies to a typed topic, checked early so the learner sees the problem while typing. */
export const normalizeTopic = (t: string) => t.replace(/\s+/g, ' ').trim()
export const topicError = (t: string): string | null => {
  const n = normalizeTopic(t)
  if (n.length < 2) return 'Enter a topic of at least two characters.'
  if (n.length > 80) return 'Topics can be at most 80 characters.'
  return /^[\p{L}\p{N} .+#&/'()-]+$/u.test(n) ? null : 'Use letters, numbers and spaces only.'
}
