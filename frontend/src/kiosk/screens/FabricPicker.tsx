import { useEffect, useState } from 'react';
import { useKiosk } from '../state';
import { Button, Header, Screen, Spinner } from '../ui';
import { useStartTryOn } from './useStartTryOn';

/**
 * Fabric customisation is deliberately separate from garment selection: the garment (cut, design, colour
 * variant) stays the same and only its material is swapped for one of the store's real fabric swatches.
 */
export function FabricPicker() {
  const { state, dispatch, go } = useKiosk();
  const { garment, variant } = state;
  const fabrics = (state.catalog?.fabrics ?? []).filter((f) => garment?.fabric_ids.includes(f.id));
  const [preview, setPreview] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const { start, busy, error } = useStartTryOn();
  const headStarted = !!state.headStart && state.headStart.garmentId === garment?.id && state.headStart.variantId === variant?.id;

  useEffect(() => {
    if (!variant || !state.fabric) {
      setPreview(null);
      return;
    }
    let url: string | null = null;
    let cancelled = false;
    setLoading(true);
    fetch(`/api/fabric-preview?variant_id=${variant.id}&fabric_id=${state.fabric.id}`)
      .then((r) => (r.ok ? r.blob() : Promise.reject(new Error('preview failed'))))
      .then((b) => {
        if (cancelled) return;
        url = URL.createObjectURL(b);
        setPreview(url);
      })
      .catch(() => !cancelled && setPreview(null))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
      if (url) URL.revokeObjectURL(url);
    };
  }, [variant, state.fabric]);

  if (!garment || !variant) return null;

  return (
    <Screen>
      <Header
        title="Choose a fabric"
        subtitle={`Keep the ${garment.name} design and change its material. Each swatch is a real fabric from our store.`}
        onBack={() => go('garments')}
        step="Step 3 of 3"
      />
      <div className="mx-[72px] mt-[40px] flex h-[760px] gap-8">
        <div className="relative flex-1 overflow-hidden rounded-[36px] bg-[#efece6]">
          <img src={preview ?? variant.image_url} alt="Garment preview" className="absolute inset-0 h-full w-full object-contain p-6" />
          {loading && (
            <div className="absolute inset-0 flex items-center justify-center bg-black/20 text-ink">
              <Spinner />
            </div>
          )}
          <div className="absolute bottom-6 left-6 rounded-full bg-black/60 px-6 py-3 text-[24px]">
            {state.fabric ? `Fabric preview · ${state.fabric.name}` : `As photographed · ${variant.name}`}
          </div>
        </div>
      </div>
      <p className="mx-[72px] mt-6 text-[24px] leading-snug text-faint">
        The preview shows the garment re-textured with the chosen swatch. This re-textured garment image is what the AI dresses you in; fine
        details such as exact weave scale can differ from the real fabric.
      </p>
      <div className="no-scrollbar mt-8 grid flex-1 auto-rows-[300px] grid-cols-3 gap-6 overflow-y-auto px-[72px]" data-testid="fabrics">
        <button
          type="button"
          onClick={() => dispatch({ type: 'fabric', fabric: null })}
          className={`flex flex-col overflow-hidden rounded-[28px] border-2 bg-panel-2 text-left ${state.fabric === null ? 'border-gold' : 'border-line'}`}
        >
          <div className="flex flex-1 items-center justify-center" style={{ background: variant.color_hex }}>
            <span className="rounded-full bg-black/50 px-5 py-2 text-[22px]">Original</span>
          </div>
          <div className="px-6 py-4">
            <div className="text-[26px]">As photographed</div>
            {headStarted && <div className="text-[21px] text-faint" data-testid="head-start">Already being prepared</div>}
          </div>
        </button>
        {fabrics.map((f) => (
          <button
            key={f.id}
            type="button"
            onClick={() => dispatch({ type: 'fabric', fabric: f })}
            className={`flex flex-col overflow-hidden rounded-[28px] border-2 bg-panel-2 text-left ${state.fabric?.id === f.id ? 'border-gold' : 'border-line'}`}
          >
            <img src={f.image_url} alt={f.name} className="h-[190px] w-full object-cover" />
            <div className="px-6 py-3">
              <div className="truncate text-[26px]">{f.name}</div>
              <div className="truncate text-[21px] text-faint">{f.material || (f.kind === 'pattern' ? 'Pattern' : 'Fabric')}</div>
            </div>
          </button>
        ))}
      </div>
      <div className="space-y-6 px-[72px] pt-8 pb-[80px]">
        {error && <div className="rounded-[24px] border-2 border-danger/50 px-8 py-6 text-[28px] text-[#f3c5c0]">{error}</div>}
        <Button className="w-full" disabled={busy} onClick={() => start(garment, variant, state.fabric)} data-testid="try-on-fabric">
          Try it on{state.fabric ? ` in ${state.fabric.name}` : ''}
        </Button>
      </div>
    </Screen>
  );
}
