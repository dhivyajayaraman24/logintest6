import { useEffect, useId, useRef, useState } from 'react';

import EmployeeShell from './EmployeeShell.jsx';
import { signInEmployee } from './api.js';

const GENERIC_SIGN_IN_ERROR = 'We couldn’t sign you in. Check your work email and password, then try again.';
const EXPIRED_NOTICE = 'Your session expired. Sign in again to return to the employee area.';
const INITIAL_FIELDS = {
  email: '',
  password: '',
};
const INITIAL_ERRORS = {
  email: '',
  password: '',
};

function navigateToEmployeeHome() {
  window.location.assign('/employee');
}

function validateFields(fields) {
  const errors = { ...INITIAL_ERRORS };
  const email = fields.email.trim();

  if (email === '') {
    errors.email = 'Enter your work email.';
  } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
    errors.email = 'Enter a valid email address.';
  }

  if (fields.password === '') {
    errors.password = 'Enter your app-specific password.';
  }

  return errors;
}

function firstInvalidField(errors) {
  if (errors.email !== '') {
    return 'email';
  }
  if (errors.password !== '') {
    return 'password';
  }
  return null;
}

export default function Login({
  bootstrap,
  navigate = navigateToEmployeeHome,
  sessionNotice = '',
  signIn = signInEmployee,
} = {}) {
  const emailErrorId = useId();
  const passwordErrorId = useId();
  const headingRef = useRef(null);
  const emailRef = useRef(null);
  const passwordRef = useRef(null);
  const pendingSubmitRef = useRef(false);
  const [fields, setFields] = useState(INITIAL_FIELDS);
  const [errors, setErrors] = useState(INITIAL_ERRORS);
  const [genericError, setGenericError] = useState('');
  const [resolvedSessionNotice, setResolvedSessionNotice] = useState(sessionNotice);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const sampleCredentials = bootstrap?.sampleCredentials;
  const isTestMode = Boolean(sampleCredentials);

  useEffect(() => {
    document.title = 'Employee Login';
    headingRef.current?.focus();
  }, []);

  useEffect(() => {
    if (sessionNotice !== '') {
      setResolvedSessionNotice(sessionNotice);
      return;
    }

    const searchParams = new URLSearchParams(window.location.search);
    setResolvedSessionNotice(
      searchParams.get('notice') === 'session_expired' ? EXPIRED_NOTICE : '',
    );
  }, [sessionNotice]);

  function updateField(event) {
    const { name, value } = event.target;
    setFields((currentFields) => ({
      ...currentFields,
      [name]: value,
    }));
    setErrors((currentErrors) => ({
      ...currentErrors,
      [name]: '',
    }));
    setGenericError('');
  }

  async function handleSubmit(event) {
    event.preventDefault();
    if (pendingSubmitRef.current) {
      return;
    }

    const nextErrors = validateFields(fields);
    const invalidField = firstInvalidField(nextErrors);
    setErrors(nextErrors);
    setGenericError('');

    if (invalidField !== null) {
      if (invalidField === 'email') {
        emailRef.current?.focus();
      } else {
        passwordRef.current?.focus();
      }
      return;
    }

    pendingSubmitRef.current = true;
    setIsSubmitting(true);
    try {
      await signIn({
        email: fields.email.trim(),
        password: fields.password,
      });
      navigate();
    } catch {
      setFields((currentFields) => ({
        ...currentFields,
        password: '',
      }));
      setGenericError(GENERIC_SIGN_IN_ERROR);
      passwordRef.current?.focus();
    } finally {
      pendingSubmitRef.current = false;
      setIsSubmitting(false);
    }
  }

  return (
    <EmployeeShell
      headingId="employee-login-title"
      headingRef={headingRef}
      isTestMode={isTestMode}
    >
      <main className="employee-login-layout" aria-labelledby="employee-login-title">
        <section className="employee-login-intro" aria-labelledby="employee-login-title">
          <p className="employee-eyebrow">Employee access</p>
          <h1 id="employee-login-title" ref={headingRef} tabIndex="-1">
            A private space for employees
          </h1>
          <p>
            Use your work email and app-specific password to enter the employee
            area. For employees only.
          </p>
          <div className="employee-lock-art" aria-hidden="true">
            <span>🔒</span>
          </div>
        </section>

        <section className="employee-sign-in-panel" aria-label="Employee sign in">
          <h2>Sign in</h2>
          {resolvedSessionNotice !== '' ? (
            <p className="employee-status" role="status">
              {resolvedSessionNotice}
            </p>
          ) : null}
          {genericError !== '' ? (
            <p className="employee-alert" role="alert">
              {genericError}
            </p>
          ) : null}
          <form
            className="employee-form"
            onSubmit={handleSubmit}
            noValidate
            aria-busy={isSubmitting}
          >
            <label htmlFor="employee-email">Work email</label>
            <input
              id="employee-email"
              ref={emailRef}
              type="email"
              name="email"
              autoComplete="username"
              value={fields.email}
              onChange={updateField}
              onInput={updateField}
              readOnly={isSubmitting}
              aria-invalid={errors.email !== ''}
              aria-describedby={errors.email !== '' ? emailErrorId : undefined}
            />
            {errors.email !== '' ? (
              <p className="employee-field-error" id={emailErrorId}>
                {errors.email}
              </p>
            ) : null}

            <label htmlFor="employee-password">App-specific password</label>
            <input
              id="employee-password"
              ref={passwordRef}
              type="password"
              name="password"
              autoComplete="current-password"
              value={fields.password}
              onChange={updateField}
              onInput={updateField}
              readOnly={isSubmitting}
              aria-invalid={errors.password !== ''}
              aria-describedby={errors.password !== '' ? passwordErrorId : undefined}
            />
            {errors.password !== '' ? (
              <p className="employee-field-error" id={passwordErrorId}>
                {errors.password}
              </p>
            ) : null}

            <button className="employee-submit-button" type="submit" disabled={isSubmitting}>
              <span>{isSubmitting ? 'Signing in…' : 'Sign in'}</span>
              <span aria-hidden="true">→</span>
            </button>
          </form>
          <p className="employee-help-text">Need access? Ask staff to reset your employee credentials.</p>

          {sampleCredentials ? (
            <aside className="employee-sample-card" aria-label="Sample credentials">
              <h3>Sample credentials</h3>
              <dl>
                <div>
                  <dt>Email</dt>
                  <dd>{sampleCredentials.email}</dd>
                </div>
                <div>
                  <dt>Password</dt>
                  <dd>{sampleCredentials.password}</dd>
                </div>
              </dl>
            </aside>
          ) : null}
        </section>
      </main>
    </EmployeeShell>
  );
}
