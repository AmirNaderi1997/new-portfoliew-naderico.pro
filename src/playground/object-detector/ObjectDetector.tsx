import { useEffect, useRef, useState } from 'react';
import type { ObjectDetection } from '@tensorflow-models/coco-ssd';

import { useLanguage } from '../../i18n/useLanguage';
import { scaleBox } from './logic';

type ErrorKind =
  'camera-denied' | 'camera-unavailable' | 'webgl' | 'model' | 'detection' | 'timeout';

const MESSAGES: Record<ErrorKind, { en: string; fa: string }> = {
  'camera-denied': {
    en: "Camera access was denied. Check your browser's site permissions and try again.",
    fa: 'دسترسی دوربین رد شد. مجوزهای سایت در مرورگر را بررسی کنید و دوباره تلاش کنید.',
  },
  'camera-unavailable': {
    en: 'No camera found on this device.',
    fa: 'دوربینی در این دستگاه یافت نشد.',
  },
  webgl: {
    en: 'WebGL is unavailable. The model will use CPU mode, which is slower.',
    fa: 'WebGL در دسترس نیست. مدل از حالت CPU استفاده می‌کند که کندتر است.',
  },
  model: {
    en: 'Model could not load. The weight files may be missing or corrupted.',
    fa: 'مدل بارگذاری نشد. فایل‌های وزن ممکن است ناقص باشند.',
  },
  detection: {
    en: 'Detection stopped unexpectedly.',
    fa: 'تشخیص اشیا به‌طور غیرمنتظره متوقف شد.',
  },
  timeout: {
    en: 'Loading timed out. Your device may be too slow for this model.',
    fa: 'بارگذاری زمان‌بر شد. دستگاه شما ممکن است برای این مدل کند باشد.',
  },
};

function withTimeout<T>(promise: Promise<T>, ms: number): Promise<T> {
  return new Promise((resolve, reject) => {
    const timer = window.setTimeout(() => reject(new Error('timeout')), ms);
    promise.then(
      (v) => {
        window.clearTimeout(timer);
        resolve(v);
      },
      (e: unknown) => {
        window.clearTimeout(timer);
        reject(e);
      },
    );
  });
}

