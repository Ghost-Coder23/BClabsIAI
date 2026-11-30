"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, Headset, MessageCircle, RefreshCw, Send, ShieldCheck } from "lucide-react";
import { apiRequest } from "@/lib/api";

type Ticket = { id:number; client:number; client_name:string; project:number|null; project_name:string|null; subject:string; description:string; category:string; status:string; priority:string; created_by_username:string; assigned_to:number|null; assigned_to_username:string|null; message_count:number; created_at:string; updated_at:string };
type Message = { id:number; author_username:string|null; body:string; is_internal:boolean; created_at:string };
const statuses=["open","in_progress","waiting_client","resolved","closed"];
const priorities=["low","normal","high","urgent"];
const label=(value:string)=>value.replaceAll("_"," ").replace(/\b\w/g,c=>c.toUpperCase());

export default function SupportPage(){
  const router=useRouter();
  const [tickets,setTickets]=useState<Ticket[]>([]);
  const [selectedId,setSelectedId]=useState<number|null>(null);
  const [messages,setMessages]=useState<Message[]>([]);
  const [reply,setReply]=useState("");
  const [internal,setInternal]=useState(false);
  const [loading,setLoading]=useState(true);
  const [sending,setSending]=useState(false);
  const [error,setError]=useState("");

  async function load(){
    setLoading(true);setError("");
    try{
      const rows=await apiRequest<Ticket[]>("/support/tickets/");
      setTickets(rows);setSelectedId(current=>current??rows[0]?.id??null);
    }catch(e){const text=e instanceof Error?e.message:"Could not load support tickets.";setError(text);if(text.includes("401")||text.includes("403"))router.replace("/login");}
    finally{setLoading(false);}
  }
  async function loadMessages(id:number){
    try{setMessages(await apiRequest<Message[]>("/support/tickets/"+id+"/messages/"));}
    catch(e){setError(e instanceof Error?e.message:"Could not load ticket messages.");}
  }
  useEffect(()=>{apiRequest<{user:{is_staff:boolean}}>("/auth/me/").then(session=>{if(!session.user.is_staff){router.replace("/portal");return;}void load();}).catch(()=>router.replace("/login"));},[router]);
  useEffect(()=>{
    if(selectedId===null)return;
    const timer=window.setTimeout(()=>{void loadMessages(selectedId);},0);
    return ()=>window.clearTimeout(timer);
  },[selectedId]);

  async function updateTicket(ticket:Ticket,field:"status"|"priority",value:string){
    try{await apiRequest("/support/tickets/"+ticket.id+"/",{method:"PATCH",body:JSON.stringify({[field]:value})});await load();}
    catch(e){setError(e instanceof Error?e.message:"Could not update ticket.");}
  }
  async function sendMessage(event:FormEvent<HTMLFormElement>){
    event.preventDefault();if(!selectedId||!reply.trim())return;setSending(true);setError("");
    try{
      await apiRequest("/support/tickets/"+selectedId+"/messages/",{method:"POST",body:JSON.stringify({body:reply,is_internal:internal})});
      setReply("");setInternal(false);await loadMessages(selectedId);await load();
    }catch(e){setError(e instanceof Error?e.message:"Could not send support response.");}
    finally{setSending(false);}
  }
  const active=tickets.find(ticket=>ticket.id===selectedId)||null;

  return <main className="workspace-page">
    <header className="workspace-topbar"><Link href="/" className="back-link"><ArrowLeft size={16}/> Command centre</Link><span className="environment"><i/> INTERNAL SUPPORT</span></header>
    <div className="workspace-content model-workspace">
      <div className="workspace-breadcrumb">BC LABS <span>/</span> CLIENT OPERATIONS</div>
      <div className="workspace-heading"><div><div className="eyebrow"><Headset size={14}/> CLIENT SUCCESS</div><h1>Support desk</h1><p>Manage client requests, service conversations, internal notes and ticket priorities.</p></div><button className="secondary-button" onClick={load} disabled={loading}><RefreshCw size={14}/> Refresh</button></div>
      {error&&<div className="model-alert model-alert-error">{error}</div>}
      <section className="registry-panel model-panel usage-table-panel">
        <div className="model-section-heading"><div className="model-section-icon"><ShieldCheck size={17}/></div><div><h2>Support queue</h2><p>{tickets.filter(t=>!["resolved","closed"].includes(t.status)).length} active tickets · {tickets.length} total</p></div></div>
        {loading?<div className="registry-empty">Loading support queue…</div>:<div className="portal-ticket-layout">
          <div className="portal-ticket-list">{tickets.map(ticket=><button key={ticket.id} className={selectedId===ticket.id?"portal-ticket active":"portal-ticket"} onClick={()=>setSelectedId(ticket.id)}><b>#{ticket.id} · {ticket.subject}</b><span>{ticket.client_name} · {label(ticket.status)}</span><span>{label(ticket.priority)} priority · {ticket.message_count} messages</span></button>)}</div>
          <div className="portal-ticket-conversation">
            {active?<><div className="portal-conversation-heading"><div><b>#{active.id} · {active.subject}</b><small style={{display:"block",marginTop:4,color:"#8b92a1"}}>{active.client_name}{active.project_name?" · "+active.project_name:""} · Opened by {active.created_by_username}</small></div><span>{label(active.status)}</span></div>
              <div className="model-form-grid" style={{padding:"12px 16px"}}><label>Status<select value={active.status} onChange={e=>void updateTicket(active,"status",e.target.value)}>{statuses.map(s=><option key={s} value={s}>{label(s)}</option>)}</select></label><label>Priority<select value={active.priority} onChange={e=>void updateTicket(active,"priority",e.target.value)}>{priorities.map(p=><option key={p} value={p}>{label(p)}</option>)}</select></label></div>
              <div className="portal-message-list"><article className="portal-message"><div><b>Initial request · {active.created_by_username}</b><small>{new Date(active.created_at).toLocaleString()}</small></div><p>{active.description}</p></article>{messages.map(message=><article className={message.is_internal?"portal-message internal-note":"portal-message"} key={message.id}><div><b>{message.author_username||"BC Labs"} {message.is_internal?"· INTERNAL NOTE":""}</b><small>{new Date(message.created_at).toLocaleString()}</small></div><p>{message.body}</p></article>)}</div>
              <form className="model-form" style={{padding:"12px 14px",borderTop:"1px solid #eceef3"}} onSubmit={sendMessage}><label>Reply or internal note<textarea rows={3} value={reply} onChange={e=>setReply(e.target.value)} placeholder="Write a response for the client or add an internal note…"/></label><label className="model-checkbox"><input type="checkbox" checked={internal} onChange={e=>setInternal(e.target.checked)}/> Internal note (hidden from client)</label><button className="primary-button" disabled={sending||!reply.trim()}><Send size={14}/>{sending?"Sending…":internal?"Add internal note":"Send client reply"}</button></form>
            </>:<div className="registry-empty"><MessageCircle size={20}/>Select a ticket to view the conversation.</div>}
          </div>
        </div>}
      </section>
    </div>
  </main>;
}
