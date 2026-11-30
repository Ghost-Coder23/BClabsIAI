"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { apiRequest, signOut } from "@/lib/api";
import { Activity, ArrowUpRight, Bot, BriefcaseBusiness, CircleAlert, Command, Cpu, LayoutDashboard, MonitorPlay, Network, Settings2, ShieldCheck, Sparkles, Workflow, Handshake, Headset, Users, Wallet, Megaphone } from "lucide-react";

type Health = { status: string; service: string; database: string; timestamp: string };
type Summary = { departments: number; agents: number; active_agents: number; paused_agents: number; draft_agents: number; projects: number; active_projects: number; open_tasks: number; tasks_in_progress: number; pending_approvals: number };
const navigation = [
  { label: "Overview", icon: LayoutDashboard, active: true, href: "/" },
  { label: "Sales CRM", icon: Handshake, href: "/sales" }, { label: "Client Support", icon: Headset, href: "/support" }, { label: "Clients", icon: Users, href: "/clients" }, { label: "Finance", icon: Wallet, href: "/finance" }, { label: "Marketing", icon: Megaphone, href: "/marketing" },
  { label: "AI Workforce", icon: Bot, href: "/agents" }, { label: "Projects", icon: BriefcaseBusiness, href: "/projects" },
  { label: "Task Centre", icon: Workflow, href: "/projects" }, { label: "Browser Operator", icon: MonitorPlay, href: "/browser" }, { label: "Approvals", icon: ShieldCheck, href: "/approvals" },
  { label: "AI Models", icon: Cpu, href: "/models" }, { label: "AI Usage", icon: Activity, href: "/usage" }, { label: "Integrations", icon: Network, href: "#" }, { label: "Settings", icon: Settings2, href: "#" },
];
function MetricCard({ label, value, note, icon: Icon }: { label: string; value: string; note: string; icon: React.ElementType }) {
  return <article className="metric-card"><div className="metric-top"><span>{label}</span><span className="metric-icon"><Icon size={17}/></span></div><strong>{value}</strong><small>{note}</small></article>;
}
export default function Home() {
  const router = useRouter();
  const [summary,setSummary] = useState<Summary|null>(null);
  const [health,setHealth] = useState<Health|null>(null);
  const [healthError,setHealthError] = useState(false);
  useEffect(() => {
    apiRequest<{authenticated:boolean;user:{is_staff:boolean}}>("/auth/me/")
      .then(session=>{
        if(!session.user.is_staff){router.replace("/portal");return null;}
        return apiRequest<Summary>("/command-summary/");
      })
      .then(data=>{if(data)setSummary(data);})
      .catch(()=>router.replace("/login"));
    const base = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api";
    fetch(`${base}/health/`).then(r => { if(!r.ok) throw new Error("API unavailable"); return r.json(); })
      .then((data:Health)=>setHealth(data)).catch(()=>setHealthError(true));
  },[router]);
  const apiState = health?.status === "ok" ? "Operational" : healthError ? "Unavailable" : "Checking";
  return <main className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark"><Command size={21}/></div><div><b>BC LABS</b><span>ARTIFICIAL INTELLIGENCE</span></div></div>
      <div className="workspace-label">WORKSPACE</div>
      <div className="workspace-switch"><div className="workspace-avatar">BC</div><div><b>BC Labs</b><span>Headquarters</span></div><span className="switch-dots">•••</span></div>
      <div className="nav-label">COMMAND</div>
      <nav className="navigation">{navigation.map(({label,icon:Icon,active,href})=><a className={active?"nav-item active":"nav-item"} href={href} key={label}><Icon size={18}/><span>{label}</span>{label==="Approvals"&&<i className="nav-count">{summary?.pending_approvals??"—"}</i>}</a>)}</nav>
      <div className="sidebar-bottom">
        <div className="system-card"><div className="system-card-icon"><Activity size={16}/></div><div><b>System status</b><span>{health?.status==="ok"?"All systems operational":healthError?"API connection unavailable":"Checking services…"}</span></div><i className={health?.status==="ok"?"status-dot":"status-dot pending"}/></div>
        <div className="profile"><div className="profile-avatar">BC</div><div><b>Chairman</b><span>Executive access</span></div><span className="profile-menu">•••</span></div>
      </div>
    </aside>
    <section className="main-area">
      <header className="topbar"><div className="breadcrumb">BC LABS <span>/</span> COMMAND CENTRE</div><div className="topbar-right"><span className="environment"><i/> DEVELOPMENT</span><button className="icon-button" aria-label="Activity"><Activity size={18}/></button><button className="logout-button" onClick={async()=>{try{await signOut();}finally{router.replace("/login");}}}>Sign out</button><div className="top-avatar">BC</div></div></header>
      <div className="content">
        <div className="welcome-row"><div><div className="eyebrow"><Sparkles size={14}/> EXECUTIVE OVERVIEW</div><h1>Good morning, Chairman.</h1><p>Your company command centre is taking shape. Here&apos;s the current operational picture.</p></div><button className="primary-button" onClick={()=>window.location.reload()}><Activity size={16}/> Refresh overview</button></div>
        <div className="hero-panel"><div className="hero-orb orb-one"/><div className="hero-orb orb-two"/><div className="hero-content"><div className="hero-kicker"><span/> BC LABS AI · CONTROL PLANE</div><h2>One company.<br/><em>Intelligence at work.</em></h2><p>Coordinate your AI workforce, projects and operations from one intelligent command centre.</p><div className="hero-actions"><span className="hero-chip"><ShieldCheck size={14}/> Human-governed autonomy</span><span className="hero-chip"><Network size={14}/> Multi-project ready</span></div></div><div className="hero-visual"><div className="core-ring ring-a"/><div className="core-ring ring-b"/><div className="core-node"><Command size={34}/></div><div className="orbit-node node-a"><Bot size={17}/></div><div className="orbit-node node-b"><Workflow size={17}/></div><div className="orbit-node node-c"><Cpu size={17}/></div><div className="orbit-node node-d"><ShieldCheck size={17}/></div></div></div>
        <div className="section-heading"><div><h3>Business pulse</h3><p>Live metrics will populate as platform modules come online.</p></div><span className="muted-label">INITIAL SETUP</span></div>
        <div className="metrics-grid"><MetricCard label="Active AI agents" value={summary?String(summary.active_agents):"—"} note={summary?`${summary.agents} registered across ${summary.departments} departments`:"Loading workforce data"} icon={Bot}/><MetricCard label="Active projects" value={summary?String(summary.active_projects):"—"} note={summary?`${summary.projects} projects in portfolio`:"Loading project data"} icon={BriefcaseBusiness}/><MetricCard label="Tasks in progress" value={summary?String(summary.tasks_in_progress):"—"} note={summary?`${summary.open_tasks} open tasks`:"Loading task data"} icon={Workflow}/><MetricCard label="Pending approvals" value={summary?String(summary.pending_approvals):"—"} note="Requests awaiting Chairman review" icon={ShieldCheck}/></div>
        <div className="lower-grid">
          <section className="panel"><div className="panel-heading"><div><h3>Platform services</h3><p>Connectivity checks from your development environment.</p></div><span className="live-label"><i/> LIVE CHECK</span></div>
            <div className="service-row"><div className="service-icon"><Activity size={17}/></div><div className="service-info"><b>Django API</b><span>{health?.service||"bc-labs-ai-api"}</span></div><span className={health?.status==="ok"?"service-status good":"service-status pending"}>{apiState}</span></div>
            <div className="service-row"><div className="service-icon"><Network size={17}/></div><div className="service-info"><b>PostgreSQL</b><span>Primary application database</span></div><span className={health?.database==="ok"?"service-status good":"service-status pending"}>{health?.database==="ok"?"Connected":"Awaiting API"}</span></div>
            <div className="service-row"><div className="service-icon"><Workflow size={17}/></div><div className="service-info"><b>Redis / Celery</b><span>Background task infrastructure</span></div><span className="service-status pending">Not monitored yet</span></div>
          </section>
          <section className="panel activity-panel"><div className="panel-heading"><div><h3>Recent activity</h3><p>Platform event stream</p></div><span className="muted-label">NO EVENTS</span></div><div className="empty-state"><div className="empty-icon"><CircleAlert size={20}/></div><b>Your activity feed is waiting</b><span>Agent runs, project updates and approvals will appear here.</span></div></section>
        </div>
        <footer className="footer"><span>BC LABS AI <i>•</i> TECHNOLOGY THAT WORKS FOR BUSINESS</span><span>FOUNDATION BUILD <ArrowUpRight size={12}/></span></footer>
      </div>
    </section>
  </main>;
}
