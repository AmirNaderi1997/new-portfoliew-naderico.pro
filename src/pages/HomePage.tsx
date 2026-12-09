import { Link } from 'react-router-dom';
import {
  ArrowUpRight,
  Download,
  FlaskConical,
  Languages,
  Mail,
  MessageSquareText,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';

import { featuredProjects, projectBySlug } from '../content/projects';
import { profile, pitch } from '../content/profile';
import { bentoHeading, heroCopy, highlights, stackLine } from '../content/highlights';
import { ProjectArtwork } from '../components/ProjectArtwork';
import { ProjectGrid } from '../components/ProjectGrid';
import { MotionStudy } from '../components/MotionStudy';
import { HeroConsole } from '../components/HeroConsole';
import { LocalTime } from '../components/LocalTime';
import { CopyEmail } from '../components/CopyEmail';
import { Section } from '../components/Section';
import { SkillGroups } from '../components/SkillGroups';
import { ROUTES } from '../routes';
import { seo, ui } from '../i18n/ui';
import { useLanguage } from '../i18n/useLanguage';
import { useSeo } from '../seo/useSeo';

/** Films from the motion pipeline, shown under the bento grid. Backdrops match each film. */
const motionGallery = [
  {
    id: 'route-dawn',
    label: ui.motionDawn,
    duration: ui.motionEightSeconds,
    backdrop: '#fbe9dc',
  },
  {
    id: 'route-night',
    label: ui.motionNight,
    duration: ui.motionEightSeconds,
    backdrop: '#0f1631',
  },
  {
    id: 'think-design-ship',
    label: ui.motionType,
    duration: ui.motionEightSeconds,
    backdrop: '#f3ede2',
  },
] as const;

const GithubMark = () => (
  <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
    <path d="M12 .5a11.5 11.5 0 0 0-3.64 22.41c.58.1.79-.25.79-.56v-2c-3.2.7-3.88-1.37-3.88-1.37-.53-1.33-1.28-1.69-1.28-1.69-1.05-.72.08-.7.08-.7 1.16.08 1.77 1.19 1.77 1.19 1.03 1.77 2.7 1.26 3.36.96.1-.75.4-1.26.73-1.55-2.55-.29-5.24-1.28-5.24-5.69 0-1.26.45-2.29 1.19-3.1-.12-.29-.52-1.46.11-3.05 0 0 .97-.31 3.17 1.18a11 11 0 0 1 5.77 0c2.2-1.49 3.17-1.18 3.17-1.18.63 1.59.23 2.76.11 3.05.74.81 1.19 1.84 1.19 3.1 0 4.42-2.69 5.39-5.26 5.68.41.36.78 1.06.78 2.14v3.17c0 .31.21.67.8.56A11.5 11.5 0 0 0 12 .5Z" />
  </svg>
);

/** Splits a headline so its last two words can carry the gradient. */
const splitHeadline = (headline: string) => {
  const words = headline.split(' ');
  const tail = words.splice(Math.max(words.length - 2, 1));
  return [words.join(' '), tail.join(' ')] as const;
};

export const HomePage = () => {
  const { t } = useLanguage();
  const lead = projectBySlug(highlights.aiRender.id);
  const email = profile.contacts.find((contact) => contact.kind === 'email');
  const github = profile.contacts.find((contact) => contact.kind === 'github');
  const [headStart, headEnd] = splitHeadline(t(heroCopy.headline));
  useSeo({ title: t(seo.homeTitle), description: t(seo.homeDescription), path: '' });

  return (
    <div className="home">
      {/* ── Hero ─────────────────────────────────────────────────────────── */}
      <section className="hero" aria-labelledby="hero-title">
        <div className="hero-copy">
          <p className="status-pill">
            <span className="status-pill__dot" aria-hidden="true" />
            <span>{t(profile.availability)}</span>
            <span className="status-pill__sep" aria-hidden="true">
              ·
            </span>
            <span>{t(profile.location)}</span>
          </p>
          <p className="hero-eyebrow">{t(profile.title)}</p>
          <h1 id="hero-title" className="hero-title">
            {headStart} <span className="text-gradient">{headEnd}</span>
          </h1>
          <p className="hero-lede">{t(pitch)}</p>
          <div className="hero-actions">
            <Link to={ROUTES.projects} className="button button-primary">
              {t(ui.heroViewProjects)}
              <ArrowUpRight size={16} aria-hidden="true" />
            </Link>
            <Link to={ROUTES.resume} className="button button-ghost">
              {t(ui.heroViewResume)}
            </Link>
            <Link
              to={ROUTES.playgroundProject('ai-chatbot')}
              className="button button-ghost"
            >
              <MessageSquareText size={16} aria-hidden="true" />
              {t(ui.askAi)}
            </Link>
          </div>
        </div>
        <HeroConsole />
      </section>

      {/* ── Stack marquee ────────────────────────────────────────────────── */}
      <div className="marquee" role="group" aria-label={t(ui.heroArchitectureLabel)}>
        <div className="marquee__track">
          {[0, 1].map((copy) => (
            <ul key={copy} className="marquee__list" aria-hidden={copy === 1}>
              {stackLine.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          ))}
        </div>
      </div>

      {/* ── Bento ────────────────────────────────────────────────────────── */}
      <section className="bento" aria-label={t(bentoHeading)}>
        {lead && (
          <article className="tile tile--lead" data-spotlight data-reveal>
            <div className="tile--lead__art">
              <ProjectArtwork slug={lead.slug} />
            </div>
            <div className="tile--lead__copy">
              <p className="tile-eyebrow">{t(highlights.aiRender.eyebrow)}</p>
              <h2 className="tile-title">
                <Link to={ROUTES.project(lead.slug)} className="stretched-link">
                  {t(lead.name)}
                </Link>
              </h2>
              <p className="tile-sub">{t(highlights.aiRender.title)}</p>
              <p className="tile-body">{t(lead.summary)}</p>
              <dl className="metrics">
                {highlights.aiRender.metrics.map((metric) => (
                  <div key={metric.value}>
                    <dt>{t(metric.label)}</dt>
                    <dd>{metric.value}</dd>
                  </div>
                ))}
              </dl>
              <p className="tile-cta" aria-hidden="true">
                {t(ui.readCaseStudy)} <ArrowUpRight size={16} />
              </p>
            </div>
          </article>
        )}

        <Link
          to={ROUTES.playgroundProject('ai-chatbot')}
          className="tile tile--ask"
          data-spotlight
          data-reveal
        >
          <span className="tile-icon" aria-hidden="true">
            <Sparkles size={20} />
          </span>
          <span className="tile-eyebrow">{t(ui.tryChat)}</span>
          <span className="tile-title">{t(ui.bentoAskTitle)}</span>
          <span className="tile-cta">
            {t(ui.askAi)} <ArrowUpRight size={16} aria-hidden="true" />
          </span>
        </Link>

        <div className="tile tile--time" data-spotlight data-reveal>
          <LocalTime />
        </div>

        <article className="tile tile--lab" data-spotlight data-reveal>
          <span className="tile-icon" aria-hidden="true">
            <FlaskConical size={20} />
          </span>
          <p className="tile-eyebrow">{t(highlights.playground.eyebrow)}</p>
          <h2 className="tile-title">{t(highlights.playground.title)}</h2>
          <p className="tile-body">{t(highlights.playground.body)}</p>
          <div className="tile-chips">
            <Link to={ROUTES.playgroundProject('ai-chatbot')}>
              <MessageSquareText size={15} aria-hidden="true" />
              {t(ui.tryChat)}
            </Link>
            <Link to={ROUTES.playgroundProject('media-downloader')}>
              <Download size={15} aria-hidden="true" />
              {t(ui.tryDownloader)}
            </Link>
            <Link to={ROUTES.playground}>
              {t(heroCopy.explore)}
              <ArrowUpRight size={15} aria-hidden="true" />
            </Link>
          </div>
        </article>

        <section
          className="tile tile--motion motion-showcase"
          aria-labelledby="motion-study-heading"
          data-reveal
        >
          <div className="tile--motion__copy">
            <p className="tile-eyebrow">{t(ui.bentoMotionEyebrow)}</p>
            <h2 id="motion-study-heading" className="tile-title">
              {t(ui.motionData)}
            </h2>
            <p className="tile-body">{t(ui.motionNote)}</p>
            <Link
              to={`${ROUTES.playgroundProject('generative-art')}?mode=motion`}
              className="text-link"
            >
              {t(ui.motionCreate)}
            </Link>
          </div>
          <MotionStudy />
        </section>
      </section>

      {/* ── Motion gallery ───────────────────────────────────────────────── */}
      <Section
        id="motion-gallery"
        title={t(ui.motionGalleryHeading)}
        description={t(ui.motionGalleryNote)}
        action={
          <Link
            to={`${ROUTES.playgroundProject('generative-art')}?mode=motion`}
            className="text-link"
          >
            {t(ui.motionCreate)}
            <ArrowUpRight size={16} aria-hidden="true" />
          </Link>
        }
      >
        <div className="motion-gallery">
          {motionGallery.map((study) => (
            <MotionStudy key={study.id} titled {...study} />
          ))}
        </div>
      </Section>

      {/* ── Featured work ────────────────────────────────────────────────── */}
      <Section
        id="featured"
        title={t(ui.featuredHeading)}
        description={t(ui.featuredNote)}
        action={
          <Link to={ROUTES.projects} className="text-link">
            {t(ui.allProjectsLink)}
            <ArrowUpRight size={16} aria-hidden="true" />
          </Link>
        }
      >
        <ProjectGrid
          projects={featuredProjects.filter(
            (project) => project.slug !== highlights.aiRender.id,
          )}
        />
      </Section>

      {/* ── Practice ─────────────────────────────────────────────────────── */}
      <div className="practice">
        {[highlights.persian, highlights.quality].map((item, index) => (
          <section key={item.id} className="practice-card" data-spotlight data-reveal>
            <span className="tile-icon" aria-hidden="true">
              {index ? <ShieldCheck size={20} /> : <Languages size={20} />}
            </span>
            <p className="tile-eyebrow">{t(item.eyebrow)}</p>
            <h2>{t(item.title)}</h2>
            <p>{t(item.body)}</p>
          </section>
        ))}
      </div>

      {/* ── Skills ───────────────────────────────────────────────────────── */}
      <Section
        id="skills"
        title={t(ui.skillsOverviewHeading)}
        action={
          <Link to={ROUTES.skills} className="text-link">
            {t(ui.allSkillsLink)}
            <ArrowUpRight size={16} aria-hidden="true" />
          </Link>
        }
      >
        <SkillGroups compact />
      </Section>

      {/* ── Contact ──────────────────────────────────────────────────────── */}
      <section
        id="contact"
        className="contact-cta"
        aria-labelledby="contact-heading"
        data-reveal
      >
        <p className="tile-eyebrow">{t(ui.contactHeading)}</p>
        <h2 id="contact-heading" className="contact-cta__title">
          {t(ui.contactTitle)}
        </h2>
        <p className="contact-cta__note">{t(ui.contactNote)}</p>
        <div className="contact-cta__actions">
          {email && (
            <>
              <a href={email.href} className="button button-primary">
                <Mail size={16} aria-hidden="true" />
                {t(ui.emailMe)}
              </a>
              <CopyEmail address={email.label} />
            </>
          )}
          {github && (
            <a
              href={github.href}
              target="_blank"
              rel="noreferrer noopener"
              className="button button-ghost"
            >
              <GithubMark />
              {t(ui.heroGithub)}
            </a>
          )}
        </div>
        {email && (
          <p className="contact-cta__address" dir="ltr">
            {email.label}
          </p>
        )}
      </section>
    </div>
  );
};
