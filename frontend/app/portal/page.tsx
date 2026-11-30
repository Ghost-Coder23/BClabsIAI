"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { signOut, apiRequest } from "@/lib/api";
import { Building2, LifeBuoy, LogOut, MessageCircle, Plus, Send, ShieldCheck } from "lucide-react";

type Client = { id:number; name:string; slug:string; role:string };
type PortalMe = { username:string; clients:Client[] };
type Project = { id:number; name:string; description:string; client_account_id:number; status:string; target_date:string|null; updated_at:string };
type Ticket = { id:number; client:number; client_name:string; project:number|null; project_name:string|null; subject:string; description:string; status:string; priority:string; created_at:string; updated_at:string; message_count:number };
type Message = { id:number; author_username:string|null; body:string; is_internal:boolean; created_at:string };

export default function ClientPortalPage(){
  const router=useRouter();
  const [me,setMe]=useState<PortalMe|null>(null);
  const [projects,setProjects]=useState<Project[]>([]);
  const [tickets,setTickets]=useState<Ticket[]>([]);
  const [messages,setMessages]=useState<Message[]>([]);
  const [clientId,setClientId]=useState<number|null>(null);
  const [selectedTicket,setSelectedTicket]=useState<number|null>(null);
  const [subject,setSubject]=useState("");
  const [description,setDescription]=useState("");
  const [projectId,setProjectId]=useState("");
  const [reply,setReply]=useState("");
  const [creating,setCreating]=useState(false);
  const [sending,setSending]=useState(false);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState("");

  async function load(){
    setLoading(true);setError("");
    try{
      const [identity,projectRows,ticketRows]=await Promise.all([
        apiRequest<PortalMe>("/portal/me/"),
        apiRequest<Project[]>("/portal/projects/"),
        apiRequest<Ticket[]>("/portal/tickets/"),
      ]);
      setMe(identity);setProjects(projectRows);setTickets(ticketRows);
      setClientId(current=>current??identity.clients[0]?.id??null);
      setSelectedTicket(current=>current??ticketRows[0]?.id??null);
    }catch(e){const message=e instanceof Error?e.message:"Could not load the client portal.";setError(message);if(message.includes("401")||message.includes("403"))router.replace("/login");}
    finally{setLoading(false);}
  }
  async function loadMessages(ticketId:number){
    try{setMessages(await apiRequest<Message[]>("/portal/tickets/"+ticketId+"/messages/"));}
    catch(e){setError(e instanceof Error?e.message:"Could not load ticket conversation.");}
  }
  useEffect(()=>{apiRequest<{authenticated:boolean}>("/auth/me/").then(load).catch(()=>router.replace("/login"));},[router]);
  useEffect(()=>{
    if(selectedTicket===null)return;
    const timer=window.setTimeout(()=>{void loadMessages(selectedTicket);},0);
    return ()=>window.clearTimeout(timer);
  },[selectedTicket]);

  async function createTicket(event:FormEvent<HTMLFormElement>){
    event.preventDefault();if(!clientId)return;setCreating(true);setError("");
    try{
      const created=await apiRequest<Ticket>("/portal/tickets/",{method:"POST",body:JSON.stringify({client:clientId,project:projectId?Number(projectId):null,subject,description})});
      setSubject("");setDescription("");setProjectId("");await load();setSelectedTicket(created.id);
    }catch(e){setError(e instanceof Error?e.message:"Could not submit support ticket.");}
    finally{setCreating(false);}
  }
  async function sendReply(event:FormEvent<HTMLFormElement>){
    event.preventDefault();if(!selectedTicket||!reply.trim())return;setSending(true);setError("");
    try{
      await apiRequest("/portal/tickets/"+selectedTicket+"/messages/",{method:"POST",body:JSON.stringify({body:reply})});
      setReply("");await loadMessages(selectedTicket);await load();
    }catch(e){setError(e instanceof Error?e.message:"Could not send reply.");}
    finally{setSending(false);}
  }
  async function logout(){await signOut();router.replace("/login");}
  const activeTicket=tickets.find(item=>item.id===selectedTicket)||null;
  const clientProjects=projects.filter(item=>item.client_account_id===clientId);

  return <main className="workspace-page">
    <header className="workspace-topbar"><a className="back-link" href="/portal"><Building2 size={16}/> BC Labs Client Portal</a><div className="workspace-top-right"><span className="environment"><i/> CLIENT ACCESS</span><button className="secondary-button" onClick={logout}><LogOut size={14}/> Sign out</button></div></header>
    <div className="workspace-content model-workspace">
      <div className="workspace-breadcrumb">BC LABS <span>/</span> CLIENT WORKSPACE</div>
      <div className="workspace-heading"><div><div className="eyebrow"><ShieldCheck size={14}/> SECURE CLIENT AREA</div><h1>Welcome, {me?.username||"Client"}</h1><p>View your delivery projects and communicate privately with the BC Labs support team.</p></div></div>
      {error&&<div className="model-alert model-alert-error">{error}</div>}
      {loading?<div className="registry-empty">Loading your workspace…</div>:<>
        <section className="registry-panel model-panel usage-table-panel">
          <div className="model-section-heading"><div className="model-section-icon"><Building2 size={17}/></div><div><h2>Your organizations</h2><p>Your access is limited to the client accounts assigned to your membership.</p></div></div>
          <div style={{padding:"14px 18px",display:"flex",gap:8,flexWrap:"wrap"}}>
            {me?.clients.map(client=><button key={client.id} className={clientId===client.id?"primary-button":"secondary-button"} onClick={()=>setClientId(client.id)}>{client.name} · {client.role}</button>)}
          </div>
        </section>
        <div className="usage-breakdown">
          <section className="registry-panel model-panel">
            <div className="model-section-heading"><div className="model-section-icon"><Building2 size={17}/></div><div><h2>Delivery projects</h2><p>Read-only project progress shared by BC Labs.</p></div></div>
            <div className="registry-list">
              {clientProjects.length?clientProjects.map(project=><article className="registry-list-item" key={project.id}><div><b>{project.name}</b><p>{project.description||"No project update yet."}</p></div><span className={"agent-status status-"+(project.status==="active"?"active":"draft")}>{project.status.replaceAll("_"," ")}</span></article>):<div className="registry-empty">No projects are linked to this account yet.</div>}
            </div>
          </section>
          <section className="registry-panel model-panel">
            <div className="model-section-heading"><div className="model-section-icon"><Plus size={17}/></div><div><h2>Open a support ticket</h2><p>Send a request to the registered BC Labs support team.</p></div></div>
            <form className="model-form" style={{padding:16}} onSubmit={createTicket}>
              <label>Subject<input required maxLength={220} value={subject} onChange={e=>setSubject(e.target.value)} placeholder="What do you need help with?"/></label>
              <label>Related project<select value={projectId} onChange={e=>setProjectId(e.target.value)}><option value="">General support</option>{clientProjects.map(project=><option key={project.id} value={project.id}>{project.name}</option>)}</select></label>
              <label>Details<textarea required rows={4} value={description} onChange={e=>setDescription(e.target.value)} placeholder="Describe the issue or request…"/></label>
              <button className="primary-button" disabled={creating||!clientId}>{creating?"Submitting…":"Submit support ticket"}</button>
            </form>
          </section>
        </div>
        <section className="registry-panel model-panel usage-table-panel">
          <div className="model-section-heading"><div className="model-section-icon"><LifeBuoy size={17}/></div><div><h2>Support conversations</h2><p>Only tickets belonging to your organization and their public replies are visible here.</p></div></div>
          <div className="portal-ticket-layout">
            <div className="portal-ticket-list">{tickets.filter(ticket=>ticket.client===clientId).map(ticket=><button key={ticket.id} className={selectedTicket===ticket.id?"portal-ticket active":"portal-ticket"} onClick={()=>setSelectedTicket(ticket.id)}><b>#{ticket.id} · {ticket.subject}</b><span>{ticket.status.replaceAll("_"," ")} · {ticket.message_count} messages</span></button>)}</div>
            <div className="portal-ticket-conversation">
              {activeTicket&&activeTicket.client===clientId?<><div className="portal-conversation-heading"><b>#{activeTicket.id} · {activeTicket.subject}</b><span>{activeTicket.status.replaceAll("_"," ")}</span></div><div className="portal-message-list">{messages.map(message=><article className="portal-message" key={message.id}><div><b>{message.author_username||"BC Labs"}</b><small>{new Date(message.created_at).toLocaleString()}</small></div><p>{message.body}</p></article>)}</div><form className="portal-reply" onSubmit={sendReply}><input value={reply} onChange={e=>setReply(e.target.value)} placeholder="Write a reply…" aria-label="Reply to support ticket"/><button className="primary-button" disabled={sending||!reply.trim()}><Send size={14}/>{sending?"Sending…":"Send"}</button></form></>:<div className="registry-empty"><MessageCircle size={20}/>Select a support conversation to view replies.</div>}
            </div>
          </div>
        </section>
      </>}
    </div>
  </main>;
}
