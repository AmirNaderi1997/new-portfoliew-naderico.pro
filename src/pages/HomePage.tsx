import { Link } from 'react-router-dom';
import { ArrowUpRight, GitBranch, Mail, MessageSquareText, Sparkles } from 'lucide-react';

import { featuredProjects } from '../content/projects';
import { profile, pitch } from '../content/profile';
import { bentoHeading, bentoNote, heroCopy, stackLine } from '../content/highlights';
import { ProjectGrid } from '../components/ProjectGrid';
import { Section } from '../components/Section';
import { SkillGroups } from '../components/SkillGroups';
import { ROUTES } from '../routes';
import { seo, ui } from '../i18n/ui';
import { useLanguage } from '../i18n/useLanguage';
import { useSeo } from '../seo/useSeo';
import { Bento } from '../system/Bento';
import { HeroVisual } from '../system/HeroVisual';
import { Reveal } from '../system/Reveal';
import { WordReveal } from '../system/WordReveal';

export const HomePage = () => {
  const { t } = useLanguage();
  useSeo({
    title: t(seo.homeTitle),
    description: t(seo.homeDescription),
    path: '',
  });

  return (
    <>
      <section className="hero" aria-labelledby="hero-title">
        <div className="hero__copy">
          <p className="telemetry hero__status">
            <span className="pulse" aria-hidden="true" />
            {t(heroCopy.status)} · {t(profile.availability)} · {t(profile.location)}
          </p>
          <p className="hero__intro">
            {t(profile.name)} <span aria-hidden="true">/</span> {t(profile.title)}
          </p>
          <div id="hero-title">
            <WordReveal text={t(heroCopy.headline)} className="hero__title" />
          </div>
          <p className="hero__pitch">{t(pitch)}</p>
          <div className="hero__actions">
            <Link to={ROUTES.projects} className="btn btn--primary magnetic">
              {t(ui.heroViewProjects)}
              <ArrowUpRight aria-hidden="true" size={18} className="flip-rtl" />
            </Link>
            <Link to={ROUTES.playground} className="btn btn--ghost">
              {t(heroCopy.explore)}
              <Sparkles aria-hidden="true" size={16} />
            </Link>
          </div>
        </div>
        <div className="hero__visual">
          <HeroVisual />
          <p className="telemetry hero__caption" aria-hidden="true">
            {t(heroCopy.coreCaption)}
          </p>
        </div>
      </section>

      <div className="stack-ticker" role="group" aria-label={t(ui.heroArchitectureLabel)}>
        <ul className="stack-ticker__track">
          {stackLine.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
        <ul className="stack-ticker__track" aria-hidden="true">
          {stackLine.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </div>

      <Section id="ship" title={t(bentoHeading)} description={t(bentoNote)}>
        <Bento />
      </Section>

      <Section
        id="featured"
        title={t(ui.featuredHeading)}
        description={t(ui.featuredNote)}
        action={
          <Link to={ROUTES.projects} className="text-link">
            {t(ui.allProjectsLink)}
            <ArrowUpRight aria-hidden="true" size={16} className="flip-rtl" />
          </Link>
        }
      >
        <ProjectGrid projects={featuredProjects} />
      </Section>

      <Section
        id="skills"
        title={t(ui.skillsOverviewHeading)}
        action={
          <Link to={ROUTES.skills} className="text-link">
            {t(ui.allSkillsLink)}
            <ArrowUpRight aria-hidden="true" size={16} className="flip-rtl" />
          </Link>
        }
      >
        <SkillGroups compact />
      </Section>

      <Section id="contact" title={t(ui.contactHeading)} description={t(ui.contactNote)}>
        <Reveal className="contact-panel glass">
          <ul className="contact-links">
            {profile.contacts.map((contact) => {
              const Icon = contact.kind === 'github' ? GitBranch : Mail;
              return (
                <li key={contact.kind}>
                  <a
                    href={contact.href}
                    dir="ltr"
                    className="contact-link"
                    {...(contact.href.startsWith('http')
                      ? { target: '_blank', rel: 'noreferrer noopener' }
                      : {})}
                  >
                    <Icon aria-hidden="true" size={18} />
                    {contact.label}
                  </a>
                </li>
              );
            })}
          </ul>
        </Reveal>
      </Section>

      <Link
        to={ROUTES.playgroundProject('ai-chatbot')}
        className="ask-ai"
        aria-label={t({ en: 'Ask AI', fa: 'از هوش مصنوعی بپرسید' })}
      >
        <MessageSquareText aria-hidden="true" size={18} />
        <span>{t({ en: 'Ask AI', fa: 'از هوش مصنوعی بپرسید' })}</span>
      </Link>
    </>
  );
};
