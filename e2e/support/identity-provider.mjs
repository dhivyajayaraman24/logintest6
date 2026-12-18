import { createServer as createHttpServer } from 'http';
import { createServer as createHttpsServer } from 'https';
import { readFileSync } from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const seedPath = path.join(__dirname, '../fixtures/feat-001-simple-employee-login.seed.json');
const certPath = path.join(__dirname, '../.tmp/certs/provider-cert.pem');
const keyPath = path.join(__dirname, '../.tmp/certs/provider-key.pem');
const samplePassword = process.env.EMPLOYEE_LOGIN_SAMPLE_PASSWORD ?? 'TestOnly-Jordan-Sample-008!';
const port = Number(process.env.E2E_IDENTITY_PROVIDER_PORT ?? '9443');
const healthPort = Number(process.env.E2E_IDENTITY_PROVIDER_HEALTH_PORT ?? '9080');

const seed = JSON.parse(readFileSync(seedPath, 'utf-8'));
const recordsById = new Map(seed.records.map((record) => [record.id, record]));
const accountsByEmail = new Map();
const accountsById = new Map();

function passwordValue(password) {
  if (password?.value) {
    return password.value;
  }
  if (password?.configRef === 'EMPLOYEE_LOGIN_SAMPLE_PASSWORD') {
    return samplePassword;
  }
  return '';
}

function addAccount({ email, accountId, status = 'enabled', eligible = true, password, resetPassword }) {
  const account = {
    email,
    accountId,
    status,
    eligible,
    enabled: status === 'enabled',
    password,
    initialPassword: password,
    resetPassword,
  };
  accountsByEmail.set(email, account);
  accountsById.set(accountId, account);
}

for (const record of seed.records) {
  if (record.type === 'employeeAccount' || record.type === 'sampleEmployeeAccount') {
    addAccount({
      email: record.credentials.email,
      accountId: record.providerProvisioning.providerAccountId,
      status: record.providerProvisioning.status,
      eligible: record.providerProvisioning.eligible,
      password: passwordValue(record.credentials.password),
    });
  }

  if (record.type === 'staffManagedEmployeeAccount') {
    addAccount({
      email: record.initialCredentials.email,
      accountId: record.providerProvisioning.providerAccountId,
      status: record.providerProvisioning.status,
      eligible: record.providerProvisioning.eligible,
      password: passwordValue(record.initialCredentials.password),
      resetPassword: passwordValue(record.resetCredentials.password),
    });
  }
}

function resetState() {
  for (const account of accountsByEmail.values()) {
    account.password = account.initialPassword;
    account.status = 'enabled';
    account.enabled = true;
    account.eligible = true;
  }
}

function resetStaffAccount() {
  const record = recordsById.get('staff-managed-account-riley-patel');
  const account = accountsByEmail.get(record.initialCredentials.email);
  account.password = account.resetPassword;
}

function sendJson(response, status, body) {
  response.writeHead(status, {
    'content-type': 'application/json',
    'cache-control': 'no-store',
  });
  response.end(JSON.stringify(body));
}

async function readJson(request) {
  const chunks = [];
  for await (const chunk of request) {
    chunks.push(chunk);
  }
  if (chunks.length === 0) {
    return {};
  }
  return JSON.parse(Buffer.concat(chunks).toString('utf-8'));
}

const healthServer = createHttpServer((request, response) => {
  if (request.method === 'GET' && request.url === '/health') {
    sendJson(response, 200, { status: 'ok' });
    return;
  }
  sendJson(response, 404, { code: 'NOT_FOUND' });
});

const server = createHttpsServer(
  {
    cert: readFileSync(certPath),
    key: readFileSync(keyPath),
  },
  async (request, response) => {
    const url = new URL(request.url ?? '/', `https://${request.headers.host}`);

    try {
      if (request.method === 'GET' && url.pathname === '/health') {
        sendJson(response, 200, { status: 'ok' });
        return;
      }

      if (request.method === 'POST' && url.pathname === '/admin/reset-state') {
        resetState();
        sendJson(response, 200, { status: 'ok' });
        return;
      }

      if (request.method === 'POST' && url.pathname === '/admin/reset-staff-account') {
        resetStaffAccount();
        sendJson(response, 200, { status: 'ok' });
        return;
      }

      if (request.method === 'POST' && url.pathname === '/verify') {
        const body = await readJson(request);
        const account = accountsByEmail.get(body.email);
        if (!account || account.password !== body.password) {
          sendJson(response, 401, { success: false, rejected: true });
          return;
        }
        sendJson(response, 200, {
          success: true,
          rejected: false,
          account_id: account.accountId,
        });
        return;
      }

      if (request.method === 'GET' && url.pathname.startsWith('/accounts/')) {
        const accountId = decodeURIComponent(url.pathname.replace('/accounts/', ''));
        const account = accountsById.get(accountId);
        if (!account) {
          sendJson(response, 404, { status: 'missing', enabled: false, eligible: false });
          return;
        }
        sendJson(response, 200, {
          status: account.status,
          enabled: account.enabled,
          eligible: account.eligible,
          account_id: account.accountId,
        });
        return;
      }

      sendJson(response, 404, { code: 'NOT_FOUND' });
    } catch (error) {
      sendJson(response, 500, { code: 'E2E_PROVIDER_ERROR', detail: String(error) });
    }
  },
);

server.listen(port, '127.0.0.1', () => {
  process.stdout.write(`e2e identity provider listening on https://127.0.0.1:${port}\n`);
});

healthServer.listen(healthPort, '127.0.0.1', () => {
  process.stdout.write(`e2e identity provider health listening on http://127.0.0.1:${healthPort}\n`);
});
