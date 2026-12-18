import { expect, test } from '@playwright/test';

import {
  expectHome,
  passwordFrom,
  recordsFor,
  resetIdentityProvider,
  submitSignIn,
} from '../../support/employeeLogin';

test('Enabled employees reach the same employee area', { tag: ['@FEAT-001', '@FAC-001'] }, async ({ page }) => {
  const employees = recordsFor('FAC-001');
  const signInRequests: string[] = [];

  await test.step('Given two enabled employees have test-only employee credentials', async () => {
    await resetIdentityProvider(page);
    expect(employees).toHaveLength(2);
    for (const employee of employees) {
      expect(employee.credentials?.email).toContain('@');
      expect(passwordFrom(employee.credentials?.password)).not.toBe('');
    }
  });

  await test.step('When each employee signs in through the employee sign-in form', async () => {
    page.on('request', (request) => {
      if (request.method() === 'POST' && new URL(request.url()).pathname === '/api/auth/sign-in') {
        signInRequests.push(request.url());
      }
    });

    for (const employee of employees) {
      await page.context().clearCookies();
      await page.goto('/login');
      await submitSignIn(page, employee.credentials!.email, passwordFrom(employee.credentials!.password));
      await expectHome(page);
    }
  });

  await test.step('Then each sign-in is submitted to the application same-origin endpoint', async () => {
    expect(signInRequests).toHaveLength(2);
    for (const requestUrl of signInRequests) {
      const url = new URL(requestUrl);
      expect(url.origin).toBe('http://127.0.0.1:5173');
      expect(url.pathname).toBe('/api/auth/sign-in');
    }
  });

  await test.step('And each employee reaches employee home', async () => {
    await expectHome(page);
  });

  await test.step('And both employees can use the same employee home features', async () => {
    for (const employee of employees) {
      await page.context().clearCookies();
      await page.goto('/login');
      await submitSignIn(page, employee.credentials!.email, passwordFrom(employee.credentials!.password));
      await expectHome(page);
      await expect(page.getByRole('complementary', { name: 'Sample data' })).toBeVisible();
      await expect(page.getByRole('button', { name: /switch to dark color scheme/i })).toBeVisible();
    }
  });
});
