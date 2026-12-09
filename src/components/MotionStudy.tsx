import { useEffect, useRef, useState } from 'react';
import { Pause, Play } from 'lucide-react';
import { useLanguage } from '../i18n/useLanguage';
import { ui } from '../i18n/ui';
import type { Localized } from '../content/types';

type MotionStudyProps = {
  /** File stem under public/motion-studies (an .mp4 film and a .webp poster). */
  id?: string;
  label?: Localized;
  duration?: Localized;
  /** Letterbox colour, matched to the film's own background. */
  backdrop?: string;
  /** Show the film's name above its length (gallery cards); the bento tile titles it itself. */
  titled?: boolean;
};

/** One film made with the motion tool, with an explicit static/reduced-motion state. */
export const MotionStudy = ({
  id = 'data',
  label = ui.motionData,
  duration = ui.motionDuration,
  backdrop,
  titled = false,
}: MotionStudyProps) => {
  const { t } = useLanguage();
  const holder = useRef<HTMLElement>(null);
  const video = useRef<HTMLVideoElement>(null);
  const [ready, setReady] = useState(() => typeof IntersectionObserver === 'undefined');
  const [visible, setVisible] = useState(
    () => typeof IntersectionObserver === 'undefined',
  );
  const [enabled, setEnabled] = useState(
    () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches === false,
  );
  const [tabVisible, setTabVisible] = useState(() => !document.hidden);
  const [playing, setPlaying] = useState(false);
  const [failed, setFailed] = useState(false);
  const base = `${import.meta.env.BASE_URL}motion-studies/${id}`;

  useEffect(() => {
    if (!holder.current || typeof IntersectionObserver === 'undefined') return;
    const warmup = new IntersectionObserver(
      ([entry]) => {
        if (entry?.isIntersecting) {
          setReady(true);
          warmup.disconnect();
        }
      },
      { rootMargin: '200px' },
    );
    const viewport = new IntersectionObserver(
      ([entry]) =>
        setVisible(Boolean(entry?.isIntersecting && entry.intersectionRatio >= 0.2)),
      { threshold: 0.2 },
    );
    warmup.observe(holder.current);
    viewport.observe(holder.current);
    return () => {
      warmup.disconnect();
      viewport.disconnect();
    };
  }, []);

  useEffect(() => {
    const query = window.matchMedia?.('(prefers-reduced-motion: reduce)');
    const preferenceChanged = () => {
      if (query?.matches) setEnabled(false);
    };
    const visibilityChanged = () => setTabVisible(!document.hidden);
    query?.addEventListener('change', preferenceChanged);
    document.addEventListener('visibilitychange', visibilityChanged);
    return () => {
      query?.removeEventListener('change', preferenceChanged);
      document.removeEventListener('visibilitychange', visibilityChanged);
    };
  }, []);

  useEffect(() => {
    const media = video.current;
    if (!media) return;
    if (ready && visible && tabVisible && enabled) {
      void media.play().catch(() => undefined);
    } else if (!media.paused) media.pause();
  }, [ready, visible, tabVisible, enabled]);

  const toggle = () => {
    const media = video.current;
    if (!media) return;
    if (playing) {
      setEnabled(false);
      media.pause();
    } else {
      setReady(true);
      setFailed(false);
      setEnabled(true);
      if (failed) media.load();
      void media.play().catch(() => undefined);
    }
  };

  return (
    <figure ref={holder} className="motion-study" data-study={id}>
      <div
        className="motion-study-screen"
        style={backdrop ? { background: backdrop } : undefined}
      >
        <img src={`${base}.webp`} alt="" width={1440} height={1080} loading="lazy" />
        <video
          ref={video}
          {...{ loading: 'lazy' }}
          src={ready ? `${base}.mp4` : undefined}
          poster={ready ? `${base}.webp` : undefined}
          width={1440}
          height={1080}
          preload="none"
          muted
          loop
          playsInline
          aria-label={t(label)}
          onPlay={() => setPlaying(true)}
          onPause={() => setPlaying(false)}
          onError={() => setFailed(true)}
        />
      </div>
      <figcaption>
        {titled ? (
          <span className="motion-study__meta">
            <strong>{t(label)}</strong>
            <span>{t(duration)}</span>
          </span>
        ) : (
          <span>{t(duration)}</span>
        )}
        <button
          type="button"
          onClick={toggle}
          aria-label={`${t(playing ? ui.pausePreview : ui.playPreview)}: ${t(label)}`}
        >
          {playing ? (
            <Pause size={18} aria-hidden="true" />
          ) : (
            <Play size={18} aria-hidden="true" />
          )}
        </button>
      </figcaption>
      {failed && <p role="status">{t(ui.motionPlaybackError)}</p>}
    </figure>
  );
};
