import { useEffect } from 'react';
import { adminRequest } from '../api/client';
import { Card, ErrorText, useAdminData } from './common';

interface Provider {
  name: string;
  label: string;
  available: boolean;
  reason: string;
  licence: string;
  commercial_use: boolean;
  kind: string;
  details: Record<string, unknown>;
}
interface SystemInfo {
  active_provider: string;
  providers: Provider[];
  jobs: Record<string, number>;
  typical_seconds: number | null;
  active_sessions: number;
  disk_free_gb: number;
  settings: Record<string, string | number>;
}
interface JobRow {
  id: string;
  status: string;
  garment_name: string;
  provider: string;
  error: string | null;
  attempts: number;
  created_at: string;
  total_seconds: number | null;
}
interface EventRow {
  id: number;
  level: string;
  source: string;
  message: string;
  created_at: string;
}

const fmt = (iso: string) => new Date(iso).toLocaleString([], { dateStyle: 'short', timeStyle: 'medium' });

export function Overview() {
  const sys = useAdminData<SystemInfo>('/system');
  const jobs = useAdminData<JobRow[]>('/jobs?limit=25');
  const events = useAdminData<EventRow[]>('/events?limit=40');
  useEffect(() => {
    const t = setInterval(() => {
      sys.reload();
      jobs.reload();
    }, 10_000);
    return () => clearInterval(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div className="space-y-6">
      <h1 className="font-display text-3xl">Overview</h1>
      <ErrorText>{sys.error}</ErrorText>
      {sys.data && (
        <div className="grid grid-cols-4 gap-4">
          {[
            ['Active provider', sys.data.active_provider],
            ['Typical generation', sys.data.typical_seconds ? `${Math.round(sys.data.typical_seconds)} s` : '—'],
            ['Open sessions', sys.data.active_sessions],
            ['Disk free', `${sys.data.disk_free_gb} GB`],
          ].map(([k, v]) => (
            <div key={k} className="rounded-2xl border border-line bg-panel p-4">
              <div className="text-xs tracking-wide text-mute uppercase">{k}</div>
              <div className="mt-1 text-2xl">{v}</div>
            </div>
          ))}
        </div>
      )}
      <Card title="AI try-on providers" actions={<button className="admin-btn-ghost" onClick={sys.reload}>Refresh</button>}>
        <div className="divide-y divide-line">
          {sys.data?.providers.map((p) => (
            <div key={p.name} className="flex items-start gap-4 py-3 text-sm">
              <span className={`mt-1 h-2.5 w-2.5 shrink-0 rounded-full ${p.available ? 'bg-ok' : 'bg-danger'}`} />
              <div className="min-w-0 flex-1">
                <div className="font-medium">
                  {p.label} {sys.data?.active_provider === p.name && <span className="ml-2 rounded bg-gold/20 px-1.5 text-xs text-gold">active</span>}
                </div>
                <div className="text-mute">{p.reason}</div>
                <div className="text-xs text-faint">
                  {p.licence} · {p.commercial_use ? 'commercial use permitted' : 'NOT licensed for commercial use'}
                  {typeof p.details?.device === 'string' && ` · ${p.details.device}`}
                </div>
              </div>
            </div>
          ))}
        </div>
        <p className="mt-3 text-xs text-faint">Choose the provider with SM_TRYON_PROVIDER in backend/.env (leffa | catvton | fashn).</p>
      </Card>
      <div className="grid grid-cols-2 gap-6">
        <Card title="Recent try-ons">
          <div className="max-h-[420px] overflow-y-auto text-sm">
            {jobs.data?.length === 0 && <div className="text-mute">No try-ons yet.</div>}
            {jobs.data?.map((j) => (
              <div key={j.id} className="border-b border-line py-2">
                <div className="flex justify-between gap-2">
                  <span className="truncate">{j.garment_name}</span>
                  <span className={j.status === 'succeeded' ? 'text-ok' : j.status === 'failed' ? 'text-danger' : 'text-gold'}>{j.status}</span>
                </div>
                <div className="text-xs text-faint">
                  {fmt(j.created_at)} · {j.provider || '—'} {j.total_seconds ? `· ${j.total_seconds}s` : ''} {j.attempts > 1 ? `· ${j.attempts} attempts` : ''}
                </div>
                {j.error && <div className="text-xs text-[#f3c5c0]">{j.error}</div>}
              </div>
            ))}
          </div>
        </Card>
        <Card
          title="System events & errors"
          actions={
            <button
              className="admin-btn-ghost"
              onClick={async () => {
                await adminRequest('/purge', { method: 'POST' });
                events.reload();
                sys.reload();
              }}
            >
              Purge expired now
            </button>
          }
        >
          <div className="max-h-[420px] overflow-y-auto text-sm">
            {events.data?.length === 0 && <div className="text-mute">No events.</div>}
            {events.data?.map((e) => (
              <div key={e.id} className="border-b border-line py-2">
                <div className="text-xs text-faint">
                  {fmt(e.created_at)} · <span className={e.level === 'error' ? 'text-danger' : e.level === 'warn' ? 'text-gold' : ''}>{e.level}</span> · {e.source}
                </div>
                <div>{e.message}</div>
              </div>
            ))}
          </div>
        </Card>
      </div>
      {sys.data && (
        <Card title="Configuration (read-only)">
          <dl className="grid grid-cols-2 gap-2 text-sm">
            {Object.entries(sys.data.settings).map(([k, v]) => (
              <div key={k} className="flex gap-3">
                <dt className="text-mute">{k}</dt>
                <dd>{String(v)}</dd>
              </div>
            ))}
          </dl>
        </Card>
      )}
    </div>
  );
}
