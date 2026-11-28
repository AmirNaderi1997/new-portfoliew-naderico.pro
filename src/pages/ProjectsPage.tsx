import { useMemo } from 'react';
import { useSearchParams } from 'react-router-dom';

import { allProjects, allTechTags, usedCategories } from '../content/projects';
import type { ProjectCategory } from '../content/types';
import { ProjectGrid } from '../components/ProjectGrid';
import { categoryLabel, seo, ui } from '../i18n/ui';
import { useLanguage } from '../i18n/useLanguage';
import { useSeo } from '../seo/useSeo';

const chipClass = (active: boolean): string =>
  [
    'rounded-full border px-3 py-1.5 text-xs font-medium transition-colors',
    active
      ? 'border-accent bg-accent-soft text-accent'
      : 'border-border-subtle bg-surface text-fg-muted hover:bg-surface-hover hover:text-fg',
  ].join(' ');

/**
 * Filters live in the query string rather than in component state, so a filtered view
 * can be linked and the back button undoes a filter instead of leaving the page.
 */
export const ProjectsPage = () => {
  const { t } = useLanguage();
  useSeo({
    title: t(seo.projectsTitle),
    description: t(seo.projectsDescription),
    path: 'projects',
  });

  const [params, setParams] = useSearchParams();
  const category = params.get('category') ?? '';
  const tech = params.get('tech') ?? '';
  const query = params.get('q') ?? '';

  const setParam = (key: string, value: string): void => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    setParams(next, { replace: true });
  };

  const visible = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return allProjects.filter((project) => {
      if (category && project.category !== category) return false;
      if (tech && !project.tech.includes(tech)) return false;
      if (!needle) return true;
      const haystack = [
        project.name.en,
        project.name.fa,
        project.resumeName,
        project.summary.en,
        project.summary.fa,
        ...project.tech,
      ]
        .join(' ')
        .toLowerCase();
      return haystack.includes(needle);
    });
  }, [category, tech, query]);

  const filtered = Boolean(category || tech || query);

  return (
    <>
      <header className="motion-rise">
        <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">
          {t(ui.projectsHeading)}
        </h1>
        <p className="mt-3 max-w-2xl text-sm leading-relaxed text-fg-muted sm:text-base">
          {t(ui.projectsIntro)}
        </p>
      </header>

      <div className="mt-8 space-y-5">
        <div>
          <label
            htmlFor="project-search"
            className="block text-xs font-medium text-fg-subtle"
          >
            {t(ui.searchLabel)}
          </label>
          <input
            id="project-search"
            type="search"
            value={query}
            onChange={(event) => setParam('q', event.target.value)}
            placeholder={t(ui.searchPlaceholder)}
            className="mt-1.5 w-full max-w-md rounded-lg border border-border-subtle bg-surface px-3 py-2 text-sm text-fg placeholder:text-fg-subtle focus:border-accent focus:outline-none"
          />
        </div>

        <fieldset>
          <legend className="text-xs font-medium text-fg-subtle">
            {t(ui.filterCategory)}
          </legend>
          <div className="mt-2 flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => setParam('category', '')}
              aria-pressed={!category}
              className={chipClass(!category)}
            >
              {t(ui.filterAll)}
            </button>
            {usedCategories.map((value) => (
              <button
                key={value}
                type="button"
                onClick={() => setParam('category', value === category ? '' : value)}
                aria-pressed={value === category}
                className={chipClass(value === category)}
              >
                {t(categoryLabel[value as ProjectCategory])}
              </button>
            ))}
          </div>
        </fieldset>

        <div>
          <label
            htmlFor="tech-filter"
            className="block text-xs font-medium text-fg-subtle"
          >
            {t(ui.filterTech)}
          </label>
          <select
            id="tech-filter"
            value={tech}
            onChange={(event) => setParam('tech', event.target.value)}
            className="mt-1.5 w-full max-w-xs rounded-lg border border-border-subtle bg-surface px-3 py-2 text-sm text-fg focus:border-accent focus:outline-none"
          >
            <option value="">{t(ui.filterAll)}</option>
            {allTechTags.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </select>
        </div>

        <div className="flex items-center gap-4">
          <p aria-live="polite" className="text-sm text-fg-muted">
            {visible.length} {t(ui.resultCount)}
          </p>
          {filtered && (
            <button
              type="button"
              onClick={() => setParams(new URLSearchParams(), { replace: true })}
              className="text-sm font-medium text-accent hover:text-accent-hover"
            >
              {t(ui.clearFilters)}
            </button>
          )}
        </div>
      </div>

      <div className="mt-8">
        {visible.length > 0 ? (
          <ProjectGrid projects={visible} />
        ) : (
          <p className="rounded-xl border border-border-subtle bg-surface p-8 text-center text-sm text-fg-muted">
            {t(ui.noResults)}
          </p>
        )}
      </div>
    </>
  );
};
