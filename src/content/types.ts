/**
 * Types for the content layer.
 *
 * Everything the site displays lives in `src/content/*.ts` and is derived from the
 * resumes in `content/`. Components read from here; they never hold copy of their own.
 *
 * `Localized` is the whole i18n strategy: a value that exists in both languages, so the
 * compiler refuses an entry that was only half translated.
 */

export type Language = 'en' | 'fa';

export type Localized<T = string> = {
  readonly en: T;
  readonly fa: T;
};

export type ProjectCategory =
  | 'flagship'
  | 'in-progress'
  | 'backend'
  | 'infrastructure'
  | 'ai-apps'
  | 'web'
  | 'blockchain'
  | 'playground';

export type Project = {
  /** URL-safe identifier, stable forever: project detail routes are built from it. */
  readonly slug: string;
  /**
   * The project exactly as the English resume names it — the `### ` heading text, or the
   * bold label of its bullet under "All other projects".
   *
   * The coverage test compares this string against the resume, in both directions, so a
   * project cannot be added to the resume without appearing here, or linger here after
   * being removed from the resume. Display copy belongs in `name`; this is the join key.
   */
  readonly resumeName: string;
  readonly name: Localized;
  readonly category: ProjectCategory;
  /** One line, for cards and lists. */
  readonly summary: Localized;
  /** Full prose, for the detail page. */
  readonly description: Localized;
  /** The resume's own bullets, for projects the resume describes in detail. */
  readonly bullets?: Localized<readonly string[]>;
  readonly tech: readonly string[];
  /** Only when the source is genuinely public. Never a guessed URL. */
  readonly repoUrl?: string;
  /** Closed source: the UI says so instead of offering a dead link. */
  readonly private?: true;
  /** Work in progress: no repo yet, the UI says so. */
  readonly inProgress?: true;
  /** Surfaced on the home page. */
  readonly featured?: true;
  /** Someone else's project, forked and studied — labelled so it is never claimed. */
  readonly fork?: true;
};

/**
 * One row of the resume's Technical Skills table. The slugs are ours; the row titles in
 * `skills.ts` are the resume's, verbatim.
 */
export type SkillArea =
  | 'languages'
  | 'backend'
  | 'async-jobs'
  | 'data'
  | 'ai-llm'
  | 'speech-media'
  | 'frontend'
  | 'devops'
  | 'networking'
  | 'integrations'
  | 'quality'
  | 'web-hosting'
  | 'scraping'
  | 'blockchain'
  | 'ai-assisted';

export type Skill = {
  /** As written in the English resume's table. Used verbatim by the coverage test. */
  readonly name: string;
  /**
   * Display label per language. Usually identical to `name`, because tool names are not
   * translated — but the resume does localise some, e.g. "TOTP 2FA".
   */
  readonly label: Localized;
};

export type SkillGroup = {
  readonly area: SkillArea;
  /** The table row's "Area" cell, exactly as each resume writes it. */
  readonly title: Localized;
  readonly skills: readonly Skill[];
};

export type Contact = {
  readonly kind: 'email' | 'github' | 'website' | 'telegram' | 'linkedin';
  readonly label: string;
  readonly href: string;
};

export type Profile = {
  readonly name: Localized;
  readonly title: Localized;
  /** The `·`-separated specialisms under the title. */
  readonly tagline: Localized<readonly string[]>;
  readonly summary: Localized;
  readonly location: Localized;
  readonly availability: Localized;
  readonly languages: Localized<readonly string[]>;
  readonly contacts: readonly Contact[];
};

export type ExperienceEntry = {
  readonly id: string;
  readonly role: Localized;
  readonly organization: Localized;
  readonly period: Localized;
  readonly highlights: Localized<readonly string[]>;
};

export type EducationEntry = {
  readonly id: string;
  readonly degree: Localized;
  readonly institution: Localized;
  readonly period: Localized;
};
