import { allSkills, skillGroups } from '../content/skills';
import { SkillGroups } from '../components/SkillGroups';
import { seo, ui } from '../i18n/ui';
import { useLanguage } from '../i18n/useLanguage';
import { useSeo } from '../seo/useSeo';

export const SkillsPage = () => {
  const { t } = useLanguage();
  useSeo({
    title: t(seo.skillsTitle),
    description: t(seo.skillsDescription),
    path: 'skills',
  });

  return (
    <>
      <header className="motion-rise">
        <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">
          {t(ui.skillsHeading)}
        </h1>
        <p className="mt-3 max-w-2xl text-sm leading-relaxed text-fg-muted sm:text-base">
          {t(ui.skillsIntro)}
        </p>
        <p className="mt-2 text-sm text-fg-subtle">
          {skillGroups.length} × {t(ui.filterCategory)} · {allSkills.length}{' '}
          {t(ui.skillCount)}
        </p>
      </header>

      <div className="mt-10">
        <SkillGroups />
      </div>
    </>
  );
};
