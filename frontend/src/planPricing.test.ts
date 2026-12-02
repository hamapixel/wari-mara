import {describe,it,expect} from 'vitest'
import {annualPrice,validPrice,validQuota} from './planPricing'
describe('Tarification simplifiée',()=>{
 it('calcule douze mensualités ou des mois offerts',()=>{expect(annualPrice('3000',0)).toBe('36000');expect(annualPrice('3000',2)).toBe('30000')})
 it('refuse les tarifs non entiers, vides, gratuits ou excessifs',()=>{for(const x of ['', '0','-1','2.5','100000001'])expect(validPrice(x)).toBe(false);expect(annualPrice('100000000',0)).toBe('')})
 it('distingue zéro et illimité',()=>{expect(validQuota('')).toBe(true);expect(validQuota('0')).toBe(true);expect(validQuota('-1')).toBe(false);expect(validQuota('1.5')).toBe(false)})
})
