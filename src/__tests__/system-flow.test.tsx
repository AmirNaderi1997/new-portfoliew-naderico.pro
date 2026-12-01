import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, expect, it } from 'vitest';
import { SystemSculpture } from '../components/SystemSculpture';
import { LanguageProvider } from '../i18n/LanguageProvider';
import { ThemeProvider } from '../theme/ThemeProvider';

beforeEach(() => {
  window.localStorage.clear();
  window.localStorage.setItem('portfolew:language', 'en');
});
const renderFlow = () =>
  render(
    <ThemeProvider>
      <LanguageProvider>
        <SystemSculpture />
      </LanguageProvider>
    </ThemeProvider>,
  );

it('offers a static reduced-motion source and a pause/resume control', async () => {
  const user = userEvent.setup();
  renderFlow();
  const image = screen.getByRole('img', { name: 'Data, services, product' });
  expect(image).toHaveAttribute('src', expect.stringContaining('.gif'));
  expect(image.closest('picture')?.querySelector('source')).toHaveAttribute(
    'media',
    '(prefers-reduced-motion: reduce)',
  );
  await user.click(screen.getByRole('button', { name: 'Pause animation' }));
  expect(image).toHaveAttribute('src', expect.stringContaining('.png'));
  await user.click(screen.getByRole('button', { name: 'Play animation' }));
  expect(image).toHaveAttribute('src', expect.stringContaining('.gif'));
});

it('uses the matching dark animation and poster for a returning dark-theme visitor', () => {
  window.localStorage.setItem('portfolew:theme', 'dark');
  renderFlow();
  expect(screen.getByRole('img')).toHaveAttribute(
    'src',
    expect.stringContaining('system-flow-dark.gif'),
  );
});
