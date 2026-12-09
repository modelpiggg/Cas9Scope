import React, { Suspense, lazy } from 'react';
import ReactDOM from 'react-dom/client';
import './styles.css';

const path = window.location.pathname.replace(/\/$/, '') || '/';
const Page = path === '/dev/molstar'
  ? lazy(() => import('./workbench/App'))
  : path === '/structure-browser'
    ? lazy(() => import('./home/StructureBrowserPage'))
    : lazy(() => import('./home/HomePage'));
document.title = path === '/structure-browser'
  ? '结构浏览 · Cas9Scope'
  : path === '/dev/molstar'
    ? '序列与结构工作台 · Cas9Scope'
    : 'Cas9Scope · 核酸序列与结构工作台';

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <Suspense fallback={<main className="page-loading" aria-live="polite">正在准备 Cas9Scope…</main>}><Page /></Suspense>
  </React.StrictMode>,
);
