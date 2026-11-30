import { Link } from 'react-router-dom';
import { FlaskConical, Mail, MessageSquareText } from 'lucide-react';

import { featuredProjects } from '../content/projects';
import { profile, pitch } from '../content/profile';
import { heroCopy, highlights, stackLine } from '../content/highlights';
import { ProjectGrid } from '../components/ProjectGrid';
import { SystemSculpture } from '../components/SystemSculpture';
import { GeometricObject } from '../components/GeometricObject';
import { Section } from '../components/Section';
import { SkillGroups } from '../components/SkillGroups';
import { ROUTES } from '../routes';
import { seo, ui } from '../i18n/ui';
import { useLanguage } from '../i18n/useLanguage';
import { useSeo } from '../seo/useSeo';

export const HomePage = () => {
  const { t } = useLanguage();
  useSeo({ title: t(seo.homeTitle), description: t(seo.homeDescription), path: '' });

  return (
    <>
      <section className="hero-mosaic" aria-labelledby="hero-title">
        <div className="mosaic-intro">
          <div className="intro-topline">
            <p>{t(profile.title)}</p>
            <GeometricObject shape="spark" />
          </div>
          <h1 id="hero-title">{t(heroCopy.headline)}</h1>
          <p className="mosaic-summary">{t(pitch)}</p>
          <div className="hero-actions">
            <Link to={ROUTES.projects} className="button button-primary">
              {t(ui.heroViewProjects)}
            </Link>
            <Link to={ROUTES.resume} className="button button-secondary">
              {t(ui.heroViewResume)}
            </Link>
          </div>
          <Link to={ROUTES.playgroundProject('ai-chatbot')} className="mosaic-chat">
            <MessageSquareText size={24} aria-hidden="true" />
            <span>{t(ui.askAi)}</span>
            <GeometricObject shape="orbit" />
          </Link>
          <SystemSculpture />
          <div className="intro-location">
            <span className="availability">{t(profile.availability)}</span>
            <span>{t(profile.location)}</span>
          </div>
        </div>
        <Link to={ROUTES.playground} className="mosaic-playground">
          <GeometricObject shape="flower" />
          <div>
            <span>{t(ui.navPlayground)}</span>
            <p>{t(highlights.playground.title)}</p>
          </div>
          <FlaskConical size={22} aria-hidden="true" />
        </Link>
      </section>

      <div
        className="technology-line"
        role="group"
        aria-label={t(ui.heroArchitectureLabel)}
      >
        {stackLine.map((item) => (
          <span key={item}>{item}</span>
        ))}
      </div>

      <Section
        id="featured"
        title={t(ui.featuredHeading)}
        description={t(ui.featuredNote)}
        action={
          <Link to={ROUTES.projects} className="text-link">
            {t(ui.allProjectsLink)}
          </Link>
        }
      >
        <ProjectGrid projects={featuredProjects} />
      </Section>

      <div className="practice-notes">
        {[highlights.persian, highlights.quality].map((item, index) => (
          <section key={item.id}>
            <GeometricObject shape={index ? 'tiles' : 'orbit'} />
            <div>
              <h2>{t(item.title)}</h2>
              <p>{t(item.body)}</p>
            </div>
          </section>
        ))}
      </div>

      <section className="lab-invitation">
        <GeometricObject shape="flower" />
        <div>
          <h2>{t(highlights.playground.title)}</h2>
          <p>{t(highlights.playground.body)}</p>
        </div>
        <Link to={ROUTES.playground} className="button button-primary">
          {t(heroCopy.explore)}
        </Link>
      </section>

      <Section
        id="skills"
        title={t(ui.skillsOverviewHeading)}
        action={
          <Link to={ROUTES.skills} className="text-link">
            {t(ui.allSkillsLink)}
          </Link>
        }
      >
        <SkillGroups compact />
      </Section>

      <Section id="contact" title={t(ui.contactHeading)} description={t(ui.contactNote)}>
        <div className="contact-mosaic">
          <GeometricObject shape="spark" />
          <ul className="contact-links">
            {profile.contacts.map((contact) => (
              <li key={contact.kind}>
                <a
                  href={contact.href}
                  dir="ltr"
                  {...(contact.href.startsWith('http')
                    ? { target: '_blank', rel: 'noreferrer noopener' }
                    : {})}
                >
                  {contact.kind === 'email' && <Mail size={18} aria-hidden="true" />}
                  {contact.label}
                </a>
              </li>
            ))}
          </ul>
        </div>
      </Section>
    </>
  );
};
