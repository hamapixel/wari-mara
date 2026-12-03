export const denominations=[...([10000,5000,2000,1000,500].map(value=>({key:'note_'+value,value,kind:'note'}))),...([500,250,200,100,50,25,10,5,1].map(value=>({key:'coin_'+value,value,kind:'coin'})))]
export type Counts=Record<string,number>
export const emptyCounts=():Counts=>Object.fromEntries(denominations.map(d=>[d.key,0]))
export function parseAmount(raw:string){if(!/^[0-9]{1,12}$/.test(raw.trim()))throw Error('Saisissez un montant entier de 0 à 999 999 999 999 FCFA.');return Number(raw.trim())}
export function countedTotal(counts:Counts){let total=0;for(const d of denominations){const q=counts[d.key]??0;if(!Number.isInteger(q)||q<0||q>999999999)throw Error('Quantité invalide.');total+=q*d.value}if(!Number.isSafeInteger(total)||total>999999999999)throw Error('Montant maximal dépassé.');return total}
export const cashMoney=(n:number|string)=>new Intl.NumberFormat('fr-FR',{maximumFractionDigits:0}).format(typeof n==='string'?BigInt(n):n)+' FCFA'
export const cashDate=(s:string|null)=>s?new Date(s).toLocaleString('fr-FR',{timeZone:'Africa/Bamako'}):'—'
export const statusLabel={open:'Ouverte',balanced:'Équilibrée',pending:'Écart à valider',approved:'Écart validé',acknowledged:'Écart reconnu personnellement'} as const
export type CashRecord={id:string;reference:string;date:string;session_number?:number;kiosk_name:string;kiosk_reference:string;opening_amount:number;opening_note:string;opened_by:string;opened_at:string;incoming:number|string;outgoing:number|string;expected:number;counted:number|null;difference:number|null;counts:Counts;closing_note:string;closed_by:string|null;closed_at:string|null;approved_by:string|null;approved_at:string|null;approval_note:string;status:keyof typeof statusLabel;version:number;stale:boolean;can_move:boolean;can_close:boolean;can_approve:boolean;can_acknowledge?:boolean;self_acknowledged?:boolean;can_report:boolean}
export type CashReport={organization:string;session:CashRecord;entry_count:number}

export type DailyCashReport={organization:string;kiosk:string;kiosk_reference:string;date:string;sessions:{reference:string;session_number:number;opened_at:string;closed_at:string|null;opened_by:string;closed_by:string|null;opening_amount:number;opening_adjustment:number|string;opening_note:string;incoming:number|string;outgoing:number|string;expected:number;counted:number|null;difference:number|null;status:keyof typeof statusLabel}[];summary:{session_count:number;pending_count:number;has_open:boolean;first_opening:number;incoming:number|string;outgoing:number|string;reopening_adjustments:number|string;discrepancies:number|string;last_expected:number;last_counted:number|null;ending_balance:number}}
export type CashCurrent={today:string;session:CashRecord|null;previous_counted:number|null;can_open:boolean;can_reopen:boolean;previous_session_id:string|null;previous_reference:string|null}
export function cashOpeningLabel(current:Pick<CashCurrent,'can_reopen'>){return current.can_reopen?'Rouvrir la caisse':'Ouvrir la caisse'}
export function openingAmount(current:Pick<CashCurrent,'previous_counted'>|null){return current?.previous_counted==null?'':String(current.previous_counted)}

export const cashEntryLabel=(direction:'in'|'out',source?:string)=>source==='deposit'?'Dépôt client':source==='withdrawal'?'Retrait client':source==='reversal'?'Contrepassation':direction==='in'?'Ajout de fonds':'Retrait de fonds'
