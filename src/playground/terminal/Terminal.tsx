import { useCallback, useEffect, useRef, useState } from 'react';

import { useTheme } from '../../theme/useTheme';
import { useLanguage } from '../../i18n/useLanguage';
import { parseCommand } from './parser';
import type { Line } from './parser';

export default function Terminal() {
  const { language } = useLanguage();
  const [lines, setLines] = useState<Line[]>([
    { type: 'output', text: 'Welcome to portfolew terminal. Type "help" to start.' },
  ]);
  const [input, setInput] = useState('');
  const [history, setHistory] = useState<string[]>([]);
  const [historyIdx, setHistoryIdx] = useState(-1);
  const inputRef = useRef<HTMLInputElement>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const { toggleTheme } = useTheme();

  useEffect(() => {
    scrollRef.current?.scrollTo(0, scrollRef.current.scrollHeight);
  }, [lines]);

  const submit = useCallback(() => {
    if (!input.trim()) return;
    const result = parseCommand(input, language);
    const newLines: Line[] = [{ type: 'input', text: `$ ${input}` }];

    if (result.includes('__CLEAR__')) {
      setLines([]);
      setInput('');
      setHistory((h) => [...h, input]);
      setHistoryIdx(-1);
      return;
    }

    if (result.includes('__THEME__')) {
      toggleTheme();
      newLines.push({
        type: 'output',
        text: language === 'fa' ? 'پوسته تغییر کرد.' : 'Theme toggled.',
      });
    } else {
      for (const line of result) {
        newLines.push({
          type: line.startsWith('command not found') ? 'error' : 'output',
          text: line,
        });
      }
    }

    setLines((prev) => [...prev, ...newLines]);
    setHistory((h) => [...h, input]);
    setHistoryIdx(-1);
    setInput('');
  }, [input, toggleTheme, language]);

  const handleKey = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') {
      submit();
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      const newIdx = historyIdx < history.length - 1 ? historyIdx + 1 : historyIdx;
      setHistoryIdx(newIdx);
      setInput(history[history.length - 1 - newIdx] ?? '');
    } else if (e.key === 'ArrowDown') {
      e.preventDefault();
      const newIdx = historyIdx > 0 ? historyIdx - 1 : -1;
      setHistoryIdx(newIdx);
      setInput(newIdx === -1 ? '' : (history[history.length - 1 - newIdx] ?? ''));
    }
  };

  return (
    <div
      className="overflow-hidden rounded-xl border border-border-subtle bg-zinc-950 font-mono text-sm text-green-400"
      onClick={() => inputRef.current?.focus()}
      role="application"
      aria-label={language === 'fa' ? 'ترمینال نمونه' : 'Terminal emulator'}
    >
      <div className="flex items-center gap-2 border-b border-zinc-800 px-4 py-2">
        <span className="h-3 w-3 rounded-full bg-red-500" />
        <span className="h-3 w-3 rounded-full bg-yellow-500" />
        <span className="h-3 w-3 rounded-full bg-green-500" />
        <span className="ms-2 text-xs text-zinc-500">portfolew</span>
      </div>
      <div ref={scrollRef} className="h-96 overflow-y-auto p-4">
        {lines.map((line, i) => (
          <div
            key={i}
            className={
              line.type === 'error'
                ? 'text-red-400'
                : line.type === 'input'
                  ? 'text-zinc-400'
                  : 'text-green-400'
            }
          >
            <pre className="whitespace-pre-wrap">{line.text}</pre>
          </div>
        ))}
        <div className="flex items-center gap-1">
          <span className="text-zinc-500">$</span>
          <input
            ref={inputRef}
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKey}
            className="flex-1 border-none bg-transparent text-green-400 outline-none"
            spellCheck={false}
            autoComplete="off"
            aria-label={language === 'fa' ? 'ورودی ترمینال' : 'Terminal input'}
          />
        </div>
      </div>
    </div>
  );
}
