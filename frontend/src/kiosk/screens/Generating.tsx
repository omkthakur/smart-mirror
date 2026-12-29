import { motion } from 'framer-motion';
import { useEffect, useRef, useState } from 'react';
import { kioskApi } from '../../api/client';
import type { Job } from '../../api/types';
import { useKiosk } from '../state';
import { Button, Notice, Screen, Spinner, useElapsed } from '../ui';

const STAGES: { key: Job['status'][]; label: string }[] = [
  { key: ['queued'], label: 'In queue' },
  { key: ['preparing'], label: 'Preparing' },
  { key: ['generating'], label: 'AI generating' },
  { key: ['finishing', 'succeeded'], label: 'Finishing' },
];

/** Shows the real backend job state (no simulated percentages): stage, queue position, elapsed time. */
export function Generating() {
  const { state, dispatch, go } = useKiosk();
  const [job, setJob] = useState<Job | null>(null);
  const [pollError, setPollError] = useState<string | null>(null);
  const [retrying, setRetrying] = useState(false);
  const handled = useRef<string | null>(null);
  const looksRef = useRef(state.looks);
  looksRef.current = state.looks;
  const elapsed = useElapsed(job?.started_at ?? job?.created_at ?? null);
  const token = state.token;
  const jobId = state.activeJobId;

  useEffect(() => {
    if (!token || !jobId) return;
    let stop = false;
    let timer: ReturnType<typeof setTimeout>;
    const tick = async () => {
      try {
        const j = await kioskApi.job(token, jobId);
        if (stop) return;
        setJob(j);
        setPollError(null);
        if (j.status === 'succeeded' && handled.current !== j.id) {
          handled.current = j.id;
          const url = await kioskApi.privateImage(token, `/api/jobs/${j.id}/result`);
          if (stop) {
            URL.revokeObjectURL(url);
            return;
          }
          const previous = looksRef.current.find((l) => l.job.id === j.id)?.resultUrl;
          if (previous) URL.revokeObjectURL(previous);
          dispatch({ type: 'look', look: { job: j, resultUrl: url } });
          return;
        }
        if (j.status === 'failed' || j.status === 'cancelled') return;
      } catch (e) {
        if (!stop) setPollError((e as Error).message);
      }
      timer = setTimeout(tick, 1200);
    };
    tick();
    return () => {
      stop = true;
      clearTimeout(timer);
    };
  }, [token, jobId, dispatch, retrying]);

  const retry = async () => {
    if (!token || !jobId) return;
    setRetrying(true);
    try {
      setJob(await kioskApi.retry(token, jobId));
    } catch (e) {
      setPollError((e as Error).message);
    } finally {
      setRetrying(false);
    }
  };

  const failed = job?.status === 'failed' || job?.status === 'cancelled';
  const stageIdx = job ? STAGES.findIndex((s) => s.key.includes(job.status)) : 0;

  return (
    <Screen>
      <div className="relative mx-[72px] mt-[110px] aspect-[3/4] overflow-hidden rounded-[40px] border-2 border-line bg-panel">
        {state.photoUrl && <img src={state.photoUrl} alt="Your photo" className={`absolute inset-0 h-full w-full object-cover transition duration-700 ${failed ? 'opacity-40 grayscale' : 'opacity-70 blur-[2px]'}`} />}
        {!failed && (
          <>
            <div className="absolute inset-0 bg-gradient-to-b from-transparent via-ink/20 to-ink/80" />
            <div className="scan-line absolute inset-x-0 h-1/3 bg-gradient-to-b from-transparent via-[color-mix(in_oklab,var(--accent)_45%,transparent)] to-transparent" />
          </>
        )}
        <div className="absolute inset-x-0 bottom-0 p-12">
          <div className="text-[26px] tracking-[0.3em] text-mute uppercase">Trying on</div>
          <div className="mt-2 font-display text-[56px] leading-tight">{job?.garment_name || state.garment?.name}</div>
        </div>
      </div>

      <div className="flex flex-1 flex-col px-[72px] pt-[56px] pb-[80px]">
        {!failed ? (
          <>
            <div className="flex items-center gap-6">
              <Spinner size={56} />
              <motion.div key={job?.stage_message} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="text-[38px]" data-testid="stage">
                {job?.stage_message ?? 'Submitting…'}
              </motion.div>
            </div>
            <div className="mt-10 grid grid-cols-4 gap-4">
              {STAGES.map((s, i) => (
                <div key={s.label}>
                  <div className={`h-[6px] rounded-full ${i < stageIdx ? 'bg-gold' : i === stageIdx ? 'bg-gold/60 animate-pulse' : 'bg-line'}`} />
                  <div className={`mt-3 text-[22px] ${i <= stageIdx ? 'text-ivory' : 'text-faint'}`}>{s.label}</div>
                </div>
              ))}
            </div>
            <div className="mt-10 space-y-2 text-[28px] text-mute">
              {job?.status === 'queued' && job.queue_position > 0 && <div>{job.queue_position} {job.queue_position === 1 ? 'person' : 'people'} ahead of you</div>}
              <div>
                {elapsed}s elapsed
                {job?.typical_seconds ? ` · usually takes about ${Math.round(job.typical_seconds)}s` : ''}
              </div>
            </div>
            {pollError && <div className="mt-8"><Notice tone="warn">Connection problem: {pollError}. Still trying…</Notice></div>}
            <div className="mt-auto text-center text-[24px] text-faint">The result is generated by an AI model and may differ from the real garment.</div>
          </>
        ) : (
          <>
            <Notice tone="error">
              <div className="mb-2 text-[34px]">We couldn’t create this look.</div>
              <div className="text-[27px]" data-testid="job-error">{job?.error}</div>
            </Notice>
            <div className="mt-auto grid grid-cols-2 gap-6">
              <Button variant="ghost" onClick={() => go('garments')}>
                Choose another
              </Button>
              <Button onClick={retry} disabled={retrying || job?.retryable === false} data-testid="retry">
                Try again
              </Button>
            </div>
          </>
        )}
      </div>
    </Screen>
  );
}
