import { expect, test } from '@playwright/test';

import {
  expectHome,
  expectNoExcludedControls,
  expectSignedOut,
  genericSignInError,
  passwordFrom,
  recordFor,
  resetIdentityProvider,
  resetStaffAccount,
  signInAndReachHome,
  submitSignIn,
} from '../../support/employeeLogin';

test('Staff-created credentials work after an external reset', { tag: ['@FEAT-001', '@FAC-004'] }, async ({ page }) => {
  const staffAccount = recordFor('FAC-004', 'staff-managed-account-riley-patel');

  await test.step('Given designated staff created an employee account outside the browser', async () => {
    await resetIdentityProvider(page);
    expect(staffAccount.initialCredentials?.email).toContain('@');
  });

  await test.step('When the employee signs in with the initial test-only credentials', async () => {
    await signInAndReachHome(
      page,
      staffAccount.initialCredentials!.email,
      passwordFrom(staffAccount.initialCredentials!.password),
    );
  });

  await test.step('Then the employee reaches employee home', async () => {
    await expectHome(page);
  });

  await test.step('And employee screens omit registration, password reset, role selection, and manual sign out controls', async () => {
    await expectNoExcludedControls(page);
  });

  await test.step('When designated staff resets the employee account outside the browser', async () => {
    await resetStaffAccount(page);
    await page.context().clearCookies();
  });

  await test.step('And the employee starts a fresh sign-in attempt with the old password', async () => {
    await page.goto('/login');
    await submitSignIn(
      page,
      staffAccount.initialCredentials!.email,
      passwordFrom(staffAccount.initialCredentials!.password),
    );
  });

  await test.step('Then the page shows the generic sign-in error', async () => {
    await expect(page.getByRole('alert')).toHaveText(genericSignInError);
  });

  await test.step('And the employee remains signed out', async () => {
    await expectSignedOut(page);
  });

  await test.step('When the employee starts a fresh sign-in attempt with the reset password', async () => {
    await page.getByLabel('Work email').fill(staffAccount.resetCredentials!.email);
    await page.getByLabel('App-specific password').fill(passwordFrom(staffAccount.resetCredentials!.password));
    await page.getByRole('button', { name: /sign in/i }).click();
  });

  await test.step('Then the employee reaches employee home', async () => {
    await expectHome(page);
  });

  await test.step('And employee screens omit registration, password reset, role selection, and manual sign out controls', async () => {
    await expectNoExcludedControls(page);
  });
});
