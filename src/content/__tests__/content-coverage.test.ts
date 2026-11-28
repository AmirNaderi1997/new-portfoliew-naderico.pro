import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';

import { profile } from '../profile';
import { skillGroups } from '../skills';
import { projects } from '../projects';
import { experience } from '../experience';
import { education } from '../education';
import type { Localized } from '../types';

/**
 * These tests read the resumes at test time, so the resume and the site cannot drift
 * apart silently — in either direction. Add a project to content/resume-en.md and forget
 * src/content/projects.ts, and the suite fails naming the project it could not find;
 * delete one from the resume and leave the data behind, and it fails naming the leftover.
 */

const here = dirname(fileURLToPath(import.meta.url));
const repoRoot = resolve(here, '../../..');
const resumeEn = readFileSync(resolve(repoRoot, 'content/resume-en.md'), 'utf8');
const resumeFa = readFileSync(resolve(repoRoot, 'content/resume-fa.md'), 'utf8');

/** The body of a `## ` section, up to the next one. */
const section = (markdown: string, heading: string): string => {
  const after = markdown.split(`## ${heading}`)[1] ?? '';
  return after.split('\n## ')[0] ?? '';
};

/**
 * Split a skills-table cell into tool names on commas and semicolons — ASCII or Arabic —
 * that sit outside parentheses, so "RAG (chunking, embeddings, retrieval)" stays one
 * token rather than becoming three.
 */
const splitTools = (cell: string): string[] => {
  const out: string[] = [];
  let depth = 0;
  let buffer = '';
  for (const char of cell) {
    if (char === '(') depth += 1;
    else if (char === ')') depth = Math.max(0, depth - 1);
    if (depth === 0 && (char === ',' || char === ';' || char === '،' || char === '؛')) {
      out.push(buffer.trim());
      buffer = '';
      continue;
    }
    buffer += char;
  }
  out.push(buffer.trim());
  return out.filter((token) => token.length > 0);
};

/** Every `| **Area** | tool, tool |` row of a Technical Skills table. */
const skillRows = (
  markdown: string,
  heading: string,
): { title: string; tools: string[] }[] =>
  [
    ...section(markdown, heading).matchAll(/^\|\s*\*\*(.+?)\*\*\s*\|\s*(.+?)\s*\|\s*$/gm),
  ].map((match) => ({ title: match[1]!.trim(), tools: splitTools(match[2]!) }));

/**
 * Project names from a Selected Projects section: every `### ` heading, plus the bold
 * label of every list item under the "all other projects" heading — which is where the
 * resume lists the smaller repositories, several to a line in the case of the forks.
 *
 * Trailing emphasis such as "*(in progress)*" is dropped: it is a status marker, not
 * part of the name.
 */
