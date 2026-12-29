import { useCallback } from 'react';
import { kioskApi } from '../api/client';
import { useKiosk } from './state';

/** Ends the customer's session on the server (deleting their photo) and clears everything locally. */
export function useEndSession() {
  const { state, dispatch } = useKiosk();
  return useCallback(
    async ({ keepShared = false }: { keepShared?: boolean } = {}) => {
      const { token, photoUrl, looks } = state;
      if (token) await kioskApi.endSession(token, keepShared).catch(() => undefined);
      if (photoUrl) URL.revokeObjectURL(photoUrl);
      looks.forEach((l) => l.resultUrl && URL.revokeObjectURL(l.resultUrl));
      dispatch({ type: 'reset' });
    },
    [state, dispatch],
  );
}
