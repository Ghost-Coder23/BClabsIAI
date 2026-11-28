"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowLeft, Bot, Plus, Search, Sparkles, Users, X } from "lucide-react";
import Link from "next/link";
import { apiRequest } from "@/lib/api";

type Department = { id: number; name: string; agent_count: number; is_active: boolean };
type Agent = {
  id: number; name: string; role: string; department: number; department_name: string;
  description: string; model_policy: "smart" | "fixed"; preferred_model: string;
  autonomy_level: string; status: string; responsibilities: string[]; allowed_tools: string[];
};

export default function AgentsPage() {
  const router = useRouter();
  const [agents, setAgents] = useState<Agent[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [showCreate, setShowCreate] = useState(false);
  const [editingAgentId, setEditingAgentId] = useState<number | null>(null);
  const [saving, setSaving] = useState(false);
  const [name, setName] = useState("");
  const [role, setRole] = useState("");
  const [department, setDepartment] = useState("");
  const [description, setDescription] = useState("");
  const [browserTools, setBrowserTools] = useState<string[]>([]);
  const [agentStatus, setAgentStatus] = useState("draft");
  const [autonomyLevel, setAutonomyLevel] = useState("restricted");
  const [modelPolicy, setModelPolicy] = useState<"smart" | "fixed">("smart");
  const [preferredModel, setPreferredModel] = useState("");
  const availableBrowserTools = [
    ["browser.navigate", "Navigate to allowlisted pages"],
    ["browser.extract_text", "Read visible page text"],
    ["browser.screenshot", "Capture page screenshots"],
    ["browser.print_pdf", "Save the current page as a PDF"],
    ["browser.wait", "Wait for page updates"],
    ["browser.click", "Click buttons and links (approval required)"],
    ["browser.fill", "Fill form fields (approval required)"],
    ["browser.select", "Choose dropdown options (approval required)"],
    ["browser.press", "Press approved keyboard keys (approval required)"],
  ];

  async function loadData() {
    setLoading(true);
    setError("");
    try {
      const [agentData, departmentData] = await Promise.all([
        apiRequest<Agent[]>("/agents/"),
        apiRequest<Department[]>("/departments/"),
      ]);
      setAgents(agentData);
      setDepartments(departmentData);
      if (!department && departmentData.length) setDepartment(String(departmentData[0].id));
    } catch (err) {
      const message = err instanceof Error ? err.message : "Could not load workforce.";
      if (message.includes("401") || message.includes("403")) router.replace("/login");
      else setError(message);
    } finally { setLoading(false); }
  }

  useEffect(() => {
    apiRequest<{authenticated:boolean}>("/auth/me/").then(loadData).catch(()=>router.replace("/login"));
  }, [router]);

  function openCreate() {
    setEditingAgentId(null);
    setName(""); setRole(""); setDescription(""); setBrowserTools([]);
    setAgentStatus("draft"); setAutonomyLevel("restricted");
    setModelPolicy("smart"); setPreferredModel("");
    setError(""); setShowCreate(true);
  }

  function openEdit(agent: Agent) {
    setEditingAgentId(agent.id);
    setName(agent.name); setRole(agent.role); setDescription(agent.description);
    setBrowserTools(agent.allowed_tools || []);
    setAgentStatus(agent.status); setAutonomyLevel(agent.autonomy_level);
    setModelPolicy(agent.model_policy); setPreferredModel(agent.preferred_model);
    setDepartment(String(agent.department));
    setError(""); setShowCreate(true);
  }

  async function createAgent(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      const payload: Record<string, unknown> = {
        name, role, department: Number(department), description,
        allowed_tools: browserTools, model_policy: modelPolicy,
        preferred_model: preferredModel, autonomy_level: autonomyLevel, status: agentStatus,
      };
      if (!editingAgentId) payload.responsibilities = [];
      await apiRequest<Agent>(editingAgentId ? `/agents/${editingAgentId}/` : "/agents/", {
        method: editingAgentId ? "PATCH" : "POST",
        body: JSON.stringify(payload),
      });
      setShowCreate(false); setName(""); setRole(""); setDescription(""); setBrowserTools([]);
      setEditingAgentId(null);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create agent.");
    } finally { setSaving(false); }
  }

  const filtered = agents.filter((agent)=>`${agent.name} ${agent.role} ${agent.department_name}`.toLowerCase().includes(search.toLowerCase()));

  return <main className="workspace-page">
    <header className="workspace-topbar"><Link href="/" className="back-link"><ArrowLeft size={16}/> Command centre</Link><div className="workspace-top-right"><span className="environment"><i/> DEVELOPMENT</span><div className="top-avatar">BC</div></div></header>
    <div className="workspace-content">
      <div className="workspace-breadcrumb">BC LABS <span>/</span> AI WORKFORCE</div>
      <div className="workspace-heading"><div><div className="eyebrow"><Sparkles size={14}/> WORKFORCE MANAGEMENT</div><h1>AI Workforce</h1><p>Define the digital team that will power BC Labs operations.</p></div><button className="primary-button" onClick={openCreate}><Plus size={16}/> Add agent</button></div>
      <div className="workforce-stats"><div><span>REGISTERED AGENTS</span><b>{agents.length}</b></div><div><span>ACTIVE AGENTS</span><b>{agents.filter(a=>a.status==="active").length}</b></div><div><span>DEPARTMENTS</span><b>{departments.length}</b></div><div><span>IN DRAFT</span><b>{agents.filter(a=>a.status==="draft").length}</b></div></div>
      <section className="registry-panel">
        <div className="registry-toolbar"><div><h2>Agent directory</h2><p>Roles, policies and operating status</p></div><div className="registry-search"><Search size={16}/><input value={search} onChange={e=>setSearch(e.target.value)} placeholder="Search agents or departments…"/></div></div>
        {error && <div className="registry-error">{error}</div>}
        {loading ? <div className="registry-empty">Loading your workforce…</div> : filtered.length===0 ? <div className="registry-empty"><div className="registry-empty-icon"><Users size={22}/></div><b>{agents.length===0?"Your AI workforce starts here":"No matching agents"}</b><span>{agents.length===0?"Create your first agent definition. Agents remain inactive until you configure and authorize them.":"Try another search term."}</span>{agents.length===0&&<button className="primary-button" onClick={openCreate}><Plus size={15}/> Create first agent</button>}</div> :
          <div className="agent-table-wrap"><table className="agent-table"><thead><tr><th>AGENT</th><th>DEPARTMENT</th><th>MODEL POLICY</th><th>TOOLS</th><th>AUTONOMY</th><th>STATUS</th><th></th></tr></thead><tbody>{filtered.map(agent=><tr key={agent.id}><td><div className="agent-name-cell"><div className="agent-avatar"><Bot size={17}/></div><div><b>{agent.name}</b><span>{agent.role}</span></div></div></td><td>{agent.department_name}</td><td><span className="policy-pill">{agent.model_policy==="smart"?"Smart routing":"Fixed model"}</span></td><td>{agent.allowed_tools?.length ? `${agent.allowed_tools.length} enabled` : "No tools"}</td><td>{agent.autonomy_level.replaceAll("_"," ")}</td><td><span className={`agent-status status-${agent.status}`}>{agent.status}</span></td><td><button className="secondary-button agent-edit-button" onClick={()=>openEdit(agent)}>Edit</button></td></tr>)}</tbody></table></div>}
      </section>
      <div className="registry-footnote"><ShieldCheckIcon/> Agents can only use explicitly enabled tools. Browser actions are restricted by the domain allowlist, execution audit and Chairman approval gates.</div>
    </div>
    {showCreate && <div className="modal-backdrop" role="presentation" onMouseDown={e=>{if(e.target===e.currentTarget)setShowCreate(false);}}><section className="agent-modal" role="dialog" aria-modal="true" aria-labelledby="create-agent-title"><div className="modal-heading"><div><span className="eyebrow">NEW WORKFORCE MEMBER</span><h2 id="create-agent-title">{editingAgentId ? "Configure AI agent" : "Create an AI agent"}</h2></div><button className="modal-close" onClick={()=>setShowCreate(false)} aria-label="Close"><X size={18}/></button></div><form onSubmit={createAgent}><label>Agent name<input value={name} onChange={e=>setName(e.target.value)} placeholder="e.g. AI Project Manager" required maxLength={120}/></label><label>Role<input value={role} onChange={e=>setRole(e.target.value)} placeholder="e.g. Project Manager" required maxLength={120}/></label><label>Department<select value={department} onChange={e=>setDepartment(e.target.value)} required><option value="">Select department</option>{departments.filter(d=>d.is_active).map(d=><option key={d.id} value={d.id}>{d.name}</option>)}</select></label><label>Description<textarea value={description} onChange={e=>setDescription(e.target.value)} placeholder="Describe what this agent is responsible for…" rows={3}/></label><label>Model routing<select value={modelPolicy} onChange={e=>setModelPolicy(e.target.value as "smart" | "fixed")}><option value="smart">Smart routing</option><option value="fixed">Fixed model</option></select></label>{modelPolicy === "fixed" && <label>Preferred model<input value={preferredModel} onChange={e=>setPreferredModel(e.target.value)} placeholder="Registered model ID"/></label>}<label>Operating status<select value={agentStatus} onChange={e=>setAgentStatus(e.target.value)}><option value="draft">Draft</option><option value="active">Active</option><option value="paused">Paused</option><option value="disabled">Disabled</option></select></label><label>Autonomy policy<select value={autonomyLevel} onChange={e=>setAutonomyLevel(e.target.value)}><option value="restricted">Restricted</option><option value="standard">Standard</option><option value="approval_required">Chairman approval required</option></select></label><fieldset className="browser-tool-permissions"><legend>Browser tool permissions (optional)</legend><p>Only select the capabilities this agent needs. State-changing tools always pause for Chairman approval.</p>{availableBrowserTools.map(([tool, description])=><label key={tool}><input type="checkbox" checked={browserTools.includes(tool)} onChange={(event)=>setBrowserTools((current)=>event.target.checked?[...current,tool]:current.filter((item)=>item!==tool))}/><span><b>{tool}</b><small>{description}</small></span></label>)}</fieldset><div className="modal-policy-note"><Sparkles size={16}/><span>New agents start as <b>Draft</b>, use smart model routing and have restricted autonomy. You can configure them before activation.</span></div>{error&&<div className="registry-error">{error}</div>}<div className="modal-actions"><button type="button" className="secondary-button" onClick={()=>setShowCreate(false)}>Cancel</button><button className="primary-button" disabled={saving||!departments.length}>{saving ? (editingAgentId ? "Saving…" : "Creating…") : (editingAgentId ? "Save changes" : "Create agent")}</button></div></form></section></div>}
  </main>;
}

function ShieldCheckIcon() {
  return <span className="registry-shield">✓</span>;
}