const projectNames = (
  markdown: string,
  heading: string,
  otherHeading: string,
): string[] => {
  const body = section(markdown, heading);
  const headings = [...body.matchAll(/^### (.+)$/gm)]
    .map((match) => match[1]!.replace(/\s*\*\(.+?\)\*\s*$/, '').trim())
    .filter((name) => name !== otherHeading);

  const otherBody = body.split(`### ${otherHeading}`)[1] ?? '';
  const bullets = otherBody
    .split('\n')
    .filter((line) => line.trimStart().startsWith('- '))
    .flatMap((line) => [...line.matchAll(/\*\*(.+?)\*\*/g)].map((m) => m[1]!.trim()));

  return [...headings, ...bullets];
};

const EN_PROJECTS = projectNames(resumeEn, 'Selected Projects', 'All other projects');
const FA_PROJECTS = projectNames(resumeFa, 'پروژه‌های منتخب', 'سایر پروژه‌ها');
const EN_SKILL_ROWS = skillRows(resumeEn, 'Technical Skills');
const FA_SKILL_ROWS = skillRows(resumeFa, 'مهارت‌های فنی');

describe('resume parsing', () => {
  // If the parser silently returns nothing, every coverage test below would pass
  // vacuously. These guard against that.
  it('finds projects in both resumes', () => {
    expect(EN_PROJECTS.length).toBeGreaterThan(10);
    expect(FA_PROJECTS.length).toBeGreaterThan(10);
  });

  it('finds skill-table rows in both resumes', () => {
    expect(EN_SKILL_ROWS.length).toBeGreaterThan(5);
    expect(FA_SKILL_ROWS.length).toBe(EN_SKILL_ROWS.length);
  });

  it('finds tools in every skill-table row', () => {
    for (const row of EN_SKILL_ROWS) {
      expect(row.tools.length, `row "${row.title}" parsed to no tools`).toBeGreaterThan(
        0,
      );
    }
  });
});

describe('resume → projects coverage', () => {
  it.each(EN_PROJECTS)('has typed data for the resume project "%s"', (name) => {
    const match = projects.find((project) => project.resumeName === name);
    expect(
      match,
      `content/resume-en.md lists the project "${name}" but no entry in src/content/projects.ts has that resumeName. Add the project — do not drop it.`,
    ).toBeDefined();
  });

  it('has no project the English resume does not list', () => {
    const extra = projects
      .map((project) => project.resumeName)
      .filter((name) => !EN_PROJECTS.includes(name));
    expect(
      extra,
      `src/content/projects.ts contains projects absent from content/resume-en.md: ${extra.join(', ')}. The resume is the source of truth.`,
    ).toEqual([]);
  });

  it('covers the resume exactly, with no duplicates', () => {
    expect(projects).toHaveLength(EN_PROJECTS.length);
    const names = projects.map((project) => project.resumeName);
    expect(new Set(names).size).toBe(names.length);
  });

  it('matches the Persian resume project count', () => {
    expect(FA_PROJECTS).toHaveLength(EN_PROJECTS.length);
  });

  it('gives every project a unique, URL-safe slug', () => {
    const slugs = projects.map((project) => project.slug);
    expect(new Set(slugs).size).toBe(slugs.length);
    for (const slug of slugs) {
      expect(slug, `slug "${slug}" is not URL-safe`).toMatch(
        /^[a-z0-9]+(?:-[a-z0-9]+)*$/,
      );
    }
  });

  it('never marks a project both private and public-with-a-repo', () => {
    for (const project of projects) {
      if (project.private) {
        expect(
          project.repoUrl,
          `${project.slug} is private but carries a repo URL`,
        ).toBeUndefined();
      }
    }
  });

  it('gives every project either a repo link, a private badge or an in-progress flag', () => {
    for (const project of projects) {
      expect(
        Boolean(project.repoUrl) ||
          Boolean(project.private) ||
          Boolean(project.inProgress),
        `${project.slug} has neither a repo URL, a private flag nor an in-progress flag`,
      ).toBe(true);
    }
  });

  it('points every repo URL at the GitHub account in the resume', () => {
    for (const project of projects) {
      if (!project.repoUrl) continue;
      expect(project.repoUrl, `${project.slug} has an off-profile repo URL`).toMatch(
        /^https:\/\/github\.com\/AmirNaderi1997\/[\w.-]+$/,
      );
    }
  });

  it('gives every project at least one technology tag', () => {
    for (const project of projects) {
      expect(project.tech.length, `${project.slug} has no tech tags`).toBeGreaterThan(0);
    }
  });

  it('marks exactly the five featured projects the brief names', () => {
    const featured = projects.filter((project) => project.featured).map((p) => p.slug);
    expect(featured.sort()).toEqual([
      'ai-app-builder',
      'ai-render',
      'openroute',
      'rag-platform',
      'ssh-manager-pro',
    ]);
  });
});

describe('resume → skills coverage', () => {
  it('has a group for every row of the English skills table', () => {
    const titles = skillGroups.map((group) => group.title.en);
    for (const row of EN_SKILL_ROWS) {
      expect(
        titles,
        `content/resume-en.md has a skills row "${row.title}" with no matching group title in src/content/skills.ts`,
      ).toContain(row.title);
    }
  });

  it('has no group the English skills table does not have', () => {
    const rowTitles = EN_SKILL_ROWS.map((row) => row.title);
    const extra = skillGroups
      .map((group) => group.title.en)
      .filter((title) => !rowTitles.includes(title));
    expect(
      extra,
      `src/content/skills.ts has groups absent from the resume's skills table: ${extra.join(', ')}`,
    ).toEqual([]);
  });

  it.each(EN_SKILL_ROWS.map((row) => [row.title, row.tools] as const))(
    'maps every tool in the "%s" row',
    (title, tools) => {
      const group = skillGroups.find((candidate) => candidate.title.en === title);
      expect(group, `no group for skills row "${title}"`).toBeDefined();
      const names = group!.skills.map((skill) => skill.name);
      for (const tool of tools) {
        expect(
          names,
          `the "${title}" row of content/resume-en.md lists "${tool}", which src/content/skills.ts does not carry in that group`,
        ).toContain(tool);
      }
      // ...and nothing beyond what the row lists.
      expect(
        names.filter((name) => !tools.includes(name)),
        `the "${title}" group carries skills the resume row does not list`,
      ).toEqual([]);
    },
  );

  it('matches the resume table row for row, with the same titles in Persian', () => {
    expect(skillGroups).toHaveLength(EN_SKILL_ROWS.length);
    const faTitles = skillGroups.map((group) => group.title.fa);
    for (const row of FA_SKILL_ROWS) {
      expect(
        faTitles,
        `content/resume-fa.md has a skills row "${row.title}" with no matching group title.fa`,
      ).toContain(row.title);
    }
  });

  it('lists every skill once within its group', () => {
    for (const group of skillGroups) {
      const names = group.skills.map((skill) => skill.name);
      expect(new Set(names).size, `group "${group.area}" repeats a skill`).toBe(
        names.length,
      );
      expect(names.length, `group "${group.area}" is empty`).toBeGreaterThan(0);
    }
  });

  it('gives every group a distinct area slug', () => {
    const areas = skillGroups.map((group) => group.area);
    expect(new Set(areas).size).toBe(areas.length);
  });
});

describe('English / Persian parity', () => {
  const expectLocalized = (
    value: Localized<string | readonly string[]>,
    where: string,
  ) => {
    for (const language of ['en', 'fa'] as const) {
      const text = value[language];
      if (Array.isArray(text)) {
        expect(text.length, `${where}.${language} is an empty list`).toBeGreaterThan(0);
        for (const item of text) {
          expect(item.trim(), `${where}.${language} has an empty item`).not.toBe('');
        }
      } else {
        expect(
          (text as string).trim(),
          `${where}.${language} is empty — every English entry needs a Persian one`,
        ).not.toBe('');
      }
    }
  };

  it('localises every field of the profile', () => {
    expectLocalized(profile.name, 'profile.name');
    expectLocalized(profile.title, 'profile.title');
    expectLocalized(profile.tagline, 'profile.tagline');
    expectLocalized(profile.summary, 'profile.summary');
    expectLocalized(profile.location, 'profile.location');
    expectLocalized(profile.availability, 'profile.availability');
    expectLocalized(profile.languages, 'profile.languages');
  });

  it('keeps the two tagline lists the same length', () => {
    expect(profile.tagline.fa).toHaveLength(profile.tagline.en.length);
  });

  it.each(projects.map((project) => [project.slug, project] as const))(
    'localises project %s',
    (slug, project) => {
      expectLocalized(project.name, `projects.${slug}.name`);
      expectLocalized(project.summary, `projects.${slug}.summary`);
      expectLocalized(project.description, `projects.${slug}.description`);
      if (project.bullets) {
        expectLocalized(project.bullets, `projects.${slug}.bullets`);
        expect(
          project.bullets.fa,
          `projects.${slug}.bullets has a different number of bullets per language`,
        ).toHaveLength(project.bullets.en.length);
      }
    },
  );

  it('translates the summary of every project', () => {
    // Repository names are identical in both languages, so `name` is exempt — but a
    // summary that is the same string in both is a summary that was never translated.
    for (const project of projects) {
      expect(
        project.summary.fa,
        `projects.${project.slug}.summary.fa is identical to the English — not translated`,
      ).not.toBe(project.summary.en);
    }
  });

  it.each(skillGroups.map((group) => [group.area, group] as const))(
    'localises skill group %s',
    (area, group) => {
      expectLocalized(group.title, `skillGroups.${area}.title`);
      for (const skill of group.skills) {
        expectLocalized(skill.label, `skillGroups.${area}.skills.${skill.name}.label`);
      }
    },
  );

  it('localises experience and education', () => {
    for (const entry of experience) {
      expectLocalized(entry.role, `experience.${entry.id}.role`);
      expectLocalized(entry.organization, `experience.${entry.id}.organization`);
      expectLocalized(entry.period, `experience.${entry.id}.period`);
      expectLocalized(entry.highlights, `experience.${entry.id}.highlights`);
    }
    for (const entry of education) {
      expectLocalized(entry.degree, `education.${entry.id}.degree`);
      expectLocalized(entry.institution, `education.${entry.id}.institution`);
      expectLocalized(entry.period, `education.${entry.id}.period`);
    }
  });
});

describe('resume placeholders', () => {
  const hasBracket = (text: string) => /\[.+\]/.test(text);

  it('keeps a bracketed value wherever the resume brackets one', () => {
    // The resume brackets what it wants confirmed — a start year, the education dates.
    // The data must carry the bracket through rather than invent a date.
    if (hasBracket(section(resumeEn, 'Experience'))) {
      expect(
        experience.some((entry) => hasBracket(entry.period.en)),
        'the resume brackets something in Experience, so the data must not state it as fact',
      ).toBe(true);
    }
    if (hasBracket(section(resumeEn, 'Education'))) {
      expect(
        education.some(
          (entry) => hasBracket(entry.period.en) || hasBracket(entry.degree.en),
        ),
        'the resume brackets something in Education, so the data must not state it as fact',
      ).toBe(true);
    }
  });

  it('never publishes the phone number the resume brackets', () => {
    const phone = '09134266895';
    expect(resumeEn).toContain(phone);
    expect(
      JSON.stringify(profile).includes(phone),
      'the phone number is bracketed in the resume and must not be published on the site',
    ).toBe(false);
  });
});
