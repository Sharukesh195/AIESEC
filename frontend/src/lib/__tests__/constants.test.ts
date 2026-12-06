import { describe, expect, it } from 'vitest'
import { ARCHETYPE_NAMES, LIKERT_OPTIONS, MINI_IPIP_QUESTIONS } from '../constants'

describe('Beyond the Bio frontend constants', () => {
  it('contains all 12 Mini-IPIP items in exact order without trait labels', () => {
    expect(MINI_IPIP_QUESTIONS).toHaveLength(12)
    expect(MINI_IPIP_QUESTIONS[0]).toEqual({ id: 'q1', text: 'Am the life of the party.' })
    expect(MINI_IPIP_QUESTIONS[11]).toEqual({ id: 'q12', text: 'Do not have a good imagination.' })
  })

  it('has 5 Likert options and 8 archetypes', () => {
    expect(LIKERT_OPTIONS).toHaveLength(5)
    expect(ARCHETYPE_NAMES).toHaveLength(8)
  })
})
