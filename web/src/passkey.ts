import { publicApi, signedIn } from './api'
import type { SignedIn } from './api'

// Passkeys (server: src/api/passkeys.py). The browser does the work; this only turns its bytes into text and back.
export const canPasskey = typeof window !== 'undefined' && 'PublicKeyCredential' in window  // missing on plain http and very old browsers

export interface PasskeyOptions { challenge: string; rp: { id: string; name: string }; exclude: string[]; user: { id: string; name: string; displayName: string } }

export const toText = (b: ArrayBuffer): string => btoa(String.fromCharCode(...new Uint8Array(b))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')
export const toBytes = (s: string) => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/')), c => c.charCodeAt(0))

/** The person closed the browser's window, or it ran out of time: nothing to report. */
export const passkeyClosed = (e: unknown): boolean => e instanceof DOMException && (e.name === 'NotAllowedError' || e.name === 'AbortError')

export async function makePasskey(o: PasskeyOptions) {
  const c = await navigator.credentials.create({ publicKey: {
    challenge: toBytes(o.challenge), rp: o.rp, user: { ...o.user, id: toBytes(o.user.id) },
    pubKeyCredParams: [-7, -8, -257].map(alg => ({ type: 'public-key', alg })),
    excludeCredentials: o.exclude.map(id => ({ type: 'public-key', id: toBytes(id) })),
    authenticatorSelection: { residentKey: 'required', userVerification: 'required' }, timeout: 120_000,
  } }) as PublicKeyCredential
  const r = c.response as AuthenticatorAttestationResponse
  return { id: toText(c.rawId), client: toText(r.clientDataJSON), data: toText(r.getAuthenticatorData()), key: toText(r.getPublicKey()!) }
}

export async function loginPasskey(): Promise<void> {
  const o = await publicApi<{ challenge: string; rp_id: string }>('POST', '/login/passkey/options', {})
  const c = await navigator.credentials.get({ publicKey: { challenge: toBytes(o.challenge), rpId: o.rp_id, userVerification: 'required', timeout: 120_000 } }) as PublicKeyCredential
  const r = c.response as AuthenticatorAssertionResponse
  signedIn(await publicApi<SignedIn>('POST', '/login/passkey', { id: toText(c.rawId), client: toText(r.clientDataJSON), data: toText(r.authenticatorData), sig: toText(r.signature) }))
}
