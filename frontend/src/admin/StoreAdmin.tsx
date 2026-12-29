import { useEffect, useState } from 'react';
import { adminRequest } from '../api/client';
import type { StoreInfo } from '../api/types';
import { Card, ErrorText, Field, useAdminData } from './common';

export function StoreAdmin() {
  const { data, error, setData } = useAdminData<StoreInfo>('/store');
  const [form, setForm] = useState<StoreInfo | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => setForm(data), [data]);
  if (!form) return <ErrorText>{error}</ErrorText>;

  const save = async () => {
    setErr(null);
    setMsg(null);
    try {
      const s = await adminRequest<StoreInfo>('/store', { method: 'PUT', body: JSON.stringify(form) });
      setData(s);
      setMsg('Saved. The kiosk picks up changes within 5 minutes or on reload.');
    } catch (e) {
      setErr((e as Error).message);
    }
  };
  const uploadLogo = async (f: File | undefined) => {
    if (!f) return;
    const fd = new FormData();
    fd.append('file', f);
    try {
      setData(await adminRequest<StoreInfo>('/store/logo', { method: 'POST', body: fd }));
    } catch (e) {
      setErr((e as Error).message);
    }
  };
  const set = (k: keyof StoreInfo, v: unknown) => setForm({ ...form, [k]: v } as StoreInfo);

  return (
    <div className="max-w-3xl space-y-6">
      <h1 className="font-display text-3xl">Branding & kiosk</h1>
      <ErrorText>{error || err}</ErrorText>
      {msg && <div className="text-sm text-ok">{msg}</div>}
      <Card title="Brand">
        <div className="grid grid-cols-2 gap-4">
          <Field label="Store name">
            <input className="admin-input" value={form.name} onChange={(e) => set('name', e.target.value)} />
          </Field>
          <Field label="Tagline">
            <input className="admin-input" value={form.tagline} onChange={(e) => set('tagline', e.target.value)} />
          </Field>
          <Field label="Accent colour">
            <div className="flex gap-2">
              <input type="color" className="h-10 w-14 rounded-lg border border-line bg-panel-2" value={form.accent_color} onChange={(e) => set('accent_color', e.target.value)} />
              <input className="admin-input" value={form.accent_color} onChange={(e) => set('accent_color', e.target.value)} />
            </div>
          </Field>
          <Field label="Logo" hint="PNG with transparency works best.">
            <div className="flex items-center gap-3">
              {form.logo_url && <img src={form.logo_url} alt="" className="h-10 w-auto rounded bg-panel-2 p-1" />}
              <input type="file" accept="image/png,image/jpeg,image/webp" className="text-xs text-mute" onChange={(e) => uploadLogo(e.target.files?.[0])} />
            </div>
          </Field>
        </div>
      </Card>
      <Card title="Welcome screen">
        <div className="space-y-3">
          <Field label="Headline">
            <input className="admin-input" value={form.welcome_title} onChange={(e) => set('welcome_title', e.target.value)} />
          </Field>
          <Field label="Introduction">
            <textarea className="admin-input" rows={2} value={form.welcome_subtitle} onChange={(e) => set('welcome_subtitle', e.target.value)} />
          </Field>
        </div>
      </Card>
      <Card title="Kiosk behaviour">
        <div className="grid grid-cols-3 gap-4">
          <Field label="Idle timeout (seconds)" hint="Ends the session and deletes the photo.">
            <input className="admin-input" type="number" min={30} max={1800} value={form.idle_timeout_seconds} onChange={(e) => set('idle_timeout_seconds', Number(e.target.value))} />
          </Field>
          <Field label="Currency symbol">
            <input className="admin-input" value={form.currency} onChange={(e) => set('currency', e.target.value)} />
          </Field>
          <label className="flex items-end gap-2 pb-2 text-sm">
            <input type="checkbox" checked={form.show_prices} onChange={(e) => set('show_prices', e.target.checked)} /> Show prices
          </label>
        </div>
      </Card>
      <button className="admin-btn" onClick={save}>
        Save settings
      </button>
    </div>
  );
}
