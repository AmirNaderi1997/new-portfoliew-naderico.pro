import { Suspense, lazy } from 'react';
import { Link, useParams } from 'react-router-dom';

import type { Project } from '../content/types';
import { playgroundProjects } from '../content/projects';
import { ROUTES } from '../routes';
import { ui } from '../i18n/ui';
import { useLanguage } from '../i18n/useLanguage';
import { useSeo } from '../seo/useSeo';
import { NotFoundPage } from './NotFoundPage';

const components: Record<string, React.LazyExoticComponent<React.ComponentType>> = {
  'media-downloader': lazy(
    () => import('../playground/media-downloader/MediaDownloader'),
  ),
  'ai-chatbot': lazy(() => import('../playground/ai-chatbot/AiChatbot')),
  vazhle: lazy(() => import('../playground/vazhle/Vazhle')),
  terminal: lazy(() => import('../playground/terminal/Terminal')),
  'github-stats': lazy(() => import('../playground/github-stats/GitHubStats')),
  'object-detector': lazy(() => import('../playground/object-detector/ObjectDetector')),
  'audio-visualizer': lazy(
    () => import('../playground/audio-visualizer/AudioVisualizer'),
  ),
  'generative-art': lazy(() => import('../playground/generative-art/GenerativeArt')),
  'tech-globe': lazy(() => import('../playground/tech-globe/TechGlobe')),
  'neon-snake': lazy(() => import('../playground/neon-snake/NeonSnake')),
  'typing-race': lazy(() => import('../playground/typing-race/TypingRace')),
  'crypto-ticker': lazy(() => import('../playground/crypto-ticker/CryptoTicker')),
};

export const PlaygroundProjectPage = () => {
  const { slug = '' } = useParams();
  const project = playgroundProjects.find((p) => p.slug === slug);
  const Component = components[slug];

  if (!project || !Component) return <NotFoundPage />;

  return <PlaygroundDetail key={slug} project={project} Component={Component} />;
};

const PlaygroundDetail = ({
  project,
  Component,
}: {
  project: Project;
  Component: React.LazyExoticComponent<React.ComponentType>;
}) => {
  const { t } = useLanguage();

  useSeo({
    title: project.name.en,
    description: t(project.summary),
    path: `playground/${project.slug}`,
  });

  return (
    <div>
      <Link
        to={ROUTES.playground}
        className="text-sm font-medium text-accent hover:text-accent-hover"
      >
        <span aria-hidden="true">←</span> {t(ui.backToPlayground)}
      </Link>
      <h1 dir="ltr" className="mt-4 text-2xl font-bold tracking-tight sm:text-3xl">
        {t(project.name)}
      </h1>
      <p className="mt-2 text-sm text-fg-muted">{t(project.summary)}</p>
      <div className="mt-6" data-playground-preview>
        <Suspense
          fallback={
            <div className="flex items-center justify-center py-20 text-fg-subtle">
              Loading…
            </div>
          }
        >
          <Component />
        </Suspense>
      </div>
    </div>
  );
};
