import { useEffect, useState } from 'react';

const DARK_LABEL = 'Switch to dark color scheme';
const LIGHT_LABEL = 'Switch to light color scheme';

export default function EmployeeShell({
  children,
  headingId,
  headingRef,
  isTestMode = false,
}) {
  const [theme, setTheme] = useState('light');
  const isDark = theme === 'dark';
  const themeLabel = isDark ? LIGHT_LABEL : DARK_LABEL;

  useEffect(() => {
    document.documentElement.dataset.employeeTheme = theme;
    return () => {
      delete document.documentElement.dataset.employeeTheme;
    };
  }, [theme]);

  function handleThemeToggle() {
    setTheme((currentTheme) => (
      currentTheme === 'light' ? 'dark' : 'light'
    ));
  }

  function handleSkipClick(event) {
    event.preventDefault();
    headingRef.current?.focus();
  }

  return (
    <div className="employee-shell">
      <a className="employee-skip-link" href={`#${headingId}`} onClick={handleSkipClick}>
        Skip to employee content
      </a>
      <header className="employee-topbar" aria-label="Employee access">
        <a className="employee-brand" href="/login" aria-label="Employee Login">
          <span className="employee-brand-mark" aria-hidden="true">🔒</span>
          <span>Employee Login</span>
        </a>
        <div className="employee-topbar-actions">
          {isTestMode ? <span className="employee-test-badge">Test</span> : null}
          <button
            className="employee-icon-button"
            type="button"
            aria-label={themeLabel}
            aria-pressed={isDark}
            title={themeLabel}
            onClick={handleThemeToggle}
          >
            <span aria-hidden="true">{isDark ? '☀' : '☾'}</span>
          </button>
        </div>
      </header>
      {children}
      <footer className="employee-footer">
        <span>Employee access</span>
        <span>Private employee area</span>
      </footer>
    </div>
  );
}
