import { expect, test } from '@playwright/test';
import { readFileSync } from 'fs';
import path from 'path';

type SeedFile = {
  requests: Array<{
    id: string;
    method: string;
    path: string;
    credentials: null | string;
  }>;
  scenarios: Record<string, string[]>;
};

test('Unauthenticated callers can check preview health', { tag: ['@FEAT-000', '@FAC-001'] }, async ({ request }) => {
  let healthRequest: SeedFile['requests'][number];
  let response;
  let responseBody: unknown;

  await test.step('Given the backend is running', async () => {
    const seedPath = path.join(__dirname, '../../fixtures/feat-000-preview-foundation.seed.json');
    const seed = JSON.parse(readFileSync(seedPath, 'utf-8')) as SeedFile;
    const [requestId] = seed.scenarios['FAC-001'];
    const seededRequest = seed.requests.find((record) => record.id === requestId);

    expect(seededRequest).toBeDefined();
    healthRequest = seededRequest!;
  });

  await test.step('When a caller without a session requests GET /api/health', async () => {
    expect(healthRequest.credentials).toBeNull();
    expect(healthRequest.method).toBe('GET');

    response = await request.get(healthRequest.path);
    responseBody = await response.json();
  });

  await test.step('Then it responds with HTTP 200 and status ok', async () => {
    expect(response.status()).toBe(200);
    expect(responseBody).toEqual({ status: 'ok' });
  });
});
