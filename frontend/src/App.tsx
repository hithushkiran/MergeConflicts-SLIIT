import { useEffect, useMemo, useRef, useState } from 'react';
import { Api, type Activity, type Case, type Decision, type Environment, type EnvironmentState, type Evidence, type Json, type Order, type Overview, type Patient, decodeCases, decodeDecision, decodeEnvironments, decodeOrder, decodeOrders, decodeOverview, decodePatients, decodeRun, obj, terminal } from './api';
import { useRun } from './useRun';

const tabs = ['Overview', 'Lab workflow', 'Case & run', 'Plan & approval', 'Evidence'] as const;
type Tab = typeof tabs[number];
const show = (value: unknown) => JSON.stringify(value, null, 2) ?? 'Not available';
const stamp = (value: string) => new Date(value).toLocaleString();
const uuid = /^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i;
function Data({ value, label = 'View details' }: { value: unknown; label?: string }) { return <details><summary>{label}</summary><pre>{show(value)}</pre></details>; }
function Badge({ value }: { value: string }) { return <span className={`badge state-${value}`}>{value.replaceAll('_', ' ')}</span>; }

export default function App() {
  const [api, setApi] = useState<Api | null>(null), [credential, setCredential] = useState('');
  const [overview, setOverview] = useState<Overview | null>(null), [envs, setEnvs] = useState<EnvironmentState[]>([]);
  const [environment, setEnvironment] = useState<Environment>('demo'), [tab, setTab] = useState<Tab>('Overview');
  const [health, setHealth] = useState('checking'), [busy, setBusy] = useState(''), [error, setError] = useState(''), [notice, setNotice] = useState('');
  const [patients, setPatients] = useState<Patient[]>([]), [patient, setPatient] = useState(''), [orders, setOrders] = useState<Order[]>([]), [order, setOrder] = useState<Order | null>(null), [report, setReport] = useState<Json>(null);
  const [cases, setCases] = useState<Case[]>([]), [fixture, setFixture] = useState('dev02');
  const [runId, setRunId] = useState<string | null>(null), [resumeId, setResumeId] = useState(''), [pulse, setPulse] = useState(0), [focusId, setFocusId] = useState('');
  const [decision, setDecision] = useState<Decision | null>(null), [lastRefresh, setLastRefresh] = useState('');
  const operation = useRef<AbortController | null>(null), submitKey = useRef<string | null>(null), mounted = useRef(true);
  const view = useRun(api, runId, pulse);
  const selected = envs.find(e => e.environment === environment);
  const locked = !!busy || !!overview?.mutation_busy || !!view.run && !terminal.has(view.run.status);
  const simulation = overview?.backend_mode === 'offline-simulation';
  const activeRun = overview?.active_run;
  const savedDecision = decision ?? view.plan?.decision;

  useEffect(() => { mounted.current = true; return () => { mounted.current = false; operation.current?.abort(); }; }, []);
  useEffect(() => {
    const c = new AbortController(); setHealth('checking');
    void fetch('/api/health', { signal: AbortSignal.any([c.signal, AbortSignal.timeout(5000)]), cache: 'no-store' })
      .then(async r => { if (!r.ok || obj(await r.json()).status !== 'ok') throw Error(); if (!c.signal.aborted) setHealth('reachable'); })
      .catch(() => { if (!c.signal.aborted) setHealth('unavailable'); });
    return () => c.abort();
  }, [pulse]);

  async function refresh(a: Api, signal: AbortSignal) {
    const [o, environments] = await Promise.all([a.call('/status', decodeOverview, signal), a.call('/environments', decodeEnvironments, signal)]);
    if (signal.aborted) return;
    setOverview(o); setEnvs(environments); setLastRefresh(new Date().toLocaleTimeString());
    if (o.active_run) setRunId(current => current ?? o.active_run!.run_id);
  }
  useEffect(() => {
    if (!api) return;
    const c = new AbortController(); let timer: ReturnType<typeof setTimeout>;
    const poll = async () => { try { await refresh(api, c.signal); } catch (e) { if (!c.signal.aborted) setError(message(e)); } if (!c.signal.aborted) timer = setTimeout(poll, 20000); };
    void poll(); return () => { c.abort(); clearTimeout(timer); };
    // A new active run is followed by useRun, without restarting this health poll.
  }, [api, environment]);
  useEffect(() => {
    if (!api) return;
    const c = new AbortController();
    void Promise.all([api.call(`/environments/${environment}/patients`, decodePatients, c.signal), api.call(`/cases?environment=${environment}`, decodeCases, c.signal)])
      .then(([p, cases]) => { if (!c.signal.aborted) { setPatients(p); setPatient(p[0]?.id ?? ''); setCases(cases); } })
      .catch(e => { if (!c.signal.aborted) setError(message(e)); });
    return () => c.abort();
  }, [api, environment, selected?.case_id]);
  useEffect(() => {
    if (!api || !view.run) return;
    const c = new AbortController();
    void api.call('/status', decodeOverview, c.signal).then(o => { if (!c.signal.aborted) setOverview(o); }).catch(() => { /* Poll errors remain visible in the run view. */ });
    return () => c.abort();
  }, [api, view.run?.status]);
  useEffect(() => { setDecision(null); setFocusId(''); }, [runId]);
  useEffect(() => {
    if (!focusId || tab !== 'Evidence') return;
    const frame = requestAnimationFrame(() => document.getElementById(`evidence-${focusId}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' }));
    return () => cancelAnimationFrame(frame);
  }, [focusId, tab, view.evidence]);

  function message(e: unknown) { return e instanceof Error && e.name !== 'AbortError' ? e.message : 'Request interrupted. Refresh status before retrying a mutation.'; }
  async function act(label: string, work: (signal: AbortSignal) => Promise<void>) {
    if (operation.current) return;
    const c = new AbortController(); operation.current = c; setBusy(label); setError(''); setNotice('');
    try { await work(c.signal); } catch (e) { if (!c.signal.aborted && mounted.current) setError(message(e)); }
    finally { if (mounted.current && !c.signal.aborted) setBusy(''); if (operation.current === c) operation.current = null; }
  }
  async function connect(token: string) {
    if (!/^[A-Za-z0-9_-]{43}$/.test(token)) { setError('Choose the operator-only control.json file or enter its operator credential.'); return; }
    await act('Connecting', async signal => { const a = new Api(token); const o = await a.call('/status', decodeOverview, signal); setApi(a); setOverview(o); setCredential(''); setRunId(o.active_run?.run_id ?? null); setNotice('Operator connected. Credential stays in memory.'); });
  }
  function disconnect() { operation.current?.abort(); operation.current = null; setBusy(''); setApi(null); setCredential(''); setOverview(null); setRunId(null); setEnvs([]); setPatients([]); setCases([]); setOrder(null); setOrders([]); setReport(null); setError(''); setNotice('Disconnected.'); }
  async function fileCredential(file?: File) {
    if (!file) return;
    try { const data = obj(JSON.parse(await file.text())); if (Object.keys(data).some(k => k !== 'operator') || typeof data.operator !== 'string') throw Error(); await connect(data.operator); }
    catch { setError('Use control.json containing only the operator credential. Administrator or verification files are not accepted.'); }
  }
  function refs(ids: string[]) { return <span className="refs">{ids.map(id => <button className="link" key={id} title={id} onClick={() => { setFocusId(id); setTab('Evidence'); }}>Evidence {id.slice(0, 8)}</button>)}</span>; }
  async function scenario(reset: boolean) {
    if (!api) return;
    await act(reset ? 'Resetting incident' : 'Loading incident', async signal => {
      await api.call(`/environments/${environment}/scenario/${reset ? 'reset' : 'load'}`, obj, signal, reset ? {} : { fixture });
      setOrder(null); setReport(null); submitKey.current = null; await refresh(api, signal);
      setCases(await api.call(`/cases?environment=${environment}`, decodeCases, signal)); setNotice(reset ? 'Selected incident baseline reset.' : 'Synthetic incident loaded.');
    });
  }
  async function start() {
    if (!api || !selected?.case_id) return;
    await act('Starting run', async signal => { const r = await api.call('/runs', decodeRun, signal, { case_id: selected.case_id, source_revision: selected.revision, environment: 'demo', model_mode: 'offline' }); setRunId(r.run_id); setTab('Case & run'); setOverview(o => o ? { ...o, mutation_busy: true, active_run: r } : o); });
  }
  async function decide(reject: boolean) {
    if (!api || !runId || !view.plan?.plan || !view.plan.review) return;
    const { plan, review } = view.plan;
    await act(reject ? 'Rejecting revision' : 'Approving revision', async signal => {
      const d = await api.call(`/runs/${runId}/${reject ? 'reject' : 'approve'}`, decodeDecision, signal, { review_id: review.review_id, plan_hash: plan.plan_hash, plan_revision: plan.plan_revision });
      setDecision(d); setPulse(p => p + 1); await refresh(api, signal); setNotice(reject ? 'Revision rejected. No execution authorized.' : 'Exact revision approved. Resume is a separate operator action.');
    });
  }
  async function resume() {
    if (!api || !runId) return;
    await act('Resuming run', async signal => {
      await api.call(`/runs/${runId}/resume`, decodeRun, signal, savedDecision?.status === 'approved' ? { approval_id: savedDecision.approval_id } : {});
      setPulse(p => p + 1); await refresh(api, signal);
    });
  }
  const measurement = view.validation?.validation;
  const mandatory = Object.values(measurement?.checks ?? {}).filter(c => c.mandatory);
  const approvable = !!view.plan?.review && !!view.plan.plan && !!measurement && mandatory.length === 15 && mandatory.every(c => c.status === 'passed') &&
    measurement.plan_hash === view.plan.plan.plan_hash && measurement.plan_revision === view.plan.plan.plan_revision &&
    (view.run?.status === 'awaiting_approval' || view.run?.status === 'interrupted') && !view.error && !savedDecision;

  return <>
    <header className="topbar"><a className="brand" href="#" onClick={e => { e.preventDefault(); setTab('Overview'); }}><span className="brand-mark">+</span><span>CareContinuity<small>Hospital operations · synthetic development</small></span></a>
      <div className="header-right"><Badge value={health} />{api && <button className="secondary" onClick={disconnect}>Disconnect</button>}</div></header>
    <main>
      <div className="page-heading"><div><p className="eyebrow">Operator workspace</p><h1>Continuity, with evidence.</h1><p>Follow a lab order, investigate an incident, and review the exact response before execution.</p></div>{overview && <div className="mode"><strong>Models: {overview.model_mode}</strong><span>{simulation ? 'Offline simulation' : 'Local Docker stack'}</span></div>}</div>
      {error && <div role="alert" className="alert error"><strong>Request failed</strong><p>{error}</p><small>Last received values may be stale. Refresh status before retrying.</small></div>}
      {notice && <div role="status" className="alert notice">{notice}</div>}
      {!api ? <section className="login card"><p className="eyebrow">Local operator access</p><h2>Connect to the operator API</h2><p>Select your local <code>control.json</code>. Only the operator credential is accepted; it stays in memory and is cleared when this view closes.</p>
        <label className="file-label">Operator credential file<input type="file" accept=".json,application/json" disabled={!!busy} onChange={e => { void fileCredential(e.target.files?.[0]); e.target.value = ''; }} /></label>
        <details><summary>Enter operator credential instead</summary><form onSubmit={e => { e.preventDefault(); void connect(credential); }}><label>Operator credential<input type="password" autoComplete="off" value={credential} onChange={e => setCredential(e.target.value)} /></label><button disabled={!!busy || !credential}>Connect</button></form></details><p className="muted">No provider key is needed. The API is reached through the Vite development proxy.</p></section> : <>
        <div className={`mode-banner ${simulation ? 'simulation' : ''}`}><strong>{simulation ? 'Simulation is selected' : 'Docker hospital services selected'}</strong><span>{simulation ? 'Hospital observations are simulated; SQLite graph, approvals and journals are real local records. These approvals cannot authorize Docker.' : 'Clinical requests go through the local gateway. Model responses remain offline.'}</span></div>
        <div className="toolbar"><nav aria-label="Workspace">{tabs.map(t => <button key={t} className={tab === t ? 'selected' : ''} aria-current={tab === t ? 'page' : undefined} onClick={() => setTab(t)}>{t}</button>)}</nav>
          <label className="inline">Environment<select aria-label="Environment" disabled={!!busy} value={environment} onChange={e => { setEnvironment(e.target.value as Environment); setOrder(null); setReport(null); setOrders([]); submitKey.current = null; }}>{['demo', 'candidate'].map(e => <option key={e}>{e}</option>)}</select></label></div>
        {busy && <p role="status" className="working">{busy}…</p>}
        {tab === 'Overview' && <>
          <div className="section-heading"><div><h2>Environment health</h2><p className="muted">Last received {lastRefresh || 'pending'} · explicit refresh checks the services again.</p></div><button className="secondary" disabled={!!busy} onClick={() => void act('Checking environment health', s => refresh(api, s))}>Refresh health</button></div>
          <div className="grid two">{envs.map(e => <section className="card" key={e.environment}><div className="card-heading"><h3>{e.environment}</h3><Badge value={e.phase} /></div><dl><dt>Revision</dt><dd>{e.revision}</dd><dt>Case</dt><dd className="mono">{e.case_id || 'No loaded incident'}</dd><dt>Service health</dt><dd>{e.readiness ? 'Latest API observations below' : 'Not probed in simulation'}</dd></dl>{e.readiness && <Data value={e.readiness} label="Gateway and service observations" />}</section>)}</div>
          <section className="card"><h3>Current run</h3>{activeRun ? <><Badge value={activeRun.status} /><p className="mono">{activeRun.run_id}</p><button onClick={() => { setRunId(activeRun!.run_id); setTab('Case & run'); }}>Follow active run</button></> : <p>No active run reported by the API.</p>}{overview?.mutation_busy && <p className="muted">A mutation lease is held. Reset, order writes and a second run are disabled until safe release.</p>}</section>
          <section className="card"><h3>Service dependencies</h3><Topology evidence={view.evidence} onEvidence={id => { setFocusId(id); setTab('Evidence'); }} /></section>
        </>}
        {tab === 'Lab workflow' && <div className="grid two"><section className="card"><p className="eyebrow">One synthetic lab pathway</p><h2>Submit an order</h2><p>Hemoglobin · CC-SYNTH-HGB</p>{simulation && <p className="alert">Normal order processing requires the stack backend. Simulation does not invent clinical results.</p>}
          <label>Patient<select disabled={locked || simulation} value={patient} onChange={e => { setPatient(e.target.value); submitKey.current = null; setOrder(null); setReport(null); }}>{patients.map(p => <option key={p.id} value={p.id}>{p.name} · {p.id}</option>)}</select></label>
          <button disabled={locked || simulation || !patient || !!order} onClick={() => void act('Submitting synthetic order', async signal => { submitKey.current ??= crypto.randomUUID(); const value = await api.call(`/environments/${environment}/orders`, decodeOrder, signal, { patient_id: patient, idempotency_key: submitKey.current }); setOrder(value); setReport(null); setNotice('Order submitted. Process it to request a synthetic result.'); })}>Submit synthetic order</button>
          <p className="muted">A timed-out submission keeps the same idempotency key for retry. No automatic mutation retries.</p>
          <button className="secondary" disabled={locked || simulation} onClick={() => void act('Reading orders', async signal => { setOrders(await api.call(`/environments/${environment}/orders`, decodeOrders, signal)); })}>Refresh orders</button>
          {orders.length > 0 && <label>Open existing order<select aria-label="Existing order" value={order?.order_id ?? ''} onChange={e => { setOrder(orders.find(o => o.order_id === e.target.value) ?? null); setReport(null); }}><option value="">Select an order</option>{orders.map(o => <option key={o.order_id} value={o.order_id}>{o.status} · {o.order_id}</option>)}</select></label>}
        </section><section className="card"><h2>Order & result</h2>{!order ? <p className="muted">Submit or select an actual order to see its status and linked report.</p> : <><Badge value={order.status} /><p className="mono">{order.order_id}</p><p>Patient <code>{order.patient_id}</code></p>{order.last_error && <p role="alert" className="error-text">{order.last_error}</p>}
          <div className="actions"><button disabled={locked || simulation || order.status === 'completed'} onClick={() => void act('Processing synthetic order', async signal => { setOrder(await api.call(`/environments/${environment}/orders/${order.order_id}/process`, decodeOrder, signal, { message_sequence: Math.max(1, order.requested_sequence) })); })}>Process pending order</button>
          <button className="secondary" disabled={!!busy} onClick={() => void act('Reading report', async signal => { setOrder(await api.call(`/environments/${environment}/orders/${order.order_id}`, decodeOrder, signal)); const value = await api.call(`/environments/${environment}/orders/${order.order_id}/report`, obj, signal); if (value.status !== 200) { setReport(null); throw new Error(`Report pending or unavailable (gateway HTTP ${String(value.status)}).`); } setReport(value.body as Json); })}>Read result</button>
          <button className="secondary" disabled={!!busy} onClick={() => { setOrder(null); setReport(null); submitKey.current = null; }}>New order</button></div>
          {report ? <><h3>Persisted report</h3><ReportSummary value={report} /><Data value={report} label="Patient, order, value, unit and linked FHIR records" /></> : <p className="muted">No report read yet. A pending or failed order is not a result.</p>}</>}</section></div>}
        {tab === 'Case & run' && <>
          <div className="grid two"><section className="card"><h2>Incident controls</h2><p>Deterministic development fixtures, using synthetic records only.</p><label>Incident<select value={fixture} disabled={locked} onChange={e => setFixture(e.target.value)}><option value="dev02">Shared integration incident</option>{!simulation && <><option value="dev01">Workstation incident</option><option value="dev03">Connector availability incident</option></>}</select></label>
            <div className="actions"><button disabled={locked || selected?.phase === 'loaded'} onClick={() => void scenario(false)}>Load incident</button><button className="secondary" disabled={locked || !selected?.case_id} onClick={() => void scenario(true)}>Reset incident</button></div>
            <dl><dt>Selected case</dt><dd className="mono">{selected?.case_id || 'None'}</dd><dt>Source revision</dt><dd>{selected?.revision ?? 'Pending'}</dd></dl>
            <button disabled={locked || environment !== 'demo' || !selected?.case_id || selected.phase !== 'loaded' || overview?.model_mode !== 'offline'} onClick={() => void start()}>Start offline run</button>
            <p className="muted">One mutating run across both environments. Server checks enforce conflicts and source revisions.</p>{cases.length > 0 && <Data value={cases} label="Case records from the API" />}
          </section><section className="card"><h2>Run control</h2>{view.run ? <><Badge value={view.run.status} /><p className="mono">{view.run.run_id}</p><dl><dt>Current phase</dt><dd>{view.run.phase}</dd><dt>Source revision</dt><dd>{view.run.source_revision}</dd><dt>Model mode</dt><dd>{view.run.model_mode}</dd></dl>{view.run.error && <p className="error-text">{view.run.error}</p>}<div className="actions"><button className="danger" disabled={!!busy || terminal.has(view.run.status) || view.run.status === 'cancelling'} onClick={() => void act('Cancelling run', async signal => { await api.call(`/runs/${runId}/cancel`, decodeRun, signal, {}); setPulse(p => p + 1); await refresh(api, signal); })}>Cancel run</button><button className="secondary" disabled={!!busy} onClick={() => { setTab('Plan & approval'); }}>Review plan</button></div></> : <p className="muted">Start a run or follow one by its ID. Pending findings and checks stay pending.</p>}
            <form onSubmit={e => { e.preventDefault(); if (uuid.test(resumeId)) { setRunId(resumeId); setPulse(p => p + 1); } }}><label>Follow run ID<input value={resumeId} placeholder="Run UUID" onChange={e => setResumeId(e.target.value)} /></label><button className="secondary" disabled={!uuid.test(resumeId) || !!busy}>Follow run</button></form>
          </section></div>
          <RunErrors error={view.error} received={view.received} />
          <div className="grid two">{(['security', 'workflow'] as const).map(role => <section className="card" key={role}><p className="eyebrow">Investigator</p><h3>{role === 'security' ? 'Security investigator' : 'Workflow analyst'}</h3>{view.findings[role] ? <><Badge value={view.findings[role]!.status} /><p>{view.findings[role]!.summary}</p>{refs(view.findings[role]!.evidence_ids)}<h4>Uncertainty</h4><ul>{view.findings[role]!.uncertainty.map(text => <li key={text}>{text}</li>)}</ul><h4>Missing information</h4>{view.findings[role]!.missing_information.length ? <ul>{view.findings[role]!.missing_information.map(t => <li key={t}>{t}</li>)}</ul> : <p>None declared.</p>}<Data value={view.findings[role]!.raw} label="Claims, dependencies and messages" /></> : <p className="muted">Pending — no accepted finding returned yet.</p>}</section>)}</div>
          <section className="card"><h2>Event timeline</h2><p className="muted">Incremental sequence polling · source timestamps · last received {view.received || 'pending'}</p><Timeline events={view.events} /></section>
        </>}
        {tab === 'Plan & approval' && <>
          <RunErrors error={view.error} received={view.received} />
          <section className="card"><div className="card-heading"><h2>Exact candidate plan</h2>{view.run && <Badge value={view.run.status} />}</div>{view.plan?.plan ? <>
            <dl><dt>Plan revision</dt><dd><strong>{view.plan.plan.plan_revision}</strong></dd><dt>Source revision</dt><dd>{view.plan.plan.source_revision}</dd><dt>Policy version</dt><dd>{view.plan.plan.policy_version}</dd><dt>Exact hash</dt><dd className="mono">{view.plan.plan.plan_hash}</dd><dt>Review</dt><dd className="mono">{view.plan.review?.review_id || 'Pending verification and review'}</dd></dl>
            <ol className="plan-actions">{view.plan.plan.actions.map(a => <li key={a.action_id}><strong>{a.operation.replaceAll('_', ' ')} · {a.target}</strong><p>{a.expected_effect}</p><p className="muted">Preconditions: {a.preconditions.join(', ')}</p>{refs(a.evidence_ids)}<Data value={a.arguments} label="Exact arguments" /></li>)}</ol>
            <h3>Tested diff</h3>{view.plan.diff ? <Data value={view.plan.diff} label="Before and after for each action" /> : <p className="muted">Pending — no reviewed diff available.</p>}<h3>Uncertainty & recovery</h3><ul>{view.plan.plan.uncertainty.map(t => <li key={t}>{t}</li>)}</ul><Data value={view.plan.plan.raw} label="Full typed plan and recovery path" />
          </> : <p className="muted">Pending — no typed plan returned yet.</p>}</section>
          <section className="card"><h2>Independent validation</h2>{measurement ? <><p>{measurement.mode === 'offline-simulation' ? 'Simulated hospital checks — not Docker verification.' : 'Real stack observations.'}</p><p className="mono">Evaluation {measurement.evaluation_id}</p><div className="table-scroll"><table><thead><tr><th>Mandatory check</th><th>Observed status</th><th>Evidence</th></tr></thead><tbody>{Object.entries(measurement.checks).map(([name, c]) => <tr key={name}><td>{name}{!c.mandatory && ' (optional)'}</td><td><Badge value={c.status} /></td><td><Data value={{ evidence_id: c.evidence_id, details: c.details }} label={`Inspect ${name}`} /></td></tr>)}</tbody></table></div></> : <p className="muted">Pending — failed, omitted or inconclusive checks cannot authorize execution.</p>}</section>
          <section className="card"><h2>Operator decision</h2><p>Approval binds this case, exact plan revision/hash and validation evidence. The server rechecks all bindings before execution.</p>{savedDecision && <p>Stored decision: <Badge value={savedDecision.status} /> <code>{savedDecision.approval_id}</code></p>}
            <div className="actions"><button disabled={!!busy || !approvable} onClick={() => void decide(false)}>Approve revision {view.plan?.plan?.plan_revision ?? '—'}</button><button className="danger" disabled={!!busy || !view.plan?.review || !!savedDecision || !['awaiting_approval', 'interrupted'].includes(view.run?.status ?? '') || !!view.error} onClick={() => void decide(true)}>Reject revision</button>
              <button className="secondary" disabled={!!busy || !view.run || !['awaiting_approval', 'interrupted', 'succeeded'].includes(view.run.status) || !!view.error || (savedDecision?.status !== 'approved' && view.run.status !== 'interrupted')} onClick={() => void resume()}>Resume approved plan</button></div>
            <p className="muted">Interrupted work can be explicitly blocked by checkpoint/journal checks. Restrictions are retained on partial or failed execution.</p>
          </section>
          <section className="card"><h2>Execution outcome</h2>{view.validation?.execution ? <><Data value={view.validation.execution} label="Actual execution receipt" /><Data value={view.validation.post_checks} label="Mandatory post-change checks" /></> : <p className="muted">{view.run?.status === 'rejected' ? 'Rejected — execution was not authorized.' : view.run && terminal.has(view.run.status) ? 'No execution receipt returned. Inspect the run status and any recorded journal; missing receipts do not prove that no action ran.' : 'Pending — no execution outcome has been returned.'}</p>}{!!view.validation?.journal.length && <Data value={view.validation.journal} label={`Action journal (${view.validation.journal.length} recorded entries)`} />}</section>
        </>}
        {tab === 'Evidence' && <>
          <section className="card"><div className="section-heading"><div><h2>Evidence & export</h2><p>Untrusted observations, displayed as data. Evidence IDs match the investigator citations.</p></div><div className="actions">{(['json', 'csv'] as const).map(format => <button className="secondary" key={format} disabled={!runId || !!busy} onClick={() => void act(`Exporting ${format.toUpperCase()}`, async signal => { const response = await api.response(`/runs/${runId}/export?format=${format}`, signal); const url = URL.createObjectURL(await response.blob()); const a = document.createElement('a'); a.href = url; a.download = `carecontinuity-${runId}.${format}`; a.click(); URL.revokeObjectURL(url); setNotice(`${format.toUpperCase()} evidence export downloaded.`); })}>Export {format.toUpperCase()}</button>)}</div></div>
            <Topology evidence={view.evidence} onEvidence={setFocusId} />
          </section><RunErrors error={view.error} received={view.received} />
          {view.evidence.length ? view.evidence.map(e => <section className={`card evidence ${focusId === e.evidence_id ? 'focused' : ''}`} id={`evidence-${e.evidence_id}`} key={e.evidence_id}><div className="card-heading"><h3>{e.summary}</h3><Badge value={e.fact.kind} /></div><p className="mono">{e.evidence_id}</p><p className="muted">{e.source} · {stamp(e.created_at)}</p><pre>{show(e.fact)}</pre><Data value={e.raw} label="Versioned evidence record" /></section>) : <section className="card"><p className="muted">Pending — evidence appears after a run captures its shared case. Test evidence is available under each validation check.</p></section>}
        </>}
        <footer>All observations come from the operator API. {lastRefresh && `Environment refresh ${lastRefresh}.`} <button className="link" onClick={() => setPulse(p => p + 1)}>Refresh run & API health</button></footer>
      </>}
    </main>
  </>;
}

function RunErrors({ error, received }: { error: string; received: string }) { return error ? <div role="alert" className="alert error"><strong>Run data unavailable</strong><p>{error}</p><p>Last received {received || 'never'}. Review controls are locked; displayed records may be stale.</p></div> : null; }
function ReportSummary({ value }: { value: Json }) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return null;
  const observation = value.observation;
  const quantity = observation && typeof observation === 'object' && !Array.isArray(observation) ? observation.valueQuantity : null;
  if (!quantity || typeof quantity !== 'object' || Array.isArray(quantity) || typeof quantity.value !== 'number' || typeof quantity.unit !== 'string') return <p>Result quantity unavailable; inspect the persisted records.</p>;
  return <div className="result-summary" aria-label="Hemoglobin result"><p>Hemoglobin · persisted observation</p><strong>{quantity.value} <span>{quantity.unit}</span></strong><p>Message sequence {String(value.sequence)} · patient {String(value.patient_id)}</p></div>;
}
function Timeline({ events }: { events: Activity[] }) { return events.length ? <ol className="timeline">{events.map(e => <li key={e.sequence}><span className="sequence">{e.sequence}</span><div><strong>{e.phase || e.kind}</strong> {e.status && <Badge value={e.status} />}<p><time dateTime={e.created_at}>{stamp(e.created_at)}</time> · {e.kind}</p>{e.error && <p className="error-text">{e.error}</p>}<small className="mono">Run {e.run_id}</small></div></li>)}</ol> : <p className="muted">No recorded activity yet.</p>; }
function Topology({ evidence, onEvidence }: { evidence: Evidence[]; onEvidence: (id: string) => void }) {
  const edges = useMemo(() => evidence.filter(e => ['declared_dependency', 'observed_dependency'].includes(e.fact.kind)), [evidence]);
  if (!edges.length) return <p className="muted">Pending — no declared or observed dependency evidence has been returned. No traffic is inferred.</p>;
  const positions: Record<string, [number, number]> = { workstation: [20, 20], clinician: [20, 125], integration: [230, 45], integration_alt: [230, 140], lab: [460, 20], fhir: [460, 125] };
  const nodes = new Set<string>(); edges.forEach(e => { if (typeof e.fact.identity_alias === 'string') nodes.add(e.fact.identity_alias); if (typeof e.fact.target === 'string') nodes.add(e.fact.target); });
  return <><div className="diagram"><svg viewBox="0 0 620 205" role="img" aria-label="Declared dependencies and observed communications"><defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="currentColor" /></marker></defs>
    {edges.map(e => { const a = positions[String(e.fact.identity_alias)], b = positions[String(e.fact.target)]; if (!a || !b) return null; return <path key={e.evidence_id} className={e.fact.kind === 'observed_dependency' ? 'observed-edge' : 'declared-edge'} d={`M${a[0] + 65} ${a[1] + 18} Q${(a[0] + b[0]) / 2} ${Math.min(a[1], b[1]) - 10} ${b[0] + 45} ${b[1] + 18}`} fill="none" markerEnd="url(#arrow)" />; })}
    {[...nodes].map(n => positions[n] && <g key={n} transform={`translate(${positions[n][0]},${positions[n][1]})`}><rect width="130" height="36" rx="7" /><text x="65" y="23" textAnchor="middle">{n}</text></g>)}
  </svg></div><p className="muted"><span className="line declared" /> Declared inventory <span className="line observed" /> Observed traffic · an observed request can have failed.</p><ul className="edge-list">{edges.map(e => <li key={e.evidence_id}><button className="link" onClick={() => onEvidence(e.evidence_id)}>{e.fact.kind === 'declared_dependency' ? 'Declared' : 'Observed'}: {String(e.fact.identity_alias)} → {String(e.fact.target)} · {String(e.fact.operation)} {e.fact.outcome ? `(${String(e.fact.outcome)})` : ''}</button></li>)}</ul></>;
}
