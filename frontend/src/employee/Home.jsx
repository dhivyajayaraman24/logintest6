import { useEffect, useRef, useState } from 'react';

import EmployeeShell from './EmployeeShell.jsx';
import { EXPIRED_SESSION_CODE, loadEmployeeHome } from './api.js';

const UNAVAILABLE_MESSAGE = 'Employee data is unavailable right now. Try again later.';

function navigateToLogin(target) {
  window.location.assign(target);
}

export default function Home({
  loadHome = loadEmployeeHome,
  navigate = navigateToLogin,
}) {
  const headingRef = useRef(null);
  const [homeData, setHomeData] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [unavailableMessage, setUnavailableMessage] = useState('');

  useEffect(() => {
    let isActive = true;
    document.title = 'Employee home';
    headingRef.current?.focus();

    async function loadAuthorizedHome() {
      try {
        const data = await loadHome();
        if (isActive) {
          setHomeData(data);
          setUnavailableMessage('');
        }
      } catch (error) {
        if (!isActive) {
          return;
        }
        setHomeData(null);
        if (error.status === 401) {
          const loginTarget = error.code === EXPIRED_SESSION_CODE
            ? '/login?notice=session_expired'
            : '/login';
          navigate(loginTarget);
          return;
        }
        setUnavailableMessage(UNAVAILABLE_MESSAGE);
      } finally {
        if (isActive) {
          setIsLoading(false);
        }
      }
    }

    loadAuthorizedHome();

    return () => {
      isActive = false;
    };
  }, [loadHome, navigate]);

  return (
    <EmployeeShell headingId="employee-home-title" headingRef={headingRef}>
      <main className="employee-home-layout" aria-labelledby="employee-home-title">
        <section className="employee-home-panel">
          <p className="employee-eyebrow">Signed in</p>
          <h1 id="employee-home-title" ref={headingRef} tabIndex="-1">
            Employee home
          </h1>

          {isLoading ? (
            <p className="employee-status" role="status">Loading employee area…</p>
          ) : null}

          {!isLoading && unavailableMessage !== '' ? (
            <p className="employee-alert" role="alert">{unavailableMessage}</p>
          ) : null}

          {!isLoading && homeData !== null ? (
            <>
              <p>
                Welcome back, {homeData.displayName}. You’re authorized for the
                employee area.
              </p>
              <aside className="employee-sample-card" aria-label="Sample data">
                <h2>Sample data</h2>
                <dl>
                  <div>
                    <dt>Name</dt>
                    <dd>{homeData.employee.name}</dd>
                  </div>
                  <div>
                    <dt>Work email</dt>
                    <dd>{homeData.employee.email ?? 'Not provided'}</dd>
                  </div>
                </dl>
              </aside>
              <p className="employee-notice">
                Sessions end after 30 minutes of inactivity or 8 hours after
                sign-in, whichever comes first. There’s no manual sign out.
              </p>
            </>
          ) : null}
        </section>
      </main>
    </EmployeeShell>
  );
}
