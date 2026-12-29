import { useState } from 'react';
import { adminRequest } from '../api/client';
import type { Category } from '../api/types';
import { Card, ErrorText, Field, TRYON_CLASS_LABELS, useAdminData } from './common';

const empty = { name: '', tryon_class: 'upper_body', description: '', sort_order: 0, active: true };

export function CategoriesAdmin() {
  const { data, error, reload } = useAdminData<Category[]>('/categories');
  const [form, setForm] = useState<typeof empty & { id?: number }>(empty);
  const [err, setErr] = useState<string | null>(null);

  const save = async () => {
    setErr(null);
    try {
      if (form.id) await adminRequest(`/categories/${form.id}`, { method: 'PUT', body: JSON.stringify(form) });
      else await adminRequest('/categories', { method: 'POST', body: JSON.stringify(form) });
      setForm(empty);
      reload();
    } catch (e) {
      setErr((e as Error).message);
    }
  };
  const remove = async (c: Category) => {
    if (!confirm(`Delete “${c.name}” and its ${c.garment_count ?? 0} garment(s)? This cannot be undone.`)) return;
    try {
      await adminRequest(`/categories/${c.id}`, { method: 'DELETE' });
      reload();
    } catch (e) {
      setErr((e as Error).message);
    }
  };

  return (
    <div className="space-y-6">
      <h1 className="font-display text-3xl">Categories</h1>
      <ErrorText>{error || err}</ErrorText>
      <div className="grid grid-cols-[1fr_360px] gap-6">
        <Card>
          <table className="w-full text-sm">
            <thead className="text-left text-xs text-mute uppercase">
              <tr>
                <th className="py-2">Name</th>
                <th>AI garment class</th>
                <th>Garments</th>
                <th>Order</th>
                <th>Visible</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {data?.map((c) => (
                <tr key={c.id} className="border-t border-line">
                  <td className="py-2">{c.name}</td>
                  <td className="text-mute">{c.tryon_class}</td>
                  <td>{c.garment_count}</td>
                  <td>{c.sort_order}</td>
                  <td>{c.active ? 'Yes' : 'Hidden'}</td>
                  <td className="space-x-2 text-right">
                    <button className="text-gold" onClick={() => setForm({ id: c.id, name: c.name, tryon_class: c.tryon_class, description: c.description, sort_order: c.sort_order, active: c.active })}>
                      Edit
                    </button>
                    <button className="text-danger" onClick={() => remove(c)}>
                      Delete
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-3 text-xs text-faint">Categories without garments are hidden from customers automatically.</p>
        </Card>
        <Card title={form.id ? 'Edit category' : 'New category'}>
          <div className="space-y-3">
            <Field label="Name">
              <input className="admin-input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </Field>
            <Field label="AI garment class" hint="Tells the try-on model which body region the garment replaces.">
              <select className="admin-input" value={form.tryon_class} onChange={(e) => setForm({ ...form, tryon_class: e.target.value })}>
                {Object.entries(TRYON_CLASS_LABELS).map(([k, v]) => (
                  <option key={k} value={k}>
                    {v}
                  </option>
                ))}
              </select>
            </Field>
            <Field label="Description">
              <input className="admin-input" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
            </Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Sort order">
                <input className="admin-input" type="number" value={form.sort_order} onChange={(e) => setForm({ ...form, sort_order: Number(e.target.value) })} />
              </Field>
              <label className="flex items-end gap-2 pb-2 text-sm">
                <input type="checkbox" checked={form.active} onChange={(e) => setForm({ ...form, active: e.target.checked })} /> Visible
              </label>
            </div>
            <div className="flex gap-2">
              <button className="admin-btn" onClick={save} disabled={!form.name.trim()}>
                {form.id ? 'Save' : 'Add category'}
              </button>
              {form.id && (
                <button className="admin-btn-ghost" onClick={() => setForm(empty)}>
                  Cancel
                </button>
              )}
            </div>
          </div>
        </Card>
      </div>
    </div>
  );
}
