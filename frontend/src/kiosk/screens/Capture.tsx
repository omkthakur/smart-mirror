import { AnimatePresence, motion } from 'framer-motion';
import { useCallback, useEffect, useRef, useState } from 'react';
import { kioskApi } from '../../api/client';
import { CameraError, captureFrame, classifyCameraError, listCameras, openCamera, stopStream } from '../camera';
import { useKiosk } from '../state';
import { Button, Header, Notice, Screen, Spinner } from '../ui';

type Phase = 'starting' | 'live' | 'countdown' | 'review' | 'uploading' | 'checked' | 'error';

function FramingGuide() {
  return (
    <svg viewBox="0 0 300 400" className="pointer-events-none absolute inset-0 h-full w-full" preserveAspectRatio="none" aria-hidden>
      <defs>
        <linearGradient id="g" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="white" stopOpacity="0.85" />
          <stop offset="1" stopColor="white" stopOpacity="0.35" />
        </linearGradient>
      </defs>
      <g fill="none" stroke="url(#g)" strokeWidth="1.4" strokeDasharray="5 5">
        <ellipse cx="150" cy="62" rx="22" ry="27" />
        <path d="M150 92 C120 92 100 100 92 112 L70 200 M150 92 C180 92 200 100 208 112 L230 200 M110 112 L112 220 L118 372 M190 112 L188 220 L182 372 M112 220 L188 220" />
      </g>
      <g stroke="white" strokeOpacity="0.9" strokeWidth="3" fill="none">
        <path d="M12 40 V12 H40 M260 12 H288 V40 M288 360 V388 H260 M40 388 H12 V360" />
      </g>
    </svg>
  );
}

