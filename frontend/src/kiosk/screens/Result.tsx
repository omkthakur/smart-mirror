import { useState } from 'react';
import { kioskApi } from '../../api/client';
import { useKiosk } from '../state';
import { Button, CompareSlider, Header, Screen } from '../ui';

export function Result() {
  const { state, dispatch, go } = useKiosk();
  const [mode, setMode] = useState<'compare' | 'side'>('compare');
  const [saving, setSaving] = useState(false);
  const look = state.looks.find((l) => l.job.id === state.currentLookId);
  if (!look || !look.resultUrl || !state.photoUrl) return null;

  const toggleSave = async () => {
    if (!state.token) return;
    setSaving(true);
    try {
      const job = await kioskApi.save(state.token, look.job.id, !look.job.saved);
      dispatch({ type: 'updateJob', job });
    } finally {
      setSaving(false);
    }
  };

  return (
    <Screen>
      <Header title="Your look" subtitle={look.job.garment_name} onBack={() => go('garments')} />
      <div className="mx-[72px] mt-[36px] flex gap-4">
        {(['compare', 'side'] as const).map((m) => (
          <button
            key={m}
            type="button"
            onClick={() => setMode(m)}
            className={`h-[72px] rounded-full px-9 text-[26px] ${mode === m ? 'bg-ivory text-ink' : 'border-2 border-line text-mute'}`}
          >
            {m === 'compare' ? 'Before / after' : 'Side by side'}
          </button>
        ))}
      </div>
      <div className="mx-[72px] mt-[28px] h-[1080px]">
        {mode === 'compare' ? (
          <CompareSlider before={state.photoUrl} after={look.resultUrl} alt={look.job.garment_name} />
        ) : (
          <div className="grid h-full grid-cols-2 gap-5">
            {[
              { src: state.photoUrl, label: 'Original' },
              { src: look.resultUrl, label: 'AI try-on' },
            ].map((p) => (
              <div key={p.label} className="relative overflow-hidden rounded-[32px] bg-panel">
                <img src={p.src} alt={p.label} className="absolute inset-0 h-full w-full object-contain" />
                <span className="absolute top-6 left-6 rounded-full bg-black/55 px-5 py-2 text-[22px] tracking-widest uppercase">{p.label}</span>
              </div>
            ))}
          </div>
        )}
      </div>

      {state.looks.length > 1 && (
        <div className="no-scrollbar mx-[72px] mt-6 flex gap-4 overflow-x-auto" data-testid="look-strip">
          {state.looks.map((l) => (
            <button
              key={l.job.id}
              type="button"
              onClick={() => dispatch({ type: 'showLook', jobId: l.job.id })}
              className={`relative h-[150px] w-[112px] shrink-0 overflow-hidden rounded-[18px] border-2 ${l.job.id === look.job.id ? 'border-gold' : 'border-line'}`}
            >
              {l.resultUrl && <img src={l.resultUrl} alt={l.job.garment_name} className="h-full w-full object-cover" />}
              {l.job.saved && <span className="absolute top-1 right-2 text-[26px] text-gold">♥</span>}
            </button>
          ))}
        </div>
      )}

      <div className="mt-auto grid grid-cols-2 gap-5 px-[72px] pb-[72px]">
        <Button variant="ghost" onClick={toggleSave} disabled={saving} data-testid="save-look">
          {look.job.saved ? '♥ Saved' : '♡ Save look'}
        </Button>
        <Button onClick={() => go('share')} data-testid="to-share">
          Send to my phone
        </Button>
        <Button variant="ghost" onClick={() => go('garments')}>
          Try another
        </Button>
        <Button variant="ghost" onClick={() => go('categories')}>
          Back to catalogue
        </Button>
      </div>
    </Screen>
  );
}
