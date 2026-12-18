const fs = require('node:fs');
const path = require('node:path');

const projectRoot = path.resolve(__dirname, '..');

/**
 * feature_id: 2731ea08593f432da34b9e49cb224f2c
 * task_id: TASK-001
 * acceptance_criterion_id: AC-001
 * Verifies the frontend dev entrypoint mounts a React application.
 */
test('frontend dev entrypoint mounts React', () => {
  const packageJson = JSON.parse(
    fs.readFileSync(path.join(projectRoot, 'package.json'), 'utf8'),
  );
  const html = fs.readFileSync(path.join(projectRoot, 'index.html'), 'utf8');
  const main = fs.readFileSync(path.join(projectRoot, 'src', 'main.jsx'), 'utf8');

  expect(packageJson.scripts.dev).toContain('vite');
  expect(html).toContain('<div id="root"></div>');
  expect(main).toContain("document.getElementById('root')");
  expect(main).toContain('createRoot(rootElement).render');
});
