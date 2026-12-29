import { useMemo, useState } from 'react';
import { adminRequest } from '../api/client';
import type { Category, Fabric, Garment } from '../api/types';
import { Card, ErrorText, Field, SampleBadge, useAdminData } from './common';

type Form = {
  id?: number;
  category_id: number;
  name: string;
  description: string;
  sku: string;
  price: string;
  collection: string;
  details: string; // "Key: Value" per line
  sort_order: number;
  active: boolean;
  fabric_ids: number[];
};

const toForm = (g: Garment): Form => ({
  id: g.id,
  category_id: g.category_id,
  name: g.name,
  description: g.description,
  sku: g.sku,
  price: g.price,
  collection: g.collection,
  details: Object.entries(g.details).map(([k, v]) => `${k}: ${v}`).join('\n'),
  sort_order: g.sort_order,
  active: g.active,
  fabric_ids: g.fabric_ids,
});

const parseDetails = (s: string) =>
  Object.fromEntries(
    s
      .split('\n')
      .map((l) => l.split(':'))
      .filter((p) => p.length >= 2 && p[0].trim())
      .map(([k, ...v]) => [k.trim(), v.join(':').trim()]),
  );

function VariantUploader({ garmentId, onDone }: { garmentId: number; onDone: (g: Garment) => void }) {
  const [name, setName] = useState('');
  const [color, setColor] = useState('#888888');
  const [file, setFile] = useState<File | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const upload = async () => {
    if (!file) return;
    setBusy(true);
    setErr(null);
    const fd = new FormData();
    fd.append('name', name || 'Default');
    fd.append('color_hex', color);
    fd.append('file', file);
    try {
      onDone(await adminRequest<Garment>(`/garments/${garmentId}/variants`, { method: 'POST', body: fd }));
      setName('');
      setFile(null);
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="space-y-2 rounded-xl border border-dashed border-line p-3">
      <div className="text-xs text-mute uppercase">Add colour / design variant</div>
      <div className="grid grid-cols-[1fr_56px] gap-2">
        <input className="admin-input" placeholder="Variant name (e.g. Navy)" value={name} onChange={(e) => setName(e.target.value)} />
        <input type="color" className="h-full w-full rounded-lg border border-line bg-panel-2" value={color} onChange={(e) => setColor(e.target.value)} />
      </div>
      <input type="file" accept="image/jpeg,image/png,image/webp" className="block w-full text-xs text-mute" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
      <p className="text-xs text-faint">Front-view product photo of the garment alone on a plain light background, ideally 768×1024 or larger.</p>
      <ErrorText>{err}</ErrorText>
      <button className="admin-btn" disabled={!file || busy} onClick={upload}>
        Upload variant
      </button>
    </div>
  );
}

export function GarmentsAdmin() {
  const cats = useAdminData<Category[]>('/categories');
  const fabrics = useAdminData<Fabric[]>('/fabrics');
  const garments = useAdminData<Garment[]>('/garments');
  const [form, setForm] = useState<Form | null>(null);
  const [filter, setFilter] = useState<number | 'all'>('all');
  const [err, setErr] = useState<string | null>(null);
  const editing = useMemo(() => garments.data?.find((g) => g.id === form?.id) ?? null, [garments.data, form?.id]);
  const catName = (id: number) => cats.data?.find((c) => c.id === id)?.name ?? '?';

  const newForm = (): Form => ({
    category_id: (filter !== 'all' ? filter : cats.data?.[0]?.id) ?? 0,
    name: '', description: '', sku: '', price: '', collection: '', details: '', sort_order: 0, active: true, fabric_ids: [],
  });

  const save = async () => {
    if (!form) return;
    setErr(null);
    const body = JSON.stringify({ ...form, details: parseDetails(form.details) });
    try {
      const g = form.id
        ? await adminRequest<Garment>(`/garments/${form.id}`, { method: 'PUT', body })
        : await adminRequest<Garment>('/garments', { method: 'POST', body });
      await garments.reload();
      setForm(toForm(g));
    } catch (e) {
      setErr((e as Error).message);
    }
  };
  const remove = async () => {
    if (!form?.id || !confirm(`Delete “${form.name}” and all its photos? This cannot be undone.`)) return;
    await adminRequest(`/garments/${form.id}`, { method: 'DELETE' });
    setForm(null);
    garments.reload();
  };
  const removeVariant = async (vid: number) => {
    if (!confirm('Delete this variant photo?')) return;
    await adminRequest(`/variants/${vid}`, { method: 'DELETE' });
    garments.reload();
  };

  const list = (garments.data ?? []).filter((g) => filter === 'all' || g.category_id === filter);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="font-display text-3xl">Garments</h1>
        <div className="flex gap-2">
          <select className="admin-input w-56" value={filter} onChange={(e) => setFilter(e.target.value === 'all' ? 'all' : Number(e.target.value))}>
            <option value="all">All categories</option>
            {cats.data?.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
          <button className="admin-btn" onClick={() => setForm(newForm())}>
            + New garment
          </button>
        </div>
      </div>
      <ErrorText>{garments.error || err}</ErrorText>
      <div className="grid grid-cols-[1fr_440px] gap-6">
        <div className="grid grid-cols-[repeat(auto-fill,minmax(160px,1fr))] content-start gap-4">
          {list.map((g) => (
            <button key={g.id} onClick={() => setForm(toForm(g))} className={`overflow-hidden rounded-xl border bg-panel text-left ${form?.id === g.id ? 'border-gold' : 'border-line'}`}>
              <div className="aspect-[3/4] bg-[#efece6]">
                {g.variants[0] ? <img src={g.variants[0].image_url} alt="" className="h-full w-full object-contain p-2" /> : <div className="flex h-full items-center justify-center text-xs text-ink/60">No photo yet</div>}
              </div>
              <div className="space-y-1 p-3">
                <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm">
                  <span className="min-w-0 truncate">{g.name}</span>
                  {g.is_sample && <SampleBadge />}
                </div>
                <div className="text-xs text-mute">
                  {catName(g.category_id)} · {g.variants.length} variant{g.variants.length === 1 ? '' : 's'} {!g.active && '· hidden'}
                </div>
              </div>
            </button>
          ))}
        </div>
        {form && (
          <Card title={form.id ? 'Edit garment' : 'New garment'} actions={form.id ? <button className="admin-btn-ghost text-danger" onClick={remove}>Delete</button> : undefined}>
            <div className="space-y-3">
              <Field label="Category">
                <select className="admin-input" value={form.category_id} onChange={(e) => setForm({ ...form, category_id: Number(e.target.value) })}>
                  {cats.data?.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name} ({c.tryon_class})
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Name">
                <input className="admin-input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
              </Field>
              <Field label="Description">
                <textarea className="admin-input" rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
              </Field>
              <div className="grid grid-cols-3 gap-2">
                <Field label="Price">
                  <input className="admin-input" value={form.price} onChange={(e) => setForm({ ...form, price: e.target.value })} />
                </Field>
                <Field label="SKU">
                  <input className="admin-input" value={form.sku} onChange={(e) => setForm({ ...form, sku: e.target.value })} />
                </Field>
                <Field label="Order">
                  <input className="admin-input" type="number" value={form.sort_order} onChange={(e) => setForm({ ...form, sort_order: Number(e.target.value) })} />
                </Field>
              </div>
              <Field label="Collection">
                <input className="admin-input" value={form.collection} onChange={(e) => setForm({ ...form, collection: e.target.value })} />
              </Field>
              <Field label="Product details" hint="One per line, e.g. “Material: Linen”">
                <textarea className="admin-input font-mono" rows={3} value={form.details} onChange={(e) => setForm({ ...form, details: e.target.value })} />
              </Field>
              <Field label="Fabrics customers may choose" hint="Leave all unticked if this garment is only offered as photographed.">
                <div className="flex max-h-40 flex-wrap gap-2 overflow-y-auto">
                  {fabrics.data?.map((f) => {
                    const on = form.fabric_ids.includes(f.id);
                    return (
                      <button
                        key={f.id}
                        type="button"
                        onClick={() => setForm({ ...form, fabric_ids: on ? form.fabric_ids.filter((x) => x !== f.id) : [...form.fabric_ids, f.id] })}
                        className={`flex items-center gap-2 rounded-full border px-2 py-1 text-xs ${on ? 'border-gold text-ivory' : 'border-line text-mute'}`}
                      >
                        <img src={f.image_url} alt="" className="h-5 w-5 rounded-full object-cover" />
                        {f.name}
                      </button>
                    );
                  })}
                </div>
              </Field>
              <label className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={form.active} onChange={(e) => setForm({ ...form, active: e.target.checked })} /> Visible on kiosk
              </label>
              <button className="admin-btn w-full" onClick={save} disabled={!form.name.trim() || !form.category_id}>
                {form.id ? 'Save changes' : 'Create garment'}
              </button>

              {editing && (
                <div className="space-y-3 border-t border-line pt-4">
                  <div className="text-xs text-mute uppercase">Variants (each needs its own product photo)</div>
                  <div className="grid grid-cols-3 gap-2">
                    {editing.variants.map((v) => (
                      <div key={v.id} className="overflow-hidden rounded-lg border border-line">
                        <div className="aspect-[3/4] bg-[#efece6]">
                          <img src={v.image_url} alt="" className="h-full w-full object-contain p-1" />
                        </div>
                        <div className="flex items-center justify-between gap-1 p-1.5 text-xs">
                          <span className="flex items-center gap-1 truncate">
                            <span className="h-3 w-3 shrink-0 rounded-full" style={{ background: v.color_hex }} />
                            {v.name}
                          </span>
                          <button className="text-danger" onClick={() => removeVariant(v.id)} aria-label={`Delete ${v.name}`}>
                            ✕
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                  {editing.variants.length === 0 && <div className="text-xs text-gold">Upload at least one photo – garments without photos are hidden from customers.</div>}
                  <VariantUploader garmentId={editing.id} onDone={() => garments.reload()} />
                </div>
              )}
            </div>
          </Card>
        )}
      </div>
    </div>
  );
}
