"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, Bot, CheckCircle2, Clock3, ExternalLink, MonitorPlay, Play, RefreshCw, ShieldCheck, TerminalSquare } from "lucide-react";
import { API_BASE, apiRequest } from "@/lib/api";

type Task = { id: number; title: string; project_name: string; assigned_agent_name: string | null; status: string };
type Project = { id: number; name: string };
type BrowserProfile = { id: number; project: number; project_name: string; name: string; base_url: string; has_session: boolean; is_active: boolean };
type Execution = {
  id: number;
  status: string;
  execution_mode: string;
  task_title: string;
  agent_name: string;
  output_text: string;
  error_message: string;
  tool_plan: { goal?: string; actions?: Array<Record<string, unknown>>; requires_approval?: boolean; current_url?: string; action_count?: number; needs_input?: boolean };
  tool_results: Array<{ step: number; tool: string; status: string; error?: string; text?: string; observation?: string; current_url?: string; page_title?: string; has_evidence?: boolean }>;
  created_at: string;
};

export default function BrowserOperatorPage() {
  const router = useRouter();
  const [tasks, setTasks] = useState<Task[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [profiles, setProfiles] = useState<BrowserProfile[]>([]);
  const [profileProjectId, setProfileProjectId] = useState("");
  const [profileName, setProfileName] = useState("");
  const [profileBaseUrl, setProfileBaseUrl] = useState("");
  const [profileState, setProfileState] = useState("");
  const [profileSaving, setProfileSaving] = useState(false);
  const [profileMessage, setProfileMessage] = useState("");
  const [taskId, setTaskId] = useState("");
  const [prompt, setPrompt] = useState("");
  const [execution, setExecution] = useState<Execution | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const loadTasks = useCallback(async () => {
    setLoading(true);
    try {
      const [rows, projectRows, profileRows] = await Promise.all([
        apiRequest<Task[]>("/tasks/"),
        apiRequest<Project[]>("/projects/"),
        apiRequest<BrowserProfile[]>("/browser-profiles/"),
      ]);
      const assigned = rows.filter((task) => task.assigned_agent_name);
      setProjects(projectRows);
      setProfiles(profileRows);
      if (projectRows.length) setProfileProjectId((current) => current || String(projectRows[0].id));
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

  async function createBrowserProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setProfileMessage("");
    setProfileSaving(true);
    try {
      let storageState: unknown;
      if (profileState.trim()) {
        storageState = JSON.parse(profileState);
      }
      const payload: Record<string, unknown> = {
        project: Number(profileProjectId),
        name: profileName.trim(),
        base_url: profileBaseUrl.trim(),
      };
      if (storageState !== undefined) payload.storage_state = storageState;
      await apiRequest<BrowserProfile>("/browser-profiles/", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      setProfiles(await apiRequest<BrowserProfile[]>("/browser-profiles/"));
      setProfileName("");
      setProfileBaseUrl("");
      setProfileState("");
      setProfileMessage("Browser profile saved. Session data is encrypted on the server.");
    } catch (err) {
      setProfileMessage(err instanceof Error ? err.message : "Unable to save browser profile. Check the JSON and allowlisted HTTPS domain.");
    } finally {
      setProfileSaving(false);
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
          <div><div className="eyebrow"><MonitorPlay size={14}/> PLAYWRIGHT TOOL ENGINE</div><h1>Browser operator</h1><p>Describe a workflow. The AI observes the page and chooses one next action at a time, with approval before changes.</p></div>
        </div>

        <div className="browser-safety-strip"><ShieldCheck size={18}/><div><b>Chairman-controlled execution</b><span>Only allowlisted HTTPS domains can be opened. The first state-changing action pauses for approval; that approval applies only to this workflow.</span></div></div>


        <section className="registry-panel browser-command-panel">
          <div className="registry-toolbar"><div><h2>Project browser profiles</h2><p>Keep ERP login sessions separate for each project. Session cookies are password-equivalent secrets.</p></div><span className="muted-label">ENCRYPTED SESSION STORE</span></div>
          <div className="browser-results">
            {profiles.map((profile) => <div className="browser-result-row" key={profile.id}>
              <b>{profile.project_name} · {profile.name}</b>
              <p>{profile.base_url}</p>
              <small>{profile.has_session ? "Authenticated session stored" : "No session stored yet"} · {profile.is_active ? "Active" : "Inactive"}</small>
            </div>)}
            {profiles.length === 0 && <div className="registry-empty"><ShieldCheck size={20}/><span>No browser profiles configured yet.</span></div>}
          </div>
          <form className="browser-command-form" onSubmit={createBrowserProfile}>
            <label htmlFor="profile-project">Project</label>
            <select id="profile-project" value={profileProjectId} onChange={(event) => setProfileProjectId(event.target.value)} required>
              {projects.map((project) => <option value={project.id} key={project.id}>{project.name}</option>)}
            </select>
            <label htmlFor="profile-name">Profile name</label>
            <input id="profile-name" value={profileName} onChange={(event) => setProfileName(event.target.value)} required placeholder="Odoo sandbox login"/>
            <label htmlFor="profile-url">ERP base URL</label>
            <input id="profile-url" type="url" value={profileBaseUrl} onChange={(event) => setProfileBaseUrl(event.target.value)} required placeholder="https://erp.example.com"/>
            <label htmlFor="profile-state">Playwright storage state JSON (optional)</label>
            <textarea id="profile-state" value={profileState} onChange={(event) => setProfileState(event.target.value)} rows={4} placeholder='{"cookies":[],"origins":[]}'/>
            <div className="browser-form-hint"><ShieldCheck size={14}/> Use a storage-state export from a trusted local browser. Never paste passwords or cookies into a task prompt. The server encrypts the session and never returns it from the API.</div>
            {profileMessage && <div className="registry-error">{profileMessage}</div>}
            <div className="browser-form-actions"><span>HTTPS allowlist enforced · project scoped</span><button className="primary-button" type="submit" disabled={profileSaving || !profileProjectId || !profileName.trim() || !profileBaseUrl.trim()}>{profileSaving ? "Saving…" : "Save browser profile"}</button></div>
          </form>
        </section>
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
            <div className="browser-form-actions"><span>Adaptive browser · approval is scoped to this workflow</span><button className="primary-button" type="submit" disabled={submitting || loading || !taskId || prompt.trim().length < 8}><Play size={14}/>{submitting ? "Submitting…" : "Plan browser workflow"}</button></div>
          </form>
          {!loading && tasks.length === 0 && <div className="registry-empty"><Bot size={22}/><b>No assigned tasks found</b><span>Create a project task and assign an active agent with browser tools enabled.</span><Link href="/projects">Open projects <ExternalLink size={12}/></Link></div>}
        </section>

        {execution && <section className="registry-panel browser-execution-panel">
          <div className="registry-toolbar"><div><h2>Execution #{execution.id}</h2><p>{execution.task_title} · {execution.agent_name}</p></div><div className="browser-execution-actions"><span className={`execution-pill state-${execution.status}`}>{execution.status.replaceAll("_", " ")}</span><button className="secondary-button" onClick={refreshExecution}><RefreshCw size={13}/> Refresh</button></div></div>
          <div className="browser-execution-message">{execution.output_text || execution.error_message || "The workflow is waiting for the worker."}</div>
          {execution.tool_plan?.actions?.length ? <div className="browser-plan-review">
            <div className="browser-plan-title"><div><span>NEXT ACTION FOR REVIEW</span><b>{execution.tool_plan.goal}</b>{execution.tool_plan.current_url && <small>Current page: {execution.tool_plan.current_url}</small>}</div>{execution.tool_plan.requires_approval && <span className="approval-status"><Clock3 size={12}/> Chairman approval required</span>}</div>
            {execution.tool_plan.actions.map((action, index) => <div className="browser-plan-step" key={index}><span>{index + 1}</span><pre>{JSON.stringify(action, null, 2)}</pre></div>)}
            {execution.status === "awaiting_approval" && <Link className="primary-button" href="/approvals"><ShieldCheck size={14}/> Review and approve actions</Link>}
          </div> : null}
          {execution.tool_results?.length ? <div className="browser-results"><h3><CheckCircle2 size={15}/> Browser results</h3>{execution.tool_results.map((item) => <div className="browser-result-row" key={item.step}><span className={item.status === "completed" ? "result-ok" : "result-failed"}>{item.status === "completed" ? "✓" : "!"}</span><b>{item.step}. {item.tool}</b>{item.error && <small>{item.error}</small>}{item.text && <p>{item.text}</p>}{item.observation && <p className="browser-observation">{item.observation.slice(0, 900)}</p>}{item.has_evidence && <a className="browser-evidence-link" href={`${API_BASE}/executions/${execution.id}/evidence/?step=${item.step}`}><ExternalLink size={12}/> Download evidence</a>}</div>)}</div> : null}
        </section>}
      </div>
    </main>
  );
}
