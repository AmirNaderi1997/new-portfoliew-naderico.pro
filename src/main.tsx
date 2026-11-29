import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';

import { App } from './App';
import { LanguageProvider } from './i18n/LanguageProvider';
import { ThemeProvider } from './theme/ThemeProvider';
import './index.css';
import './system/system.css';

const container = document.getElementById('root');
if (!container) {
  throw new Error('Root element #root is missing from index.html');
}

/**
 * `basename` comes from Vite's BASE_URL, which the Pages workflow sets to /<repo>/.
 * That is what lets the same build serve from a project site, a user site and a custom
 * domain without a routing change. Deep links are handled by dist/404.html, which Pages
 * serves for unknown paths and which is a copy of index.html.
 */
createRoot(container).render(
  <StrictMode>
    <BrowserRouter basename={import.meta.env.BASE_URL}>
      <ThemeProvider>
        <LanguageProvider>
          <App />
        </LanguageProvider>
      </ThemeProvider>
    </BrowserRouter>
  </StrictMode>,
);
