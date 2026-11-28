import { projects } from '../../content/projects';
import { skillGroups } from '../../content/skills';
import { profile } from '../../content/profile';
import type { Language } from '../../content/types';

export type Line = { type: 'input' | 'output' | 'error'; text: string };

const HELP = `Available commands:
  help         — show this help
  ls projects  — list projects
  ls skills    — list skill areas
  cat <slug>   — show project details
  less <slug>  — read a project's full description
  echo <text>  — print text
  skills       — show all skills
  contact      — show contact info
  theme        — toggle dark/light
  whoami       — about me
  whoami | less — read my full profile (also works with cat)
  clear        — clear screen
  sudo hire-me — ???`;

export function parseCommand(input: string, language: Language = 'en'): string[] {
  const original = input.trim().replace(/^\$\s*/, '');
  const commands = original.split('|').map((part) => part.trim());
  if (commands.length > 1) {
    if (commands.some((part) => !part)) {
      return [language === 'fa' ? 'دستور ناقص در پایپ.' : 'Incomplete pipe command.'];
    }

    const [sourceCommand = '', ...targets] = commands;
    for (const target of targets) {
      if (target.toLowerCase() !== 'cat' && target.toLowerCase() !== 'less') {
        return [
          language === 'fa'
            ? `دستور پایپ پشتیبانی نمی‌شود: ${target}`
            : `Unsupported pipe target: ${target}. Use cat or less.`,
        ];
      }
    }

    const source = sourceCommand.toLowerCase();
    if (source === 'clear' || source === 'theme') {
      return [
        language === 'fa'
          ? `خروجی ${source} قابل پایپ نیست.`
          : `${source}: no output to pipe.`,
      ];
    }

    return parseSingleCommand(sourceCommand, language, true);
  }

  return parseSingleCommand(original, language);
}

function parseSingleCommand(
  original: string,
  language: Language,
  fullWhoami = false,
): string[] {
  const cmd = original.toLowerCase();
  if (!cmd) return [];

  if (cmd === 'help') return [language === 'fa' ? `دستورها:\n${HELP}` : HELP];

  if (cmd === 'ls projects' || cmd === 'ls') {
    return projects.map((p) => `  ${p.slug.padEnd(28)} ${p.name[language]}`);
  }

  if (cmd === 'ls skills') {
    return skillGroups.map((g) => `  ${g.area.padEnd(16)} ${g.title[language]}`);
  }

  if (cmd === 'echo') return [''];
  if (cmd.startsWith('echo ')) return [original.slice(5)];

  if (cmd === 'cat' || cmd === 'less') {
    return [language === 'fa' ? `روش استفاده: ${cmd} <slug>` : `Usage: ${cmd} <slug>`];
  }

  if (cmd.startsWith('cat ') || cmd.startsWith('less ')) {
    const isLess = cmd.startsWith('less ');
    const command = isLess ? 'less' : 'cat';
    const slug = cmd.slice(command.length + 1).trim();
    const project = projects.find((p) => p.slug === slug);
    if (!project)
      return [
        language === 'fa'
          ? `پروژه پیدا نشد: ${slug}`
          : `${command}: ${slug}: No such project`,
      ];
    return [
      project.name[language],
      isLess ? project.description[language] : project.summary[language],
      '',
      `Tech: ${project.tech.join(', ')}`,
      project.repoUrl
        ? `Repo: ${project.repoUrl}`
        : project.inProgress
          ? language === 'fa'
            ? 'در حال ساخت'
            : 'In progress'
          : language === 'fa'
            ? 'مخزن خصوصی'
            : 'Private repository',
    ];
  }

  if (cmd === 'skills') {
    return skillGroups.flatMap((g) => [
      `[${g.title[language]}]`,
      `  ${g.skills.map((s) => s.name).join(', ')}`,
      '',
    ]);
  }

  if (cmd === 'contact') {
    return profile.contacts.map((c) => `  ${c.kind.padEnd(10)} ${c.label}`);
  }

  if (cmd === 'whoami') {
    return [
      profile.name[language],
      profile.title[language],
      fullWhoami
        ? profile.summary[language]
        : profile.summary[language].slice(0, 200) + '…',
    ];
  }

  if (cmd === 'clear') return ['__CLEAR__'];

  if (cmd === 'theme') return ['__THEME__'];

  if (cmd === 'sudo hire-me') {
    return [
      '🚀 ACCESS GRANTED',
      '',
      "You've unlocked the secret hiring protocol!",
      `Email: ${profile.contacts.find((c) => c.kind === 'email')?.label ?? ''}`,
      '',
      "Let's build something together.",
    ];
  }

  return [
    language === 'fa'
      ? `دستور پیدا نشد: ${cmd.split(' ')[0]}. help را وارد کنید.`
      : `command not found: ${cmd.split(' ')[0]}. Type "help" for commands.`,
  ];
}
