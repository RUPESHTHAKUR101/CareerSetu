// One decimal at most: 48.35 reads as 48.4, and 80.0 as 80.
export const num = (v) => (typeof v === 'number' ? Math.round(v * 10) / 10 : v)

// Links from outside the app are only ever followed if they are real web links, never javascript: or data:.
export const safeUrl = (url) => (/^https?:\/\//i.test(url || '') ? url : null)
