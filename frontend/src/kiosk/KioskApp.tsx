import { AnimatePresence, motion } from 'framer-motion';
import { useEffect, useRef, useState } from 'react';
import { kioskApi } from '../api/client';
import { Capture } from './screens/Capture';
import { Categories } from './screens/Categories';
import { FabricPicker } from './screens/FabricPicker';
import { Garments } from './screens/Garments';
import { Generating } from './screens/Generating';
import { Result } from './screens/Result';
import { Share } from './screens/Share';
import { Welcome } from './screens/Welcome';
import { KioskProvider, useKiosk } from './state';
import { Button, KioskFrame, Notice, Spinner } from './ui';
import { useEndSession } from './useEndSession';

const SCREENS = { welcome: Welcome, capture: Capture, categories: Categories, garments: Garments, fabric: FabricPicker, generating: Generating, result: Result, share: Share };
const WARN_SECONDS = 15;

function useBootstrap() {
  const { state, dispatch } = useKiosk();
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout>;
    const load = async () => {
      try {
        const [config, catalog] = await Promise.all([kioskApi.config(), kioskApi.catalog()]);
        if (cancelled) return;
        dispatch({ type: 'loaded', config, catalog });
        setError(null);
        timer = setTimeout(load, 5 * 60_000); // pick up catalogue edits made in the admin panel
      } catch (e) {
        if (cancelled) return;
        setError((e as Error).message);
        timer = setTimeout(load, 8000);
      }
    };
    load();
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [dispatch]);
  useEffect(() => {
    if (state.config) document.documentElement.style.setProperty('--accent', state.config.store.accent_color);
  }, [state.config]);
  return error;
}

/** Returns to the welcome screen (deleting the customer's photo) after a period without touches. */
function IdleGuard() {
  const { state } = useKiosk();
  const endSession = useEndSession();
  const [warn, setWarn] = useState<number | null>(null);
  const last = useRef(Date.now());
  const timeout = state.config?.store.idle_timeout_seconds ?? 120;
  const active = state.screen !== 'welcome' && state.screen !== 'generating';

  useEffect(() => {
    const bump = () => {
      last.current = Date.now();
      setWarn(null);
    };
    window.addEventListener('pointerdown', bump);
    window.addEventListener('keydown', bump);
    return () => {
      window.removeEventListener('pointerdown', bump);
      window.removeEventListener('keydown', bump);
    };
  }, []);

  useEffect(() => {
    last.current = Date.now();
    setWarn(null);
  }, [state.screen]);

  useEffect(() => {
    if (!active) return;
    const t = setInterval(() => {
      const idle = (Date.now() - last.current) / 1000;
      if (idle >= timeout + WARN_SECONDS) {
        setWarn(null);
        // Like "Finish": keep only looks the customer explicitly shared via QR (they may have scanned and
        // walked away); the original photo and everything unshared are deleted.
        endSession({ keepShared: true });
      } else if (idle >= timeout) setWarn(Math.ceil(timeout + WARN_SECONDS - idle));
    }, 500);
    return () => clearInterval(t);
  }, [active, timeout, endSession]);

  return (
    <AnimatePresence>
      {warn !== null && active && (
        <motion.div className="absolute inset-0 z-50 flex items-center justify-center bg-black/75" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
          <div className="w-[820px] rounded-[48px] border-2 border-line bg-panel p-16 text-center">
            <div className="font-display text-[72px]">Still there?</div>
            <p className="mt-6 text-[32px] text-mute">For your privacy, this fitting will end and your photo will be deleted from this mirror in {warn} seconds.</p>
            <Button className="mt-12 w-full" onClick={() => setWarn(null)}>
              I’m still here
            </Button>
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}

function KioskScreens() {
  const { state } = useKiosk();
  const error = useBootstrap();
  const Current = SCREENS[state.screen];
  if (!state.config) {
    return (
      <div className="flex h-full flex-col items-center justify-center gap-10 px-24 text-center">
        {error ? <Notice tone="error">{error} Retrying…</Notice> : <Spinner size={88} />}
      </div>
    );
  }
  return (
    <>
      <AnimatePresence mode="wait">
        <Current key={state.screen} />
      </AnimatePresence>
      <IdleGuard />
    </>
  );
}

export default function KioskApp() {
  return (
    <KioskFrame>
      <KioskProvider>
        <KioskScreens />
      </KioskProvider>
    </KioskFrame>
  );
}
