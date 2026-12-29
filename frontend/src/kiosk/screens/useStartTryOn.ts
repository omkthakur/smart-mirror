import { useState } from 'react';
import { kioskApi } from '../../api/client';
import type { Fabric, Garment, Variant } from '../../api/types';
import { useKiosk } from '../state';

/** Submits a try-on job for the confirmed photo and moves to the generating screen. */
export function useStartTryOn() {
  const { state, dispatch } = useKiosk();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const start = async (garment: Garment, variant: Variant, fabric: Fabric | null) => {
    if (!state.token) return;
    setBusy(true);
    setError(null);
    try {
      const job = await kioskApi.startTryOn(state.token, { garment_id: garment.id, variant_id: variant.id, fabric_id: fabric?.id ?? null });
      dispatch({ type: 'job', jobId: job.id });
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return { start, busy, error };
}
