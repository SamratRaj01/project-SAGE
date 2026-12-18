import type { Answer } from '../api/types'

export const found: Answer = {
  schema_version: '1.0',
  question: 'How much electricity did SNHU use?',
  model: 'scripted',
  answered_at: '2026-12-17T12:00:00Z',
  found: true,
  text: 'SNHU used about 12,900 MWh of electricity.',
  evidence: [
    {
      chunk_id: 'SNHU_STARS_2026_chunk_40',
      source: 'SNHU_STARS_2026',
      report_title: 'STARS Report',
      report_date: '2026-02-26',
      pages: [88],
      quote: 'Total electricity consumption: 12,886.625',
      passage: 'OP-5 Building Energy\nTotal electricity consumption: 12,886.625',
    },
  ],
}

export const notFound: Answer = {
  ...found,
  question: 'How many trees are on campus?',
  found: false,
  text: "The reports don't say.",
  evidence: [],
}
