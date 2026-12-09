import { useEffect, useState } from 'react';
import { Moon, Sun } from 'lucide-react';

import { ui } from '../i18n/ui';
import { useLanguage } from '../i18n/useLanguage';

const ZONE = 'Asia/Tehran';

const hourIn = (date: Date) =>
  Number(
    new Intl.DateTimeFormat('en-GB', { hour: 'numeric', hour12: false, timeZone: ZONE })
      .format(date)
      .replace(/\D/g, ''),
  );

/** The clock where the work happens, so a visitor can tell when a reply is likely. */
export const LocalTime = () => {
  const { t, language } = useLanguage();
  const [now, setNow] = useState(() => new Date());

  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 30_000);
    return () => window.clearInterval(timer);
  }, []);

  const hour = hourIn(now);
  const day = hour >= 7 && hour < 19;
  const time = new Intl.DateTimeFormat(language === 'fa' ? 'fa-IR' : 'en-GB', {
    hour: '2-digit',
    minute: '2-digit',
    timeZone: ZONE,
  }).format(now);

  return (
    <div className="local-time">
      <span className="local-time__icon" aria-hidden="true">
        {day ? <Sun size={18} /> : <Moon size={18} />}
      </span>
      <p className="local-time__label">{t(ui.localTime)}</p>
      <p className="local-time__clock">
        <time dateTime={now.toISOString()}>{time}</time>
        <span>UTC+3:30</span>
      </p>
    </div>
  );
};
