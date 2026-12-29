import { AnimatePresence, motion } from 'framer-motion';
import { useState } from 'react';
import type { Garment, Variant } from '../../api/types';
import { useKiosk } from '../state';
import { Button, Header, Screen } from '../ui';
import { useStartTryOn } from './useStartTryOn';

function Swatches({ variants, active, onPick, size = 46 }: { variants: Variant[]; active?: number; onPick?: (v: Variant) => void; size?: number }) {
  return (
    <div className="flex flex-wrap gap-4">
      {variants.map((v) => (
        <button
          key={v.id}
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            onPick?.(v);
          }}
          aria-label={v.name}
          className={`rounded-full border-2 transition ${active === v.id ? 'border-gold p-[4px]' : 'border-transparent p-[4px]'}`}
        >
          <span className="block rounded-full border border-white/20" style={{ width: size, height: size, background: v.color_hex }} />
        </button>
      ))}
    </div>
  );
}

export function Garments() {
  const { state, dispatch, go } = useKiosk();
  const [detail, setDetail] = useState<Garment | null>(state.garment);
  const [variant, setVariant] = useState<Variant | null>(state.variant);
  const { start, headStart, busy, error } = useStartTryOn();
  const store = state.config?.store;
  const garments = (state.catalog?.garments ?? []).filter((g) => g.category_id === state.category?.id);
  const fabricsFor = (g: Garment) => (state.catalog?.fabrics ?? []).filter((f) => g.fabric_ids.includes(f.id));

  const open = (g: Garment) => {
    setDetail(g);
    setVariant(g.variants[0]);
  };

  return (
    <Screen>
      <Header title={state.category?.name ?? 'Collection'} subtitle="Tap a piece to see details, colours and fabrics." onBack={() => go('categories')} step="Step 2 of 3" />
      <div className="no-scrollbar mt-[48px] grid flex-1 auto-rows-[640px] grid-cols-2 gap-8 overflow-y-auto px-[72px] pb-[80px]" data-testid="garments">
        {garments.map((g) => (
          <button key={g.id} type="button" onClick={() => open(g)} className="flex flex-col overflow-hidden rounded-[36px] border-2 border-line bg-panel text-left active:scale-[0.98]">
            <div className="relative flex-1 bg-[#efece6]">
              <img src={g.variants[0].image_url} alt={g.name} className="absolute inset-0 h-full w-full object-contain p-6" />
            </div>
            <div className="space-y-3 px-8 py-7">
              <div className="flex items-start justify-between gap-4">
                <div className="text-[34px] leading-tight">{g.name}</div>
                {store?.show_prices && g.price && <div className="shrink-0 text-[30px] text-gold">{store.currency}{g.price}</div>}
              </div>
              <Swatches variants={g.variants} size={34} />
            </div>
          </button>
        ))}
      </div>

      <AnimatePresence>
        {detail && variant && (
          <motion.div className="absolute inset-0 z-20 flex flex-col justify-end bg-black/60" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={() => setDetail(null)}>
            <motion.div
              className="max-h-[1700px] overflow-y-auto rounded-t-[56px] border-t-2 border-line bg-panel px-[72px] pt-[56px] pb-[72px]"
              initial={{ y: 400 }}
              animate={{ y: 0 }}
              exit={{ y: 600 }}
              transition={{ type: 'spring', damping: 30, stiffness: 260 }}
              onClick={(e) => e.stopPropagation()}
              data-testid="garment-detail"
            >
              <div className="mx-auto mb-10 h-[8px] w-[120px] rounded-full bg-line" />
              <div className="flex gap-12">
                <div className="h-[760px] w-[560px] shrink-0 overflow-hidden rounded-[32px] bg-[#efece6]">
                  <img src={variant.image_url} alt={`${detail.name} – ${variant.name}`} className="h-full w-full object-contain p-6" />
                </div>
                <div className="flex flex-1 flex-col">
                  {detail.collection && <div className="text-[24px] tracking-[0.25em] text-faint uppercase">{detail.collection}</div>}
                  <div className="mt-3 font-display text-[60px] leading-tight">{detail.name}</div>
                  {store?.show_prices && detail.price && <div className="mt-3 text-[38px] text-gold">{store.currency}{detail.price}</div>}
                  <p className="mt-6 text-[28px] leading-snug text-mute">{detail.description}</p>
                  <div className="mt-8 text-[24px] tracking-[0.2em] text-faint uppercase">Colour · {variant.name}</div>
                  <div className="mt-4">
                    <Swatches variants={detail.variants} active={variant.id} onPick={setVariant} size={58} />
                  </div>
                  <dl className="mt-8 space-y-2 text-[26px]">
                    {Object.entries(detail.details).map(([k, v]) => (
                      <div key={k} className="flex gap-4">
                        <dt className="text-faint">{k}</dt>
                        <dd>{v}</dd>
                      </div>
                    ))}
                  </dl>
                </div>
              </div>
              {error && <div className="mt-8 rounded-[24px] border-2 border-danger/50 px-8 py-6 text-[28px] text-[#f3c5c0]">{error}</div>}
              <div className="mt-12 grid grid-cols-2 gap-6">
                {fabricsFor(detail).length > 0 ? (
                  <Button
                    variant="ghost"
                    onClick={() => {
                      dispatch({ type: 'garment', garment: detail, variant });
                      // Begin generating the garment as photographed while the customer looks at fabrics.
                      void headStart(detail, variant);
                      go('fabric');
                    }}
                    data-testid="choose-fabric"
                  >
                    Choose fabric ({fabricsFor(detail).length})
                  </Button>
                ) : (
                  <Button variant="ghost" onClick={() => setDetail(null)}>
                    Close
                  </Button>
                )}
                <Button
                  disabled={busy}
                  onClick={() => {
                    dispatch({ type: 'garment', garment: detail, variant });
                    start(detail, variant, null);
                  }}
                  data-testid="try-on"
                >
                  Try it on
                </Button>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </Screen>
  );
}
