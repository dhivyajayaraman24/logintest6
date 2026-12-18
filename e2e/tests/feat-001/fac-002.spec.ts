import { expect, test } from '@playwright/test';

import {
  expectSignedOut,
  genericSignInError,
  goToLogin,
  passwordFrom,
  recordFor,
  resetIdentityProvider,
  submitSignIn,
} from '../../support/employeeLogin';

test('Blank fields are corrected before sign-in', { tag: ['@FEAT-001', '@FAC-002'] }, async ({ page }) => {
  const blankCase = recordFor('FAC-002', 'invalid-input-blank-fields');
  let signInRequests = 0;

  await test.step('Given a tester is on the employee sign-in page', async () => {
    await resetIdentityProvider(page);
    page.on('request', (request) => {
      if (request.method() === 'POST' && new URL(request.url()).pathname === '/api/auth/sign-in') {
        signInRequests += 1;
      }
    });
    await goToLogin(page);
  });

  await test.step('When the tester submits the form with blank fields', async () => {
    await page.getByRole('button', { name: /sign in/i }).click();
  });

  await test.step('Then the page shows field errors', async () => {
    for (const error of blankCase.expectedBrowserBehavior!.fieldErrors!) {
      await expect(page.getByText(error)).toBeVisible();
    }
    await expect(page.getByLabel('Work email')).toBeFocused();
  });

  await test.step('And the sign-in request is not submitted', async () => {
    expect(signInRequests).toBe(0);
  });

  await test.step('And the tester remains signed out', async () => {
    await expectSignedOut(page);
  });
});

test('Malformed email is corrected before sign-in', { tag: ['@FEAT-001', '@FAC-002'] }, async ({ page }) => {
  const malformedCase = recordFor('FAC-002', 'invalid-input-malformed-email');
  let signInRequests = 0;

  await test.step('Given a tester is on the employee sign-in page', async () => {
    await resetIdentityProvider(page);
    page.on('request', (request) => {
      if (request.method() === 'POST' && new URL(request.url()).pathname === '/api/auth/sign-in') {
        signInRequests += 1;
      }
    });
    await goToLogin(page);
  });

  await test.step('When the tester submits the form with a malformed work email', async () => {
    await submitSignIn(page, malformedCase.formInput!.email, malformedCase.formInput!.password);
  });

  await test.step('Then the page shows a field error for the work email', async () => {
    await expect(page.getByText(malformedCase.expectedBrowserBehavior!.fieldErrors![0])).toBeVisible();
    await expect(page.getByLabel('Work email')).toBeFocused();
  });

  await test.step('And the sign-in request is not submitted', async () => {
    expect(signInRequests).toBe(0);
  });

  await test.step('And the tester remains signed out', async () => {
    await expectSignedOut(page);
  });
});

test('Rejected credentials show the same generic message', { tag: ['@FEAT-001', '@FAC-002'] }, async ({ page }) => {
  const unknown = recordFor('FAC-002', 'rejection-unknown-email');
  const wrongPassword = recordFor('FAC-002', 'rejection-wrong-password');

  await test.step('Given an enabled employee has test-only employee credentials', async () => {
    await resetIdentityProvider(page);
    const employee = recordFor('FAC-002', 'employee-enabled-alex-rivera');
    expect(employee.credentials?.email).toBe(wrongPassword.credentials?.email);
  });

  await test.step('When a tester tries to sign in with an unknown work email', async () => {
    await goToLogin(page);
    await submitSignIn(page, unknown.credentials!.email, passwordFrom(unknown.credentials!.password));
  });

  await test.step('Then the page shows the generic sign-in error', async () => {
    await expect(page.getByRole('alert')).toHaveText(genericSignInError);
    await expect(page.getByLabel('App-specific password')).toBeFocused();
  });

  await test.step('And the tester remains signed out', async () => {
    await expectSignedOut(page);
  });

  await test.step('When the tester tries to sign in with the employee work email and a wrong password', async () => {
    await page.getByLabel('Work email').fill(wrongPassword.credentials!.email);
    await page.getByLabel('App-specific password').fill(passwordFrom(wrongPassword.credentials!.password));
    await page.getByRole('button', { name: /sign in/i }).click();
  });

  await test.step('Then the page shows the same generic sign-in error', async () => {
    await expect(page.getByRole('alert')).toHaveText(genericSignInError);
    await expect(page.getByLabel('App-specific password')).toBeFocused();
  });

  await test.step('And the tester remains signed out', async () => {
    await expectSignedOut(page);
  });
});
