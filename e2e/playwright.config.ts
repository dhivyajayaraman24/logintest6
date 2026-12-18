import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testDir: './tests',
  workers: 1,
  fullyParallel: false,
  retries: 0,
  use: {
    baseURL: 'http://127.0.0.1:5173',
    headless: true,
    ignoreHTTPSErrors: true,
    trace: 'on',
    screenshot: 'on',
    video: 'on',
  },
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
  ],
  webServer: [
    {
      command:
        'mkdir -p .tmp/certs && (test -f .tmp/certs/provider-cert.pem || openssl req -x509 -newkey rsa:2048 -nodes -sha256 -days 2 -subj "/CN=127.0.0.1" -addext "subjectAltName=IP:127.0.0.1,DNS:localhost" -keyout .tmp/certs/provider-key.pem -out .tmp/certs/provider-cert.pem) && EMPLOYEE_LOGIN_SAMPLE_PASSWORD=TestOnly-Jordan-Sample-008! node support/identity-provider.mjs',
      cwd: '.',
      url: 'http://127.0.0.1:9080/health',
      reuseExistingServer: false,
      timeout: 180000,
    },
    {
      command:
        'test -x ../e2e/.tmp/backend-venv/bin/uvicorn || (python -m venv ../e2e/.tmp/backend-venv && ../e2e/.tmp/backend-venv/bin/python -m pip install -r requirements.txt) && SSL_CERT_FILE=../e2e/.tmp/certs/provider-cert.pem REQUESTS_CA_BUNDLE=../e2e/.tmp/certs/provider-cert.pem EMPLOYEE_SESSION_DATABASE_URL=sqlite:///../e2e/.tmp/employee-sessions.sqlite3 EMPLOYEE_LOGIN_ENVIRONMENT=test EMPLOYEE_LOGIN_SAMPLE_EMAIL=employee@example.test EMPLOYEE_LOGIN_SAMPLE_PASSWORD=TestOnly-Jordan-Sample-008! EMPLOYEE_LOGIN_SAMPLE_EMPLOYEE_NAME="Jordan Lee" EMPLOYEE_LOGIN_SAMPLE_ACCOUNT_ID=acct-test-jordan-lee EMPLOYEE_IDENTITY_PROVIDER_BASE_URL=https://127.0.0.1:9443 EMPLOYEE_IDENTITY_PROVIDER_CONTRACT_ID=e2e-seed EMPLOYEE_IDENTITY_AUTH_SCHEME=bearer_client_secret EMPLOYEE_IDENTITY_CLIENT_ID=e2e-client EMPLOYEE_IDENTITY_CLIENT_SECRET=e2e-secret EMPLOYEE_IDENTITY_TENANT_ID=e2e-tenant EMPLOYEE_IDENTITY_STORE_ID=e2e-store EMPLOYEE_IDENTITY_DEPLOYMENT_ENVIRONMENT=test EMPLOYEE_IDENTITY_VERIFY_PATH=/verify EMPLOYEE_IDENTITY_STATUS_PATH=/accounts/{account_id} EMPLOYEE_IDENTITY_VERIFY_EMAIL_FIELD=email EMPLOYEE_IDENTITY_VERIFY_PASSWORD_FIELD=password EMPLOYEE_IDENTITY_VERIFY_TENANT_FIELD=tenant_id EMPLOYEE_IDENTITY_VERIFY_STORE_FIELD=store_id EMPLOYEE_IDENTITY_VERIFY_SUCCESS_FIELD=success EMPLOYEE_IDENTITY_VERIFY_REJECTION_FIELD=rejected EMPLOYEE_IDENTITY_ACCOUNT_STATUS_FIELD=status EMPLOYEE_IDENTITY_ACCOUNT_ELIGIBLE_FIELD=eligible EMPLOYEE_IDENTITY_ACCOUNT_ENABLED_FIELD=enabled EMPLOYEE_IDENTITY_ACCOUNT_ID_FIELDS=\'["account_id"]\' ../e2e/.tmp/backend-venv/bin/uvicorn api.main:app --host 127.0.0.1 --port 8000',
      cwd: '../backend',
      url: 'http://127.0.0.1:8000/api/health',
      reuseExistingServer: false,
      timeout: 180000,
    },
    {
      command: 'test -d node_modules || npm ci; npm run dev -- --port 5173',
      cwd: '../frontend',
      url: 'http://127.0.0.1:5173',
      reuseExistingServer: false,
      timeout: 180000,
    },
  ],
});
