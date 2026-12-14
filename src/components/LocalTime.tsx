import { useEffect, useState } from 'react';

import { ui } from '../i18n/ui';
import { useLanguage } from '../i18n/useLanguage';

const ZONE = 'Asia/Tehran';

export const LocalTime = () => {
  const { t, language } = useLanguage();
  const [now, setNow] = useState(() => new Date());

  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 30_000);
    return () => window.clearInterval(timer);
  }, []);

  const time = new Intl.DateTimeFormat(language === 'fa' ? 'fa-IR' : 'en-GB', {
    hour: '2-digit',
    minute: '2-digit',
    timeZone: ZONE,
  }).format(now);

  return (
    <time
      dir="ltr"
      dateTime={now.toISOString()}
      aria-label={t(ui.localTime) + ' ' + time}
    >
      {time}
    </time>
  );
};
