import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';

import Home from './employee/Home.jsx';
import Login from './employee/Login.jsx';
import './employee/employee.css';

export function App({
  bootstrap,
  pathname = '/login',
  sessionNotice = '',
} = {}) {
  if (pathname === '/employee') {
    return <Home />;
  }

  return <Login bootstrap={bootstrap} sessionNotice={sessionNotice} />;
}

const rootElement = document.getElementById('root');

if (rootElement !== null) {
  const searchParams = new URLSearchParams(window.location.search);
  const sessionNotice = searchParams.get('notice') === 'session_expired'
    ? 'Your session expired. Sign in again to return to the employee area.'
    : '';

  createRoot(rootElement).render(
    <StrictMode>
      <App
        bootstrap={window.__EMPLOYEE_LOGIN_BOOTSTRAP__}
        pathname={window.location.pathname}
        sessionNotice={sessionNotice}
      />
    </StrictMode>,
  );
}
