import { useCallback, useEffect, useId, useMemo, useRef, useState } from 'react';
import type { KeyboardEvent as ReactKeyboardEvent, ReactNode } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  ArrowUpRight,
  Clock3,
  Copy,
  FlaskConical,
  FolderGit2,
  Home,
  Languages,
  Moon,
  Search,
  Sparkles,
  Sun,
  FileText,
} from 'lucide-react';

import { playgroundProjects, projects } from '../content/projects';
import { profile } from '../content/profile';
import { ROUTES } from '../routes';
import { ui } from '../i18n/ui';
import { useLanguage } from '../i18n/useLanguage';
import { useTheme } from '../theme/useTheme';

type Command = {
  id: string;
  group: string;
  label: string;
  /** Extra words the filter matches on but does not show. */
  keywords?: string;
  icon: ReactNode;
  run: () => void;
};

/** Opens the palette from anywhere: a custom event, so the header button needs no prop drilling. */
export const OPEN_PALETTE_EVENT = 'portfolew:open-palette';
export const openCommandPalette = () =>
  window.dispatchEvent(new CustomEvent(OPEN_PALETTE_EVENT));

const normalise = (value: string) => value.toLocaleLowerCase().replace(/\s+/g, ' ').trim();

/**
 * A Ctrl/Cmd+K command menu: every page, every project and demo, plus language and theme.
 *
 * Built as an ARIA combobox over a listbox, so the input keeps focus while the arrow keys
 * move the active option. Works the same in both directions; nothing here branches on
 * language except the labels it reads.
 */
