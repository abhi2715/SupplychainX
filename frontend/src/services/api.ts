// Central API client: every request to the FastAPI backend goes through here.
const BASE = (import.meta.env.VITE_API_URL ?? '').replace(/\/$/, '')

export type Params = Record<string, string | number | boolean | null | undefined | (string | number)[]>

export function buildUrl(path: string, params: Params = {}): string {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (Array.isArray(value)) value.forEach((v) => query.append(key, String(v)))
    else if (value !== '' && value !== null && value !== undefined) query.set(key, String(value))
  }
  const qs = query.toString()
  return `${BASE}${path}${qs ? `?${qs}` : ''}`
}

async function parse<T>(response: Response): Promise<T> {
  if (response.ok) return response.json() as Promise<T>
  const body = await response.json().catch(() => null)
  const detail = body?.detail
  const message = Array.isArray(detail) ? detail.map((d: { msg: string }) => d.msg).join('; ') : detail
  throw new Error(message || `Request failed (${response.status})`)
}

export const apiGet = <T>(url: string, signal?: AbortSignal) => fetch(url, { signal }).then((r) => parse<T>(r))

export const updateInventory = (
  body: { changes: { product_id: number; warehouse_id: number; quantity_change: number }[]; reason?: string },
  apiKey: string,
) =>
  fetch(buildUrl('/api/inventory/update'), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...(apiKey ? { 'X-API-Key': apiKey } : {}) },
    body: JSON.stringify(body),
  }).then((r) => parse<{ updated: { previous_quantity: number; new_quantity: number; risk_level: string }[] }>(r))
