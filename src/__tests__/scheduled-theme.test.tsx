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
afterEach(() => vi.useRealTimers());

it.each([
  [6, 59, 'dark'],
  [7, 0, 'light'],
  [18, 59, 'light'],
  [19, 0, 'dark'],
  [23, 59, 'dark'],
  [0, 0, 'dark'],
])('uses the local clock at %s:%s', (hours, minutes, expected) => {
  expect(scheduledTheme(new Date(2026, 11, 1, Number(hours), Number(minutes)))).toBe(
    expected,
  );
});

it('follows day/night while mounted, preserves overrides and returns to auto', () => {
  vi.useFakeTimers();
  vi.setSystemTime(new Date(2026, 11, 1, 6, 59));
  render(
    <ThemeProvider>
      <Probe />
    </ThemeProvider>,
  );
  expect(screen.getByRole('status')).toHaveTextContent('auto:dark');
  act(() => vi.advanceTimersByTime(60_000));
  expect(screen.getByRole('status')).toHaveTextContent('auto:light');
  fireEvent.click(screen.getByText('Dark'));
  expect(window.localStorage.getItem(STORAGE_KEY)).toBe('dark');
  act(() => vi.advanceTimersByTime(60_000));
  expect(screen.getByRole('status')).toHaveTextContent('dark:dark');
  fireEvent.click(screen.getByText('Auto'));
  expect(screen.getByRole('status')).toHaveTextContent('auto:light');
  expect(window.localStorage.getItem(STORAGE_KEY)).toBe('auto');
  vi.setSystemTime(new Date(2026, 11, 1, 19, 1));
  fireEvent.focus(window);
  expect(screen.getByRole('status')).toHaveTextContent('auto:dark');
});
