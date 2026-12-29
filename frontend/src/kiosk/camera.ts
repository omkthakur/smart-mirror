/** Browser camera helpers (getUserMedia). Pure functions + small class; no React. */

export type CameraErrorKind = 'denied' | 'not-found' | 'in-use' | 'insecure' | 'unsupported' | 'unknown';

export class CameraError extends Error {
  kind: CameraErrorKind;
  constructor(kind: CameraErrorKind, message: string) {
    super(message);
    this.kind = kind;
  }
}

export function classifyCameraError(e: unknown): CameraError {
  if (e instanceof CameraError) return e;
  const name = (e as { name?: string })?.name ?? '';
  switch (name) {
    case 'NotAllowedError':
    case 'SecurityError':
      return new CameraError('denied', 'Camera access was blocked. Allow camera access in the browser settings to take your photo.');
    case 'NotFoundError':
    case 'OverconstrainedError':
      return new CameraError('not-found', 'No camera was found. Connect a camera, or upload a photo instead.');
    case 'NotReadableError':
    case 'AbortError':
      return new CameraError('in-use', 'The camera is busy in another application. Close it and try again.');
    default:
      return new CameraError('unknown', `The camera could not start (${name || 'unknown error'}).`);
  }
}

export async function listCameras(): Promise<MediaDeviceInfo[]> {
  if (!navigator.mediaDevices?.enumerateDevices) return [];
  const devices = await navigator.mediaDevices.enumerateDevices();
  return devices.filter((d) => d.kind === 'videoinput');
}

export async function openCamera(deviceId?: string | null): Promise<MediaStream> {
  if (!window.isSecureContext) {
    throw new CameraError('insecure',
      `Browsers only allow the camera on secure pages. Open https://${location.hostname}:5174 instead, or use “Upload a photo”.`);
  }
  if (!navigator.mediaDevices?.getUserMedia) throw new CameraError('unsupported', 'This browser cannot access cameras.');
  const video: MediaTrackConstraints = {
    width: { ideal: 1920 },
    height: { ideal: 1080 },
    ...(deviceId ? { deviceId: { exact: deviceId } } : { facingMode: 'user' }),
  };
  try {
    return await navigator.mediaDevices.getUserMedia({ video, audio: false });
  } catch (e) {
    throw classifyCameraError(e);
  }
}

export function stopStream(stream: MediaStream | null | undefined) {
  stream?.getTracks().forEach((t) => t.stop());
}

/** Portrait 3:4 crop centred on the frame – the aspect the try-on models are trained on. */
export function portraitCrop(srcW: number, srcH: number, aspect = 3 / 4) {
  let w = srcW;
  let h = srcH;
  if (srcW / srcH > aspect) w = Math.round(srcH * aspect);
  else h = Math.round(srcW / aspect);
  return { sx: Math.round((srcW - w) / 2), sy: Math.round((srcH - h) / 2), sw: w, sh: h };
}

/**
 * Capture the current video frame as a JPEG. The *stored* photo is un-mirrored (true orientation);
 * only the on-screen preview is mirrored like a mirror.
 */
export async function captureFrame(video: HTMLVideoElement, quality = 0.93): Promise<Blob> {
  const { videoWidth: vw, videoHeight: vh } = video;
  if (!vw || !vh) throw new Error('Camera not ready yet');
  const c = portraitCrop(vw, vh);
  const canvas = document.createElement('canvas');
  canvas.width = c.sw;
  canvas.height = c.sh;
  const ctx = canvas.getContext('2d');
  if (!ctx) throw new Error('Canvas unavailable');
  ctx.drawImage(video, c.sx, c.sy, c.sw, c.sh, 0, 0, c.sw, c.sh);
  return new Promise((resolve, reject) => canvas.toBlob((b) => (b ? resolve(b) : reject(new Error('Capture failed'))), 'image/jpeg', quality));
}
