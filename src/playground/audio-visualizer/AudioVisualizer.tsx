import { useCallback, useEffect, useRef, useState } from 'react';

import { useLanguage } from '../../i18n/useLanguage';
import { ART_API_URL } from '../generative-art/artApi';
import { amplitudes } from './logic';
import { voices, type VoiceId } from './voices';

type VisMode = 'bars' | 'waveform' | 'radial';

const reducedMotion =
  typeof window !== 'undefined' &&
  window.matchMedia('(prefers-reduced-motion: reduce)').matches;

export default function AudioVisualizer() {
  const { language } = useLanguage();
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const rafRef = useRef(0);
  const [mode, setMode] = useState<VisMode>('bars');
  const [active, setActive] = useState(false);
  const [error, setError] = useState('');
  const streamRef = useRef<MediaStream | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const playbackRef = useRef<HTMLAudioElement>(null);
  const playbackUrlRef = useRef<string | null>(null);
  const [transcript, setTranscript] = useState('');
  const [text, setText] = useState('');
  const [busy, setBusy] = useState<'transcribe' | 'synthesize' | null>(null);
  const [recording, setRecording] = useState(false);
  const [micActive, setMicActive] = useState(false);
  const discardRecordingRef = useRef(false);
  const [transcriptionLanguage, setTranscriptionLanguage] = useState<'fa' | 'en'>(
    language === 'fa' ? 'fa' : 'en',
  );
  const defaultVoice: VoiceId = language === 'fa' ? 'Sulafat' : 'Achernar';
  const [selectedVoice, setSelectedVoice] = useState<VoiceId>(defaultVoice);

  const postSpeech = async (path: string, data: object) => {
    if (!ART_API_URL)
      throw new Error('Speech proxy is not configured. Set VITE_ART_API_URL.');
    const response = await fetch(`${ART_API_URL}/speech/${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    const result = (await response.json()) as {
      detail?: string;
      text?: string;
      audioBase64?: string;
      mediaType?: string;
    };
    if (!response.ok) throw new Error(result.detail || 'Speech request failed');
    return result;
  };

  const transcribe = async (blob: Blob, requestedLanguage = transcriptionLanguage) => {
    setBusy('transcribe');
    setError('');
    try {
      if (blob.size > 25_000_000) throw new Error('Audio must be smaller than 25 MB.');
      const encoded = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result).split(',')[1] || '');
        reader.onerror = () => reject(new Error('Could not read audio'));
        reader.readAsDataURL(blob);
      });
      const result = await postSpeech('transcribe', {
        audioBase64: encoded,
        mediaType: blob.type.split(';')[0],
        language: requestedLanguage,
      });
      const resultText = result.text || '';
      setTranscript(resultText);
      setText(resultText);
    } catch (cause) {
      const message = cause instanceof Error ? cause.message : 'Transcription failed';
      setError(
        message === 'no_speech'
          ? language === 'fa'
            ? 'گفتاری در ضبط شنیده نشد. دوباره ضبط کنید و نزدیک میکروفون صحبت کنید.'
            : 'No speech was heard. Record again and speak near the microphone.'
          : message,
      );
    } finally {
      setBusy(null);
    }
  };

  const synthesize = async () => {
    setBusy('synthesize');
    setError('');
    try {
      const result = await postSpeech('synthesize', {
        text: text.trim(),
        voice: selectedVoice,
      });
      if (!result.audioBase64 || !result.mediaType)
        throw new Error('The voice service returned no audio');
      const binary = atob(result.audioBase64);
      const bytes = Uint8Array.from(binary, (character) => character.charCodeAt(0));
      if (playbackUrlRef.current) URL.revokeObjectURL(playbackUrlRef.current);
      playbackUrlRef.current = URL.createObjectURL(
        new Blob([bytes], { type: result.mediaType }),
      );
      const player = playbackRef.current;
      if (player) {
        player.src = playbackUrlRef.current;
        await player.play();
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Voice generation failed');
    } finally {
      setBusy(null);
    }
  };

  const stop = useCallback(() => {
    discardRecordingRef.current = true;
    if (recorderRef.current?.state === 'recording') recorderRef.current.stop();
    setRecording(false);
    setMicActive(false);
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    void audioCtxRef.current?.close();
    audioCtxRef.current = null;
    analyserRef.current = null;
    setActive(false);
  }, []);

  const startRecording = () => {
    const mimeType =
      typeof MediaRecorder === 'undefined'
        ? ''
        : ['audio/webm', 'audio/mp4', 'audio/ogg'].find((type) =>
            MediaRecorder.isTypeSupported(type),
          ) || '';
    if (!streamRef.current || !mimeType) {
      setError(
        language === 'fa'
          ? 'ضبط صدا در این مرورگر پشتیبانی نمی‌شود.'
          : 'Recording is not supported in this browser.',
      );
      return;
    }
    setError('');
    discardRecordingRef.current = false;
    chunksRef.current = [];
    const recorder = new MediaRecorder(streamRef.current, { mimeType });
    recorderRef.current = recorder;
    recorder.ondataavailable = (event) => {
      if (event.data.size) chunksRef.current.push(event.data);
    };
    recorder.onstop = () => {
      setRecording(false);
      if (!discardRecordingRef.current && chunksRef.current.length)
        void transcribe(new Blob(chunksRef.current, { type: mimeType }));
    };
    recorder.start();
    setRecording(true);
  };

  const startMic = useCallback(async () => {
    setError('');
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      setMicActive(true);
      const ctx = new AudioContext();
      audioCtxRef.current = ctx;
      const source = ctx.createMediaStreamSource(stream);
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 256;
      source.connect(analyser);
      analyserRef.current = analyser;
      setActive(true);
    } catch {
      setError(
        language === 'fa' ? 'دسترسی میکروفون رد شد.' : 'Microphone access denied.',
      );
      stop();
    }
  }, [language, stop]);

  const handleFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    e.target.value = '';
    setError('');
    try {
      void transcribe(file);
      const ctx = new AudioContext();
      audioCtxRef.current = ctx;
      const buffer = await file.arrayBuffer();
      const audioBuffer = await ctx.decodeAudioData(buffer);
      const source = ctx.createBufferSource();
      source.buffer = audioBuffer;
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 256;
      source.connect(analyser);
      analyser.connect(ctx.destination);
      source.start();
      source.onended = stop;
      analyserRef.current = analyser;
      setActive(true);
    } catch {
      setError(language === 'fa' ? 'فایل پشتیبانی نمی‌شود.' : 'Unsupported file format.');
      stop();
    }
  };

  useEffect(() => {
    if (!active || !analyserRef.current || !canvasRef.current) return;
    const analyser = analyserRef.current;
    const canvas = canvasRef.current;
    const ctx = canvas.getContext('2d')!;
    const bufferLength = analyser.frequencyBinCount;
    const dataArray = new Uint8Array(bufferLength);

    const draw = () => {
      if (!reducedMotion) rafRef.current = requestAnimationFrame(draw);
      const { width, height } = canvas;
      ctx.fillStyle = 'rgba(0,0,0,0.85)';
      ctx.fillRect(0, 0, width, height);

      if (mode === 'bars') {
        analyser.getByteFrequencyData(dataArray);
        const levels = amplitudes(dataArray);
        const barWidth = width / bufferLength;
        for (let i = 0; i < bufferLength; i++) {
          const barHeight = levels[i]! * height;
          const hue = (i / bufferLength) * 360;
          ctx.fillStyle = `hsl(${hue}, 80%, 55%)`;
          ctx.fillRect(i * barWidth, height - barHeight, barWidth - 1, barHeight);
        }
      } else if (mode === 'waveform') {
        analyser.getByteTimeDomainData(dataArray);
        ctx.lineWidth = 2;
        ctx.strokeStyle = '#00ff88';
        ctx.beginPath();
        const sliceWidth = width / bufferLength;
        for (let i = 0; i < bufferLength; i++) {
          const v = dataArray[i]! / 128.0;
          const y = (v * height) / 2;
          if (i === 0) ctx.moveTo(0, y);
          else ctx.lineTo(i * sliceWidth, y);
        }
        ctx.stroke();
      } else {
        analyser.getByteFrequencyData(dataArray);
        const cx = width / 2;
        const cy = height / 2;
        const radius = Math.min(cx, cy) * 0.6;
        for (let i = 0; i < bufferLength; i++) {
          const angle = (i / bufferLength) * Math.PI * 2;
          const amp = (dataArray[i]! / 255) * radius;
          const x1 = cx + Math.cos(angle) * radius;
          const y1 = cy + Math.sin(angle) * radius;
          const x2 = cx + Math.cos(angle) * (radius + amp);
          const y2 = cy + Math.sin(angle) * (radius + amp);
          const hue = (i / bufferLength) * 360;
          ctx.strokeStyle = `hsl(${hue}, 80%, 55%)`;
          ctx.lineWidth = 2;
          ctx.beginPath();
          ctx.moveTo(x1, y1);
          ctx.lineTo(x2, y2);
          ctx.stroke();
        }
      }
    };

    draw();
    return () => cancelAnimationFrame(rafRef.current);
  }, [active, mode]);

  useEffect(() => {
    return () => {
      cancelAnimationFrame(rafRef.current);
      streamRef.current?.getTracks().forEach((t) => t.stop());
      audioCtxRef.current?.close();
      if (playbackUrlRef.current) URL.revokeObjectURL(playbackUrlRef.current);
    };
  }, []);

  return (
    <div className="flex flex-col items-center gap-4">
      <p className="text-sm text-fg-muted">
        {language === 'fa'
          ? 'میکروفون فقط با فشردن دکمه فعال می‌شود. برای تبدیل گفتار به متن، صدا به سرویس هوش مصنوعی ابر آروان فرستاده می‌شود.'
          : 'Microphone access starts only after you press the button. Speech transcription sends audio to ArvanCloud AI.'}
      </p>
      {!active && (
        <div className="flex flex-wrap justify-center gap-3">
          <button
            type="button"
            onClick={startMic}
            className="rounded-lg bg-accent px-4 py-2 text-sm font-semibold text-accent-contrast hover:bg-accent-hover"
          >
            {language === 'fa' ? '🎤 میکروفون' : '🎤 Microphone'}
          </button>
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="rounded-lg border border-border-strong bg-surface px-4 py-2 text-sm font-semibold hover:bg-surface-hover"
          >
            {language === 'fa' ? 'بارگذاری فایل' : 'Upload file'}
          </button>
          <input
            ref={fileInputRef}
            type="file"
            accept="audio/*"
            onChange={handleFile}
            className="hidden"
            tabIndex={-1}
          />
        </div>
      )}

      {error && <p className="text-sm text-red-400">{error}</p>}

      {active && (
        <div className="flex flex-wrap gap-2">
          {micActive && (
            <button
              type="button"
              onClick={() => (recording ? recorderRef.current?.stop() : startRecording())}
              className="rounded border border-border-strong px-3 py-1 text-sm"
            >
              {recording
                ? language === 'fa'
                  ? '■ پایان ضبط و تبدیل'
                  : '■ Stop & transcribe'
                : language === 'fa'
                  ? '● ضبط و تبدیل گفتار'
                  : '● Record & transcribe'}
            </button>
          )}
          {(['bars', 'waveform', 'radial'] as const).map((m) => (
            <button
              key={m}
              type="button"
              onClick={() => setMode(m)}
              className={`rounded px-3 py-1 text-sm font-medium ${
                mode === m
                  ? 'bg-accent text-accent-contrast'
                  : 'bg-surface-hover text-fg-muted'
              }`}
            >
              {m === 'bars'
                ? language === 'fa'
                  ? 'میله‌ای'
                  : 'Bars'
                : m === 'waveform'
                  ? language === 'fa'
                    ? 'موج'
                    : 'Waveform'
                  : language === 'fa'
                    ? 'شعاعی'
                    : 'Radial'}
            </button>
          ))}
          <button
            type="button"
            onClick={stop}
            className="rounded border border-border-strong px-3 py-1 text-sm"
          >
            {language === 'fa' ? 'توقف' : 'Stop'}
          </button>
        </div>
      )}

      <canvas
        ref={canvasRef}
        width={640}
        height={320}
        className="w-full max-w-2xl rounded-lg bg-black"
        style={{ display: active ? 'block' : 'none' }}
      />
      <div className="w-full max-w-2xl space-y-3 rounded-lg border border-border-strong bg-surface p-4">
        <label htmlFor="transcription-language" className="block text-sm font-semibold">
          {language === 'fa' ? 'زبان گفتار' : 'Spoken language'}
        </label>
        <select
          id="transcription-language"
          value={transcriptionLanguage}
          onChange={(event) =>
            setTranscriptionLanguage(event.target.value as 'fa' | 'en')
          }
          className="rounded border border-border-strong bg-surface px-3 py-2 text-sm"
        >
          <option value="fa">{language === 'fa' ? 'فارسی' : 'Persian'}</option>
          <option value="en">English</option>
        </select>
        <label htmlFor="speech-text" className="block text-sm font-semibold">
          {language === 'fa'
            ? 'متن گفتار یا متن دلخواه شما'
            : 'Transcript or your own text'}
        </label>
        <textarea
          id="speech-text"
          dir="auto"
          value={text}
          onChange={(event) => setText(event.target.value)}
          rows={4}
          maxLength={24000}
          className="w-full rounded border border-border-strong bg-background p-3 text-sm"
          placeholder={
            language === 'fa' ? 'متن را اینجا بنویسید…' : 'Type something to hear it…'
          }
        />
        {transcript && (
          <p className="text-xs text-fg-muted">
            {language === 'fa' ? 'متن تشخیص داده شده:' : 'Recognized speech:'}{' '}
            {transcript}
          </p>
        )}
        <fieldset className="space-y-3">
          <legend className="text-sm font-semibold">
            {language === 'fa' ? 'صداها — همهٔ گزینه‌ها' : 'Voices — all options'}
          </legend>
          <p className="text-xs text-fg-muted">
            {language === 'fa' ? 'صدای مورد نظر خود را انتخاب کنید.' : 'Choose a voice.'}
          </p>
          {(['fa', 'en'] as const).map((locale) => (
            <div key={locale} className="space-y-2">
              <p className="text-xs font-semibold text-fg-muted">
                {locale === 'fa' ? (language === 'fa' ? 'فارسی' : 'Persian') : 'English'}
              </p>
              <div className="grid gap-2 sm:grid-cols-2">
                {voices
                  .filter((voice) => voice.locale === locale)
                  .map((voice) => (
                    <button
                      key={voice.id}
                      type="button"
                      data-testid={`voice-option-${voice.id}`}
                      aria-pressed={selectedVoice === voice.id}
                      onClick={() => setSelectedVoice(voice.id)}
                      className={`rounded-lg border px-3 py-2 text-start text-sm transition-colors ${
                        selectedVoice === voice.id
                          ? 'border-accent bg-accent/15 text-fg'
                          : 'border-border-strong bg-background text-fg-muted hover:bg-surface-hover'
                      }`}
                    >
                      <span className="block font-semibold text-fg">{voice.id}</span>
                      <span className="block text-xs">
                        {voice.gender === 'female'
                          ? language === 'fa'
                            ? 'زن'
                            : 'Woman'
                          : language === 'fa'
                            ? 'مرد'
                            : 'Man'}{' '}
                        #{voice.rank} · {voice.tone} ·{' '}
                        {voice.style === 'intimate'
                          ? language === 'fa'
                            ? 'بسیار صمیمی'
                            : 'Very intimate'
                          : language === 'fa'
                            ? 'بسیار رسمی'
                            : 'Very formal'}
                      </span>
                    </button>
                  ))}
              </div>
            </div>
          ))}
        </fieldset>
        <button
          type="button"
          disabled={!text.trim() || busy !== null}
          onClick={() => void synthesize()}
          className="rounded-lg bg-accent px-4 py-2 text-sm font-semibold text-accent-contrast disabled:opacity-50"
        >
          {busy === 'synthesize'
            ? language === 'fa'
              ? 'در حال ساخت صدا…'
              : 'Generating voice…'
            : language === 'fa'
              ? '🔊 خواندن متن'
              : '🔊 Read text aloud'}
        </button>
        {busy === 'transcribe' && (
          <p role="status" className="text-sm text-fg-muted">
            {language === 'fa' ? 'در حال تبدیل گفتار به متن…' : 'Transcribing speech…'}
          </p>
        )}
        {busy === 'transcribe' && (
          <div
            role="alert"
            style={{
              position: 'fixed',
              bottom: '1.5rem',
              left: '50%',
              transform: 'translateX(-50%)',
              zIndex: 9999,
              display: 'flex',
              alignItems: 'center',
              gap: '0.75rem',
              padding: '0.75rem 1.5rem',
              borderRadius: '0.75rem',
              border: '1px solid var(--accent)',
              background: 'var(--surface)',
              boxShadow: '0 8px 32px rgba(0,0,0,0.4)',
              animation: 'toast-in 0.3s ease-out',
            }}
          >
            <span className="relative flex h-3.5 w-3.5">
              <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-accent opacity-75" />
              <span className="relative inline-flex h-3.5 w-3.5 rounded-full bg-accent" />
            </span>
            <span style={{ fontSize: '0.875rem', fontWeight: 600, color: 'var(--fg)' }}>
              {language === 'fa'
                ? 'در حال تبدیل گفتار به متن...'
                : 'Transcribing your speech...'}
            </span>
          </div>
        )}
        <audio
          ref={playbackRef}
          controls
          className="w-full"
          aria-label={language === 'fa' ? 'صدای تولید شده' : 'Generated speech'}
        />
      </div>
    </div>
  );
}
