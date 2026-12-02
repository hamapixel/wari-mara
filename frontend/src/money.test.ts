import { describe, expect, it } from 'vitest'
import { formatMoney } from './money'
describe('Montants FCFA', () => {
  it('formate les milliers', () => expect(formatMoney(200000).replace(/\s/g, ' ')).toBe('200 000 FCFA'))
  it('affiche zéro', () => expect(formatMoney(0)).toBe('0 FCFA'))
})
