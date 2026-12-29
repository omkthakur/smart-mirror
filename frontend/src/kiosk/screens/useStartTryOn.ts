import { useState } from 'react';
import { kioskApi } from '../../api/client';
import type { Fabric, Garment, Variant } from '../../api/types';
import { useKiosk } from '../state';

/**
 * Starts try-on jobs.
 *
 * `start` submits a job and moves to the generating screen. If a head start for the same garment "as photographed"
 * is already running (begun while the customer browsed fabrics), it is reused instead of starting again; any other
 * head start is cancelled so it does not hold up the GPU queue.
 *
 * `headStart` begins generating the garment as photographed in the background, without leaving the current screen.
 */
export function useStartTryOn() {
  const { state, dispatch } = useKiosk();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const token = state.token;
  const hs = state.headStart;

  const dropHeadStart = async () => {
    if (!hs || !token) return;
    dispatch({ type: 'headStart', headStart: null });
    await kioskApi.cancel(token, hs.jobId).catch(() => undefined);
  };

  const start = async (garment: Garment, variant: Variant, fabric: Fabric | null) => {
    if (!token) return;
    if (!fabric && hs && hs.garmentId === garment.id && hs.variantId === variant.id) {
      dispatch({ type: 'job', jobId: hs.jobId });
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await dropHeadStart();
      const job = await kioskApi.startTryOn(token, { garment_id: garment.id, variant_id: variant.id, fabric_id: fabric?.id ?? null });
      dispatch({ type: 'job', jobId: job.id });
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const headStart = async (garment: Garment, variant: Variant) => {
    if (!token || (hs && hs.garmentId === garment.id && hs.variantId === variant.id)) return;
    try {
      await dropHeadStart();
      const job = await kioskApi.startTryOn(token, { garment_id: garment.id, variant_id: variant.id, fabric_id: null });
      dispatch({ type: 'headStart', headStart: { garmentId: garment.id, variantId: variant.id, jobId: job.id } });
    } catch {
      // A head start is only an optimisation: if it cannot start, "Try it on" starts the job normally.
    }
  };

  return { start, headStart, busy, error };
}
