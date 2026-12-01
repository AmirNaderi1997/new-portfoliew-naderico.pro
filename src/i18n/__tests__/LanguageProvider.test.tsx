import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it } from 'vitest';

import { App } from '../../App';
import { pitch } from '../../content/profile';
import { featuredProjects } from '../../content/projects';
import { LanguageProvider } from '../LanguageProvider';
import { ThemeProvider } from '../../theme/ThemeProvider';
import { STORAGE_KEY } from '../language';

const renderApp = (route = '/') =>
  render(
    <MemoryRouter initialEntries={[route]}>
      <ThemeProvider>
        <LanguageProvider>
          <App />
        </LanguageProvider>
      </ThemeProvider>
    </MemoryRouter>,
  );

beforeEach(() => {
  window.localStorage.clear();
  document.documentElement.lang = 'en';
  document.documentElement.dir = 'ltr';
});

describe('language switching', () => {
  it('starts in English and renders English content', () => {
    renderApp();
    expect(document.documentElement.lang).toBe('en');
    expect(document.documentElement.dir).toBe('ltr');
    expect(
      screen.getByRole('heading', {
        level: 1,
        name: 'Ideas, engineered into real products.',
      }),
    ).toBeInTheDocument();
  });

  it('sets lang and dir to Persian and rtl when Persian is chosen', async () => {
    const user = userEvent.setup();
    renderApp();

    await user.click(screen.getByRole('button', { name: 'فارسی' }));

    expect(document.documentElement.lang).toBe('fa');
    expect(document.documentElement.dir).toBe('rtl');
    expect(
      screen.getByRole('heading', { level: 1, name: 'از یک ایده، تا محصولی واقعی.' }),
    ).toBeInTheDocument();
  });

  it('persists the choice so a reload keeps it', async () => {
    const user = userEvent.setup();
    const first = renderApp();

    await user.click(screen.getByRole('button', { name: 'فارسی' }));
    expect(window.localStorage.getItem(STORAGE_KEY)).toBe('fa');

    first.unmount();
    renderApp();

    expect(document.documentElement.dir).toBe('rtl');
    expect(
      screen.getByRole('heading', { level: 1, name: 'از یک ایده، تا محصولی واقعی.' }),
    ).toBeInTheDocument();
  });

  it('marks the active language as pressed for screen readers', async () => {
    const user = userEvent.setup();
    renderApp();

    expect(screen.getByRole('button', { name: 'English' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );

    await user.click(screen.getByRole('button', { name: 'فارسی' }));

    expect(screen.getByRole('button', { name: 'فارسی' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
  });
});

describe('home page renders the content model', () => {
  it('shows the pitch and every featured project in English', () => {
    renderApp();
    expect(screen.getByText(pitch.en)).toBeInTheDocument();
    for (const project of featuredProjects) {
      expect(
        screen.getByRole('heading', {
          level: project.slug === 'ai-render' ? 2 : 3,
          name: project.name.en,
        }),
      ).toBeInTheDocument();
    }
  });

  it('switches the featured projects into Persian', async () => {
    const user = userEvent.setup();
    renderApp();

    await user.click(screen.getByRole('button', { name: 'فارسی' }));

    expect(screen.getByText(pitch.fa)).toBeInTheDocument();
    for (const project of featuredProjects) {
      expect(screen.getByText(project.summary.fa)).toBeInTheDocument();
    }
  });

  it('has exactly one h1', () => {
    renderApp();
    expect(screen.getAllByRole('heading', { level: 1 })).toHaveLength(1);
  });
});