export default function ObjectDetector() {
  const { language } = useLanguage();
  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const frameRef = useRef(0);
  const activeRef = useRef(true);
  const [started, setStarted] = useState(false);
  const [loading, setLoading] = useState(false);
  const [status, setStatus] = useState('');
  const [errorKind, setErrorKind] = useState<ErrorKind | null>(null);
  const [webglWarning, setWebglWarning] = useState(false);
  const [count, setCount] = useState(0);

  useEffect(() => {
    activeRef.current = true;
    return () => {
      activeRef.current = false;
      cancelAnimationFrame(frameRef.current);
      streamRef.current?.getTracks().forEach((t) => t.stop());
    };
  }, []);

  const reset = () => {
    cancelAnimationFrame(frameRef.current);
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    setStarted(false);
    setLoading(false);
    setCount(0);
  };

  const startCamera = async () => {
    reset();
    setErrorKind(null);
    setWebglWarning(false);
    setLoading(true);

    // 1. Camera
    setStatus(language === 'fa' ? 'درخواست دوربین…' : 'Requesting camera…');
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'environment', width: 640, height: 480 },
      });
    } catch (cause) {
      if (!activeRef.current) return;
      setLoading(false);
      if (cause instanceof DOMException && cause.name === 'NotAllowedError') {
        setErrorKind('camera-denied');
      } else {
        setErrorKind('camera-unavailable');
      }
      return;
    }
    streamRef.current = stream;
    const video = videoRef.current;
    if (!video || !activeRef.current) return;
    video.srcObject = stream;
    try {
      await withTimeout(video.play(), 15_000);
    } catch {
      if (!activeRef.current) return;
      setLoading(false);
      setErrorKind('timeout');
      return;
    }

    // 2. TF backend
    setStatus(language === 'fa' ? 'آماده‌سازی موتور…' : 'Initializing engine…');
    try {
      const tf = await import('@tensorflow/tfjs');
      try {
        tf.setBackend('webgl');
        await tf.ready();
      } catch {
        setWebglWarning(true);
        tf.setBackend('cpu');
        await tf.ready();
      }
    } catch {
      if (!activeRef.current) return;
      setLoading(false);
      setErrorKind('model');
      return;
    }

    // 3. Load model with self-hosted weights
    setStatus(language === 'fa' ? 'بارگذاری مدل…' : 'Loading model…');
    let model: ObjectDetection;
    try {
      const base = (import.meta.env.BASE_URL || '/').replace(/\/$/, '');
      const cocoSsd = await import('@tensorflow-models/coco-ssd');
      model = await withTimeout(
        cocoSsd.load({
          base: 'lite_mobilenet_v2',
          modelUrl: `${base}/models/coco-ssd/model.json`,
        }),
        60_000,
      );
    } catch (cause) {
      if (!activeRef.current) return;
      setLoading(false);
      const msg = cause instanceof Error ? cause.message : '';
      setErrorKind(msg === 'timeout' ? 'timeout' : 'model');
      return;
    }

    if (!activeRef.current) return;
    setStarted(true);
    setLoading(false);
    setStatus('');

    // 4. Detection loop
    const detect = async () => {
      if (!activeRef.current || video.paused) return;
      try {
        const predictions = await model.detect(video);
        if (!activeRef.current) return;
        const canvas = canvasRef.current;
        const ctx = canvas?.getContext('2d');
        if (canvas && ctx) {
          canvas.width = video.videoWidth;
          canvas.height = video.videoHeight;
          ctx.clearRect(0, 0, canvas.width, canvas.height);
          for (const p of predictions) {
            const [x, y, w, h] = scaleBox(p.bbox, video.videoWidth, canvas.width);
            ctx.strokeStyle = '#00ff88';
            ctx.lineWidth = 2;
            ctx.strokeRect(x, y, w, h);
            ctx.fillStyle = '#00ff88';
            ctx.font = '14px sans-serif';
            ctx.fillText(
              `${p.class} ${Math.round(p.score * 100)}%`,
              x,
              y > 20 ? y - 5 : y + 15,
            );
          }
        }
        setCount(predictions.length);
        frameRef.current = requestAnimationFrame(() => void detect());
      } catch {
        if (!activeRef.current) return;
        setErrorKind('detection');
        reset();
      }
    };
    void detect();
  };

  const t = (key: ErrorKind) => MESSAGES[key][language];

  return (
    <section className="flex flex-col items-center gap-4">
      <p className="text-sm text-fg-muted">
        {language === 'fa'
          ? 'دوربین فقط پس از فشردن دکمه فعال می‌شود. تصویر روی دستگاه شما پردازش می‌شود و آپلود نمی‌شود.'
          : 'Camera access starts only after you press the button. Video is processed on your device and never uploaded.'}
      </p>

      {!started && !loading && (
        <button
          type="button"
          onClick={() => void startCamera()}
          className="rounded bg-accent px-5 py-2 font-semibold text-accent-contrast"
        >
          {errorKind
            ? language === 'fa'
              ? 'تلاش دوباره'
              : 'Retry'
            : language === 'fa'
              ? 'شروع دوربین'
              : 'Start camera'}
        </button>
      )}

      {loading && status && (
        <p role="status" className="text-sm text-fg-muted">
          {status}
        </p>
      )}

      {webglWarning && (
        <p role="status" className="text-sm text-yellow-400">
          {t('webgl')}
        </p>
      )}

      {errorKind && (
        <p role="alert" className="text-red-400">
          {t(errorKind)}
        </p>
      )}

      <div className="relative max-w-full">
        <video
          ref={videoRef}
          playsInline
          muted
          className="max-w-full rounded"
          style={{ display: started || loading ? 'block' : 'none' }}
        />
        <canvas
          ref={canvasRef}
          className="pointer-events-none absolute inset-0 h-full w-full"
        />
      </div>

      {started && (
        <div className="flex items-center gap-4">
          <p aria-live="polite" className="text-sm text-fg-muted">
            {language === 'fa' ? `${count} شیء شناسایی شد` : `${count} objects detected`}
          </p>
          <button
            type="button"
            onClick={reset}
            className="rounded border border-border-strong px-3 py-1 text-sm"
          >
            {language === 'fa' ? 'توقف' : 'Stop'}
          </button>
        </div>
      )}
    </section>
  );
}
