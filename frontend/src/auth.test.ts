import { describe, expect, it } from 'vitest'
import { normalizePhone } from './auth'
describe('Numéros maliens', () => {
  it.each(['70123456', '70 12 34 56', '+223 70 12 34 56', '0022370123456'])('normalise %s', value => expect(normalizePhone(value)).toBe('+22370123456'))
  it.each(['123', '+22170123456', '7012345x', '+223701234567'])('rejette %s', value => expect(() => normalizePhone(value)).toThrow())
})
