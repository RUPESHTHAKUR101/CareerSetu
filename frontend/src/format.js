// Shared display formats.

// Scores everywhere: one decimal at most (75.89 -> "75.9", 70 -> "70").
export const fmtScore = (v) => (Math.round(Number(v) * 10) / 10).toFixed(1).replace(/\.0$/, '')

// A resume's display name: the student's label, else the file name, else a generic name.
export function resumeName(r, t) {
  return r?.label || r?.file_name || t(r?.source === 'text' ? 'resumes.written_profile' : 'resumes.untitled')
}
