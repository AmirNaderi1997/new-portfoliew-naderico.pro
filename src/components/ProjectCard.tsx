import { Link } from 'react-router-dom';

import type { Project } from '../content/types';
import { ROUTES } from '../routes';
import { categoryLabel, ui } from '../i18n/ui';
import { useLanguage } from '../i18n/useLanguage';
import { TechTag } from './TechTag';
import { ProjectArtwork } from './ProjectArtwork';
import { Tilt } from '../system/Tilt';

/**
 * The whole card is a link to the detail page. The repository link lives on the detail
 * page rather than here, so the card has exactly one target and keyboard users tab
 * through one stop per project rather than two.
 */
export const ProjectCard = ({ project }: { project: Project }) => {
  const { t } = useLanguage();

  return (
    <Tilt className="h-full">
      <article className="project-card glass group relative flex h-full flex-col p-5">
        <ProjectArtwork slug={project.slug} />
        <div className="mb-3 flex flex-wrap items-center gap-1.5">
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

        <h3 className="text-base font-semibold tracking-tight">
          <Link
            to={
              project.category === 'playground'
                ? ROUTES.playgroundProject(project.slug)
                : ROUTES.project(project.slug)
            }
            className="after:absolute after:inset-0 after:content-['']"
          >
            <span dir="ltr" className="inline-block">
              {t(project.name)}
            </span>
          </Link>
        </h3>

        <p className="mt-2 grow text-sm leading-relaxed text-fg-muted">
          {t(project.summary)}
        </p>

        <ul className="mt-4 flex flex-wrap gap-1.5">
          {project.tech.slice(0, 5).map((tech) => (
            <li key={tech}>
              <TechTag>{tech}</TechTag>
            </li>
          ))}
          {project.tech.length > 5 && (
            <li>
              <TechTag>{`+${project.tech.length - 5}`}</TechTag>
            </li>
          )}
        </ul>

        <p className="mt-4 text-xs text-fg-subtle">
          {project.category === 'playground'
            ? t(ui.readMore)
            : project.private
              ? t(ui.privateSource)
              : project.inProgress
                ? t(ui.inProgressSource)
                : t(ui.readMore)}
        </p>
      </article>
    </Tilt>
  );
};
