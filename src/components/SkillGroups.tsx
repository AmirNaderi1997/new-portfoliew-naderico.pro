import { skillGroups } from '../content/skills';
import { useLanguage } from '../i18n/useLanguage';
import { TechTag } from './TechTag';

/**
 * The resume's skills table as cards, one per row of the table.
 *
 * `compact` is the home page's overview: the same groups, with long rows truncated so
 * the section stays scannable. The Skills page shows every tool.
 */
export const SkillGroups = ({ compact = false }: { compact?: boolean }) => {
  const { t } = useLanguage();
  const groups = compact ? skillGroups.slice(0, 6) : skillGroups;

  return (
    <div className={`skill-groups${compact ? ' skill-groups-compact' : ''}`}>
      {groups.map((group) => {
        const shown = compact ? group.skills.slice(0, 6) : group.skills;
        const hidden = group.skills.length - shown.length;

        return (
          <div
            key={group.area}
            className="skill-card rounded-xl border border-border-subtle bg-surface p-5"
          >
            <h3 className="text-sm font-semibold tracking-tight">{t(group.title)}</h3>
            <ul className="mt-3 flex flex-wrap gap-1.5">
              {shown.map((skill) => (
                <li key={skill.name}>
                  <TechTag>{t(skill.label)}</TechTag>
                </li>
              ))}
              {hidden > 0 && (
                <li>
                  <TechTag>{`+${hidden}`}</TechTag>
                </li>
              )}
            </ul>
          </div>
        );
      })}
    </div>
  );
};
