import { useState } from 'react';
import { Check, Copy } from 'lucide-react';

import { ui } from '../i18n/ui';
import { useLanguage } from '../i18n/useLanguage';

/** Copies an address and says so for two seconds, politely announced to screen readers. */
export const CopyEmail = ({ address }: { address: string }) => {
  const { t } = useLanguage();
  const [copied, setCopied] = useState(false);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(address);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      window.location.href = `mailto:${address}`;
    }
  };

  return (
    <button type="button" className="button button-ghost" onClick={copy}>
      {copied ? (
        <Check size={16} aria-hidden="true" />
      ) : (
        <Copy size={16} aria-hidden="true" />
      )}
      <span aria-live="polite">{copied ? t(ui.copied) : t(ui.copyEmail)}</span>
    </button>
  );
};
