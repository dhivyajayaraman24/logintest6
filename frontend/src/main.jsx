import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';

export function App() {
  return (
    <main>
      <h1>logintest3</h1>
    </main>
  );
}

const rootElement = document.getElementById('root');

if (rootElement !== null) {
  createRoot(rootElement).render(
    <StrictMode>
      <App />
    </StrictMode>,
  );
}
