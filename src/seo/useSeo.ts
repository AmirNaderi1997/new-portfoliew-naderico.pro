import { useEffect } from 'react';

import { absoluteUrl } from './site';
import { SITE_NAME } from './site';

type Seo = {
  /** Page title without the site suffix; omitted on the home page, which is the name. */
  title: string;
  description: string;
  /** Router path, e.g. "projects/ai-render". Used for canonical and og:url. */
  path: string;
};

const setMeta = (selector: string, attribute: string, value: string): void => {
  let element = document.head.querySelector<HTMLMetaElement>(selector);
  if (!element) {
    element = document.createElement('meta');
    const [, name] = selector.match(/\[(?:name|property)="(.+?)"\]/) ?? [];
    if (!name) return;
    element.setAttribute(selector.includes('property=') ? 'property' : 'name', name);
    document.head.append(element);
  }
  element.setAttribute(attribute, value);
};

const setLink = (rel: string, href: string): void => {
  let element = document.head.querySelector<HTMLLinkElement>(`link[rel="${rel}"]`);
  if (!element) {
    element = document.createElement('link');
    element.rel = rel;
    document.head.append(element);
  }
  element.href = href;
};

/**
 * Per-page title, description, canonical and Open Graph tags.
 *
 * Written directly to the document rather than through a helmet library: the site is a
 * static SPA with a handful of routes, so a 20-line effect beats a dependency. The tags
 * in index.html are the defaults a crawler sees before hydration; these update them for
 * whichever route is open, and for the active language.
 */
export const useSeo = ({ title, description, path }: Seo): void => {
  useEffect(() => {
    const fullTitle = title ? `${title} — ${SITE_NAME}` : SITE_NAME;
    const url = absoluteUrl(path);
    const language = document.documentElement.lang || 'en';

    document.title = fullTitle;
    setMeta('meta[name="description"]', 'content', description);
    setMeta('meta[property="og:title"]', 'content', fullTitle);
    setMeta('meta[property="og:description"]', 'content', description);
    setMeta('meta[property="og:url"]', 'content', url);
    setMeta('meta[property="og:type"]', 'content', 'website');
    setMeta('meta[property="og:site_name"]', 'content', SITE_NAME);
    setMeta(
      'meta[property="og:locale"]',
      'content',
      language === 'fa' ? 'fa_IR' : 'en_US',
    );
    setMeta('meta[name="twitter:card"]', 'content', 'summary_large_image');
    setMeta('meta[name="twitter:title"]', 'content', fullTitle);
    setMeta('meta[name="twitter:description"]', 'content', description);
    setLink('canonical', url);
  }, [title, description, path]);
};
