import { useCallback, useEffect, useState, type ReactNode } from 'react';
import { adminRequest } from '../api/client';

export function useAdminData<T>(path: string) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const reload = useCallback(async () => {
    setLoading(true);
    try {
      setData(await adminRequest<T>(path));
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }, [path]);
  useEffect(() => {
    reload();
  }, [reload]);
  return { data, error, loading, reload, setData };
}

export function Card({ title, actions, children }: { title?: string; actions?: ReactNode; children: ReactNode }) {
  return (
    <section className="rounded-2xl border border-line bg-panel p-5">
      {(title || actions) && (
        <div className="mb-4 flex items-center justify-between gap-4">
          {title && <h2 className="text-base font-semibold">{title}</h2>}
          <div className="flex gap-2">{actions}</div>
        </div>
      )}
      {children}
    </section>
  );
}

export function Field({ label, children, hint }: { label: string; children: ReactNode; hint?: string }) {
  return (
    <label className="block space-y-1">
      <span className="text-xs tracking-wide text-mute uppercase">{label}</span>
      {children}
      {hint && <span className="block text-xs text-faint">{hint}</span>}
    </label>
  );
}

export function ErrorText({ children }: { children: ReactNode }) {
  if (!children) return null;
  return <div className="rounded-lg border border-danger/50 bg-danger/10 px-3 py-2 text-sm text-[#f3c5c0]">{children}</div>;
}

export function SampleBadge() {
  return (
    <span className="rounded-full border border-gold/50 px-2 py-0.5 text-[10px] tracking-wide text-gold uppercase" title="Procedurally generated sample artwork – replace with real product photos">
      Sample
    </span>
  );
}

export const TRYON_CLASS_LABELS: Record<string, string> = {
  upper_body: 'Upper body (tops, shirts, jackets, kurtas)',
  lower_body: 'Lower body (trousers, jeans, skirts)',
  dresses: 'Full length (dresses, sarees, lehengas)',
};
