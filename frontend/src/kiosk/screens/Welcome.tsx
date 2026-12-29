import { motion } from 'framer-motion';
import { useState } from 'react';
import { kioskApi } from '../../api/client';
import { useKiosk } from '../state';
import { Button, Notice, Screen, Spinner } from '../ui';

const STEPS = [
  { n: '01', t: 'Take one photo', d: 'Stand back so your whole body is in the frame.' },
  { n: '02', t: 'Choose your style', d: 'Pick a garment, its colour and — where offered — a fabric.' },
  { n: '03', t: 'See it on you', d: 'Our AI creates a photo of you wearing it. Save it to your phone.' },
];

export function Welcome() {
  const { state, dispatch, go } = useKiosk();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const store = state.config?.store;
  const provider = state.config?.provider;

  const start = async () => {
    setBusy(true);
    setError(null);
    try {
      const s = await kioskApi.createSession();
      dispatch({ type: 'session', token: s.token });
      go('capture');
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Screen>
      {/* ambient backdrop */}
      <div className="pointer-events-none absolute inset-0 overflow-hidden">
        <motion.div
          className="absolute -top-[300px] -left-[200px] h-[1100px] w-[1100px] rounded-full opacity-25 blur-[140px]"
          style={{ background: 'var(--accent)' }}
          animate={{ x: [0, 120, 0], y: [0, 80, 0] }}
          transition={{ duration: 18, repeat: Infinity, ease: 'easeInOut' }}
        />
        <motion.div
          className="absolute -right-[300px] bottom-[200px] h-[900px] w-[900px] rounded-full bg-[#6d5a8a] opacity-20 blur-[160px]"
          animate={{ x: [0, -100, 0], y: [0, -60, 0] }}
          transition={{ duration: 22, repeat: Infinity, ease: 'easeInOut' }}
        />
      </div>

      <div className="relative flex flex-1 flex-col px-[88px] pt-[110px] pb-[90px]">
        <div className="flex items-center gap-6">
          {store?.logo_url ? (
            <img src={store.logo_url} alt="" className="h-[96px] w-auto object-contain" />
          ) : (
            <div className="flex h-[96px] w-[96px] items-center justify-center rounded-full border-2 border-gold font-display text-[48px] text-gold">
              {(store?.name ?? 'S').charAt(0)}
            </div>
          )}
          <div>
            <div className="text-[34px] tracking-[0.35em] uppercase">{store?.name ?? 'Smart Mirror'}</div>
            <div className="mt-1 text-[24px] tracking-[0.25em] text-mute uppercase">{store?.tagline || 'Virtual trial room'}</div>
          </div>
        </div>

        <motion.h1
          className="mt-[120px] font-display text-[136px] leading-[1.02] font-normal"
          initial={{ opacity: 0, y: 30 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.9, ease: [0.22, 1, 0.36, 1] }}
        >
          {store?.welcome_title || 'See it on you. Instantly.'}
        </motion.h1>
        <p className="mt-10 max-w-[860px] text-[38px] leading-snug text-mute">
          {store?.welcome_subtitle || 'Take one photo, choose a garment, and our AI shows you wearing it.'}
        </p>

        <div className="mt-[80px] space-y-8">
          {STEPS.map((s, i) => (
            <motion.div
              key={s.n}
              className="flex gap-10 border-t border-line pt-10"
              initial={{ opacity: 0, x: -30 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: 0.3 + i * 0.12, duration: 0.6 }}
            >
              <span className="font-display text-[44px] text-gold">{s.n}</span>
              <div>
                <div className="text-[40px]">{s.t}</div>
                <div className="mt-2 text-[29px] text-mute">{s.d}</div>
              </div>
            </motion.div>
          ))}
        </div>

        <div className="mt-auto space-y-8 pt-12">
          {provider && !provider.available && (
            <Notice tone="warn">
              The AI try-on service is currently offline, so photos cannot be generated right now. Please ask a member of staff.
            </Notice>
          )}
          {error && <Notice tone="error">{error}</Notice>}
          <Button className="w-full" onClick={start} disabled={busy || !state.config} data-testid="start">
            {busy ? <Spinner size={48} /> : 'Start your fitting'}
          </Button>
          <p className="text-center text-[24px] leading-relaxed text-faint">
            Your photo is used only for this fitting and is deleted automatically when you finish.
          </p>
        </div>
      </div>
    </Screen>
  );
}
