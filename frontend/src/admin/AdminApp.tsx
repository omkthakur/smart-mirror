import { useState } from 'react';
import { NavLink, Navigate, Route, Routes } from 'react-router-dom';
import { adminRequest, adminToken } from '../api/client';
import { CategoriesAdmin } from './CategoriesAdmin';
import { ErrorText } from './common';
import { FabricsAdmin } from './FabricsAdmin';
import { GarmentsAdmin } from './GarmentsAdmin';
import { Overview } from './Overview';
import { StoreAdmin } from './StoreAdmin';

function Login({ onDone }: { onDone: () => void }) {
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const r = await adminRequest<{ token: string }>('/login', { method: 'POST', body: JSON.stringify({ password }) });
      adminToken.set(r.token);
      onDone();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="flex min-h-full items-center justify-center p-6">
      <form onSubmit={submit} className="w-full max-w-sm space-y-4 rounded-2xl border border-line bg-panel p-8">
        <div>
          <div className="text-xs tracking-[0.3em] text-mute uppercase">Smart Mirror</div>
          <h1 className="mt-1 font-display text-3xl">Store admin</h1>
        </div>
        <input className="admin-input" type="password" placeholder="Admin password" value={password} onChange={(e) => setPassword(e.target.value)} autoFocus />
        <ErrorText>{error}</ErrorText>
        <button className="admin-btn w-full" disabled={busy || !password}>
          Sign in
        </button>
      </form>
    </div>
  );
}

const NAV = [
  ['overview', 'Overview'],
  ['garments', 'Garments'],
  ['categories', 'Categories'],
  ['fabrics', 'Fabrics & patterns'],
  ['store', 'Branding & kiosk'],
] as const;

export default function AdminApp() {
  const [authed, setAuthed] = useState(() => !!adminToken.get());
  if (!authed) return <Login onDone={() => setAuthed(true)} />;
  return (
    <div className="flex min-h-full">
      <aside className="sticky top-0 flex h-screen w-60 shrink-0 flex-col border-r border-line bg-panel p-5">
        <div className="text-xs tracking-[0.3em] text-mute uppercase">Smart Mirror</div>
        <div className="mt-1 mb-8 font-display text-2xl">Store admin</div>
        <nav className="space-y-1">
          {NAV.map(([to, label]) => (
            <NavLink key={to} to={`/admin/${to}`} className={({ isActive }) => `block rounded-lg px-3 py-2 text-sm ${isActive ? 'bg-panel-2 text-gold' : 'text-mute hover:text-ivory'}`}>
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="mt-auto space-y-2">
          <a href="/" target="_blank" rel="noreferrer" className="admin-btn-ghost w-full">
            Open kiosk ↗
          </a>
          <button
            className="admin-btn-ghost w-full"
            onClick={() => {
              adminToken.clear();
              setAuthed(false);
            }}
          >
            Sign out
          </button>
        </div>
      </aside>
      <main className="min-w-0 flex-1 p-8">
        <Routes>
          <Route index element={<Navigate to="overview" replace />} />
          <Route path="overview" element={<Overview />} />
          <Route path="garments" element={<GarmentsAdmin />} />
          <Route path="categories" element={<CategoriesAdmin />} />
          <Route path="fabrics" element={<FabricsAdmin />} />
          <Route path="store" element={<StoreAdmin />} />
          <Route path="*" element={<Navigate to="overview" replace />} />
        </Routes>
      </main>
    </div>
  );
}
