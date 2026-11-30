"use client";

import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Check, ChevronDown, ChevronUp, Code2, GitCommit, Loader2, RefreshCw, ShieldCheck, Sparkles, X } from "lucide-react";
import { apiRequest } from "@/lib/api";

type WorkEvent = { id: number; event_type: string; message: string; actor_username: string | null; created_at: string };

type WorkItem = {
  id: number;
  project: number;
  repository_url: string;
  repair_attempt: number;
  parent_work_item: number | null;
  ci_status: "not_started" | "pending" | "success" | "failure" | "unavailable";
  ci_run_url: string;
  ci_summary: string;
  ci_checked_at: string | null;
  validation_status: "not_started" | "pending" | "success" | "failure" | "unavailable";
  validation_run_url: string;
  validation_summary: string;
  task_description: string;
  status: "queued" | "generating" | "proposed" | "approved" | "applying" | "applied" | "rejected" | "stale" | "failed";
  base_commit_sha: string;
  commit_sha: string;
  summary: string;
  rationale: string;
  changed_paths: string[];
  diff_text: string;
  provider: string;
  model: string;
  error_message: string;
  created_at: string;
};

const labels: Record<WorkItem["status"], string> = {
  queued: "Queued",
  generating: "Inspecting repository",
  proposed: "Ready for review",
  approved: "Approved",
  applying: "Committing changes",
  applied: "Committed to main",
  rejected: "Rejected",
  stale: "Repository changed",
  failed: "Failed",
};

