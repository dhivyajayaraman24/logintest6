const fs = require('node:fs');
const path = require('node:path');
const { createElement } = require('react');
const { renderToStaticMarkup } = require('react-dom/server');

const projectRoot = path.resolve(__dirname, '..');

jest.mock('react-dom/client', () => ({
  createRoot: jest.fn(() => ({
    render: jest.fn(),
  })),
}));

/**
 * feature_id: 2731ea08593f432da34b9e49cb224f2c
 * task_id: TASK-001
 * acceptance_criterion_id: AC-001
 * Verifies the frontend dev entrypoint mounts a React application.
 */
test('frontend dev entrypoint mounts React', () => {
  document.body.innerHTML = '<div id="root"></div>';

  const { createRoot } = require('react-dom/client');
  const { App } = require('./main.jsx');
  const packageJson = JSON.parse(
    fs.readFileSync(path.join(projectRoot, 'package.json'), 'utf8'),
  );
  const html = fs.readFileSync(path.join(projectRoot, 'index.html'), 'utf8');

  expect(packageJson.scripts.dev).toContain('vite');
  expect(html).toContain('<div id="root"></div>');
  expect(createRoot).toHaveBeenCalledWith(document.getElementById('root'));
  expect(renderToStaticMarkup(createElement(App))).toContain('Employee Login');
});
