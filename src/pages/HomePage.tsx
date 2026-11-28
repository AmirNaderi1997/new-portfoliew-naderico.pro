import { SystemSculpture } from '../components/SystemSculpture';
import { Link } from 'react-router-dom';

import { featuredProjects } from '../content/projects';
import { profile, pitch } from '../content/profile';
import { ProjectGrid } from '../components/ProjectGrid';
import { Section } from '../components/Section';
import { SkillGroups } from '../components/SkillGroups';
import { ROUTES } from '../routes';
import { seo, ui } from '../i18n/ui';
import { useLanguage } from '../i18n/useLanguage';
import { useSeo } from '../seo/useSeo';

export const HomePage = () => {
  const { t } = useLanguage();
  useSeo({
    title: t(seo.homeTitle),
    description: t(seo.homeDescription),
    path: '',
  });

  return (
    <>
      <section className="studio-hero">
        <div className="studio-hero__copy">
          <p className="studio-intro">
            {t(profile.name)} <span> / </span> {t(profile.title)}
          </p>
          <h1>
            {t({
              en: 'Ideas, engineered into real products.',
              fa: 'از یک ایده، تا محصولی واقعی.',
            })}
          </h1>
          <p className="studio-pitch">{t(pitch)}</p>
          <div className="studio-actions">
            <Link to={ROUTES.projects} className="studio-button studio-button--primary">
              {t(ui.heroViewProjects)}
              <span aria-hidden="true">↗</span>
            </Link>
            <Link
              to={ROUTES.playground}
              className="studio-button studio-button--secondary"
            >
              {t({ en: 'Explore the playground', fa: 'کشف آزمایشگاه' })}
              <span aria-hidden="true">✦</span>
            </Link>
          </div>
          <div className="studio-availability">
            <span aria-hidden="true" />
            {t(profile.availability)}
            <span className="studio-location">{t(profile.location)}</span>
          </div>
        </div>
        <div className="studio-hero__visual">
          <div className="studio-visual-caption">
            {t({
              en: 'Thoughtful systems. Tangible outcomes.',
              fa: 'سیستم‌های سنجیده. نتیجه‌های واقعی.',
            })}
          </div>
          <SystemSculpture />
          <div className="studio-chip studio-chip--api">
            <span>⌘</span>
            <div>
              <small>{t(ui.heroLayerApi)}</small>
              <strong>FastAPI</strong>
            </div>
          </div>
          <div className="studio-chip studio-chip--ai">
            <span>✦</span>
            <div>
              <small>{t({ en: 'Intelligence, connected', fa: 'هوش یکپارچه' })}</small>
              <strong>AI / LLM</strong>
            </div>
          </div>
          <div className="studio-chip studio-chip--data">
            <span>▤</span>
            <div>
              <small>{t(ui.heroLayerData)}</small>
              <strong>PostgreSQL</strong>
            </div>
          </div>
          <span className="studio-orbit studio-orbit--one" />
          <span className="studio-orbit studio-orbit--two" />
          <p className="studio-visual-foot">
            {t({
              en: 'Designed to connect. Built to work.',
              fa: 'طراحی برای اتصال. ساختن برای عمل.',
            })}
          </p>
        </div>
      </section>
      <div className="studio-stack" role="group" aria-label={t(ui.heroArchitectureLabel)}>
        <p>
          {t({
            en: 'From the first API to the final experience.',
            fa: 'از اولین API تا تجربهٔ نهایی.',
          })}
        </p>
        <div>
          <span>Python</span>
          <span>FastAPI</span>
          <span>React</span>
          <span>PostgreSQL</span>
          <span>Docker</span>
        </div>
      </div>
      <section className="studio-lab">
        <div>
          <span className="studio-lab-icon" aria-hidden="true">
            ✦
          </span>
          <h2>{t({ en: 'Less talking. More trying.', fa: 'کمتر حرف. بیشتر تجربه.' })}</h2>
          <p>
            {t({
              en: 'Chat, create, download. Explore the tools I build, right here.',
              fa: 'گفت‌وگو، ساختن، دانلود. ابزارهایی که می‌سازم را همین‌جا امتحان کنید.',
            })}
          </p>
        </div>
        <Link to={ROUTES.playground} className="studio-button studio-button--secondary">
          {t(ui.navPlayground)}
          <span aria-hidden="true">↗</span>
        </Link>
      </section>
      <Section
        id="featured"
        title={t(ui.featuredHeading)}
        description={t(ui.featuredNote)}
        action={
          <Link
            to={ROUTES.projects}
            className="text-sm font-medium text-accent hover:text-accent-hover"
          >
            {t(ui.allProjectsLink)} →
          </Link>
        }
      >
        <ProjectGrid projects={featuredProjects} />
      </Section>

      <Section
        id="skills"
        title={t(ui.skillsOverviewHeading)}
        action={
          <Link
            to={ROUTES.skills}
            className="text-sm font-medium text-accent hover:text-accent-hover"
          >
            {t(ui.allSkillsLink)} →
          </Link>
        }
      >
        <SkillGroups compact />
      </Section>

      <Section id="contact" title={t(ui.contactHeading)} description={t(ui.contactNote)}>
        <ul className="contact-links flex flex-wrap gap-3 text-sm">
          {profile.contacts.map((contact) => (
            <li key={contact.kind}>
              <a
                href={contact.href}
                dir="ltr"
                className="font-medium text-accent underline decoration-dotted underline-offset-4 hover:text-accent-hover"
                {...(contact.href.startsWith('http')
                  ? { target: '_blank', rel: 'noreferrer noopener' }
                  : {})}
              >
                {contact.label}
              </a>
            </li>
          ))}
        </ul>
      </Section>
      <Link
        to={ROUTES.playgroundProject('ai-chatbot')}
        className="fixed bottom-5 end-5 z-30 rounded-full bg-accent px-4 py-3 text-sm font-semibold text-accent-contrast shadow-lg"
        aria-label={t({ en: 'Ask AI', fa: 'از هوش مصنوعی بپرسید' })}
      >
        {t({ en: '✦ Ask AI', fa: '✦ از هوش مصنوعی بپرسید' })}
      </Link>
    </>
  );
};
