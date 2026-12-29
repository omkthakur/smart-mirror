import { useEffect, useState } from 'react';
import { adminRequest, adminToken } from '../api/client';
import type { Fabric, Garment } from '../api/types';
import { Card, ErrorText, Field, SampleBadge, useAdminData } from './common';

function Preview({ fabric, garments }: { fabric: Fabric; garments: Garment[] }) {
  const options = garments.flatMap((g) => g.variants.map((v) => ({ id: v.id, label: `${g.name} – ${v.name}` })));
  const [variantId, setVariantId] = useState<number | null>(options[0]?.id ?? null);
  const [url, setUrl] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    if (!variantId) return;
    let u: string | null = null;
    setErr(null);
    fetch(`/api/admin/fabric-preview?variant_id=${variantId}&fabric_id=${fabric.id}`, { headers: { Authorization: `Bearer ${adminToken.get()}` } })
      .then((r) => (r.ok ? r.blob() : Promise.reject(new Error(`Preview failed (${r.status})`))))
      .then((b) => setUrl((u = URL.createObjectURL(b))))
      .catch((e) => setErr(e.message));
    return () => {
      if (u) URL.revokeObjectURL(u);
    };
  }, [variantId, fabric.id]);
  return (
    <div className="space-y-2">
      <select className="admin-input" value={variantId ?? ''} onChange={(e) => setVariantId(Number(e.target.value))}>
        {options.map((o) => (
          <option key={o.id} value={o.id}>
            {o.label}
          </option>
        ))}
      </select>
      <ErrorText>{err}</ErrorText>
      <div className="aspect-[3/4] overflow-hidden rounded-lg bg-[#efece6]">{url && <img src={url} alt="Fabric preview" className="h-full w-full object-contain" />}</div>
      <p className="text-xs text-faint">This is exactly the garment image the AI model receives when a customer picks this fabric.</p>
    </div>
  );
}