export const CommandPalette = () => {
  const { t, toggleLanguage } = useLanguage();
  const { setPreference } = useTheme();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [active, setActive] = useState(0);
  const input = useRef<HTMLInputElement>(null);
  const restoreFocus = useRef<HTMLElement | null>(null);
  const listId = useId();

  const close = useCallback(() => {
    setOpen(false);
    restoreFocus.current?.focus?.();
  }, []);

  const show = useCallback(() => {
    restoreFocus.current = document.activeElement as HTMLElement | null;
    setQuery('');
    setActive(0);
    setOpen(true);
  }, []);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        if (open) close();
        else show();
      }
    };
    window.addEventListener('keydown', onKey);
    window.addEventListener(OPEN_PALETTE_EVENT, show);
    return () => {
      window.removeEventListener('keydown', onKey);
      window.removeEventListener(OPEN_PALETTE_EVENT, show);
    };
  }, [open, close, show]);

  useEffect(() => {
    if (!open) return;
    input.current?.focus();
    const root = document.documentElement;
    root.classList.add('palette-open');
    return () => root.classList.remove('palette-open');
  }, [open]);

  const email = profile.contacts.find((contact) => contact.kind === 'email');

  const commands = useMemo<Command[]>(() => {
    const go = (path: string) => () => {
      navigate(path);
      setOpen(false);
    };
    const pages: Command[] = [
      { id: 'home', label: t(ui.navHome), icon: <Home size={16} />, run: go(ROUTES.home) },
      {
        id: 'projects',
        label: t(ui.navProjects),
        icon: <FolderGit2 size={16} />,
        run: go(ROUTES.projects),
      },
      {
        id: 'skills',
        label: t(ui.navSkills),
        icon: <Sparkles size={16} />,
        run: go(ROUTES.skills),
      },
      {
        id: 'resume',
        label: t(ui.navResume),
        keywords: 'cv pdf',
        icon: <FileText size={16} />,
        run: go(ROUTES.resume),
      },
      {
        id: 'playground',
        label: t(ui.navPlayground),
        keywords: 'lab demos',
        icon: <FlaskConical size={16} />,
        run: go(ROUTES.playground),
      },
    ].map((command) => ({ ...command, group: t(ui.paletteGroupPages) }));

    const work: Command[] = projects.map((project) => ({
      id: `project-${project.slug}`,
      group: t(ui.paletteGroupProjects),
      label: t(project.name),
      keywords: `${project.name.en} ${project.tech.join(' ')}`,
      icon: <ArrowUpRight size={16} />,
      run: go(ROUTES.project(project.slug)),
    }));

    const demos: Command[] = playgroundProjects.map((project) => ({
      id: `demo-${project.slug}`,
      group: t(ui.paletteGroupPlayground),
      label: t(project.name),
      keywords: `${project.name.en} ${project.tech.join(' ')}`,
      icon: <FlaskConical size={16} />,
      run: go(ROUTES.playgroundProject(project.slug)),
    }));

    const actions: Command[] = [
      {
        id: 'language',
        label: t(ui.paletteSwitchLanguage),
        keywords: 'language persian english farsi زبان',
        icon: <Languages size={16} />,
        run: () => {
          toggleLanguage();
          setOpen(false);
        },
      },
      {
        id: 'theme-dark',
        label: t(ui.paletteThemeDark),
        keywords: 'theme dark night',
        icon: <Moon size={16} />,
        run: () => {
          setPreference('dark');
          setOpen(false);
        },
      },
      {
        id: 'theme-light',
        label: t(ui.paletteThemeLight),
        keywords: 'theme light day',
        icon: <Sun size={16} />,
        run: () => {
          setPreference('light');
          setOpen(false);
        },
      },
      {
        id: 'theme-auto',
        label: t(ui.paletteThemeAuto),
        keywords: 'theme auto schedule',
        icon: <Clock3 size={16} />,
        run: () => {
          setPreference('auto');
          setOpen(false);
        },
      },
      ...(email
        ? [
            {
              id: 'copy-email',
              label: t(ui.paletteCopyEmail),
              keywords: `email contact ${email.label}`,
              icon: <Copy size={16} />,
              run: () => {
                void navigator.clipboard?.writeText(email.label);
                setOpen(false);
              },
            },
          ]
        : []),
    ].map((command) => ({ ...command, group: t(ui.paletteGroupActions) }));

    return [...pages, ...work, ...demos, ...actions];
  }, [t, navigate, toggleLanguage, setPreference, email]);

  const results = useMemo(() => {
    const needle = normalise(query);
    if (!needle) return commands;
    return commands.filter((command) =>
      normalise(`${command.label} ${command.keywords ?? ''} ${command.group}`).includes(
        needle,
      ),
    );
  }, [commands, query]);

  const current = Math.min(active, Math.max(results.length - 1, 0));

  useEffect(() => {
    document
      .getElementById(`${listId}-${current}`)
      ?.scrollIntoView?.({ block: 'nearest' });
  }, [current, listId]);

  if (!open) return null;

  const onKeyDown = (event: ReactKeyboardEvent) => {
    if (event.key === 'ArrowDown') {
      event.preventDefault();
      setActive((current + 1) % Math.max(results.length, 1));
    } else if (event.key === 'ArrowUp') {
      event.preventDefault();
      setActive((current - 1 + results.length) % Math.max(results.length, 1));
    } else if (event.key === 'Enter') {
      event.preventDefault();
      results[current]?.run();
    } else if (event.key === 'Escape') {
      event.preventDefault();
      close();
    } else if (event.key === 'Tab') {
      // The palette is modal: keep focus on its single input.
      event.preventDefault();
    }
  };

  let lastGroup = '';

  return (
    <div className="palette-layer" data-print="hide">
      <div className="palette-scrim" onClick={close} aria-hidden="true" />
      <div
        className="palette"
        role="dialog"
        aria-modal="true"
        aria-label={t(ui.paletteLabel)}
        onKeyDown={onKeyDown}
      >
        <div className="palette-search">
          <Search size={18} aria-hidden="true" />
          <input
            ref={input}
            type="text"
            role="combobox"
            aria-expanded="true"
            aria-controls={listId}
            aria-activedescendant={results.length ? `${listId}-${current}` : undefined}
            aria-label={t(ui.paletteInput)}
            placeholder={t(ui.paletteInput)}
            value={query}
            onChange={(event) => {
              setQuery(event.target.value);
              setActive(0);
            }}
            autoComplete="off"
            spellCheck={false}
          />
          <kbd>Esc</kbd>
        </div>
        <ul id={listId} role="listbox" className="palette-list">
          {results.length === 0 && <li className="palette-empty">{t(ui.paletteEmpty)}</li>}
          {results.map((command, index) => {
            const heading = command.group !== lastGroup ? command.group : null;
            lastGroup = command.group;
            return (
              <li key={command.id} role="presentation">
                {heading && (
                  <p className="palette-group" aria-hidden="true">
                    {heading}
                  </p>
                )}
                <div
                  id={`${listId}-${index}`}
                  role="option"
                  aria-selected={index === current}
                  className="palette-option"
                  onMouseMove={() => setActive(index)}
                  onClick={() => command.run()}
                >
                  <span className="palette-icon" aria-hidden="true">
                    {command.icon}
                  </span>
                  <span dir="auto">{command.label}</span>
                </div>
              </li>
            );
          })}
        </ul>
        <p className="palette-footer">{t(ui.paletteHint)}</p>
      </div>
    </div>
  );
};
