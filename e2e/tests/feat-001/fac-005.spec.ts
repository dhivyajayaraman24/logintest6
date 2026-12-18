import { expect, test } from '@playwright/test';

import {
  expectHome,
  expiredSessionNotice,
  passwordFrom,
  recordFor,
  resetIdentityProvider,
  signInAndReachHome,
  submitSignIn,
} from '../../support/employeeLogin';

test('Expired sessions return to sign-in and recover', { tag: ['@FEAT-001', '@FAC-005'] }, async ({ page }) => {
  const expiredOutcome = recordFor('FAC-005', 'expired-session-api-outcome');
  const employee = recordFor('FAC-005', 'employee-enabled-morgan-chen');

  await test.step('Given an employee is signed in to employee home', async () => {
    await resetIdentityProvider(page);
    await signInAndReachHome(page, employee.credentials!.email, passwordFrom(employee.credentials!.password));
  });

  await test.step('When employee home receives an expired-session response', async () => {
    await page.route('**/api/employee/home', async (route) => {
      await route.fulfill({
        status: expiredOutcome.response!.status,
        contentType: 'application/json',
        body: JSON.stringify(expiredOutcome.response!.body),
      });
    });
    await page.reload();
  });

  await test.step('Then the browser returns to sign-in with the expiration notice', async () => {
    await expect(page).toHaveURL(/\/login\?notice=session_expired$/);
    await expect(page.getByRole('status')).toHaveText(expiredSessionNotice);
  });

  await test.step('When the employee signs in again with valid credentials', async () => {
    await page.unroute('**/api/employee/home');
    await submitSignIn(page, employee.credentials!.email, passwordFrom(employee.credentials!.password));
  });

  await test.step('Then the employee reaches employee home', async () => {
    await expectHome(page);
  });
});
