import { Link } from 'react-router-dom';

import { playgroundProjects } from '../content/projects';
import { ROUTES } from '../routes';
import { seo, ui } from '../i18n/ui';
import { useLanguage } from '../i18n/useLanguage';
import { useSeo } from '../seo/useSeo';
import { TechTag } from '../components/TechTag';
import { Reveal } from '../system/Reveal';
import { Tilt } from '../system/Tilt';

const previewFrame =
  'mb-4 flex aspect-video w-full flex-col justify-center overflow-hidden rounded border border-border-subtle bg-gradient-to-br from-surface-hover to-surface p-4';

const ChatPreview = () => (
  <div className={`${previewFrame} gap-2.5`} aria-hidden="true" dir="ltr">
    <div className="ms-auto max-w-[70%] rounded-2xl bg-accent/20 px-3 py-2">
      <div className="h-1.5 w-24 rounded bg-accent/70" />
    </div>
    <div className="max-w-[85%] space-y-1.5 rounded-2xl border border-border-subtle bg-background/60 px-3 py-2.5">
      <div className="h-1.5 w-40 rounded bg-fg-muted/50" />
      <div className="h-1.5 w-32 rounded bg-fg-muted/40" />
      <div className="h-1.5 w-20 rounded bg-fg-muted/30" />
    </div>
    <div className="ms-auto max-w-[60%] rounded-2xl bg-accent/20 px-3 py-2">
      <div className="h-1.5 w-16 rounded bg-accent/70" />
    </div>
    <div className="mt-1 flex items-center gap-2 rounded-full border border-border-strong bg-background/60 px-3 py-1.5">
      <div className="h-1.5 flex-1 rounded bg-fg-muted/30" />
      <span className="text-xs text-accent">✦</span>
    </div>
  </div>
);

const DownloaderPreview = () => (
  <div className={`${previewFrame} gap-3`} aria-hidden="true" dir="ltr">
    <div className="flex items-center gap-3 rounded-lg border border-border-subtle bg-background/60 p-2.5">
      <div className="flex h-12 w-20 shrink-0 items-center justify-center rounded bg-accent/20 text-accent">
        ▶
      </div>
      <div className="flex-1 space-y-1.5">
        <div className="h-1.5 w-3/4 rounded bg-fg-muted/50" />
        <div className="h-1.5 w-1/2 rounded bg-fg-muted/30" />
      </div>
    </div>
    <div className="flex gap-2 text-[10px] font-semibold">
      <span className="rounded-full border border-accent bg-accent/15 px-2.5 py-1 text-fg">
        MP4
      </span>
      <span className="rounded-full border border-border-strong px-2.5 py-1 text-fg-muted">
        MP3
      </span>
      <span className="rounded-full border border-border-strong px-2.5 py-1 text-fg-muted">
        1080p
      </span>
    </div>
    <div className="h-2 w-full overflow-hidden rounded-full bg-border-subtle">
      <div className="h-full w-2/3 rounded-full bg-accent" />
    </div>
  </div>
);

export const PlaygroundPage = () => {
  const { t } = useLanguage();
  useSeo({
    title: t(seo.playgroundTitle),
    description: t(seo.playgroundDescription),
    path: 'playground',
  });

  return (
    <>
      <header className="page-intro">
        <p className="telemetry">
          <span className="pulse" aria-hidden="true" />
          {t({
            en: `${playgroundProjects.length} tools online`,
            fa: `${playgroundProjects.length.toLocaleString('fa-IR')} ابزار آنلاین`,
          })}
        </p>
        <h1 className="page-title">{t(ui.playgroundHeading)}</h1>
        <p className="mt-3 max-w-2xl text-base text-fg-muted">{t(ui.playgroundIntro)}</p>
      </header>

      <div className="mt-10 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
        {playgroundProjects.map((project, index) => (
          <Reveal key={project.slug} delay={(index % 3) * 0.06}>
            <Tilt className="h-full">
              <article className="playground-card glass group relative flex h-full flex-col p-5">
                <p className="telemetry playground-card__label">
                  <span className="pulse" aria-hidden="true" />
                  {t({ en: 'live', fa: 'زنده' })} · {String(index + 1).padStart(2, '0')}
                </p>
                {project.slug === 'ai-chatbot' ? (
                  <ChatPreview />
                ) : project.slug === 'media-downloader' ? (
                  <DownloaderPreview />
                ) : (
                  <img
                    src={`${import.meta.env.BASE_URL}playground/${project.slug}.png`}
                    alt=""
                    loading="lazy"
                    className="playground-card__shot mb-4 aspect-video w-full object-cover"
                  />
                )}
                <h2 className="text-base font-semibold tracking-tight">
                  <Link
                    to={ROUTES.playgroundProject(project.slug)}
                    className="after:absolute after:inset-0 after:content-['']"
                  >
                    <span dir="ltr" className="inline-block">
                      {t(project.name)}
                    </span>
                  </Link>
                </h2>
                <p className="mt-2 grow text-sm leading-relaxed text-fg-muted">
                  {t(project.summary)}
                </p>
                <ul className="mt-4 flex flex-wrap gap-1.5">
                  {project.tech.map((tech) => (
                    <li key={tech}>
                      <TechTag>{tech}</TechTag>
                    </li>
                  ))}
                </ul>
              </article>
            </Tilt>
          </Reveal>
        ))}
      </div>
    </>
  );
};
