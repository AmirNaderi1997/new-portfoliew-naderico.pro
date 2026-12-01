import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it } from 'vitest';

import { App } from '../App';
import { allProjects, projects } from '../content/projects';
import { skillGroups } from '../content/skills';
import { LanguageProvider } from '../i18n/LanguageProvider';
import { ui } from '../i18n/ui';
import { ThemeProvider } from '../theme/ThemeProvider';
import { STORAGE_KEY as THEME_KEY } from '../theme/theme';

const renderAt = (route: string) =>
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
  document.documentElement.removeAttribute('data-theme');
});

describe('routing', () => {
  it('renders the projects page with every project', () => {
    renderAt('/projects');
    expect(
      screen.getByRole('heading', { level: 1, name: ui.projectsHeading.en }),
    ).toBeInTheDocument();
    for (const project of allProjects) {
      expect(
        screen.getByRole('heading', { level: 3, name: project.name.en }),
        `${project.slug} is missing from the projects page`,
      ).toBeInTheDocument();
    }
  });

  it('renders a detail page for every project slug', () => {
    for (const project of projects) {
      const view = renderAt(`/projects/${project.slug}`);
      expect(
        screen.getByRole('heading', { level: 1, name: project.name.en }),
        `no detail page rendered for ${project.slug}`,
      ).toBeInTheDocument();
      expect(screen.getByText(project.description.en)).toBeInTheDocument();
      view.unmount();
    }
  });

  it('shows a repo link for public projects and a status badge otherwise', () => {
    for (const project of projects) {
      const view = renderAt(`/projects/${project.slug}`);
      if (project.repoUrl) {
        expect(screen.getByRole('link', { name: ui.openRepo.en })).toHaveAttribute(
          'href',
          project.repoUrl,
        );
      } else {
        const expected = project.inProgress
          ? ui.inProgressSource.en
          : ui.privateSource.en;
        expect(screen.getAllByText(expected).length).toBeGreaterThan(0);
        expect(
          screen.queryByRole('link', { name: ui.openRepo.en }),
        ).not.toBeInTheDocument();
      }
      view.unmount();
    }
  });

  it('renders the skills page with every group', () => {
    renderAt('/skills');
    for (const group of skillGroups) {
      expect(
        screen.getByRole('heading', { level: 3, name: group.title.en }),
      ).toBeInTheDocument();
    }
  });

  // The resume route is code-split (the markdown renderer is large), so this one awaits
  // the lazy chunk rather than asserting synchronously.
  it('renders the resume page with a download button and the skills table', async () => {
    renderAt('/resume');
    expect(
      await screen.findByRole('button', { name: ui.downloadPdf.en }, { timeout: 5000 }),
    ).toBeInTheDocument();
    // The markdown is rendered, not merely imported.
    expect(screen.getByRole('table')).toBeInTheDocument();
  });

  it('shows the not-found page for an unknown route and an unknown slug', () => {
    const first = renderAt('/nope');
    expect(
      screen.getByRole('heading', { level: 1, name: ui.notFoundTitle.en }),
    ).toBeInTheDocument();
    first.unmount();

    renderAt('/projects/does-not-exist');
    expect(
      screen.getByRole('heading', { level: 1, name: ui.notFoundTitle.en }),
    ).toBeInTheDocument();
  });

  it('links to the Playground', () => {
    renderAt('/');
    expect(screen.getAllByRole('link', { name: ui.navPlayground.en })[0]).toHaveAttribute(
      'href',
      '/playground',
    );
  });

  it('filters the projects list by search query', async () => {
    const user = userEvent.setup();
    renderAt('/projects');

    await user.type(screen.getByLabelText(ui.searchLabel.en), 'wireguard');

    expect(
      screen.getByRole('heading', { level: 3, name: 'SSH Manager Pro' }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole('heading', { level: 3, name: 'AB' }),
    ).not.toBeInTheDocument();
  });
});

describe('theme', () => {
  it('keeps a saved light choice and lets the visitor select dark', async () => {
    window.localStorage.setItem(THEME_KEY, 'light');
    const user = userEvent.setup();
    renderAt('/');

    expect(document.documentElement.dataset.theme).toBe('light');

    await user.selectOptions(
      screen.getByRole('combobox', { name: /change theme/i }),
      'dark',
    );

    expect(document.documentElement.dataset.theme).toBe('dark');
    expect(window.localStorage.getItem(THEME_KEY)).toBe('dark');
  });
});