export function FabricsAdmin() {
  const { data, error, reload } = useAdminData<Fabric[]>('/fabrics');
  const garments = useAdminData<Garment[]>('/garments');
  const [selected, setSelected] = useState<Fabric | null>(null);
  const [upload, setUpload] = useState({ name: '', kind: 'fabric', material: '', description: '', tile_scale: 0.25 });
  const [file, setFile] = useState<File | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const create = async () => {
    if (!file) return;
    setBusy(true);
    setErr(null);
    const fd = new FormData();
    Object.entries(upload).forEach(([k, v]) => fd.append(k, String(v)));
    fd.append('file', file);
    try {
      const f = await adminRequest<Fabric>('/fabrics', { method: 'POST', body: fd });
      setUpload({ name: '', kind: 'fabric', material: '', description: '', tile_scale: 0.25 });
      setFile(null);
      await reload();
      setSelected(f);
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const saveSelected = async () => {
    if (!selected) return;
    setErr(null);
    try {
      const f = await adminRequest<Fabric>(`/fabrics/${selected.id}`, { method: 'PUT', body: JSON.stringify(selected) });
      setSelected(f);
      reload();
    } catch (e) {
      setErr((e as Error).message);
    }
  };
  const remove = async () => {
    if (!selected || !confirm(`Delete fabric “${selected.name}”? Garments will no longer offer it.`)) return;
    await adminRequest(`/fabrics/${selected.id}`, { method: 'DELETE' });
    setSelected(null);
    reload();
  };
  const usedBy = (id: number) => (garments.data ?? []).filter((g) => g.fabric_ids.includes(id));

  return (
    <div className="space-y-6">
      <h1 className="font-display text-3xl">Fabrics & patterns</h1>
      <p className="max-w-3xl text-sm text-mute">
        Upload photographs of your real fabrics. When a customer chooses one, the garment’s product photo is re-textured with the swatch (keeping its folds and
        shading) and that image is sent to the AI try-on model. Photograph swatches flat, evenly lit, filling the frame.
      </p>
      <ErrorText>{error || err}</ErrorText>
      <div className="grid grid-cols-[1fr_400px] gap-6">
        <div className="grid grid-cols-[repeat(auto-fill,minmax(140px,1fr))] content-start gap-4">
          {data?.map((f) => (
            <button key={f.id} onClick={() => setSelected(f)} className={`overflow-hidden rounded-xl border bg-panel text-left ${selected?.id === f.id ? 'border-gold' : 'border-line'}`}>
              <img src={f.image_url} alt={f.name} className="aspect-square w-full object-cover" />
              <div className="p-2">
                <div className="flex flex-wrap items-center gap-x-1 gap-y-1 text-sm">
                  <span className="min-w-0 truncate">{f.name}</span>
                  {f.is_sample && <SampleBadge />}
                </div>
                <div className="text-xs text-mute">
                  {f.kind} · {usedBy(f.id).length} garment{usedBy(f.id).length === 1 ? '' : 's'} {!f.active && '· hidden'}
                </div>
              </div>
            </button>
          ))}
        </div>
        <div className="space-y-6">
          {selected ? (
            <Card title="Edit fabric" actions={<button className="admin-btn-ghost text-danger" onClick={remove}>Delete</button>}>
              <div className="space-y-3">
                <Field label="Name">
                  <input className="admin-input" value={selected.name} onChange={(e) => setSelected({ ...selected, name: e.target.value })} />
                </Field>
                <div className="grid grid-cols-2 gap-2">
                  <Field label="Type">
                    <select className="admin-input" value={selected.kind} onChange={(e) => setSelected({ ...selected, kind: e.target.value as Fabric['kind'] })}>
                      <option value="fabric">Fabric</option>
                      <option value="pattern">Pattern</option>
                    </select>
                  </Field>
                  <Field label="Material">
                    <input className="admin-input" value={selected.material} onChange={(e) => setSelected({ ...selected, material: e.target.value })} />
                  </Field>
                </div>
                <Field label={`Pattern scale: ${Math.round(selected.tile_scale * 100)}% of garment width`} hint="How wide one swatch photo appears on the garment.">
                  <input type="range" min={0.05} max={1} step={0.01} value={selected.tile_scale} onChange={(e) => setSelected({ ...selected, tile_scale: Number(e.target.value) })} className="w-full" />
                </Field>
                <label className="flex items-center gap-2 text-sm">
                  <input type="checkbox" checked={selected.active} onChange={(e) => setSelected({ ...selected, active: e.target.checked })} /> Available to customers
                </label>
                <button className="admin-btn w-full" onClick={saveSelected}>
                  Save
                </button>
                {garments.data && garments.data.length > 0 && <Preview key={`${selected.id}-${selected.tile_scale}`} fabric={selected} garments={usedBy(selected.id).length ? usedBy(selected.id) : garments.data} />}
              </div>
            </Card>
          ) : null}
          <Card title="Upload a fabric">
            <div className="space-y-3">
              <Field label="Name">
                <input className="admin-input" value={upload.name} onChange={(e) => setUpload({ ...upload, name: e.target.value })} />
              </Field>
              <div className="grid grid-cols-2 gap-2">
                <Field label="Type">
                  <select className="admin-input" value={upload.kind} onChange={(e) => setUpload({ ...upload, kind: e.target.value })}>
                    <option value="fabric">Fabric</option>
                    <option value="pattern">Pattern</option>
                  </select>
                </Field>
                <Field label="Material">
                  <input className="admin-input" value={upload.material} onChange={(e) => setUpload({ ...upload, material: e.target.value })} />
                </Field>
              </div>
              <input type="file" accept="image/jpeg,image/png,image/webp" className="block w-full text-xs text-mute" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
              <button className="admin-btn w-full" disabled={!file || !upload.name.trim() || busy} onClick={create}>
                Upload fabric
              </button>
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}