export function DevelopmentAgentPanel({ projectId }: { projectId: number }) {
  const [items, setItems] = useState<WorkItem[]>([]);
  const [description, setDescription] = useState("");
  const [paths, setPaths] = useState("");
  const [loading, setLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [actionId, setActionId] = useState<number | null>(null);
  const [expanded, setExpanded] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [auditId, setAuditId] = useState<number | null>(null);
  const [auditEvents, setAuditEvents] = useState<WorkEvent[]>([]);
  const [auditLoading, setAuditLoading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setItems(await apiRequest<WorkItem[]>("/development-work-items/?project=" + projectId));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load development requests.");
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  useEffect(() => {\n    const timer = window.setTimeout(() => { void load(); }, 0);\n    return () => window.clearTimeout(timer);\n  }, [load]);

  useEffect(() => {
    const hasPending = items.some((item) =>
      ["queued", "generating", "approved", "applying"].includes(item.status)
      || (item.status === "proposed" && ["not_started", "pending"].includes(item.validation_status))
      || (item.status === "applied" && ["not_started", "pending"].includes(item.ci_status))
      || (item.ci_status === "failure" && item.repair_attempt < 2
          && !!item.ci_checked_at
          && Date.now() - new Date(item.ci_checked_at).getTime() < 120000
          && !items.some((child) =>
            child.parent_work_item === (item.parent_work_item ?? item.id)
            && child.repair_attempt > item.repair_attempt
          ))
    );
    if (!hasPending) return;
    const timer = window.setInterval(() => { void load(); }, 7000);
    return () => window.clearInterval(timer);
  }, [items, load]);

  async function toggleAudit(item: WorkItem) {
    if (auditId === item.id) {
      setAuditId(null);
      setAuditEvents([]);
      return;
    }
    setAuditId(item.id);
    setAuditLoading(true);
    try {
      setAuditEvents(await apiRequest<WorkEvent[]>("/development-work-items/" + item.id + "/events/"));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load the development audit trail.");
    } finally {
      setAuditLoading(false);
    }
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    setError("");
    try {
      const requestedPaths = paths.split(",").map((path) => path.trim()).filter(Boolean);
      await apiRequest<WorkItem>("/development-work-items/", {
        method: "POST",
        body: JSON.stringify({
          project: projectId,
          task_description: description.trim(),
          requested_paths: requestedPaths,
        }),
      });
      setDescription("");
      setPaths("");
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not submit the development task.");
    } finally {
      setSubmitting(false);
    }
  }

  async function decide(item: WorkItem, decision: "approve" | "reject") {
    setActionId(item.id);
    setError("");
    try {
      await apiRequest<WorkItem>("/development-work-items/" + item.id + "/" + decision + "/", {
        method: "POST",
        body: JSON.stringify({}),
      });
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not " + decision + " this proposal.");
    } finally {
      setActionId(null);
    }
  }

  return (
    <section className="registry-panel development-agent-panel">
      <div className="registry-toolbar">
        <div>
          <h2><Code2 size={17}/> Development Agent</h2>
          <p>Describe the change. The agent inspects source code, drafts a diff and waits for your approval before committing to main.</p>
        </div>
        <button className="secondary-button" onClick={() => void load()} disabled={loading}>
          {loading ? <Loader2 size={14} className="spin-icon"/> : <RefreshCw size={14}/>} Refresh
        </button>
      </div>
      <form className="development-agent-form" onSubmit={submit}>
        <label>What should the agent build or fix?
          <textarea required minLength={12} maxLength={5000} rows={3} value={description} onChange={(event) => setDescription(event.target.value)} placeholder="Example: Fix the project workspace so task cards show the assigned agent and latest execution result."/>
        </label>
        <label>Files to inspect (optional)
          <input value={paths} onChange={(event) => setPaths(event.target.value)} placeholder="backend/core/views.py, frontend/app/projects/[id]/page.tsx"/>
          <small>Leave blank for automatic source-file selection. Maximum six files. Separate paths with commas.</small>
        </label>
        {error && <div className="registry-error">{error}</div>}
        <div className="development-agent-submit">
          <span><ShieldCheck size={14}/> Read-only analysis first · no automatic commit</span>
          <button className="primary-button" disabled={submitting || description.trim().length < 12}>
            {submitting ? <Loader2 size={14} className="spin-icon"/> : <Sparkles size={14}/>}
            {submitting ? "Submitting…" : "Generate code proposal"}
          </button>
        </div>
      </form>
      <div className="development-work-list">
        <div className="development-work-heading"><b>Development activity</b><span>{items.length} requests</span></div>
        {loading && items.length === 0 ? <div className="registry-empty">Loading development activity…</div> : items.length === 0 ? (
          <div className="registry-empty"><Code2 size={20}/><b>No development requests yet</b><span>Submit a task above to let the agent inspect this repository.</span></div>
        ) : items.map((item) => (
          <article className="development-work-card" key={item.id}>
            <div className="development-work-top">
              <div><b>Request #{item.id}</b><span>{new Date(item.created_at).toLocaleString()}</span></div>
              <span className={"development-work-status status-" + item.status}>{labels[item.status]}</span>
            </div>
            <h3>{item.summary || item.task_description}</h3>
            {item.summary && <p>{item.task_description}</p>}
            {item.changed_paths.length > 0 && <div className="development-work-files">{item.changed_paths.map((path) => <code key={path}>{path}</code>)}</div>}
            {item.error_message && <div className="registry-error">{item.error_message}</div>}
            {item.status === "proposed" && <div className={"development-ci-status ci-" + item.validation_status}>Pre-approval validation: {item.validation_status.replaceAll("_", " ")}{item.validation_summary ? " · " + item.validation_summary : ""}{item.validation_run_url ? <a href={item.validation_run_url} target="_blank" rel="noreferrer">Open validation run ↗</a> : null}</div>}
            {item.repair_attempt > 0 && <span className="development-repair-label">Automated repair attempt {item.repair_attempt}/2</span>}
            {item.commit_sha && <a className="development-commit-link" href={item.repository_url.replace(/\.git$/, "") + "/commit/" + item.commit_sha} target="_blank" rel="noreferrer"><GitCommit size={14}/> Commit {item.commit_sha.slice(0, 10)}</a>}
            {item.commit_sha && <div className={"development-ci-status ci-" + item.ci_status}>CI: {item.ci_status.replaceAll("_", " ")}{item.ci_summary ? " · " + item.ci_summary : ""}{item.ci_run_url ? <a href={item.ci_run_url} target="_blank" rel="noreferrer">Open run ↗</a> : null}</div>}
            <div className="development-work-actions">
              <button className="secondary-button" onClick={() => setExpanded(expanded === item.id ? null : item.id)}>
                {expanded === item.id ? <ChevronUp size={14}/> : <ChevronDown size={14}/>}
                {expanded === item.id ? "Hide proposal" : "Review proposal"}
              </button>
              <button className="secondary-button" onClick={() => void toggleAudit(item)}>
                {auditId === item.id ? "Hide audit trail" : "Audit trail"}
              </button>
              {item.status === "proposed" && (
                <button className="secondary-button development-reject" disabled={actionId !== null} onClick={() => void decide(item, "reject")}>
                  <X size={14}/> Reject
                </button>
              )}
              {item.status === "proposed" && item.validation_status === "success" && (
                <button className="primary-button" disabled={actionId !== null} onClick={() => void decide(item, "approve")}>
                  {actionId === item.id ? <Loader2 size={14} className="spin-icon"/> : <Check size={14}/>}
                  Approve and commit to main
                </button>
              )}
            </div>
            {auditId === item.id && (
              <div className="development-audit-list">
                {auditLoading ? <small>Loading audit trail…</small> : auditEvents.length === 0 ? <small>No audit events recorded.</small> : auditEvents.map((event) => (
                  <div className="development-audit-event" key={event.id}>
                    <i/>
                    <div><b>{event.event_type.replaceAll("_", " ")}</b><p>{event.message}</p><small>{event.actor_username ? "By " + event.actor_username + " · " : ""}{new Date(event.created_at).toLocaleString()}</small></div>
                  </div>
                ))}
              </div>
            )}
            {expanded === item.id && (
              <div className="development-proposal-detail">
                {item.rationale && <div><b>Engineering rationale</b><p>{item.rationale}</p></div>}
                <div className="development-proposal-meta">Base commit: {item.base_commit_sha || "Not captured"} · {item.provider}{item.model ? " / " + item.model : ""}</div>
                {item.diff_text ? <pre>{item.diff_text}</pre> : <p>The proposal is still being generated, or no diff is available yet. Refresh to check its status.</p>}
              </div>
            )}
          </article>
        ))}
      </div>
    </section>
  );
}
