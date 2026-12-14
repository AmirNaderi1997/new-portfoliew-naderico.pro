import { useEffect, useRef, useState } from 'react';
import { Check, Copy } from 'lucide-react';
import { ui } from '../i18n/ui';
import { useLanguage } from '../i18n/useLanguage';

const phone = '09134266895';

export const PhoneContact = () => {
  const { t } = useLanguage();
  const [status, setStatus] = useState<'idle' | 'copied' | 'manual'>('idle');
  const timer = useRef<number | undefined>(undefined);
  useEffect(() => () => window.clearTimeout(timer.current), []);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(phone);
      setStatus('copied');
    } catch {
      setStatus('manual');
    }
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setStatus('idle'), 2500);
  };
  const Icon = status === 'copied' ? Check : Copy;
  return (
    <>
      <a href={`tel:+98${phone.slice(1)}`} dir="ltr">
        {phone}
      </a>
      <button type="button" className="button button-secondary" onClick={copy}>
        <Icon size={16} aria-hidden="true" />
        <span aria-live="polite">
          {t(
            status === 'copied'
              ? ui.phoneCopied
              : status === 'manual'
                ? ui.selectPhone
                : ui.copyPhone,
          )}
        </span>
      </button>
    </>
  );
};
