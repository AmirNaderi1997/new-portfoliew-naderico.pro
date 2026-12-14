import { expect, test } from '@playwright/test';
import { visit } from './helpers';

for (const language of ['en', 'fa'] as const) {
  test(`phone contact copies the local number in ${language}`, async ({
    page,
    context,
  }) => {
    await context.grantPermissions(['clipboard-read', 'clipboard-write']);
    await visit(page, '/', { language });
    const section = page.locator('#contact');
    await expect(section.getByRole('link', { name: '09134266895' })).toHaveAttribute(
      'href',
      'tel:+989134266895',
    );
    const copy = section.getByRole('button', {
      name: language === 'en' ? 'Copy phone number' : 'کپی شماره تماس',
    });
    await copy.click();
    await expect(
      section.getByText(language === 'en' ? 'Copied' : 'کپی شد'),
    ).toBeVisible();
    expect(await page.evaluate(() => navigator.clipboard.readText())).toBe('09134266895');
  });
}
