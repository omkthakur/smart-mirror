import type { Catalog, Job, KioskConfig, PhotoInfo, SessionInfo, ShareInfo } from './types';

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function parse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let msg = res.statusText || `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body?.detail === 'string') msg = body.detail;
      else if (Array.isArray(body?.detail)) msg = body.detail.map((d: { msg?: string }) => d.msg).join('; ');
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(res.status, msg);
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

async function request<T>(path: string, init: RequestInit = {}, token?: string | null): Promise<T> {
  const headers = new Headers(init.headers);
  if (token) headers.set('X-Session-Token', token);
  if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json');
  let res: Response;
  try {
    res = await fetch(path, { ...init, headers });
  } catch {
    throw new ApiError(0, 'Cannot reach the Smart Mirror server. Check that the backend is running.');
  }
  return parse<T>(res);
}

/** Customer-facing kiosk API. The session token is held in memory only (never persisted). */
export const kioskApi = {
  config: () => request<KioskConfig>('/api/kiosk/config'),
  catalog: () => request<Catalog>('/api/catalog'),
  createSession: () => request<SessionInfo>('/api/sessions', { method: 'POST' }),
  endSession: (token: string, keepShared = false) =>
    request<void>(`/api/sessions/me${keepShared ? '?keep_shared=true' : ''}`, { method: 'DELETE' }, token),
  uploadPhoto: (token: string, blob: Blob) => {
    const fd = new FormData();
    fd.append('file', blob, 'photo.jpg');
    return request<PhotoInfo>('/api/sessions/me/photo', { method: 'POST', body: fd }, token);
  },
  startTryOn: (token: string, body: { garment_id: number; variant_id: number; fabric_id: number | null }) =>
    request<Job>('/api/sessions/me/tryon', { method: 'POST', body: JSON.stringify(body) }, token),
  job: (token: string, id: string) => request<Job>(`/api/jobs/${id}`, {}, token),
  cancel: (token: string, id: string) => request<Job>(`/api/jobs/${id}/cancel`, { method: 'POST' }, token),
  retry: (token: string, id: string) => request<Job>(`/api/jobs/${id}/retry`, { method: 'POST' }, token),
  save: (token: string, id: string, saved: boolean) =>
    request<Job>(`/api/jobs/${id}/save`, { method: 'POST', body: JSON.stringify({ saved }) }, token),
  share: (token: string, jobIds: string[]) =>
    request<ShareInfo>('/api/sessions/me/share', { method: 'POST', body: JSON.stringify({ job_ids: jobIds }) }, token),
  revokeShare: (token: string, shareId: string) => request<void>(`/api/share/${shareId}/revoke`, { method: 'POST' }, token),
  /** Fetch a private image (photo / result) with the session header and return an object URL. */
  privateImage: async (token: string, path: string): Promise<string> => {
    const res = await fetch(path, { headers: { 'X-Session-Token': token }, cache: 'no-store' });
    if (!res.ok) throw new ApiError(res.status, 'Image unavailable');
    return URL.createObjectURL(await res.blob());
  },
};

/** Admin API: bearer token kept in sessionStorage for the browser tab only. */
const ADMIN_KEY = 'sm-admin-token';
export const adminToken = {
  get: () => sessionStorage.getItem(ADMIN_KEY),
  set: (t: string) => sessionStorage.setItem(ADMIN_KEY, t),
  clear: () => sessionStorage.removeItem(ADMIN_KEY),
};

export async function adminRequest<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const t = adminToken.get();
  if (t) headers.set('Authorization', `Bearer ${t}`);
  if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json');
  let res: Response;
  try {
    res = await fetch(`/api/admin${path}`, { ...init, headers });
  } catch {
    throw new ApiError(0, 'Cannot reach the Smart Mirror server.');
  }
  if (res.status === 401) adminToken.clear();
  return parse<T>(res);
}
