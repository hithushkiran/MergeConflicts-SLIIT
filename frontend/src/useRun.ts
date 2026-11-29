import { useEffect, useState } from 'react';
import { Api, type Run, type Activity, type PlanView, type Validation, type Finding, type Evidence, decodeRun, decodeEvents, decodeFindings, decodePlan, decodeValidation, decodeEvidence, terminal } from './api';

export interface RunView { run: Run | null; events: Activity[]; findings: Record<'security' | 'workflow', Finding | null>; plan: PlanView | null; validation: Validation | null; evidence: Evidence[]; error: string; received: string }
const empty = (): RunView => ({ run: null, events: [], findings: { security: null, workflow: null }, plan: null, validation: null, evidence: [], error: '', received: '' });
export function useRun(api: Api | null, runId: string | null, refresh: number) {
  const [view, setView] = useState<RunView>(empty);
  useEffect(() => {
    setView(empty());
    if (!api || !runId) return;
    const controller = new AbortController(); let timer: ReturnType<typeof setTimeout> | undefined, cursor = 0;
    const poll = async () => {
      try {
        const path = `/runs/${encodeURIComponent(runId)}`;
        const run = await api.call(path, decodeRun, controller.signal);
        const [events, findings, plan, validation, evidence] = await Promise.all([
          api.call(`/cases/${encodeURIComponent(run.case_id)}/events?after=${cursor}&limit=100`, decodeEvents, controller.signal),
          api.call(`${path}/findings`, decodeFindings, controller.signal), api.call(`${path}/plan`, decodePlan, controller.signal),
          api.call(`${path}/validation`, decodeValidation, controller.signal), api.call(`${path}/evidence`, decodeEvidence, controller.signal),
        ]);
        if (controller.signal.aborted) return;
        cursor = events.next_cursor;
        setView(previous => ({ run, findings, plan, validation, evidence, error: '', received: new Date().toLocaleTimeString(),
          events: [...previous.events, ...events.events.filter(e => e.run_id === runId && !previous.events.some(old => old.sequence === e.sequence))] }));
        if (!terminal.has(run.status) || events.events.length === 100) timer = setTimeout(poll, events.events.length === 100 ? 100 : 2500);
      } catch (error) {
        if (controller.signal.aborted) return;
        setView(previous => ({ ...previous, error: error instanceof Error ? error.message : 'Run polling unavailable' }));
        timer = setTimeout(poll, 5000);
      }
    };
    void poll();
    return () => { controller.abort(); if (timer) clearTimeout(timer); };
  }, [api, runId, refresh]);
  return view;
}
