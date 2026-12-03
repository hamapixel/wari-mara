import {parseAmount,cashMoney} from './cash'
import type {Operator} from './MobileMoneyPanel'
export type Kind='deposit'|'withdrawal'|'commission'|'reversal'
export const operationLabels:Record<Kind,string>={deposit:'Dépôt',withdrawal:'Retrait',commission:'Commission créditée',reversal:'Contrepassation'}
export const operatorLabels:Record<Operator,string>={orange:'Orange Money',moov:'Moov Money',wave:'Wave'}
export type Operation={id:string;reference:string;account_id:string;account_reference:string;operator:Operator;session_id:string;kind:Kind;amount:number;client_name?:string;client_phone?:string;paid_amount?:number|null;has_debt_payments?:boolean;operator_reference:string;reason:string;actor:string;cash_delta:number;electronic_delta:number;cash_before:number;cash_after:number;electronic_before:number;electronic_after:number;reverses:string|null;reversed:boolean;reversal_reference:string|null;original_reference:string|null;business_date:string;date:string}
export type Summary={count:number;deposit:string;withdrawal:string;commission:string;reversal:string;cash_net:string;electronic_net:string;commission_net:string}
export type OperationPage={items:Operation[];summary:Summary;page:number;pages:number;total:number}
export type Report={organization:string;kiosk:string;kiosk_reference:string;start:string;end:string;filters:{kind:string;operator:string;state:string;q:string};summary:Summary;items:Operation[]}
export type Filters={q:string;kind:string;operator:string;state:string;start:string;end:string}
export const emptyFilters:Filters={q:'',kind:'all',operator:'all',state:'all',start:'',end:''}
export function todayBamako(){const parts=new Intl.DateTimeFormat('en-CA',{timeZone:'Africa/Bamako',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date());return ['year','month','day'].map(k=>parts.find(p=>p.type===k)?.value||'').join('-')}
export function signedMoney(value:number|string){return (BigInt(value)>0n?'+':'')+cashMoney(value)}
export function operationAmount(raw:string){const value=parseAmount(raw);if(value<=0)throw Error('Le montant doit être strictement positif.');return value}
export function operationDeltas(kind:Kind,amount:number,original?:Operation|null){if(kind==='deposit')return [amount,-amount];if(kind==='withdrawal')return [-amount,amount];if(kind==='commission')return [0,amount];if(!original)throw Error('Opération originale requise.');return [-original.cash_delta,-original.electronic_delta]}
export function previewBalances(kind:Kind,amount:number,cash:number,electronic:number,original?:Operation|null,paid=amount){const [normalCash,electronicDelta]=operationDeltas(kind,amount,original);const cashDelta=kind==='deposit'?paid:normalCash;const cashAfter=cash+cashDelta,electronicAfter=electronic+electronicDelta;return {cashDelta,electronicDelta,cashAfter,electronicAfter,valid:amount>0&&(kind!=='deposit'||(Number.isSafeInteger(paid)&&paid>=0&&paid<=amount))&&cashAfter>=0&&electronicAfter>=0&&cashAfter<=999999999999&&electronicAfter<=999999999999}}
export function normalizeReference(value:string){const normalized=value.trim().toUpperCase();if(normalized&&!/^[A-Z0-9][A-Z0-9 ._:/+\-]{0,99}$/.test(normalized))throw Error('Référence opérateur invalide (100 caractères maximum).');return normalized}
export function reportFilters(filters:Filters){if(!filters.start||!filters.end||filters.start>filters.end)throw Error('Choisissez une période de rapport valide.');return new URLSearchParams(filters).toString()}

// Present the direction explicitly without changing the signed accounting values.
export function movementDisplay(value:number|string,asset:'cash'|'electronic',net=false){
 const n=BigInt(value),amount=(n<0n?-n:n).toString()
 const label=asset==='cash'?(n>0n?(net?'Espèces : hausse nette':'Espèces reçues'):n<0n?(net?'Espèces : baisse nette':'Espèces remises'):'Espèces : aucun changement'):(n>0n?(net?'Solde électronique : hausse nette':'Solde électronique reçu'):n<0n?(net?'Solde électronique : baisse nette':'Solde électronique utilisé'):'Solde électronique : aucun changement')
 return {label,amount}
}

export function paidForDeposit(amount:number,mode:'full'|'partial'|'credit',raw:string){if(mode==='full')return amount;if(mode==='credit')return 0;const paid=parseAmount(raw);if(paid<=0||paid>=amount)throw Error('Saisissez un montant reçu inférieur au dépôt, ou choisissez Tout payé / À crédit.');return paid}
