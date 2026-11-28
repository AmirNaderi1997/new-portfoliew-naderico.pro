import { expect, test } from 'vitest';
import { profile } from '../../content/profile';
import { parseCommand } from './parser';

test('explores actual portfolio content', () => {
  expect(parseCommand('ls projects').join(' ')).toContain('ai-render');
  expect(parseCommand('cat ai-render').join(' ')).toContain('FastAPI');
  expect(parseCommand('skills').join(' ')).toContain('Python');
});
test('handles shell commands and unknown input', () => {
  expect(parseCommand(' theme ')).toEqual(['__THEME__']);
  expect(parseCommand('sudo hire-me').join(' ')).toContain('Email:');
  expect(parseCommand('wat')[0]).toContain('command not found');
});

test('supports cat, less and echo', () => {
  expect(parseCommand('cat ai-render').join(' ')).toContain('FastAPI');
  expect(parseCommand('cat')).toEqual(['Usage: cat <slug>']);
  expect(parseCommand('less ai-render')[1]).toBeTruthy();
  expect(parseCommand('less ai-render')[1]).not.toEqual(parseCommand('cat ai-render')[1]);
  expect(parseCommand('less missing')[0]).toContain('No such project');
  expect(parseCommand('less')).toEqual(['Usage: less <slug>']);
  expect(parseCommand('echo Hello World')).toEqual(['Hello World']);
  expect(parseCommand('echo')).toEqual(['']);
});

test('pipes full whoami output into cat and less', () => {
  expect(parseCommand('whoami')[2]).not.toEqual(profile.summary.en);
  expect(parseCommand('whoami | cat')[2]).toEqual(profile.summary.en);
  expect(parseCommand('$whoami | less')[2]).toEqual(profile.summary.en);
  expect(parseCommand('whoami | cat', 'fa')[2]).toEqual(profile.summary.fa);
  expect(parseCommand('echo Hello World | cat')).toEqual(['Hello World']);
  expect(parseCommand('ls skills | less')).toEqual(parseCommand('ls skills'));
  expect(parseCommand('whoami |')).toEqual(['Incomplete pipe command.']);
  expect(parseCommand('whoami | echo')).toEqual([
    'Unsupported pipe target: echo. Use cat or less.',
  ]);
  expect(parseCommand('clear | cat')).toEqual(['clear: no output to pipe.']);
});
