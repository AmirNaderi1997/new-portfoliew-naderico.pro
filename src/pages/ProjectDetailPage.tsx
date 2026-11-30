import { Link, useParams } from 'react-router-dom';

import { projectBySlug } from '../content/projects';
import type { Project } from '../content/types';
import { ProjectArtwork } from '../components/ProjectArtwork';
import { TechTag } from '../components/TechTag';
import { ROUTES } from '../routes';
import { categoryLabel, ui } from '../i18n/ui';
import { useLanguage } from '../i18n/useLanguage';
import { useSeo } from '../seo/useSeo';
import { NotFoundPage } from './NotFoundPage';

/**
 * A bad slug is a 404, not an empty page.
 *
 * The lookup and the rendering are separate components so that `useSeo` is never called
 * conditionally: this one either renders the not-found page or hands a definite project
 * to the one below.
 */
export const ProjectDetailPage = () => {
  const { slug = '' } = useParams();
  const project = projectBySlug(slug);

  if (!project) return <NotFoundPage />;

  return <ProjectDetail key={project.slug} project={project} />;
};

const ProjectDetail = ({ project }: { project: Project }) => {
  const { t } = useLanguage();

  useSeo({
    title: project.name.en,
    description: t(project.summary),
    path: `projects/${project.slug}`,
  });

  const bullets = project.bullets ? t(project.bullets) : [];

  return (
    <article className="project-detail">
      <Link
        to={ROUTES.projects}
        className="text-sm font-medium text-accent hover:text-accent-hover"
      >
        {t(ui.backToProjects)}
      </Link>

      <div className="detail-introduction">
        <div className="detail-copy">
          <div className="mt-6 flex flex-wrap items-center gap-1.5">
            <span className="rounded-md bg-accent-soft px-2 py-0.5 text-xs font-medium text-accent">
              {t(categoryLabel[project.category])}
            </span>
            {project.featured && (
              <span className="rounded-md border border-border-subtle px-2 py-0.5 text-xs font-medium text-fg-muted">
                {t(ui.featured)}
              </span>
            )}
            {project.fork && (
              <span className="rounded-md border border-border-subtle px-2 py-0.5 text-xs text-fg-subtle">
                {t(ui.forkNote)}
              </span>
            )}
          </div>

          <h1 className="page-title mt-3">{t(project.name)}</h1>

          <p className="mt-4 max-w-3xl text-base leading-relaxed text-fg-muted">
            {t(project.description)}
          </p>

          <div className="mt-6">
            {project.repoUrl ? (
              <a
                href={project.repoUrl}
                target="_blank"
                rel="noreferrer noopener"
                className="inline-flex items-center justify-center rounded-lg bg-accent px-4 py-2.5 text-sm font-semibold text-accent-contrast transition-colors hover:bg-accent-hover"
              >
                {t(ui.openRepo)}
              </a>
            ) : (
              <p className="inline-flex items-center gap-2 rounded-lg border border-border-strong bg-surface px-3 py-2 text-sm font-medium text-fg-muted">
                {t(project.inProgress ? ui.inProgressSource : ui.privateSource)}
              </p>
            )}
          </div>
        </div>
        <ProjectArtwork slug={project.slug} />
      </div>
      <div className="detail-body">
        {bullets.length > 0 && (
          <section aria-labelledby="highlights-heading" className="mt-12">
            <h2 id="highlights-heading" className="text-lg font-semibold tracking-tight">
              {t(ui.highlightsHeading)}
            </h2>
            <ul className="mt-4 space-y-3">
              {bullets.map((bullet) => (
                <li
                  key={bullet}
                  className="border-s-2 border-border-subtle ps-4 text-sm leading-relaxed text-fg-muted"
                >
                  {bullet}
                </li>
              ))}
            </ul>
          </section>
        )}

        <section aria-labelledby="stack-heading" className="mt-12">
          <h2 id="stack-heading" className="text-lg font-semibold tracking-tight">
            {t(ui.stackHeading)}
          </h2>
          <ul className="mt-4 flex flex-wrap gap-2">
            {project.tech.map((tech) => (
              <li key={tech}>
                <TechTag>{tech}</TechTag>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </article>
  );
};
