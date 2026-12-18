import { expect, test } from '@playwright/test';

import {
  expectHome,
  passwordFrom,
  recordFor,
  resetIdentityProvider,
  samplePassword,
  submitSignIn,
} from '../../support/employeeLogin';

test('Displayed sample credentials open the representative employee home', { tag: ['@FEAT-001', '@FAC-003'] }, async ({ page }) => {
  const sampleAccount = recordFor('FAC-003', 'sample-account-jordan-lee');
  const sampleHome = recordFor('FAC-003', 'sample-home-jordan-lee');

  await test.step('Given the test sign-in page displays sample employee credentials', async () => {
    await resetIdentityProvider(page);
    await page.addInitScript((password) => {
      window.__EMPLOYEE_LOGIN_BOOTSTRAP__ = {
        sampleCredentials: {
          email: 'employee@example.test',
          password,
        },
      };
    }, samplePassword);
    await page.goto('/login');
    await expect(page.getByRole('complementary', { name: 'Sample credentials' })).toBeVisible();
    await expect(page.getByText(sampleAccount.credentials!.email)).toBeVisible();
    await expect(page.getByText(passwordFrom(sampleAccount.credentials!.password))).toBeVisible();
  });

  await test.step('When a tester signs in with the displayed sample credentials', async () => {
    await submitSignIn(page, sampleAccount.credentials!.email, passwordFrom(sampleAccount.credentials!.password));
  });

  await test.step('Then the tester reaches employee home', async () => {
    await expectHome(page);
  });

  await test.step('And employee home shows the representative employee details', async () => {
    await expect(page.getByText(sampleHome.homeResponse!.body.displayName, { exact: true })).toBeVisible();
    await expect(page.getByText(sampleHome.homeResponse!.body.employee.email!)).toBeVisible();
  });
});
