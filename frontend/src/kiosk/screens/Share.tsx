import { useState } from 'react';
import { kioskApi } from '../../api/client';
import type { ShareInfo } from '../../api/types';
import { useEndSession } from '../useEndSession';
import { useKiosk } from '../state';
import { Button, Header, Notice, Screen, Spinner } from '../ui';

export function Share() {
  const { state, go } = useKiosk();
  const endSession = useEndSession();
  const done = state.looks.filter((l) => l.job.status === 'succeeded' && l.resultUrl);
  const [selected, setSelected] = useState<string[]>(() => {
    const saved = done.filter((l) => l.job.saved).map((l) => l.job.id);
    return saved.length ? saved : state.currentLookId ? [state.currentLookId] : [];
  });
  const [share, setShare] = useState<ShareInfo | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const toggle = (id: string) => {
    setShare(null);
    setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]));
  };

  const create = async () => {
    if (!state.token || !selected.length) return;
    setBusy(true);
    setError(null);
    try {
      setShare(await kioskApi.share(state.token, selected));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Screen>
      <Header title="Take your looks home" subtitle="Choose looks, then scan the code with your phone camera. No app or sign-up needed." onBack={() => go('result')} />
      <div className="no-scrollbar mx-[72px] mt-[40px] flex gap-5 overflow-x-auto pb-2">
        {done.map((l) => (
          <button
            key={l.job.id}
            type="button"
            onClick={() => toggle(l.job.id)}
            className={`relative h-[330px] w-[248px] shrink-0 overflow-hidden rounded-[26px] border-[3px] ${selected.includes(l.job.id) ? 'border-gold' : 'border-line opacity-60'}`}
          >
            <img src={l.resultUrl!} alt={l.job.garment_name} className="h-full w-full object-cover" />
            <span className={`absolute top-3 right-3 flex h-[48px] w-[48px] items-center justify-center rounded-full text-[28px] ${selected.includes(l.job.id) ? 'bg-gold text-ink' : 'bg-black/60'}`}>
              {selected.includes(l.job.id) ? '✓' : ''}
            </span>
          </button>
        ))}
      </div>

      <div className="mx-[72px] mt-[48px] flex flex-1 flex-col items-center">
        {share ? (
          <>
            <div className="rounded-[40px] bg-white p-10" data-testid="qr" dangerouslySetInnerHTML={{ __html: share.qr_svg.replace('<svg ', '<svg width="560" height="560" ') }} />
            <div className="mt-8 text-center text-[28px] text-mute">
              Private link · expires {new Date(share.expires_at).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' })}
            </div>
            {share.warning && <div className="mt-6 w-full"><Notice tone="warn">{share.warning}</Notice></div>}
          </>
        ) : (
          <div className="flex h-[640px] w-full flex-col items-center justify-center gap-8 rounded-[40px] border-2 border-dashed border-line text-center">
            <p className="max-w-[700px] text-[30px] text-mute">
              {selected.length ? `${selected.length} look${selected.length > 1 ? 's' : ''} selected.` : 'Select at least one look.'}
            </p>
            <Button onClick={create} disabled={busy || !selected.length} data-testid="make-qr">
              {busy ? <Spinner size={44} /> : 'Create QR code'}
            </Button>
          </div>
        )}
        {error && <div className="mt-6 w-full"><Notice tone="error">{error}</Notice></div>}
      </div>

      <div className="space-y-5 px-[72px] pb-[72px]">
        <p className="text-center text-[24px] leading-relaxed text-faint">
          Pressing “Finish” deletes your photo from this mirror. Shared looks stay available through your private link until it expires, and you can delete them from your phone at any time.
        </p>
        <div className="grid grid-cols-2 gap-5">
          <Button variant="ghost" onClick={() => go('categories')}>
            Keep trying on
          </Button>
          <Button onClick={() => endSession({ keepShared: !!share })} data-testid="finish">
            Finish
          </Button>
        </div>
      </div>
    </Screen>
  );
}
