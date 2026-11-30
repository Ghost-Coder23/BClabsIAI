"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, Megaphone, Plus, RefreshCw, Users } from "lucide-react";
import { apiRequest } from "@/lib/api";

type Campaign={id:number;name:string;channel:string;objective:string;subject:string;message_body:string;status:string;planned_budget_usd:string;actual_spend_usd:string;recipient_count:number;owner_username:string;starts_at:string|null;ends_at:string|null};
type Lead={id:number;company_name:string;email:string;stage:string};
type Client={id:number;name:string};
type Recipient={id:number;campaign:number;lead:number|null;lead_name:string|null;client:number|null;client_name:string|null;status:string};
const label=(v:string)=>v.replaceAll("_"," ").replace(/\b\w/g,c=>c.toUpperCase());
const money=(v:string)=>"$"+Number(v||0).toFixed(2);

export default function MarketingPage(){
  const router=useRouter();
  const [campaigns,setCampaigns]=useState<Campaign[]>([]);
  const [leads,setLeads]=useState<Lead[]>([]);
  const [clients,setClients]=useState<Client[]>([]);
  const [recipients,setRecipients]=useState<Recipient[]>([]);
  const [loading,setLoading]=useState(true);
  const [saving,setSaving]=useState(false);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");
  const [name,setName]=useState("");
  const [channel,setChannel]=useState("email");
  const [objective,setObjective]=useState("");
  const [subject,setSubject]=useState("");
  const [body,setBody]=useState("");
  const [plannedBudget,setPlannedBudget]=useState("0");
  const [campaignId,setCampaignId]=useState("");
  const [targetType,setTargetType]=useState("lead");
  const [targetId,setTargetId]=useState("");

  async function load(){
    setLoading(true);setError("");
    try{
      const [campaignRows,leadRows,clientRows,recipientRows]=await Promise.all([
        apiRequest<Campaign[]>("/marketing/campaigns/"),
        apiRequest<Lead[]>("/crm/leads/"),
        apiRequest<Client[]>("/clients/"),
        apiRequest<Recipient[]>("/marketing/recipients/"),
      ]);
      setCampaigns(campaignRows);setLeads(leadRows);setClients(clientRows);setRecipients(recipientRows);
      setCampaignId(current=>current||String(campaignRows[0]?.id||""));
    }catch(e){const text=e instanceof Error?e.message:"Could not load marketing workspace.";setError(text);if(text.includes("401")||text.includes("403"))router.replace("/login");}
    finally{setLoading(false);}
  }
  useEffect(()=>{apiRequest<{user:{is_staff:boolean}}>("/auth/me/").then(session=>{if(!session.user.is_staff){router.replace("/portal");return;}void load();}).catch(()=>router.replace("/login"));},[router]);
  async function createCampaign(event:FormEvent<HTMLFormElement>){
    event.preventDefault();setSaving(true);setError("");setNotice("");
    try{await apiRequest("/marketing/campaigns/",{method:"POST",body:JSON.stringify({name,channel,objective,subject,message_body:body,planned_budget_usd:plannedBudget,status:"draft"})});setName("");setObjective("");setSubject("");setBody("");setPlannedBudget("0");setNotice("Campaign draft created. No messages have been sent.");await load();}
    catch(e){setError(e instanceof Error?e.message:"Could not create campaign.");}
    finally{setSaving(false);}
  }
  async function addRecipient(event:FormEvent<HTMLFormElement>){
    event.preventDefault();if(!campaignId||!targetId)return;setSaving(true);setError("");setNotice("");
    const target=targetType==="lead"?{lead:Number(targetId),client:null}:{lead:null,client:Number(targetId)};
    try{await apiRequest("/marketing/recipients/",{method:"POST",body:JSON.stringify({campaign:Number(campaignId),...target,status:"selected"})});setTargetId("");setNotice("Recipient added to campaign audience.");await load();}
    catch(e){setError(e instanceof Error?e.message:"Could not add campaign recipient.");}
    finally{setSaving(false);}
  }
  async function changeStatus(campaign:Campaign,status:string){
    try{await apiRequest("/marketing/campaigns/"+campaign.id+"/",{method:"PATCH",body:JSON.stringify({status})});await load();}
    catch(e){setError(e instanceof Error?e.message:"Could not update campaign.");}
  }
  const activeCampaigns=campaigns.filter(c=>["scheduled","active"].includes(c.status)).length;
  const totalRecipients=campaigns.reduce((sum,c)=>sum+c.recipient_count,0);
  return <main className="workspace-page">
    <header className="workspace-topbar"><Link href="/" className="back-link"><ArrowLeft size={16}/> Command centre</Link><span className="environment"><i/> MARKETING OPERATIONS</span></header>
    <div className="workspace-content model-workspace">
      <div className="workspace-breadcrumb">BC LABS <span>/</span> GROWTH & ACQUISITION</div>
      <div className="workspace-heading"><div><div className="eyebrow"><Megaphone size={14}/> MARKETING DEPARTMENT</div><h1>Campaign studio</h1><p>Plan campaigns, prepare channel content, build audiences from CRM leads and client accounts, and track campaign activity.</p></div><button className="secondary-button" onClick={load} disabled={loading}><RefreshCw size={14}/> Refresh</button></div>
      <div className="model-notice"><Megaphone size={17}/><div><b>Drafting and audience management only</b><span>Email, WhatsApp and social publishing connectors are not yet configured. This workspace does not send messages or claim delivery. Campaigns remain drafts until you manage their status.</span></div></div>
      {error&&<div className="model-alert model-alert-error">{error}</div>}{notice&&<div className="model-alert model-alert-success">{notice}</div>}
      <section className="model-overview-stats usage-stats"><div><span>CAMPAIGNS</span><b>{campaigns.length}</b></div><div><span>ACTIVE / SCHEDULED</span><b>{activeCampaigns}</b></div><div><span>SELECTED RECIPIENTS</span><b>{totalRecipients}</b></div><div><span>PLANNED BUDGET</span><b>{money(String(campaigns.reduce((sum,c)=>sum+Number(c.planned_budget_usd),0)))}</b></div></section>
      <div className="model-layout">
        <section className="registry-panel model-panel"><div className="model-section-heading"><div className="model-section-icon"><Megaphone size={17}/></div><div><h2>Create campaign</h2><p>Prepare the campaign brief and content.</p></div></div>
          <form className="model-form" style={{padding:16}} onSubmit={createCampaign}>
            <label>Campaign name<input required value={name} onChange={e=>setName(e.target.value)}/></label>
            <div className="model-form-grid"><label>Channel<select value={channel} onChange={e=>setChannel(e.target.value)}><option value="email">Email</option><option value="whatsapp">WhatsApp</option><option value="linkedin">LinkedIn</option><option value="facebook">Facebook</option><option value="website">Website</option><option value="other">Other</option></select></label><label>Planned budget USD<input type="number" min="0" step="0.01" value={plannedBudget} onChange={e=>setPlannedBudget(e.target.value)}/></label></div>
            <label>Objective<input value={objective} onChange={e=>setObjective(e.target.value)} placeholder="Generate demos, renewals, awareness…"/></label>
            <label>Subject / headline<input value={subject} onChange={e=>setSubject(e.target.value)}/></label>
            <label>Message / content<textarea rows={5} value={body} onChange={e=>setBody(e.target.value)} placeholder="Draft the campaign content here…"/></label>
            <button className="primary-button" disabled={saving||!name.trim()}><Plus size={14}/> Save campaign draft</button>
          </form>
        </section>
        <section className="registry-panel model-panel"><div className="model-section-heading"><div className="model-section-icon"><Users size={17}/></div><div><h2>Build campaign audience</h2><p>Add a CRM lead or registered client to a campaign.</p></div></div>
          <form className="model-form" style={{padding:16}} onSubmit={addRecipient}>
            <label>Campaign<select required value={campaignId} onChange={e=>setCampaignId(e.target.value)}><option value="">Choose campaign</option>{campaigns.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
            <label>Recipient type<select value={targetType} onChange={e=>{setTargetType(e.target.value);setTargetId("");}}><option value="lead">CRM lead</option><option value="client">Client account</option></select></label>
            <label>Recipient<select required value={targetId} onChange={e=>setTargetId(e.target.value)}><option value="">Choose recipient</option>{targetType==="lead"?leads.map(lead=><option key={lead.id} value={lead.id}>{lead.company_name} · {lead.stage}</option>):clients.map(client=><option key={client.id} value={client.id}>{client.name}</option>)}</select></label>
            <button className="primary-button" disabled={saving||!campaignId||!targetId}><Plus size={14}/> Add audience member</button>
          </form>
          <div className="registry-list">{recipients.slice(0,12).map(row=><article className="registry-list-item" key={row.id}><div><b>{row.lead_name||row.client_name}</b><p>{campaigns.find(c=>c.id===row.campaign)?.name||"Campaign"} · {label(row.status)}</p></div><span className="agent-status">{label(row.status)}</span></article>)}{recipients.length===0&&<div className="registry-empty">No campaign recipients selected yet.</div>}</div>
        </section>
      </div>
      <section className="registry-panel model-panel usage-table-panel"><div className="model-section-heading"><div className="model-section-icon"><Megaphone size={17}/></div><div><h2>Campaign register</h2><p>Campaign status is an internal planning state; outbound delivery is not connected.</p></div></div>
        {loading?<div className="registry-empty">Loading campaigns…</div>:campaigns.length===0?<div className="registry-empty">No campaigns created yet.</div>:<div className="usage-table-wrap"><table className="usage-table"><thead><tr><th>CAMPAIGN</th><th>CHANNEL</th><th>RECIPIENTS</th><th>PLANNED / ACTUAL</th><th>STATUS</th></tr></thead><tbody>{campaigns.map(c=><tr key={c.id}><td><b>{c.name}</b><br/><small>{c.objective}</small></td><td>{label(c.channel)}</td><td>{c.recipient_count}</td><td>{money(c.planned_budget_usd)} / {money(c.actual_spend_usd)}</td><td><select value={c.status} onChange={e=>void changeStatus(c,e.target.value)}>{["draft","scheduled","active","paused","completed","archived"].map(status=><option key={status} value={status}>{label(status)}</option>)}</select></td></tr>)}</tbody></table></div>}
      </section>
    </div>
  </main>;
}
