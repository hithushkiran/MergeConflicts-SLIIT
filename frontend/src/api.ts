export type Json = null | boolean | number | string | Json[] | { [key: string]: Json };
type Obj = Record<string, unknown>;
export type Environment = 'demo' | 'candidate';
export type RunStatus = 'queued' | 'running' | 'awaiting_approval' | 'interrupted' | 'cancelling' | 'cancelled' | 'succeeded' | 'rejected' | 'escalated' | 'budget_exhausted';
export interface Run { run_id: string; case_id: string; source_revision: number; environment: Environment; status: RunStatus; phase: string; error: string | null; backend_mode: string; model_mode: string }
export interface Overview { backend_mode: string; model_mode: string; mutation_busy: boolean; active_run: Run | null }
export interface EnvironmentState { environment: Environment; revision: number; case_id: string | null; phase: string; readiness?: Json }
export interface Patient { id: string; name: string }
export interface Order { order_id: string; patient_id: string; status: string; last_error: string | null; requested_sequence: number; raw: Json }
export interface Case { case_id: string; title: string; status: string; revision: number }
export interface Activity { sequence: number; event_id: string; run_id: string; created_at: string; kind: string; phase?: string; status?: string; error?: string | null }
export interface Evidence { evidence_id: string; source: string; summary: string; fact: { kind: string; [key: string]: Json }; created_at: string; raw: Json }
export interface Finding { summary: string; status: string; evidence_ids: string[]; uncertainty: string[]; missing_information: string[]; raw: Json }
export interface Action { action_id: string; operation: string; target: string; expected_effect: string; preconditions: string[]; evidence_ids: string[]; arguments: Json }
export interface Plan { plan_hash: string; plan_revision: number; source_revision: number; policy_version: string; actions: Action[]; uncertainty: string[]; raw: Json }
export interface Review { review_id: string; raw: Json }
export interface Decision { approval_id: string; status: 'approved' | 'rejected' | 'invalidated'; raw: Json }
export interface PlanView { plan: Plan | null; review: Review | null; decision: Decision | null; diff: Json }
export interface Check { status: 'passed' | 'failed' | 'inconclusive' | 'unchecked'; mandatory: boolean; evidence_id: string; details: Json }
export interface Measurement { mode: string; evaluation_id: string; plan_hash: string; plan_revision: number; checks: Record<string, Check> }
export interface Validation { validation: Measurement | null; execution: Json; post_checks: Json; journal: Json[] }
export const terminal = new Set<RunStatus>(['cancelled', 'succeeded', 'rejected', 'escalated', 'budget_exhausted']);
const statuses = new Set<RunStatus>(['queued', 'running', 'awaiting_approval', 'interrupted', 'cancelling', ...terminal]);
export function obj(value: unknown): Obj { if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('Unexpected API response'); return value as Obj; }
function str(value: unknown): string { if (typeof value !== 'string') throw new Error('Unexpected API response'); return value; }
function num(value: unknown): number { if (typeof value !== 'number' || !Number.isFinite(value)) throw new Error('Unexpected API response'); return value; }
function list(value: unknown): unknown[] { if (!Array.isArray(value)) throw new Error('Unexpected API response'); return value; }
const strings = (value: unknown): string[] => list(value).map(str);
const raw = (value: unknown): Json => value as Json;
export function decodeRun(value: unknown): Run {
  const d = obj(value), status = str(d.status) as RunStatus;
  if (!statuses.has(status)) throw new Error('Unknown run state; controls are locked');
  return { run_id: str(d.run_id), case_id: str(d.case_id), source_revision: num(d.source_revision), environment: str(d.environment) as Environment,
    status, phase: str(d.phase), error: d.error == null ? null : str(d.error), backend_mode: str(d.backend_mode), model_mode: str(d.model_mode) };
}
export function decodeOverview(value: unknown): Overview {
  const d = obj(value);
  if (typeof d.mutation_busy !== 'boolean') throw new Error('Operator API unavailable; check the Vite API target');
  return { backend_mode: str(d.backend_mode), model_mode: str(d.model_mode), mutation_busy: d.mutation_busy, active_run: d.active_run ? decodeRun(d.active_run) : null };
}
export const decodeEnvironments = (v: unknown): EnvironmentState[] => list(v).map(value => {
  const d = obj(value); return { environment: str(d.environment) as Environment, revision: num(d.revision), case_id: d.case_id == null ? null : str(d.case_id), phase: str(d.phase), readiness: raw(d.readiness) };
});
export const decodePatients = (v: unknown): Patient[] => list(v).map(value => {
  const d = obj(value); const first = Array.isArray(d.name) && d.name.length ? obj(d.name[0]) : {};
  const name = typeof first.text === 'string' ? first.text : [...(Array.isArray(first.given) ? first.given.map(str) : []), ...(typeof first.family === 'string' ? [first.family] : [])].join(' ');
  return { id: str(d.id), name: name || str(d.id) };
});
export const decodeCases = (v: unknown): Case[] => list(v).map(value => { const d = obj(value); return { case_id: str(d.case_id), title: str(d.title), status: str(d.status), revision: num(d.revision) }; });
export function decodeOrder(value: unknown): Order {
  let d = obj(value); if (d.body) d = obj(d.body); if (d.order) d = obj(d.order);
  return { order_id: str(d.order_id), patient_id: str(d.patient_id), status: str(d.status), last_error: d.last_error == null ? null : str(d.last_error), requested_sequence: num(d.requested_sequence), raw: raw(d) };
}
export const decodeOrders = (v: unknown): Order[] => (Array.isArray(v) ? v : list(obj(v).items)).map(decodeOrder);
export function decodeEvents(value: unknown): { events: Activity[]; next_cursor: number } {
  const d = obj(value); return { next_cursor: num(d.next_cursor), events: list(d.events).map(value => {
    const e = obj(value); return { sequence: num(e.sequence), event_id: str(e.event_id), run_id: str(e.run_id), created_at: str(e.created_at), kind: str(e.kind),
      phase: e.phase == null ? undefined : str(e.phase), status: e.status == null ? undefined : str(e.status), error: e.error == null ? null : str(e.error) };
  }) };
}
export function decodeFindings(value: unknown): Record<'security' | 'workflow', Finding | null> {
  const d = obj(value); const role = (key: string): Finding | null => {
    if (!d[key]) return null; const f = obj(obj(d[key]).finding);
    return { summary: str(f.summary), status: str(f.status), evidence_ids: strings(f.evidence_ids), uncertainty: strings(f.uncertainty), missing_information: strings(f.missing_information), raw: raw(d[key]) };
  }; return { security: role('security'), workflow: role('workflow') };
}
export function decodePlan(value: unknown): PlanView {
  const d = obj(value), proposal = obj(d.plan), manual = proposal.manual ? obj(proposal.manual) : null;
  let plan: Plan | null = null;
  if (manual) {
    const p = obj(manual.plan);
    plan = { plan_hash: str(p.plan_hash), plan_revision: num(p.plan_revision), source_revision: num(p.source_revision), policy_version: String(p.policy_version), uncertainty: strings(proposal.uncertainty), raw: raw(proposal),
      actions: list(manual.actions).map(value => { const a = obj(value); return { action_id: str(a.action_id), operation: str(a.operation), target: str(a.target), expected_effect: str(a.expected_effect),
        preconditions: strings(a.preconditions), evidence_ids: strings(a.evidence_ids), arguments: raw(a.arguments) }; }) };
  }
  const review = d.review && obj(d.review).review_id ? { review_id: str(obj(d.review).review_id), raw: raw(d.review) } : null;
  return { plan, review, decision: d.decision ? decodeDecision(d.decision) : null, diff: raw(d.diff ?? null) };
}
export function decodeDecision(value: unknown): Decision {
  const d = obj(value), status = str(d.status);
  if (!['approved', 'rejected', 'invalidated'].includes(status)) throw new Error('Invalid approval response');
  return { approval_id: str(d.approval_id), status: status as Decision['status'], raw: raw(d) };
}
export function decodeValidation(value: unknown): Validation {
  const d = obj(value); let validation: Measurement | null = null;
  if (d.validation) {
    const m = obj(d.validation), checks: Record<string, Check> = {};
    for (const [key, value] of Object.entries(obj(m.checks))) {
      const c = obj(value), status = str(c.status);
      if (!['passed', 'failed', 'inconclusive', 'unchecked'].includes(status) || typeof c.mandatory !== 'boolean') throw new Error('Invalid verification response');
      checks[key] = { status: status as Check['status'], mandatory: c.mandatory, evidence_id: str(c.evidence_id), details: raw(c.details) };
    }
    validation = { mode: str(m.mode), evaluation_id: str(m.evaluation_id), plan_hash: str(m.plan_hash), plan_revision: num(m.plan_revision), checks };
  }
  return { validation, execution: raw(d.execution ?? null), post_checks: raw(d.post_checks ?? null), journal: list(d.journal).map(raw) };
}
export const decodeEvidence = (v: unknown): Evidence[] => list(v).map(value => {
  const d = obj(value), fact = obj(d.fact); return { evidence_id: str(d.evidence_id), source: str(d.source), summary: str(d.summary), created_at: str(d.created_at), fact: { ...raw(fact) as Record<string, Json>, kind: str(fact.kind) }, raw: raw(d) };
});

export class Api {
  constructor(private readonly token: string) {}
  async response(path: string, signal: AbortSignal, body?: unknown): Promise<Response> {
    const response = await fetch(`/api/operator${path}`, { method: body === undefined ? 'GET' : 'POST', cache: 'no-store',
      headers: { Authorization: `Bearer ${this.token}`, ...(body === undefined ? {} : { 'Content-Type': 'application/json' }) },
      body: body === undefined ? undefined : JSON.stringify(body), signal: AbortSignal.any([signal, AbortSignal.timeout(120000)]) });
    if (!response.ok) {
      let code = `HTTP ${response.status}`, correlation = '';
      try { const d = obj(await response.json()); code = str(d.error); correlation = str(d.correlation_id); } catch { /* No raw server error text. */ }
      throw new Error(`${code}${correlation ? ` · correlation ${correlation}` : ''}`);
    }
    return response;
  }
  async call<T>(path: string, decode: (v: unknown) => T, signal: AbortSignal, body?: unknown): Promise<T> { return decode(await (await this.response(path, signal, body)).json()); }
}
