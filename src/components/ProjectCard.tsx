import { Link } from 'react-router-dom';
import { ArrowUpRight } from 'lucide-react';

import type { Project } from '../content/types';
import { ROUTES } from '../routes';
import { categoryLabel, ui } from '../i18n/ui';
import { useLanguage } from '../i18n/useLanguage';
import { TechTag } from './TechTag';
import { ProjectArtwork } from './ProjectArtwork';

/**
 * The whole card is a link to the detail page. The repository link lives on the detail
 * page rather than here, so the card has exactly one target and keyboard users tab
 * through one stop per project rather than two.
 */
export const ProjectCard = ({ project }: { project: Project }) => {
  const { t } = useLanguage();

  return (
    <article className="project-card" data-spotlight data-reveal>
      <ProjectArtwork slug={project.slug} />
      <div className="project-badges">
        <span className="badge badge--accent">
          {t(categoryLabel[project.category])}
        </span>
        {project.featured && (
          <span className="badge">
            {t(ui.featured)}
          </span>
        )}
        {project.fork && (
          <span className="badge badge--quiet">
            {t(ui.forkNote)}
          </span>
        )}
      </div>

      <h3 className="project-card__title">
        <Link
          to={
            project.category === 'playground'
              ? ROUTES.playgroundProject(project.slug)
              : ROUTES.project(project.slug)
          }
          className="stretched-link"
        >
          <span dir="ltr" className="inline-block">
            {t(project.name)}
          </span>
        </Link>
      </h3>

      <p className="project-card__summary">
        {t(project.summary)}
      </p>

      <ul className="tag-row">
        {project.tech.slice(0, 4).map((tech) => (
          <li key={tech}>
            <TechTag>{tech}</TechTag>
          </li>
        ))}
        {project.tech.length > 4 && (
          <li>
            <TechTag>{`+${project.tech.length - 4}`}</TechTag>
          </li>
        )}
      </ul>

      <p className="project-destination">
        {project.category === 'playground'
          ? t(ui.readMore)
          : project.private
            ? t(ui.privateSource)
            : project.inProgress
              ? t(ui.inProgressSource)
              : t(ui.readMore)}
        <ArrowUpRight size={16} aria-hidden="true" />
      </p>
    </article>
  );
};
