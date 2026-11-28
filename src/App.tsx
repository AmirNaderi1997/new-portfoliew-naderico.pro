import { Suspense, lazy } from 'react';
import { Route, Routes } from 'react-router-dom';

import { Layout } from './components/Layout';
import { HomePage } from './pages/HomePage';
import { NotFoundPage } from './pages/NotFoundPage';
import { ProjectDetailPage } from './pages/ProjectDetailPage';
import { ProjectsPage } from './pages/ProjectsPage';
import { SkillsPage } from './pages/SkillsPage';
import { ROUTES } from './routes';

/**
 * The resume page is split out because it pulls in the markdown renderer, which is the
 * single largest dependency on the site and is needed on exactly one route. Everything
 * else is small enough that splitting would cost a round trip for no gain.
 */
const ResumePage = lazy(async () => ({
  default: (await import('./pages/ResumePage')).ResumePage,
}));

const PlaygroundPage = lazy(async () => ({
  default: (await import('./pages/PlaygroundPage')).PlaygroundPage,
}));

const PlaygroundProjectPage = lazy(async () => ({
  default: (await import('./pages/PlaygroundProjectPage')).PlaygroundProjectPage,
}));

export const App = () => (
  <Layout>
    <Suspense fallback={null}>
      <Routes>
        <Route path={ROUTES.home} element={<HomePage />} />
        <Route path={ROUTES.projects} element={<ProjectsPage />} />
        <Route path={`${ROUTES.projects}/:slug`} element={<ProjectDetailPage />} />
        <Route path={ROUTES.skills} element={<SkillsPage />} />
        <Route path={ROUTES.resume} element={<ResumePage />} />
        <Route path={ROUTES.playground} element={<PlaygroundPage />} />
        <Route path={`${ROUTES.playground}/:slug`} element={<PlaygroundProjectPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </Suspense>
  </Layout>
);
