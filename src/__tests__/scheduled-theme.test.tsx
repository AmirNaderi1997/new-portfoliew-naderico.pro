import { act, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { ThemeProvider } from '../theme/ThemeProvider';
import { useTheme } from '../theme/useTheme';
import { scheduledTheme, STORAGE_KEY } from '../theme/theme';

const Probe = () => {
  const { theme, preference, setPreference } = useTheme();
  return (
    <>
      <output>
        {preference}:{theme}
      </output>
      <button onClick={() => setPreference('dark')}>Dark</button>
      <button onClick={() => setPreference('auto')}>Auto</button>
    </>
  );
};
afterEach(() => {
  vi.unstubAllGlobals();
  window.localStorage.removeItem(STORAGE_KEY);
});
it('follows device appearance and preserves manual overrides', () => {
  const media = Object.assign(new EventTarget(), { matches: true });
  vi.stubGlobal('matchMedia', () => media);
  expect(scheduledTheme()).toBe('dark');
  render(
    <ThemeProvider>
      <Probe />
    </ThemeProvider>,
  );
  const change = (dark: boolean) => {
    media.matches = dark;
    act(() => {
      media.dispatchEvent(new Event('change'));
    });
  };
  change(false);
  expect(screen.getByRole('status')).toHaveTextContent('auto:light');
  fireEvent.click(screen.getByText('Dark'));
  change(true);
  change(false);
  expect(screen.getByRole('status')).toHaveTextContent('dark:dark');
  fireEvent.click(screen.getByText('Auto'));
  expect(screen.getByRole('status')).toHaveTextContent('auto:light');
  expect(window.localStorage.getItem(STORAGE_KEY)).toBe('auto');
});
