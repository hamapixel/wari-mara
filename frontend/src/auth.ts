export type Account = {
  id: string; first_name: string; last_name: string; phone: string;
  activity_name: string; kind: 'independent' | 'owner' | 'employee'; employee_login?:string; must_change_password?:boolean; access: 'pending'; phone_verified: boolean; email: string; email_verified: boolean; mfa_enabled: boolean;
}
export type Session = {user: Account | null; csrf_token: string; message?: string; enrollment_key?: string}
export function normalizePhone(value: string): string {
  let phone = value.replace(/[\s.-]/g, '')
  if (phone.startsWith('00223')) phone = '+' + phone.slice(2)
  if (/^[0-9]{8}$/.test(phone)) phone = '+223' + phone
  if (!/^\+223[0-9]{8}$/.test(phone)) throw new Error('Saisissez un numéro malien de 8 chiffres.')
  return phone
}
export class AuthError extends Error {
  constructor(message: string, public code?: string) { super(message); this.name = 'AuthError' }
}
async function readSession(response: Response): Promise<Session> {
  const result = await response.json().catch(() => null)
  if (!response.ok) throw new AuthError(typeof result?.message === 'string' ? result.message : 'Service indisponible. Veuillez réessayer.', typeof result?.code === 'string' ? result.code : undefined)
  if (!result || typeof result.csrf_token !== 'string' || !('user' in result)) throw new Error('Réponse du serveur invalide.')
  return result as Session
}
export async function fetchSession(signal?: AbortSignal): Promise<Session> {
  return readSession(await fetch('/api/v1/auth/session/', {credentials: 'same-origin', cache: 'no-store', signal}))
}
export async function submitAuth(action: 'register' | 'login' | 'logout' | 'email/send' | 'email/confirm' | 'phone/confirm' | 'reset/send' | 'reset/confirm' | 'mfa/start' | 'mfa/confirm' | 'employee/password', data: Record<string, string> = {}): Promise<Session> {
  const {csrf_token} = await fetchSession()
  return readSession(await fetch('/api/v1/auth/' + action + '/', {
    method: 'POST', credentials: 'same-origin', cache: 'no-store',
    headers: {'Content-Type': 'application/json', 'X-CSRFToken': csrf_token},
    body: JSON.stringify(data)
  }))
}

// Navigation only: the server validates MFA and professional permissions independently.
export function opensProfessionalSpace(account:Account|null):boolean {
  if(!account)return false
  if(account.kind==='employee')return account.must_change_password===false
  return (account.kind==='owner'||account.kind==='independent')&&account.phone_verified===true&&account.mfa_enabled===true
}
export function completedFounderSecurity(previous:Account|null,next:Account):boolean {
  return previous!==null&&previous.id===next.id&&next.kind!=='employee'&&!opensProfessionalSpace(previous)&&opensProfessionalSpace(next)
}

export function normalizeEmployeeLogin(raw:string){const value=raw.trim().toUpperCase();return /^WM-[0-9A-F]{10}$/.test(value)?value:normalizePhone(value)}
