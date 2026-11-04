// The backend's two decimals at most, so a number on screen never differs from the stored one: 48.35 stays 48.35, 80.0 reads as 80.
export const num = (v) => (typeof v === 'number' ? Math.round(v * 100) / 100 : v)

// Links from outside the app are only ever followed if they are real web links, never javascript: or data:.
export const safeUrl = (url) => (/^https?:\/\//i.test(url || '') ? url : null)
