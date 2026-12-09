import type { Project } from '../content/types';
import { ProjectCard } from './ProjectCard';

export const ProjectGrid = ({ projects }: { projects: readonly Project[] }) => (
  <div className="project-grid">
    {projects.map((project) => (
      <ProjectCard key={project.slug} project={project} />
    ))}
  </div>
);
