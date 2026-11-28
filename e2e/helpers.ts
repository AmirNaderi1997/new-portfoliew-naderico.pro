import type { Page } from '@playwright/test';

export type Language = 'en' | 'fa';
export type Theme = 'dark' | 'light';

/**
 * Set language and theme before the app boots.
 *
 * Writing localStorage through an init script rather than clicking the switches keeps
 * the tests about the page under test: a Persian resume test should not depend on the
 * language toggle working, which has its own test.
 */
export const visit = async (
  page: Page,
  path: string,
  { language = 'en', theme = 'dark' }: { language?: Language; theme?: Theme } = {},
): Promise<void> => {
  await page.addInitScript(
    ([lang, mode]) => {
      localStorage.setItem('portfolew:language', lang as string);
      localStorage.setItem('portfolew:theme', mode as string);
    },
    [language, theme],
  );
  await page.goto(path);
  // Webfonts shift text metrics; waiting avoids half-rendered screenshots.
  await page.waitForLoadState('networkidle');
  await page.evaluate(() => document.fonts.ready);
};
