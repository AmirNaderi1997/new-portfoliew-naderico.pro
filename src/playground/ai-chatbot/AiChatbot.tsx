import { useRef, useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

import { useLanguage } from '../../i18n/useLanguage';
import { ART_API_URL } from '../generative-art/artApi';

type Message = { role: 'user' | 'assistant'; content: string; sources?: string[] };
const labels = {
  en: {
    intro:
      'Ask me anything. I can also answer questions about Amirhossein’s projects and skills.',
    prompt: 'Type your question…',
    send: 'Send',
    stop: 'Stop',
    clear: 'Clear chat',
    offline: 'Chat is offline right now. Please try again later.',
    sources: 'Portfolio sources',
    suggest: [
      'What did Amir build with FastAPI?',
      'Explain how a RAG system works.',
      'Help me write a Python function.',
    ],
  },
  fa: {
    intro: 'هر سؤالی دارید بپرسید. درباره پروژه‌ها و مهارت‌های امیرحسین هم پاسخ می‌دهم.',
    prompt: 'سؤال خود را بنویسید…',
    send: 'ارسال',
    stop: 'توقف',
    clear: 'پاک کردن گفتگو',
    offline: 'گفتگو فعلاً در دسترس نیست. کمی بعد دوباره تلاش کنید.',
    sources: 'منابع نمونه‌کار',
    suggest: [
      'مهارت‌های امیر چیه؟',
      'سیستم RAG چطور کار می‌کند؟',
      'در نوشتن یک تابع پایتون کمکم کن.',
    ],
  },
};

export default function AiChatbot() {
  const { language } = useLanguage();
  const t = labels[language];
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const abort = useRef<AbortController | null>(null);

  async function send(question = input) {
    const text = question.trim();
    if (!text || busy || !ART_API_URL) {
      if (!ART_API_URL) setError(t.offline);
      return;
    }
    const history: Message[] = [...messages, { role: 'user', content: text }];
    setMessages([...history, { role: 'assistant', content: '' }]);
    setInput('');
    setError('');
    setBusy(true);
    const controller = new AbortController();
    abort.current = controller;
    try {
      const response = await fetch(`${ART_API_URL}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          messages: history.slice(-10).map(({ role, content }) => ({ role, content })),
        }),
        signal: controller.signal,
      });
      if (!response.ok || !response.body)
        throw new Error(
          response.status === 429
            ? language === 'fa'
              ? 'سهمیهٔ روزانهٔ گفتگو تمام شده است.'
              : 'Daily chat limit reached.'
            : t.offline,
        );
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const frames = buffer.split('\n\n');
        buffer = frames.pop() ?? '';
        for (const frame of frames) {
          const type = frame.match(/^event: (.+)$/m)?.[1];
          const data = frame.match(/^data: (.+)$/m)?.[1];
          if (!data) continue;
          if (type === 'delta') {
            const delta = JSON.parse(data) as string;
            setMessages((current) =>
              current.map((message, index) =>
                index === current.length - 1
                  ? { ...message, content: message.content + delta }
                  : message,
              ),
            );
          } else if (type === 'sources') {
            const sources = JSON.parse(data) as string[];
            setMessages((current) =>
              current.map((message, index) =>
                index === current.length - 1 ? { ...message, sources } : message,
              ),
            );
          } else if (type === 'error') throw new Error(t.offline);
        }
      }
    } catch (cause) {
      if (!controller.signal.aborted)
        setError(cause instanceof Error ? cause.message : t.offline);
    } finally {
      abort.current = null;
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto flex min-h-[32rem] max-w-3xl flex-col overflow-hidden rounded-2xl border border-border-subtle bg-surface">
      <div className="flex items-center justify-between border-b border-border-subtle p-4">
        <p className="text-sm text-fg-muted">{t.intro}</p>
        <button
          type="button"
          onClick={() => {
            abort.current?.abort();
            setMessages([]);
            setError('');
          }}
          className="shrink-0 rounded-lg border border-border-strong px-3 py-2 text-xs"
        >
          {t.clear}
        </button>
      </div>
      <div className="flex-1 space-y-4 p-4" aria-live="polite">
        {messages.length === 0 && (
          <div className="flex flex-wrap gap-2">
            {t.suggest.map((suggestion) => (
              <button
                key={suggestion}
                type="button"
                onClick={() => void send(suggestion)}
                className="rounded-full border border-border-strong px-3 py-2 text-sm text-fg-muted hover:text-fg"
              >
                {suggestion}
              </button>
            ))}
          </div>
        )}
        {messages.map((message, index) => (
          <div
            key={index}
            className={`max-w-[95%] rounded-xl p-3 text-sm leading-relaxed ${message.role === 'user' ? 'ms-auto bg-accent text-accent-contrast' : 'border border-border-subtle bg-background'}`}
            dir="auto"
          >
            {message.role === 'assistant' ? (
              <div className="prose prose-sm max-w-none text-fg">
                <ReactMarkdown remarkPlugins={[remarkGfm]} skipHtml>
                  {message.content || (busy ? '…' : '')}
                </ReactMarkdown>
              </div>
            ) : (
              message.content
            )}
            {message.sources && message.sources.length > 0 && (
              <div className="mt-3 flex flex-wrap items-center gap-1 text-xs text-fg-muted">
                <span>{t.sources}:</span>
                {message.sources.map((source) => (
                  <span
                    key={source}
                    className="rounded-full border border-border-strong px-2 py-1"
                  >
                    {source}
                  </span>
                ))}
              </div>
            )}
          </div>
        ))}
        {error && (
          <p role="alert" className="text-sm text-red-400">
            {error}
          </p>
        )}
      </div>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          void send();
        }}
        className="flex gap-2 border-t border-border-subtle p-4"
      >
        <textarea
          aria-label={t.prompt}
          placeholder={t.prompt}
          value={input}
          onChange={(event) => setInput(event.target.value)}
          maxLength={1000}
          rows={2}
          className="min-w-0 flex-1 resize-none rounded-lg border border-border-strong bg-background p-3 text-fg"
        />
        <button
          type="submit"
          disabled={busy || !input.trim()}
          className="rounded-lg bg-accent px-4 font-semibold text-accent-contrast disabled:opacity-50"
        >
          {t.send}
        </button>
        {busy && (
          <button
            type="button"
            onClick={() => abort.current?.abort()}
            className="rounded-lg border border-border-strong px-3"
          >
            {t.stop}
          </button>
        )}
      </form>
    </div>
  );
}
