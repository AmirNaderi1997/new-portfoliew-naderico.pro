import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { LanguageProvider } from '../i18n/LanguageProvider';
import AiChatbot from './ai-chatbot/AiChatbot';
import MediaDownloader from './media-downloader/MediaDownloader';

vi.mock('./generative-art/artApi', () => ({ ART_API_URL: 'https://api.test' }));

afterEach(() => vi.unstubAllGlobals());

describe('API playground error and rendering boundaries', () => {
  it('shows a useful invalid-link message from the downloader API', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(new Response('{}', { status: 422 })),
    );
    render(
      <LanguageProvider>
        <MediaDownloader />
      </LanguageProvider>,
    );
    await userEvent.type(
      screen.getByRole('textbox', { name: /paste a public/i }),
      'https://example.com/video',
    );
    await userEvent.click(screen.getByRole('button', { name: 'Preview' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Enter a YouTube video or Instagram post/reel link.',
    );
  });

  it('renders a streamed general answer without executing HTML', async () => {
    const stream =
      'event: sources\ndata: []\n\nevent: delta\ndata: "Hello <script>alert(1)</script> **friend**"\n\nevent: done\ndata: {}\n\n';
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(stream, {
          status: 200,
          headers: { 'Content-Type': 'text/event-stream' },
        }),
      ),
    );
    render(
      <LanguageProvider>
        <AiChatbot />
      </LanguageProvider>,
    );
    await userEvent.type(
      screen.getByRole('textbox', { name: 'Type your question…' }),
      'Explain sorting',
    );
    await userEvent.click(screen.getByRole('button', { name: 'Send' }));
    expect(await screen.findByText('friend')).toBeInTheDocument();
    expect(document.querySelector('script')).toBeNull();
    expect(screen.queryByText('Portfolio sources:')).toBeNull();
  });
});
