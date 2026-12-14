import { Link } from 'react-router-dom';
import { Mail, MessageSquareText, Download } from 'lucide-react';

import { featuredProjects, projectBySlug } from '../content/projects';
import { profile, pitch } from '../content/profile';
import { heroCopy, highlights, stackLine } from '../content/highlights';
import { ProjectArtwork } from '../components/ProjectArtwork';
import { ProjectGrid } from '../components/ProjectGrid';
import { SystemSculpture } from '../components/SystemSculpture';
import { MotionStudy } from '../components/MotionStudy';
import { GeometricObject } from '../components/GeometricObject';
import { PhoneContact } from '../components/PhoneContact';
import { Section } from '../components/Section';
import { SkillGroups } from '../components/SkillGroups';
import { ROUTES } from '../routes';
import { seo, ui } from '../i18n/ui';
import { useLanguage } from '../i18n/useLanguage';
import { useSeo } from '../seo/useSeo';

export const HomePage = () => {
  const { t } = useLanguage();
  const lead = projectBySlug(highlights.aiRender.id);
  const email = profile.contacts.find((contact) => contact.kind === 'email');
  useSeo({ title: t(seo.homeTitle), description: t(seo.homeDescription), path: '' });

  return (
    <div className="portfolio-home">
      <section className="hero-mosaic" aria-labelledby="hero-title">
        <div className="mosaic-intro">
          <div className="intro-topline">
            <p>{t(profile.title)}</p>
            <GeometricObject shape="spark" />
          </div>
          <h1 id="hero-title">{t(heroCopy.headline)}</h1>
          <p className="mosaic-summary">{t(pitch)}</p>
          <Link className="hero-proof" to={ROUTES.project(highlights.aiRender.id)}>
            <span>AI Render</span>
            {highlights.aiRender.metrics.slice(1, 2).map((metric) => (
              <span key={metric.value}>
                {t(metric.label)}: {metric.value}
              </span>
            ))}
          </Link>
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
            {email && (
              <a className="hero-contact" href={email.href}>
                {t(ui.talkProject)}
              </a>
            )}
          </div>
        </div>
        {lead && (
          <article className="hero-case">
            <div className="hero-case-art">
              <ProjectArtwork slug={lead.slug} />
            </div>
            <div className="hero-case-copy">
              <p className="case-context">{t(ui.startHere)}</p>
              <h2>
                <Link to={ROUTES.project(lead.slug)}>{t(lead.name)}</Link>
              </h2>
              <p className="case-outcome">{t(highlights.aiRender.title)}</p>
              <p className="case-description">{t(lead.summary)}</p>
              <dl className="case-evidence">
                {highlights.aiRender.metrics.map((metric) => (
                  <div key={metric.value}>
                    <dt>{t(metric.label)}</dt>
                    <dd>{metric.value}</dd>
                  </div>
                ))}
              </dl>
              <p className="case-destination">{t(ui.readCaseStudy)}</p>
            </div>
          </article>
        )}
        <aside
          className="mosaic-playground quick-tools"
          aria-labelledby="quick-tools-title"
        >
          <h2 id="quick-tools-title">{t(ui.tryTools)}</h2>
          <div>
            <Link to={ROUTES.playgroundProject('ai-chatbot')}>
              <MessageSquareText aria-hidden="true" size={19} />
              <span>{t(ui.tryChat)}</span>
            </Link>
            <Link to={ROUTES.playgroundProject('media-downloader')}>
              <Download aria-hidden="true" size={19} />
              <span>{t(ui.tryDownloader)}</span>
            </Link>
          </div>
          <Link className="text-link" to={ROUTES.playground}>
            {t(heroCopy.explore)}
          </Link>
        </aside>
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

      <section className="motion-showcase" aria-labelledby="motion-study-heading">
        <div className="motion-showcase-copy">
          <h2 id="motion-study-heading">{t(ui.motionData)}</h2>
          <p>{t(ui.motionNote)}</p>
          <Link
            to={`${ROUTES.playgroundProject('generative-art')}?mode=motion`}
            className="text-link"
          >
            {t(ui.motionCreate)}
          </Link>
        </div>
        <MotionStudy />
      </section>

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
        <ProjectGrid
          projects={featuredProjects.filter(
            (project) => project.slug !== highlights.aiRender.id,
          )}
        />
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
        <div id="contact" className="contact-mosaic">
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
            <li className="phone-contact">
              <PhoneContact />
            </li>
          </ul>
        </div>
      </Section>
    </div>
  );
};
