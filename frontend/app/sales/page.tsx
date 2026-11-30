"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, Building2, CheckCircle2, Handshake, Plus, RefreshCw, TrendingUp } from "lucide-react";
import { apiRequest } from "@/lib/api";

type Lead = { id:number; company_name:string; contact_name:string; email:string; phone:string; source:string; stage:string; estimated_value_usd:string|null; probability:number; next_follow_up:string|null; notes:string; owner_username:string; converted_client:number|null; converted_client_name:string|null };
const stages=["new","contacted","qualified","proposal","negotiation","won","lost"];
const label=(value:string)=>value.replaceAll("_"," ").replace(/\b\w/g,c=>c.toUpperCase());
const money=(value:string|null)=>value===null?"—":"$"+Number(value).toFixed(2);

export default function SalesPage(){
  const router=useRouter();
  const [leads,setLeads]=useState<Lead[]>([]);
  const [loading,setLoading]=useState(true);
  const [saving,setSaving]=useState(false);
  const [error,setError]=useState("");
  const [message,setMessage]=useState("");
  const [open,setOpen]=useState(false);
  const [company,setCompany]=useState("");
  const [contact,setContact]=useState("");
  const [email,setEmail]=useState("");
  const [phone,setPhone]=useState("");
  const [source,setSource]=useState("Website");
  const [value,setValue]=useState("");
  const [notes,setNotes]=useState("");

  async function load(){
    setLoading(true);setError("");
    try{setLeads(await apiRequest<Lead[]>("/crm/leads/"));}
    catch(e){const text=e instanceof Error?e.message:"Could not load sales pipeline.";setError(text);if(text.includes("401")||text.includes("403"))router.replace("/login");}
    finally{setLoading(false);}
  }
  useEffect(()=>{apiRequest<{user:{is_staff:boolean}}>("/auth/me/").then(session=>{if(!session.user.is_staff){router.replace("/portal");return;}void load();}).catch(()=>router.replace("/login"));},[router]);
  async function create(event:FormEvent<HTMLFormElement>){
    event.preventDefault();setSaving(true);setError("");
    try{
      await apiRequest("/crm/leads/",{method:"POST",body:JSON.stringify({company_name:company,contact_name:contact,email,phone,source,estimated_value_usd:value||null,notes})});
      setCompany("");setContact("");setEmail("");setPhone("");setValue("");setNotes("");setOpen(false);await load();
    }catch(e){setError(e instanceof Error?e.message:"Could not create lead.");}
    finally{setSaving(false);}
  }
  async function changeStage(lead:Lead,stage:string){
    setError("");try{await apiRequest("/crm/leads/"+lead.id+"/",{method:"PATCH",body:JSON.stringify({stage,probability:stage==="won"?100:stage==="lost"?0:lead.probability})});await load();}
    catch(e){setError(e instanceof Error?e.message:"Could not update lead stage.");}
  }
  async function convert(lead:Lead){
    setError("");setMessage("");
    try{const result=await apiRequest<{client:{name:string}}>("/crm/leads/"+lead.id+"/convert/",{method:"POST",body:"{}"});setMessage("Created client account: "+result.client.name);await load();}
    catch(e){setError(e instanceof Error?e.message:"Could not convert lead.");}
  }
  const openLeads=leads.filter(l=>!["won","lost"].includes(l.stage));
  const pipelineValue=openLeads.reduce((sum,l)=>sum+Number(l.estimated_value_usd||0),0);
  const wonValue=leads.filter(l=>l.stage==="won").reduce((sum,l)=>sum+Number(l.estimated_value_usd||0),0);

  return <main className="workspace-page">
    <header className="workspace-topbar"><Link href="/" className="back-link"><ArrowLeft size={16}/> Command centre</Link><span className="environment"><i/> INTERNAL CRM</span></header>
    <div className="workspace-content model-workspace">
      <div className="workspace-breadcrumb">BC LABS <span>/</span> SALES & CUSTOMER ACQUISITION</div>
      <div className="workspace-heading"><div><div className="eyebrow"><Handshake size={14}/> SALES OPERATIONS</div><h1>Sales pipeline</h1><p>Track prospects, follow-ups, deal values and convert won opportunities into client accounts.</p></div><div style={{display:"flex",gap:8}}><button className="secondary-button" onClick={load} disabled={loading}><RefreshCw size={14}/> Refresh</button><button className="primary-button" onClick={()=>setOpen(true)}><Plus size={15}/> New lead</button></div></div>
      {error&&<div className="model-alert model-alert-error">{error}</div>}{message&&<div className="model-alert model-alert-success">{message}</div>}
      <section className="model-overview-stats usage-stats">
        <div><span>OPEN OPPORTUNITIES</span><b>{openLeads.length}</b></div>
        <div><span>OPEN PIPELINE VALUE</span><b>{money(String(pipelineValue))}</b></div>
        <div><span>WON VALUE</span><b>{money(String(wonValue))}</b></div>
        <div><span>CONVERTED CLIENTS</span><b>{leads.filter(l=>l.converted_client).length}</b></div>
      </section>
      <section className="registry-panel model-panel usage-table-panel">
        <div className="model-section-heading"><div className="model-section-icon"><TrendingUp size={17}/></div><div><h2>Opportunity board</h2><p>Move each opportunity through the sales process. Only won leads can become client accounts.</p></div></div>
        {loading?<div className="registry-empty">Loading pipeline…</div>:leads.length===0?<div className="registry-empty"><Building2 size={20}/>No leads yet. Add your first prospect to begin.</div>:<div className="usage-table-wrap"><table className="usage-table"><thead><tr><th>COMPANY / CONTACT</th><th>VALUE</th><th>STAGE</th><th>FOLLOW-UP</th><th>OWNER</th><th></th></tr></thead><tbody>
          {leads.map(lead=><tr key={lead.id}><td><b>{lead.company_name}</b><br/><small>{lead.contact_name||"No contact"} · {lead.email||lead.phone||"No contact details"}</small></td><td>{money(lead.estimated_value_usd)}</td><td><select aria-label={"Stage for "+lead.company_name} value={lead.stage} onChange={e=>void changeStage(lead,e.target.value)}>{stages.map(stage=><option key={stage} value={stage}>{label(stage)}</option>)}</select></td><td>{lead.next_follow_up?new Date(lead.next_follow_up).toLocaleDateString():"—"}</td><td>{lead.owner_username}</td><td>{lead.stage==="won"&&!lead.converted_client?<button className="secondary-button" onClick={()=>void convert(lead)}><CheckCircle2 size={13}/> Convert</button>:lead.converted_client_name?<small>{lead.converted_client_name}</small>:null}</td></tr>)}
        </tbody></table></div>}
      </section>
      {open&&<div className="modal-backdrop" onMouseDown={e=>{if(e.target===e.currentTarget)setOpen(false);}}><section className="agent-modal" role="dialog" aria-modal="true"><div className="modal-heading"><div><span className="eyebrow">NEW OPPORTUNITY</span><h2>Add a sales lead</h2></div><button className="modal-close" onClick={()=>setOpen(false)}>×</button></div><form className="model-form" onSubmit={create}><label>Company / prospect<input required maxLength={180} value={company} onChange={e=>setCompany(e.target.value)}/></label><label>Contact name<input value={contact} onChange={e=>setContact(e.target.value)}/></label><div className="model-form-grid"><label>Email<input type="email" value={email} onChange={e=>setEmail(e.target.value)}/></label><label>Phone<input value={phone} onChange={e=>setPhone(e.target.value)}/></label></div><div className="model-form-grid"><label>Lead source<input value={source} onChange={e=>setSource(e.target.value)}/></label><label>Estimated value (USD)<input type="number" min="0" step="0.01" value={value} onChange={e=>setValue(e.target.value)}/></label></div><label>Notes<textarea rows={3} value={notes} onChange={e=>setNotes(e.target.value)}/></label><div className="modal-actions"><button type="button" className="secondary-button" onClick={()=>setOpen(false)}>Cancel</button><button className="primary-button" disabled={saving}>{saving?"Saving…":"Create lead"}</button></div></form></section></div>}
    </div>
  </main>;
}
