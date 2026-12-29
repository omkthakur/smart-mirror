import { describe, expect, it } from 'vitest';
import { classifyCameraError, portraitCrop } from './camera';
import { kioskInitialState, kioskReducer } from './state';

describe('portraitCrop', () => {
  it('crops a landscape 1920x1080 frame to a centred 3:4 portrait', () => {
    const c = portraitCrop(1920, 1080);
    expect(c.sh).toBe(1080);
    expect(c.sw).toBe(810);
    expect(c.sx).toBe(555);
    expect(c.sy).toBe(0);
  });
  it('crops a tall 1080x1920 frame vertically', () => {
    const c = portraitCrop(1080, 1920);
    expect(c.sw).toBe(1080);
    expect(c.sh).toBe(1440);
    expect(c.sy).toBe(240);
  });
});

describe('classifyCameraError', () => {
  it.each([
    ['NotAllowedError', 'denied'],
    ['NotFoundError', 'not-found'],
    ['NotReadableError', 'in-use'],
    ['WeirdError', 'unknown'],
  ])('%s -> %s', (name, kind) => {
    expect(classifyCameraError({ name }).kind).toBe(kind);
  });
});

describe('kiosk reducer', () => {
  it('selecting a category clears garment and fabric and opens the garment list', () => {
    const s = kioskReducer(
      { ...kioskInitialState, fabric: { id: 1 } as never, garment: { id: 2 } as never },
      { type: 'category', category: { id: 3 } as never },
    );
    expect(s.screen).toBe('garments');
    expect(s.garment).toBeNull();
    expect(s.fabric).toBeNull();
  });
  it('reset keeps the loaded catalogue but forgets the customer', () => {
    const s = kioskReducer(
      { ...kioskInitialState, token: 'x', photoUrl: 'blob:1', catalog: { categories: [], garments: [], fabrics: [] } },
      { type: 'reset' },
    );
    expect(s.token).toBeNull();
    expect(s.photoUrl).toBeNull();
    expect(s.catalog).not.toBeNull();
    expect(s.screen).toBe('welcome');
  });
  it('adding a look shows the result screen and replaces an older copy of the same job', () => {
    const job = { id: 'j1' } as never;
    let s = kioskReducer(kioskInitialState, { type: 'look', look: { job, resultUrl: 'a' } });
    s = kioskReducer(s, { type: 'look', look: { job, resultUrl: 'b' } });
    expect(s.looks).toHaveLength(1);
    expect(s.looks[0].resultUrl).toBe('b');
    expect(s.screen).toBe('result');
  });
  it('choosing a different garment drops a previously chosen fabric', () => {
    const s = kioskReducer({ ...kioskInitialState, fabric: { id: 9 } as never }, { type: 'garment', garment: { id: 1 } as never, variant: { id: 2 } as never });
    expect(s.fabric).toBeNull();
    expect(s.variant).toEqual({ id: 2 });
  });
  it('submitting a job opens the generating screen; updateJob only touches the matching look', () => {
    let s = kioskReducer(kioskInitialState, { type: 'job', jobId: 'j1' });
    expect(s.screen).toBe('generating');
    s = kioskReducer(s, { type: 'look', look: { job: { id: 'j1', saved: false } as never, resultUrl: 'a' } });
    s = kioskReducer(s, { type: 'look', look: { job: { id: 'j2', saved: false } as never, resultUrl: 'b' } });
    s = kioskReducer(s, { type: 'updateJob', job: { id: 'j1', saved: true } as never });
    expect(s.looks.find((l) => l.job.id === 'j1')!.job.saved).toBe(true);
    expect(s.looks.find((l) => l.job.id === 'j2')!.job.saved).toBe(false);
    expect(s.currentLookId).toBe('j2');
  });
  it('using a head-start job consumes it; starting a different job keeps it until cancelled', () => {
    const hs = { garmentId: 1, variantId: 2, jobId: 'early' };
    let s = kioskReducer(kioskInitialState, { type: 'headStart', headStart: hs });
    expect(kioskReducer(s, { type: 'job', jobId: 'other' }).headStart).toEqual(hs);
    s = kioskReducer(s, { type: 'job', jobId: 'early' });
    expect(s.headStart).toBeNull();
    expect(s.activeJobId).toBe('early');
    expect(kioskReducer({ ...s, headStart: hs }, { type: 'reset' }).headStart).toBeNull();
  });
});