export function Capture() {
  const { state, dispatch, go } = useKiosk();
  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const [phase, setPhase] = useState<Phase>('starting');
  const [error, setError] = useState<CameraError | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [cameras, setCameras] = useState<MediaDeviceInfo[]>([]);
  const [deviceId, setDeviceId] = useState<string | null>(null);
  const [count, setCount] = useState(3);
  const [shot, setShot] = useState<{ blob: Blob; url: string } | null>(null);
  const [warnings, setWarnings] = useState<string[]>([]);

  const start = useCallback(async (id: string | null) => {
    setPhase('starting');
    setError(null);
    stopStream(streamRef.current);
    try {
      const stream = await openCamera(id);
      streamRef.current = stream;
      const track = stream.getVideoTracks()[0];
      track.addEventListener('ended', () => {
        setError(new CameraError('not-found', 'The camera was disconnected. Reconnect it and tap “Try again”.'));
        setPhase('error');
      });
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play().catch(() => undefined);
      }
      setCameras(await listCameras());
      setDeviceId(track.getSettings().deviceId ?? id);
      setPhase('live');
    } catch (e) {
      setError(classifyCameraError(e));
      setPhase('error');
    }
  }, []);

  useEffect(() => {
    start(null);
    const onDevices = () => listCameras().then(setCameras).catch(() => undefined);
    navigator.mediaDevices?.addEventListener?.('devicechange', onDevices);
    return () => {
      navigator.mediaDevices?.removeEventListener?.('devicechange', onDevices);
      stopStream(streamRef.current);
    };
  }, [start]);

  // countdown → capture
  useEffect(() => {
    if (phase !== 'countdown') return;
    if (count === 0) {
      const v = videoRef.current;
      if (!v) return;
      captureFrame(v)
        .then((blob) => {
          setShot({ blob, url: URL.createObjectURL(blob) });
          setPhase('review');
        })
        .catch((e) => {
          setUploadError((e as Error).message);
          setPhase('live');
        });
      return;
    }
    const t = setTimeout(() => setCount((c) => c - 1), 1000);
    return () => clearTimeout(t);
  }, [phase, count]);

  const retake = () => {
    if (shot) URL.revokeObjectURL(shot.url);
    setShot(null);
    setWarnings([]);
    setUploadError(null);
    if (streamRef.current?.active) setPhase('live');
    else start(deviceId);
  };

  const confirm = async (blob: Blob, url: string) => {
    if (!state.token) return;
    setPhase('uploading');
    setUploadError(null);
    try {
      const info = await kioskApi.uploadPhoto(state.token, blob);
      dispatch({ type: 'photo', url, warnings: info.warnings });
      if (info.warnings.length) {
        setWarnings(info.warnings);
        setPhase('checked');
      } else {
        stopStream(streamRef.current);
        go('categories');
      }
    } catch (e) {
      setUploadError((e as Error).message);
      setPhase(shot ? 'review' : 'live');
    }
  };

  const onFile = (f: File | undefined) => {
    if (!f) return;
    const url = URL.createObjectURL(f);
    setShot({ blob: f, url });
    setPhase('review');
  };

  const showLive = phase === 'starting' || phase === 'live' || phase === 'countdown';

  return (
    <Screen>
      <Header
        title={phase === 'review' || phase === 'uploading' || phase === 'checked' ? 'Happy with this photo?' : 'Strike a pose'}
        subtitle={
          phase === 'review' || phase === 'uploading' || phase === 'checked'
            ? 'This is the photo the AI will dress. Your face, body and background stay the same.'
            : 'Stand about 2–3 metres away, facing the screen, arms slightly away from your body.'
        }
        onBack={() => {
          stopStream(streamRef.current);
          go('welcome');
        }}
        step="Step 1 of 3"
      />

      <div className="relative mx-[72px] mt-[44px] aspect-[3/4] overflow-hidden rounded-[40px] border-2 border-line bg-panel" data-testid="camera-stage">
        <video
          ref={videoRef}
          playsInline
          muted
          className={`absolute inset-0 h-full w-full -scale-x-100 object-cover transition-opacity ${showLive ? 'opacity-100' : 'opacity-0'}`}
        />
        {showLive && phase !== 'starting' && <FramingGuide />}
        {phase === 'starting' && (
          <div className="absolute inset-0 flex flex-col items-center justify-center gap-6 text-mute">
            <Spinner />
            <span className="text-[30px]">Starting camera…</span>
          </div>
        )}
        {shot && !showLive && <img src={shot.url} alt="Captured" className="absolute inset-0 h-full w-full object-cover" />}
        {phase === 'error' && error && (
          <div className="absolute inset-0 flex flex-col items-center justify-center gap-8 p-16 text-center">
            <svg width="96" height="96" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.3" className="text-mute">
              <path d="M3 7h3l2-3h8l2 3h3v12H3z M2 2l20 20" />
            </svg>
            <p className="text-[34px] leading-snug">{error.message}</p>
            <Button variant="ghost" onClick={() => start(deviceId)}>
              Try again
            </Button>
          </div>
        )}
        <AnimatePresence>
          {phase === 'countdown' && count > 0 && (
            <motion.div
              key={count}
              className="absolute inset-0 flex items-center justify-center font-display text-[360px] text-ivory drop-shadow-2xl"
              initial={{ scale: 1.6, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.6, opacity: 0 }}
              transition={{ duration: 0.45 }}
            >
              {count}
            </motion.div>
          )}
        </AnimatePresence>
        {phase === 'uploading' && (
          <div className="absolute inset-0 flex flex-col items-center justify-center gap-6 bg-black/55">
            <Spinner />
            <span className="text-[30px]">Checking your photo…</span>
          </div>
        )}
      </div>

      <div className="mt-auto space-y-6 px-[72px] pb-[80px]">
        {uploadError && <Notice tone="error">{uploadError}</Notice>}
        {phase === 'checked' && (
          <Notice tone="warn">
            <div className="mb-2 font-medium">A few things to check:</div>
            <ul className="list-disc space-y-1 pl-8">
              {warnings.map((w) => (
                <li key={w}>{w}</li>
              ))}
            </ul>
          </Notice>
        )}

        {showLive && (
          <>
            <Button className="w-full" disabled={phase !== 'live'} onClick={() => { setCount(3); setPhase('countdown'); }} data-testid="capture">
              <svg width="44" height="44" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"><circle cx="12" cy="12" r="9" /><circle cx="12" cy="12" r="4" fill="currentColor" /></svg>
              Take photo
            </Button>
            <div className="flex items-center justify-between">
              {cameras.length > 1 ? (
                <select
                  className="h-[80px] rounded-full border-2 border-line bg-panel px-8 text-[26px] text-ivory"
                  value={deviceId ?? ''}
                  onChange={(e) => start(e.target.value)}
                  aria-label="Camera"
                >
                  {cameras.map((c, i) => (
                    <option key={c.deviceId} value={c.deviceId}>
                      {c.label || `Camera ${i + 1}`}
                    </option>
                  ))}
                </select>
              ) : (
                <span />
              )}
              <Button variant="quiet" onClick={() => fileRef.current?.click()}>
                Upload a photo instead
              </Button>
            </div>
          </>
        )}
        {phase === 'error' && (
          <Button variant="ghost" className="w-full" onClick={() => fileRef.current?.click()}>
            Upload a photo instead
          </Button>
        )}
        {(phase === 'review' || phase === 'uploading') && shot && (
          <div className="grid grid-cols-2 gap-6">
            <Button variant="ghost" onClick={retake} disabled={phase === 'uploading'}>
              Retake
            </Button>
            <Button onClick={() => confirm(shot.blob, shot.url)} disabled={phase === 'uploading'} data-testid="confirm-photo">
              Use this photo
            </Button>
          </div>
        )}
        {phase === 'checked' && (
          <div className="grid grid-cols-2 gap-6">
            <Button variant="ghost" onClick={retake}>
              Retake
            </Button>
            <Button
              onClick={() => {
                stopStream(streamRef.current);
                go('categories');
              }}
              data-testid="continue-anyway"
            >
              Continue
            </Button>
          </div>
        )}
        <input ref={fileRef} type="file" accept="image/jpeg,image/png,image/webp" className="hidden" onChange={(e) => onFile(e.target.files?.[0])} data-testid="photo-file" />
      </div>
    </Screen>
  );
}
