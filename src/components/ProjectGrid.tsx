import type { Project } from '../content/types';
import { ProjectCard } from './ProjectCard';

export const ProjectGrid = ({ projects }: { projects: readonly Project[] }) => (
  <div className="project-grid grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
    {projects.map((project) => (
      <ProjectCard key={project.slug} project={project} />
    ))}
  </div>
);
