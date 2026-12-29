import { motion } from 'framer-motion';
import { useEffect, useLayoutEffect, useRef, useState, type ButtonHTMLAttributes, type ReactNode } from 'react';

export const DESIGN_W = 1080;
export const DESIGN_H = 1920;

/** Lays the kiosk out at its native 1080x1920 portrait resolution and scales it to fit any window. */
export function KioskFrame({ children }: { children: ReactNode }) {
  const [scale, setScale] = useState(1);
  useLayoutEffect(() => {
    const fit = () => setScale(Math.min(window.innerWidth / DESIGN_W, window.innerHeight / DESIGN_H));
    fit();
    window.addEventListener('resize', fit);
    return () => window.removeEventListener('resize', fit);
  }, []);
  return (
    <div className="kiosk-root fixed inset-0 flex items-center justify-center overflow-clip bg-black">
      <div
        className="relative overflow-clip bg-ink"
        style={{ width: DESIGN_W, height: DESIGN_H, transform: `scale(${scale})`, transformOrigin: 'center center', flex: 'none' }}
        data-testid="kiosk-frame"
      >
        {children}
      </div>
    </div>
  );
}

type Variant = 'primary' | 'ghost' | 'quiet';

export function Button({ variant = 'primary', className = '', children, ...rest }: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant }) {
  const base = 'inline-flex items-center justify-center gap-4 rounded-full font-medium tracking-wide transition active:scale-[0.97] disabled:opacity-35 disabled:active:scale-100';
  const styles: Record<Variant, string> = {
    primary: 'bg-gold text-ink px-14 h-[112px] text-[38px] shadow-[0_20px_60px_-20px_var(--accent)]',
    ghost: 'border-2 border-line text-ivory px-12 h-[104px] text-[34px] hover:border-gold',
    quiet: 'text-mute px-6 h-[88px] text-[30px] hover:text-ivory',
  };
  return (
    <button type="button" className={`${base} ${styles[variant]} ${className}`} {...rest}>
      {children}
    </button>
  );
}

export function Header({ title, subtitle, onBack, step }: { title: string; subtitle?: string; onBack?: () => void; step?: string }) {
  return (
    <div className="px-[72px] pt-[64px]">
      <div className="flex h-[88px] items-center justify-between">
        {onBack ? (
          <button type="button" onClick={onBack} className="-ml-4 flex h-[88px] items-center gap-3 px-4 text-[30px] text-mute active:text-ivory" aria-label="Back">
            <svg width="34" height="34" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
              <path d="M15 5l-7 7 7 7" />
            </svg>
            Back
          </button>
        ) : (
          <span />
        )}
        {step && <span className="text-[26px] tracking-[0.3em] text-faint uppercase">{step}</span>}
      </div>
      <h1 className="mt-6 font-display text-[84px] leading-[1.05] font-normal">{title}</h1>
      {subtitle && <p className="mt-5 max-w-[880px] text-[32px] leading-snug text-mute">{subtitle}</p>}
    </div>
  );
}

export function Screen({ children, className = '' }: { children: ReactNode; className?: string }) {
  return (
    <motion.div
      className={`absolute inset-0 flex flex-col ${className}`}
      initial={{ opacity: 0, x: 60 }}
      animate={{ opacity: 1, x: 0 }}
      exit={{ opacity: 0, x: -60 }}
      transition={{ duration: 0.38, ease: [0.22, 1, 0.36, 1] }}
    >
      {children}
    </motion.div>
  );
}

export function Notice({ tone = 'info', children }: { tone?: 'info' | 'warn' | 'error'; children: ReactNode }) {
  const color = tone === 'error' ? 'border-danger/60 text-[#f3c5c0]' : tone === 'warn' ? 'border-gold/60 text-ivory' : 'border-line text-mute';
  return <div className={`rounded-[28px] border-2 bg-panel px-9 py-7 text-[29px] leading-snug ${color}`}>{children}</div>;
}

export function Spinner({ size = 64 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 50 50" className="animate-spin" aria-hidden>
      <circle cx="25" cy="25" r="20" fill="none" stroke="currentColor" strokeOpacity="0.2" strokeWidth="4" />
      <path d="M45 25a20 20 0 0 0-20-20" fill="none" stroke="currentColor" strokeWidth="4" strokeLinecap="round" />
    </svg>
  );
}

/** Draggable before/after comparison. */
export function CompareSlider({ before, after, alt }: { before: string; after: string; alt: string }) {
  const [pos, setPos] = useState(0.5);
  const ref = useRef<HTMLDivElement>(null);
  const dragging = useRef(false);
  const update = (clientX: number) => {
    const r = ref.current?.getBoundingClientRect();
    if (!r) return;
    setPos(Math.min(1, Math.max(0, (clientX - r.left) / r.width)));
  };
  return (
    <div
      ref={ref}
      className="relative h-full w-full cursor-ew-resize overflow-hidden rounded-[36px] bg-panel"
      onPointerDown={(e) => {
        dragging.current = true;
        (e.target as HTMLElement).setPointerCapture?.(e.pointerId);
        update(e.clientX);
      }}
      onPointerMove={(e) => dragging.current && update(e.clientX)}
      onPointerUp={() => (dragging.current = false)}
      data-testid="compare-slider"
    >
      <img src={after} alt={`AI try-on: ${alt}`} className="absolute inset-0 h-full w-full object-contain" draggable={false} />
      <div className="absolute inset-0 overflow-hidden" style={{ clipPath: `inset(0 ${(1 - pos) * 100}% 0 0)` }}>
        <img src={before} alt="Your original photo" className="absolute inset-0 h-full w-full object-contain" draggable={false} />
      </div>
      <div className="pointer-events-none absolute inset-y-0 w-[3px] bg-ivory/90" style={{ left: `${pos * 100}%` }}>
        <div className="absolute top-1/2 left-1/2 flex h-[92px] w-[92px] -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full bg-ivory text-ink shadow-xl">
          <svg width="44" height="44" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M9 6l-6 6 6 6M15 6l6 6-6 6" />
          </svg>
        </div>
      </div>
      <span className="absolute top-7 left-7 rounded-full bg-black/55 px-6 py-3 text-[24px] tracking-widest uppercase">Original</span>
      <span className="absolute top-7 right-7 rounded-full bg-black/55 px-6 py-3 text-[24px] tracking-widest uppercase">AI try-on</span>
    </div>
  );
}

/** Elapsed seconds since `since` (ISO), ticking every second. */
export function useElapsed(since: string | null): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, []);
  if (!since) return 0;
  return Math.max(0, Math.round((now - new Date(since).getTime()) / 1000));
}
