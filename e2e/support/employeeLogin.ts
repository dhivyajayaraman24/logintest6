import { expect, type Page } from '@playwright/test';
import { readFileSync } from 'fs';
import path from 'path';

export const samplePassword = 'TestOnly-Jordan-Sample-008!';
export const genericSignInError = 'We couldn’t sign you in. Check your work email and password, then try again.';
export const expiredSessionNotice = 'Your session expired. Sign in again to return to the employee area.';

type SeedRecord = {
  id: string;
  type: string;
  providerProvisioning?: {
    providerAccountId?: string;
    email?: string;
    displayName?: string;
    status?: string;
    eligible?: boolean;
  };
  credentials?: {
    email: string;
    password: { value?: string; configRef?: string };
  };
  initialCredentials?: {
    email: string;
    password: { value?: string };
  };
  resetCredentials?: {
    email: string;
    password: { value?: string };
  };
  formInput?: {
    email: string;
    password: string;
  };
  browserContracts?: {
    displayedMessage?: string;
    homeResponse?: { body: { displayName: string; employee: { name: string; email?: string } } };
  };
  expectedBrowserBehavior?: {
    fieldErrors?: string[];
    notice?: string;
  };
  response?: {
    status: number;
    body: Record<string, string>;
  };
  homeResponse?: { body: { displayName: string; employee: { name: string; email?: string } } };
};

type SeedFile = {
  records: SeedRecord[];
  scenarios: Record<string, string[]>;
};

export function loadSeed(): SeedFile {
  const seedPath = path.join(__dirname, '../fixtures/feat-001-simple-employee-login.seed.json');
  return JSON.parse(readFileSync(seedPath, 'utf-8')) as SeedFile;
}

export function recordsFor(facId: string): SeedRecord[] {
  const seed = loadSeed();
  const ids = seed.scenarios[facId] ?? [];
  return ids.map((id) => {
    const record = seed.records.find((candidate) => candidate.id === id);
    expect(record, `seed record ${id}`).toBeDefined();
    return record!;
  });
}

export function recordFor(facId: string, id: string): SeedRecord {
  const record = recordsFor(facId).find((candidate) => candidate.id === id);
  expect(record, `seed record ${id} for ${facId}`).toBeDefined();
  return record!;
}

export function passwordFrom(password: { value?: string; configRef?: string } = {}): string {
  if (password.value) {
    return password.value;
  }
  if (password.configRef === 'EMPLOYEE_LOGIN_SAMPLE_PASSWORD') {
    return samplePassword;
  }
  throw new Error(`Unsupported password source ${password.configRef ?? '<missing>'}`);
}

export async function resetIdentityProvider(page: Page): Promise<void> {
  const response = await page.request.post('https://127.0.0.1:9443/admin/reset-state');
  expect(response.ok()).toBeTruthy();
}

export async function resetStaffAccount(page: Page): Promise<void> {
  const response = await page.request.post('https://127.0.0.1:9443/admin/reset-staff-account');
  expect(response.ok()).toBeTruthy();
}

export async function goToLogin(page: Page): Promise<void> {
  await page.goto('/login');
  await expect(page.getByRole('heading', { name: 'A private space for employees' })).toBeVisible();
}

export async function submitSignIn(page: Page, email: string, password: string): Promise<void> {
  await page.getByLabel('Work email').fill(email);
  await page.getByLabel('App-specific password').fill(password);
  await page.getByRole('button', { name: /sign in/i }).click();
}

export async function signInAndReachHome(page: Page, email: string, password: string): Promise<void> {
  await goToLogin(page);
  await submitSignIn(page, email, password);
  await expectHome(page);
}

export async function expectHome(page: Page): Promise<void> {
  await expect(page).toHaveURL(/\/employee$/);
  await expect(page.getByRole('heading', { name: 'Employee home' })).toBeVisible();
  await expect(page.getByText(/You’re authorized for the employee area\./)).toBeVisible();
}

export async function expectSignedOut(page: Page): Promise<void> {
  await expect(page).toHaveURL(/\/login(?:\?|$)/);
  await expect(page.getByRole('heading', { name: 'A private space for employees' })).toBeVisible();
  await expect(page.getByLabel('Work email')).toBeVisible();
}

export async function expectNoExcludedControls(page: Page): Promise<void> {
  await expect(page.getByRole('link', { name: /register|registration/i })).toHaveCount(0);
  await expect(page.getByRole('button', { name: /register|registration/i })).toHaveCount(0);
  await expect(page.getByRole('link', { name: /reset/i })).toHaveCount(0);
  await expect(page.getByRole('button', { name: /reset/i })).toHaveCount(0);
  await expect(page.getByLabel(/role/i)).toHaveCount(0);
  await expect(page.getByRole('button', { name: /sign out/i })).toHaveCount(0);
  await expect(page.getByRole('link', { name: /sign out/i })).toHaveCount(0);
}
