import { describe, expect, it } from 'vitest';

import { DIRECTION, detectBrowserLanguage, isLanguage, pick } from '../language';

describe('detectBrowserLanguage', () => {
  it('chooses Persian for a Persian browser', () => {
    expect(detectBrowserLanguage(['fa-IR', 'en-US'])).toBe('fa');
  });

  it('chooses English for an English browser', () => {
    expect(detectBrowserLanguage(['en-GB'])).toBe('en');
  });

  it('respects the order of the preference list', () => {
    expect(detectBrowserLanguage(['en', 'fa'])).toBe('en');
    expect(detectBrowserLanguage(['fa', 'en'])).toBe('fa');
  });

  it('skips languages it does not support', () => {
    expect(detectBrowserLanguage(['de-DE', 'fr', 'fa'])).toBe('fa');
  });

  it('falls back to English when nothing matches', () => {
    expect(detectBrowserLanguage(['de-DE', 'ja'])).toBe('en');
    expect(detectBrowserLanguage([])).toBe('en');
  });

  it('is case-insensitive', () => {
    expect(detectBrowserLanguage(['FA-ir'])).toBe('fa');
  });
});

describe('direction', () => {
  it('maps Persian to rtl and English to ltr', () => {
    expect(DIRECTION.fa).toBe('rtl');
    expect(DIRECTION.en).toBe('ltr');
  });
});

describe('isLanguage', () => {
  it('accepts supported codes and rejects anything else', () => {
    expect(isLanguage('en')).toBe(true);
    expect(isLanguage('fa')).toBe(true);
    expect(isLanguage('de')).toBe(false);
    expect(isLanguage(null)).toBe(false);
    expect(isLanguage(undefined)).toBe(false);
  });
});

describe('pick', () => {
  it('reads the requested side of a localized value', () => {
    const value = { en: 'Projects', fa: 'پروژه‌ها' };
    expect(pick(value, 'en')).toBe('Projects');
    expect(pick(value, 'fa')).toBe('پروژه‌ها');
  });
});
