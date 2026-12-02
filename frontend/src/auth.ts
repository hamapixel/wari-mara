export type Account = {
  id: string; first_name: string; last_name: string; phone: string;
  activity_name: string; kind: 'independent' | 'owner'; access: 'pending'; phone_verified: boolean;
}
export type Session = {user: Account | null; csrf_token: string}
export function normalizePhone(value: string): string {
  let phone = value.replace(/[\s.-]/g, '')
  if (phone.startsWith('00223')) phone = '+' + phone.slice(2)
  if (/^[0-9]{8}$/.test(phone)) phone = '+223' + phone
  if (!/^\+223[0-9]{8}$/.test(phone)) throw new Error('Saisissez un numéro malien de 8 chiffres.')
  return phone
}
async function readSession(response: Response): Promise<Session> {
  const result = await response.json().catch(() => null)
  if (!response.ok) throw new Error(typeof result?.message === 'string' ? result.message : 'Service indisponible. Veuillez réessayer.')
  if (!result || typeof result.csrf_token !== 'string' || !('user' in result)) throw new Error('Réponse du serveur invalide.')
  return result as Session
}
export async function fetchSession(signal?: AbortSignal): Promise<Session> {
  return readSession(await fetch('/api/v1/auth/session/', {credentials: 'same-origin', cache: 'no-store', signal}))
}
export async function submitAuth(action: 'register' | 'login' | 'logout', data: Record<string, string> = {}): Promise<Session> {
  const {csrf_token} = await fetchSession()
  return readSession(await fetch('/api/v1/auth/' + action + '/', {
    method: 'POST', credentials: 'same-origin', cache: 'no-store',
    headers: {'Content-Type': 'application/json', 'X-CSRFToken': csrf_token},
    body: JSON.stringify(data)
  }))
}
