"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, CheckCircle2, Clock3, ShieldCheck, Sparkles, Workflow, AlertTriangle, RefreshCw } from "lucide-react";
import { apiRequest } from "@/lib/api";

type ExecutionEvent = {
  id: number;
  event_type: string;
  message: string;
  details: Record<string, unknown>;
  actor_username: string | null;
  created_at: string;
};

type Execution = {
  id: number;
  task: number;
  task_title: string;
  agent: number;
  agent_name: string;
  requested_by_username: string;
  status: "awaiting_approval" | "queued" | "running" | "succeeded" | "failed" | "cancelled";
  execution_mode: "text" | "browser";
  tool_plan: { goal?: string; actions?: Array<Record<string, unknown>>; requires_approval?: boolean };
  input_prompt: string;
  output_text: string;
  error_message: string;
  provider: string;
  model: string;
  created_at: string;
  finished_at: string | null;
};

const statusLabel: Record<Execution["status"], string> = {
  awaiting_approval: "Awaiting approval",
  queued: "Queued",
  running: "Running",
  succeeded: "Completed",
  failed: "Failed",
  cancelled: "Cancelled",
};

export default function ApprovalsPage() {
  const router = useRouter();
  const [items, setItems] = useState<Execution[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [approvingId, setApprovingId] = useState<number | null>(null);
  const [rejectingId, setRejectingId] = useState<number | null>(null);
  const [selectedAuditId, setSelectedAuditId] = useState<number | null>(null);
  const [auditEvents, setAuditEvents] = useState<ExecutionEvent[]>([]);
  const [auditLoading, setAuditLoading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setItems(await apiRequest<Execution[]>("/executions/"));
    } catch (err) {
      const message = err instanceof Error ? err.message : "Unable to load approval requests.";
      if (message.includes("401") || message.includes("403")) router.replace("/login");
      setError(message);
    } finally {
      setLoading(false);
    }
  }, [router]);

  useEffect(() => {
    apiRequest<{ authenticated: boolean }>("/auth/me/").then(load).catch(() => router.replace("/login"));
  }, [load, router]);

  async function approve(id: number) {
    setApprovingId(id);
    setError("");
    try {
      await apiRequest<Execution>(`/executions/${id}/approve/`, {
        method: "POST",
        body: JSON.stringify({}),
      });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to approve this execution.");
    } finally {
      setApprovingId(null);
    }
  }

  async function toggleAuditTrail(id: number) {
    if (selectedAuditId === id) {
      setSelectedAuditId(null);
      setAuditEvents([]);
      return;
    }
    setSelectedAuditId(id);
    setAuditLoading(true);
    setAuditEvents([]);
    try {
      setAuditEvents(await apiRequest<ExecutionEvent[]>(`/executions/${id}/events/`));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load the execution audit trail.");
    } finally {
      setAuditLoading(false);
    }
  }

  async function reject(id: number) {
    setRejectingId(id);
    setError("");
    try {
      await apiRequest<Execution>(`/executions/${id}/reject/`, {
        method: "POST",
        body: JSON.stringify({}),
      });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to reject this execution.");
    } finally {
      setRejectingId(null);
    }
  }

  const pending = items.filter((item) => item.status === "awaiting_approval");
  const active = items.filter((item) => item.status === "queued" || item.status === "running");
  const recent = items.filter((item) => item.status !== "awaiting_approval").slice(0, 12);

  return (
    <main className="workspace-page">
      <header className="workspace-topbar">
        <Link href="/" className="back-link"><ArrowLeft size={16}/> Command centre</Link>
        <div className="workspace-top-right"><span className="environment"><i/> DEVELOPMENT</span><button className="secondary-button" onClick={load} disabled={loading}><RefreshCw size={13}/> Refresh</button></div>
      </header>
      <div className="workspace-content">
        <div className="workspace-breadcrumb">BC LABS <span>/</span> GOVERNANCE <span>/</span> APPROVALS</div>
        <div className="workspace-heading">
          <div>
            <div className="eyebrow"><ShieldCheck size={14}/> CHAIRMAN CONTROL</div>
            <h1>Approval centre</h1>
            <p>Review agent requests before work is allowed to begin.</p>
          </div>
        </div>
        <div className="workforce-stats">
          <div><span>AWAITING YOUR APPROVAL</span><b>{pending.length}</b></div>
          <div><span>IN THE EXECUTION QUEUE</span><b>{active.length}</b></div>
          <div><span>RECENTLY FINISHED / FAILED</span><b>{items.filter((item) => item.status === "succeeded" || item.status === "failed").length}</b></div>
          <div><span>ALL EXECUTIONS</span><b>{items.length}</b></div>
        </div>
        {error && <div className="registry-error">{error}</div>}
        <section className="registry-panel approval-panel">
          <div className="registry-toolbar">
            <div><h2>Requests requiring a decision</h2><p>Approving a request queues it for the background worker. It does not bypass the agent&apos;s configured permissions.</p></div>
            <span className="approval-count"><ShieldCheck size={14}/>{pending.length} pending</span>
          </div>
          {loading ? <div className="registry-empty">Loading approval requests…</div> : pending.length === 0 ? (
            <div className="registry-empty">
              <div className="registry-empty-icon"><CheckCircle2 size={22}/></div>
              <b>No pending approvals</b>
              <span>New requests from approval-required agents will appear here. You remain in control of work that needs your authorization.</span>
            </div>
          ) : (
            <div className="approval-list">
              {pending.map((item) => (
                <article className="approval-card" key={item.id}>
                  <div className="approval-card-head">
                    <div className="approval-agent"><span className="approval-agent-icon"><Sparkles size={17}/></span><div><b>{item.agent_name}</b><span>Requested by {item.requested_by_username || "Chairman"}</span></div></div>
                    <span className="approval-status"><Clock3 size={12}/> Awaiting approval</span>
                  </div>
                  <h3>{item.task_title}</h3>
                  <p className="approval-prompt">{item.input_prompt}</p>
                  {item.execution_mode === "browser" && item.tool_plan?.actions?.length ? <div className="approval-browser-plan"><div><b>PROPOSED BROWSER ACTIONS</b><span>{item.tool_plan.goal}</span></div>{item.tool_plan.actions.map((action, index) => <pre key={index}>{index + 1}. {JSON.stringify(action, null, 2)}</pre>)}</div> : null}
                  <div className="approval-card-foot">
                    <span>Request #{item.id} · {new Date(item.created_at).toLocaleString()}</span>
                    <div className="approval-actions">
                      <button className="secondary-button approval-reject" onClick={() => reject(item.id)} disabled={approvingId !== null || rejectingId !== null}>
                        {rejectingId === item.id ? "Rejecting…" : "Reject"}
                      </button>
                      <button className="primary-button" onClick={() => approve(item.id)} disabled={approvingId !== null || rejectingId !== null}>
                        <CheckCircle2 size={14}/>{approvingId === item.id ? "Approving…" : "Approve and queue"}
                      </button>
                    </div>
                  </div>
                </article>
              ))}
            </div>
          )}
        </section>
        <section className="registry-panel approval-history">
          <div className="registry-toolbar"><div><h2>Execution activity</h2><p>Recent queued, running, completed and failed agent work.</p></div><span className="muted-label">LATEST 12</span></div>
          {loading ? <div className="registry-empty">Loading execution activity…</div> : recent.length === 0 ? (
            <div className="registry-empty"><div className="registry-empty-icon"><Workflow size={22}/></div><b>No execution activity yet</b><span>Once approved or authorized agent tasks are submitted, their progress will be shown here.</span></div>
          ) : (
            <div className="approval-history-list">
              {recent.map((item) => (
                <article className="approval-history-row" key={item.id}>
                  <div className={`approval-history-icon state-${item.status}`}>{item.status === "succeeded" ? <CheckCircle2 size={16}/> : item.status === "failed" ? <AlertTriangle size={16}/> : <Workflow size={16}/>}</div>
                  <div className="approval-history-main"><b>{item.task_title}</b><span>{item.agent_name} · #{item.id}</span>{item.error_message && <small className="approval-error">{item.error_message}</small>}{item.output_text && <small className="approval-output">{item.output_text.slice(0, 220)}{item.output_text.length > 220 ? "…" : ""}</small>}<button className="secondary-button" onClick={() => toggleAuditTrail(item.id)}>{selectedAuditId === item.id ? "Hide audit trail" : "View audit trail"}</button></div>
                  <div className="approval-history-meta"><span className={`execution-pill state-${item.status}`}>{statusLabel[item.status]}</span><small>{new Date(item.created_at).toLocaleString()}</small></div>
                  {selectedAuditId === item.id && <div className="execution-audit-timeline">{auditLoading ? <small>Loading audit events…</small> : auditEvents.length === 0 ? <small>No audit events recorded.</small> : auditEvents.map((event) => <div className="execution-audit-event" key={event.id}><span className="execution-audit-dot"/><div><b>{event.event_type.replaceAll("_", " ")}</b><p>{event.message}</p><small>{event.actor_username ? `By ${event.actor_username} · ` : ""}{new Date(event.created_at).toLocaleString()}</small></div></div>)}</div>}
                </article>
              ))}
            </div>
          )}
        </section>
        <div className="registry-footnote"><ShieldCheckIcon/> Approval is an explicit authorization checkpoint. Production changes and external actions must remain separately permissioned and audited.</div>
      </div>
    </main>
  );
}

function ShieldCheckIcon() {
  return <span className="registry-shield">✓</span>;
}
