export const MAX_PRICE=100000000
export function annualPrice(monthly:string,freeMonths:number):string{
 const n=Number(monthly)
 return monthly.trim()!==''&&Number.isInteger(n)&&n>0&&Number.isInteger(freeMonths)&&freeMonths>=0&&freeMonths<=3&&n*(12-freeMonths)<=MAX_PRICE?String(n*(12-freeMonths)):''
}
export function validPrice(value:string){const n=Number(value);return value.trim()!==''&&Number.isInteger(n)&&n>0&&n<=MAX_PRICE}
export function validQuota(value:string){const n=Number(value);return value===''||(Number.isInteger(n)&&n>=0&&n<=10000)}
