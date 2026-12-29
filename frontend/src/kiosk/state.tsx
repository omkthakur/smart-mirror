import { createContext, useCallback, useContext, useMemo, useReducer, type ReactNode } from 'react';
import type { Catalog, Category, Fabric, Garment, Job, KioskConfig, Variant } from '../api/types';

export type Screen = 'welcome' | 'capture' | 'categories' | 'garments' | 'fabric' | 'generating' | 'result' | 'share';

export interface Look {
  job: Job;
  resultUrl: string | null; // object URL of the generated image
}

/** A try-on started early, while the customer browses fabrics, for the garment "as photographed". */
export interface HeadStart {
  garmentId: number;
  variantId: number;
  jobId: string;
}

export interface KioskState {
  screen: Screen;
  config: KioskConfig | null;
  catalog: Catalog | null;
  token: string | null;
  photoUrl: string | null;
  photoWarnings: string[];
  category: Category | null;
  garment: Garment | null;
  variant: Variant | null;
  fabric: Fabric | null;
  activeJobId: string | null;
  headStart: HeadStart | null;
  looks: Look[];
  currentLookId: string | null;
}

const initial: KioskState = {
  screen: 'welcome',
  config: null,
  catalog: null,
  token: null,
  photoUrl: null,
  photoWarnings: [],
  category: null,
  garment: null,
  variant: null,
  fabric: null,
  activeJobId: null,
  headStart: null,
  looks: [],
  currentLookId: null,
};

type Action =
  | { type: 'loaded'; config: KioskConfig; catalog: Catalog }
  | { type: 'go'; screen: Screen }
  | { type: 'session'; token: string }
  | { type: 'photo'; url: string; warnings: string[] }
  | { type: 'category'; category: Category }
  | { type: 'garment'; garment: Garment; variant: Variant }
  | { type: 'fabric'; fabric: Fabric | null }
  | { type: 'job'; jobId: string }
  | { type: 'headStart'; headStart: HeadStart | null }
  | { type: 'look'; look: Look }
  | { type: 'updateJob'; job: Job }
  | { type: 'showLook'; jobId: string }
  | { type: 'reset' };

function reducer(s: KioskState, a: Action): KioskState {
  switch (a.type) {
    case 'loaded':
      return { ...s, config: a.config, catalog: a.catalog };
    case 'go':
      return { ...s, screen: a.screen };
    case 'session':
      return { ...s, token: a.token };
    case 'photo':
      return { ...s, photoUrl: a.url, photoWarnings: a.warnings };
    case 'category':
      return { ...s, category: a.category, garment: null, variant: null, fabric: null, screen: 'garments' };
    case 'garment':
      return { ...s, garment: a.garment, variant: a.variant, fabric: null };
    case 'fabric':
      return { ...s, fabric: a.fabric };
    case 'job':
      return { ...s, activeJobId: a.jobId, screen: 'generating', headStart: s.headStart?.jobId === a.jobId ? null : s.headStart };
    case 'headStart':
      return { ...s, headStart: a.headStart };
    case 'look': {
      const others = s.looks.filter((l) => l.job.id !== a.look.job.id);
      return { ...s, looks: [...others, a.look], currentLookId: a.look.job.id, screen: 'result' };
    }
    case 'updateJob':
      return { ...s, looks: s.looks.map((l) => (l.job.id === a.job.id ? { ...l, job: a.job } : l)) };
    case 'showLook':
      return { ...s, currentLookId: a.jobId, screen: 'result' };
    case 'reset':
      return { ...initial, config: s.config, catalog: s.catalog };
  }
}

interface Ctx {
  state: KioskState;
  dispatch: (a: Action) => void;
  go: (screen: Screen) => void;
}

const KioskCtx = createContext<Ctx | null>(null);

export function KioskProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(reducer, initial);
  const go = useCallback((screen: Screen) => dispatch({ type: 'go', screen }), []);
  const value = useMemo(() => ({ state, dispatch, go }), [state, go]);
  return <KioskCtx.Provider value={value}>{children}</KioskCtx.Provider>;
}

export function useKiosk(): Ctx {
  const c = useContext(KioskCtx);
  if (!c) throw new Error('useKiosk outside KioskProvider');
  return c;
}

export { reducer as kioskReducer, initial as kioskInitialState };
