export const EXPIRED_SESSION_CODE = 'SESSION_EXPIRED';

export async function signInEmployee({ email, password }) {
  const response = await fetch('/api/auth/sign-in', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    credentials: 'same-origin',
    body: JSON.stringify({ email, password }),
  });

  let body = {};
  try {
    body = await response.json();
  } catch {
    body = {};
  }

  if (!response.ok) {
    const error = new Error('Employee sign-in failed.');
    error.status = response.status;
    error.code = body.code;
    throw error;
  }

  return body;
}

export async function loadEmployeeHome() {
  const response = await fetch('/api/employee/home', {
    method: 'GET',
    credentials: 'same-origin',
    headers: {
      Accept: 'application/json',
    },
  });

  let body = {};
  try {
    body = await response.json();
  } catch {
    body = {};
  }

  if (!response.ok) {
    const error = new Error('Employee home unavailable.');
    error.status = response.status;
    error.code = body.code;
    throw error;
  }

  return body;
}
