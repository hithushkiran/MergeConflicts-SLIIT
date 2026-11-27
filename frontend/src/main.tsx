import { StrictMode, useCallback, useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './style.css';

type Availability = 'checking' | 'reachable' | 'unavailable';

const messages: Record<Availability, string> = {
  checking: 'Checking backend availability…',
  reachable: 'Backend reachable',
  unavailable: 'Backend unavailable',
};

function App() {
  const [availability, setAvailability] = useState<Availability>('checking');

  const checkHealth = useCallback(async (signal: AbortSignal) => {
    setAvailability('checking');
    try {
      const response = await fetch('/api/health', {
        signal: AbortSignal.any([signal, AbortSignal.timeout(5000)]),
        cache: 'no-store',
      });
      if (!response.ok) throw new Error('Health request failed');
      const body: unknown = await response.json();
      if (typeof body !== 'object' || body === null ||
          !('status' in body) || body.status !== 'ok') {
        throw new Error('Unexpected health response');
      }
      if (!signal.aborted) setAvailability('reachable');
    } catch {
      if (!signal.aborted) setAvailability('unavailable');
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void checkHealth(controller.signal);
    return () => controller.abort();
  }, [checkHealth]);

  return (
    <main>
      <p className="eyebrow">Development foundation · Block 01</p>
      <h1>CareContinuity</h1>
      <p className="intro">Hospital pathology continuity, with evidence at every step.</p>
      <section aria-labelledby="status-heading">
        <h2 id="status-heading">Control API</h2>
        <p role="status" className={`status ${availability}`}>
          <span aria-hidden="true" className="dot" />
          {messages[availability]}
        </p>
        <p>Availability reflects the latest health request. Hospital workflows and incident planning are planned for later blocks.</p>
        <button
          disabled={availability === 'checking'}
          onClick={() => void checkHealth(new AbortController().signal)}
        >
          Check again
        </button>
      </section>
      <footer>Local development shell · API process health only</footer>
    </main>
  );
}

createRoot(document.getElementById('root')!).render(
  <StrictMode><App /></StrictMode>,
);
