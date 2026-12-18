import { act } from 'react';
import { createRoot } from 'react-dom/client';

import Home from './Home.jsx';
import Login from './Login.jsx';
import { EXPIRED_SESSION_CODE, loadEmployeeHome, signInEmployee } from './api.js';

global.IS_REACT_ACT_ENVIRONMENT = true;

function createDeferred() {
  let resolve;
  let reject;
  const promise = new Promise((nextResolve, nextReject) => {
    resolve = nextResolve;
    reject = nextReject;
  });
  return { promise, resolve, reject };
}

async function render(element) {
  const container = document.createElement('div');
  document.body.appendChild(container);
  const root = createRoot(container);
  await act(async () => {
    root.render(element);
  });
  return { container, root };
}

async function typeInto(input, value) {
  await act(async () => {
    input.value = value;
    input.dispatchEvent(new Event('input', { bubbles: true }));
  });
}

async function submit(form) {
  await act(async () => {
    form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
  });
}

describe('employee frontend', () => {
  afterEach(() => {
    document.body.innerHTML = '';
    jest.restoreAllMocks();
    delete global.fetch;
    window.history.pushState({}, '', '/login');
  });

  /**
   * feature_id: 787817658df044e196dbe033cd0390dd
   * task_id: TASK-004
   * acceptance_criterion_id: AC-004
   * Verifies sign-in and employee-home helpers use same-origin relative APIs.
   */
  test('uses relative API routes for sign-in and employee home data', async () => {
    const fetchMock = jest.fn()
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({ next: '/employee' }),
      })
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          displayName: 'Sample Employee',
          employee: {
            name: 'Sample Employee',
            email: 'employee@example.test',
          },
        }),
      });
    global.fetch = fetchMock;

    await signInEmployee({
      email: 'employee@example.test',
      password: 'sample-password',
    });
    await loadEmployeeHome();

    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      '/api/auth/sign-in',
      expect.objectContaining({
        method: 'POST',
        credentials: 'same-origin',
        body: JSON.stringify({
          email: 'employee@example.test',
          password: 'sample-password',
        }),
      }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      '/api/employee/home',
      expect.objectContaining({
        method: 'GET',
        credentials: 'same-origin',
      }),
    );
  });

  /**
   * feature_id: 787817658df044e196dbe033cd0390dd
   * task_id: TASK-004
   * acceptance_criterion_id: AC-004
   * Verifies valid submitted values navigate to the employee home document.
   */
  test('navigates to employee home after valid sign-in values succeed', async () => {
    const signIn = jest.fn().mockResolvedValue({ next: '/employee' });
    const navigate = jest.fn();
    const { container } = await render(<Login signIn={signIn} navigate={navigate} />);

    await typeInto(container.querySelector('#employee-email'), 'employee@example.test');
    await typeInto(container.querySelector('#employee-password'), 'sample-password');
    await submit(container.querySelector('form'));

    expect(signIn).toHaveBeenCalledWith({
      email: 'employee@example.test',
      password: 'sample-password',
    });
    expect(navigate).toHaveBeenCalledTimes(1);
  });

  /**
   * feature_id: 787817658df044e196dbe033cd0390dd
   * task_id: TASK-004
   * acceptance_criterion_id: AC-005
   * Verifies client validation blocks requests and reports field errors.
   */
  test('validates fields without sending a request', async () => {
    const signIn = jest.fn();
    const { container } = await render(<Login signIn={signIn} navigate={jest.fn()} />);

    await submit(container.querySelector('form'));

    expect(signIn).not.toHaveBeenCalled();
    expect(container.textContent).toContain('Enter your work email.');
    expect(container.textContent).toContain('Enter your app-specific password.');
    expect(container.querySelector('#employee-email').getAttribute('aria-invalid')).toBe('true');
  });

  /**
   * feature_id: 787817658df044e196dbe033cd0390dd
   * task_id: TASK-004
   * acceptance_criterion_id: AC-005
   * Verifies pending duplicates are suppressed and failures are generic.
   */
  test('suppresses duplicate pending submits and shows generic failures', async () => {
    const deferred = createDeferred();
    const signIn = jest.fn().mockReturnValue(deferred.promise);
    const { container } = await render(<Login signIn={signIn} navigate={jest.fn()} />);
    const emailInput = container.querySelector('#employee-email');
    const passwordInput = container.querySelector('#employee-password');
    const form = container.querySelector('form');

    await typeInto(emailInput, 'employee@example.test');
    await typeInto(passwordInput, 'wrong-password');
    await submit(form);
    await submit(form);

    expect(signIn).toHaveBeenCalledTimes(1);

    await act(async () => {
      deferred.reject(new Error('wrong password'));
    });

    expect(container.textContent).toContain(
      'We couldn’t sign you in. Check your work email and password, then try again.',
    );
    expect(emailInput.value).toBe('employee@example.test');
    expect(passwordInput.value).toBe('');
    expect(document.activeElement).toBe(passwordInput);
  });

  /**
   * feature_id: 787817658df044e196dbe033cd0390dd
   * task_id: TASK-004
   * acceptance_criterion_id: AC-006
   * Verifies sample credentials/data render and expired sessions return to login.
   */
  test('shows sample credentials, sample data, and expired-session notice', async () => {
    window.history.pushState({}, '', '/login?notice=session_expired');
    const sampleCredentials = {
      email: 'employee@example.test',
      password: 'sample-password',
    };
    const loginRender = await render(
      <Login
        bootstrap={{ sampleCredentials }}
        signIn={jest.fn()}
        navigate={jest.fn()}
      />,
    );

    expect(loginRender.container.textContent).toContain('Sample credentials');
    expect(loginRender.container.textContent).toContain('employee@example.test');
    expect(loginRender.container.textContent).toContain(
      'Your session expired. Sign in again to return to the employee area.',
    );
    await act(async () => {
      loginRender.root.unmount();
    });
    loginRender.container.remove();

    const loadHome = jest.fn().mockResolvedValue({
      displayName: 'Sample Employee',
      employee: {
        name: 'Sample Employee',
        email: 'employee@example.test',
      },
    });
    const homeRender = await render(<Home loadHome={loadHome} navigate={jest.fn()} />);

    expect(homeRender.container.textContent).toContain('Signed in');
    expect(homeRender.container.textContent).toContain('Sample Employee');
    expect(homeRender.container.textContent).toContain('employee@example.test');
    await act(async () => {
      homeRender.root.unmount();
    });
    homeRender.container.remove();

    const expiredError = new Error('expired');
    expiredError.status = 401;
    expiredError.code = EXPIRED_SESSION_CODE;
    const navigate = jest.fn();
    await render(
      <Home
        loadHome={jest.fn().mockRejectedValue(expiredError)}
        navigate={navigate}
      />,
    );

    expect(navigate).toHaveBeenCalledWith('/login?notice=session_expired');
  });
});
