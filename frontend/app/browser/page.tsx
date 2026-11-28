"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, Bot, CheckCircle2, Clock3, ExternalLink, MonitorPlay, Play, RefreshCw, ShieldCheck, TerminalSquare } from "lucide-react";
import { API_BASE, apiRequest } from "@/lib/api";

type Task = { id: number; title: string; project_name: string; assigned_agent_name: string | null; status: string };
type Execution = {
  id: number;
  status: string;
  execution_mode: string;
  task_title: string;
  agent_name: string;
  output_text: string;
  error_message: string;
  tool_plan: { goal?: string; actions?: Array<Record<string, unknown>>; requires_approval?: boolean };
  tool_results: Array<{ step: number; tool: string; status: string; error?: string; text?: string; evidence_path?: string }>;
  created_at: string;
};

export default function BrowserOperatorPage() {
  const router = useRouter();
  const [tasks, setTasks] = useState<Task[]>([]);
  const [taskId, setTaskId] = useState("");
  const [prompt, setPrompt] = useState("");
  const [execution, setExecution] = useState<Execution | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const loadTasks = useCallback(async () => {
    setLoading(true);
    try {
      const rows = await apiRequest<Task[]>("/tasks/");
      const assigned = rows.filter((task) => task.assigned_agent_name);
      setTasks(assigned);
      if (assigned.length) setTaskId((current) => current || String(assigned[0].id));
    } catch (err) {
      const message = err instanceof Error ? err.message : "Unable to load tasks.";
      if (message.includes("401") || message.includes("403")) router.replace("/login");
      else setError(message);
    } finally {
      setLoading(false);
    }
  }, [router]);

  useEffect(() => {
    apiRequest<{ authenticated: boolean }>("/auth/me/").then(loadTasks).catch(() => router.replace("/login"));
  }, [loadTasks, router]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setExecution(null);
    setSubmitting(true);
    try {
      const result = await apiRequest<Execution>("/executions/", {
        method: "POST",
        body: JSON.stringify({ task: Number(taskId), input_prompt: prompt.trim(), execution_mode: "browser" }),
      });
      setExecution(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to submit browser workflow.");
    } finally {
      setSubmitting(false);
    }
  }

  async function refreshExecution() {
    if (!execution) return;
    try {
      setExecution(await apiRequest<Execution>(`/executions/${execution.id}/`));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to refresh execution.");
    }
  }

  return (
    <main className="workspace-page">
      <header className="workspace-topbar">
        <Link href="/" className="back-link"><ArrowLeft size={16}/> Command centre</Link>
        <div className="workspace-top-right"><span className="environment"><i/> CONTROLLED BROWSER</span><Link className="secondary-button" href="/approvals"><ShieldCheck size={13}/> Approvals</Link></div>
      </header>
      <div className="workspace-content browser-operator-content">
        <div className="workspace-breadcrumb">BC LABS <span>/</span> AUTOMATION <span>/</span> BROWSER OPERATOR</div>
        <div className="workspace-heading">
          <div><div className="eyebrow"><MonitorPlay size={14}/> PLAYWRIGHT TOOL ENGINE</div><h1>Browser operator</h1><p>Describe a browser workflow. The AI prepares a plan, checks permissions and runs approved actions.</p></div>
        </div>

        <div className="browser-safety-strip"><ShieldCheck size={18}/><div><b>Chairman-controlled execution</b><span>Only allowlisted HTTPS domains can be opened. Click, fill, select and keyboard actions pause for your approval.</span></div></div>

        <section className="registry-panel browser-command-panel">
          <div className="registry-toolbar"><div><h2>New browser workflow</h2><p>Choose a task with an assigned active agent and describe exactly what should happen.</p></div><span className="muted-label">AI PLANNED · PLAYWRIGHT EXECUTED</span></div>
          {error && <div className="registry-error">{error}</div>}
          <form className="browser-command-form" onSubmit={submit}>
            <label htmlFor="browser-task">Assigned task</label>
            <select id="browser-task" value={taskId} onChange={(event) => setTaskId(event.target.value)} required disabled={loading || tasks.length === 0}>
              {tasks.length === 0 && <option value="">{loading ? "Loading tasks…" : "No tasks with an assigned agent"}</option>}
              {tasks.map((task) => <option value={task.id} key={task.id}>#{task.id} · {task.project_name} — {task.title} ({task.assigned_agent_name})</option>)}
            </select>
            <label htmlFor="browser-prompt">What should the browser do?</label>
            <textarea id="browser-prompt" value={prompt} onChange={(event) => setPrompt(event.target.value)} rows={5} required minLength={8} placeholder={"Example: Open https://erp.your-company.com/web. Go to Purchasing, create a draft purchase order for ABC Supplies with the items and quantities listed in this task, then stop before confirming it."}/>
            <div className="browser-form-hint"><TerminalSquare size={14}/> Include the exact ERP URL and business details. Do not include passwords or API keys.</div>
            <div className="browser-form-actions"><span>Browser mode · state-changing actions require approval</span><button className="primary-button" type="submit" disabled={submitting || loading || !taskId || prompt.trim().length < 8}><Play size={14}/>{submitting ? "Submitting…" : "Plan browser workflow"}</button></div>
          </form>
          {!loading && tasks.length === 0 && <div className="registry-empty"><Bot size={22}/><b>No assigned tasks found</b><span>Create a project task and assign an active agent with browser tools enabled.</span><Link href="/projects">Open projects <ExternalLink size={12}/></Link></div>}
        </section>

        {execution && <section className="registry-panel browser-execution-panel">
          <div className="registry-toolbar"><div><h2>Execution #{execution.id}</h2><p>{execution.task_title} · {execution.agent_name}</p></div><div className="browser-execution-actions"><span className={`execution-pill state-${execution.status}`}>{execution.status.replaceAll("_", " ")}</span><button className="secondary-button" onClick={refreshExecution}><RefreshCw size={13}/> Refresh</button></div></div>
          <div className="browser-execution-message">{execution.output_text || execution.error_message || "The workflow is waiting for the worker."}</div>
          {execution.tool_plan?.actions?.length ? <div className="browser-plan-review">
            <div className="browser-plan-title"><div><span>AI-PROPOSED PLAN</span><b>{execution.tool_plan.goal}</b></div>{execution.tool_plan.requires_approval && <span className="approval-status"><Clock3 size={12}/> Chairman approval required</span>}</div>
            {execution.tool_plan.actions.map((action, index) => <div className="browser-plan-step" key={index}><span>{index + 1}</span><pre>{JSON.stringify(action, null, 2)}</pre></div>)}
            {execution.status === "awaiting_approval" && <Link className="primary-button" href="/approvals"><ShieldCheck size={14}/> Review and approve actions</Link>}
          </div> : null}
          {execution.tool_results?.length ? <div className="browser-results"><h3><CheckCircle2 size={15}/> Browser results</h3>{execution.tool_results.map((item) => <div className="browser-result-row" key={item.step}><span className={item.status === "completed" ? "result-ok" : "result-failed"}>{item.status === "completed" ? "✓" : "!"}</span><b>{item.step}. {item.tool}</b>{item.error && <small>{item.error}</small>}{item.text && <p>{item.text}</p>}{item.evidence_path && <a className="browser-evidence-link" href={`${API_BASE}/executions/${execution.id}/evidence/?step=${item.step}`}><ExternalLink size={12}/> Download evidence</a>}</div>)}</div> : null}
        </section>}
      </div>
    </main>
  );
}
