"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, Building2, Plus, RefreshCw, Users } from "lucide-react";
import { apiRequest } from "@/lib/api";

type Client={id:number;name:string;slug:string;legal_name:string;billing_email:string;phone:string;status:string;membership_count:number;project_count:number};
type Membership={id:number;client:number;client_name:string;user:number;username:string;role:string;is_active:boolean};
export default function ClientsPage(){
  const router=useRouter();
  const [clients,setClients]=useState<Client[]>([]);
  const [memberships,setMemberships]=useState<Membership[]>([]);
  const [loading,setLoading]=useState(true);
  const [saving,setSaving]=useState(false);
  const [error,setError]=useState("");
  const [name,setName]=useState("");
  const [legalName,setLegalName]=useState("");
  const [email,setEmail]=useState("");
  const [phone,setPhone]=useState("");
  const [selectedClient,setSelectedClient]=useState("");
  const [userId,setUserId]=useState("");
  const [role,setRole]=useState("member");

  async function load(){
    setLoading(true);setError("");
    try{const [clientRows,membershipRows]=await Promise.all([apiRequest<Client[]>("/clients/"),apiRequest<Membership[]>("/client-memberships/")]);setClients(clientRows);setMemberships(membershipRows);setSelectedClient(current=>current||String(clientRows[0]?.id||""));}
    catch(e){const text=e instanceof Error?e.message:"Could not load client accounts.";setError(text);if(text.includes("401")||text.includes("403"))router.replace("/login");}
    finally{setLoading(false);}
  }
  useEffect(()=>{apiRequest<{user:{is_staff:boolean}}>("/auth/me/").then(session=>{if(!session.user.is_staff){router.replace("/portal");return;}void load();}).catch(()=>router.replace("/login"));},[router]);
  async function createClient(event:FormEvent<HTMLFormElement>){
    event.preventDefault();setSaving(true);setError("");
    try{await apiRequest("/clients/",{method:"POST",body:JSON.stringify({name,legal_name:legalName,billing_email:email,phone,status:"active"})});setName("");setLegalName("");setEmail("");setPhone("");await load();}
    catch(e){setError(e instanceof Error?e.message:"Could not create client account.");}
    finally{setSaving(false);}
  }
  async function addMember(event:FormEvent<HTMLFormElement>){
    event.preventDefault();setSaving(true);setError("");
    try{await apiRequest("/client-memberships/",{method:"POST",body:JSON.stringify({client:Number(selectedClient),user:Number(userId),role,is_active:true})});setUserId("");await load();}
    catch(e){setError(e instanceof Error?e.message:"Could not assign client membership.");}
    finally{setSaving(false);}
  }
  async function toggleMembership(item:Membership){
    try{await apiRequest("/client-memberships/"+item.id+"/",{method:"PATCH",body:JSON.stringify({is_active:!item.is_active})});await load();}
    catch(e){setError(e instanceof Error?e.message:"Could not update membership.");}
  }
  return <main className="workspace-page">
    <header className="workspace-topbar"><Link href="/" className="back-link"><ArrowLeft size={16}/> Command centre</Link><span className="environment"><i/> CLIENT ADMINISTRATION</span></header>
    <div className="workspace-content model-workspace">
      <div className="workspace-breadcrumb">BC LABS <span>/</span> CUSTOMER MANAGEMENT</div>
      <div className="workspace-heading"><div><div className="eyebrow"><Users size={14}/> CLIENT OPERATIONS</div><h1>Client accounts</h1><p>Register client organizations and grant individual users access to their isolated portal.</p></div><button className="secondary-button" onClick={load} disabled={loading}><RefreshCw size={14}/> Refresh</button></div>
      {error&&<div className="model-alert model-alert-error">{error}</div>}
      <div className="model-layout">
        <section className="registry-panel model-panel">
          <div className="model-section-heading"><div className="model-section-icon"><Building2 size={17}/></div><div><h2>Register a client</h2><p>Create an organization account.</p></div></div>
          <form className="model-form" style={{padding:16}} onSubmit={createClient}>
            <label>Organization name<input required value={name} onChange={e=>setName(e.target.value)}/></label>
            <label>Legal name<input value={legalName} onChange={e=>setLegalName(e.target.value)}/></label>
            <label>Billing email<input type="email" value={email} onChange={e=>setEmail(e.target.value)}/></label>
            <label>Phone<input value={phone} onChange={e=>setPhone(e.target.value)}/></label>
            <button className="primary-button" disabled={saving||!name.trim()}><Plus size={14}/> Create client account</button>
          </form>
        </section>
        <section className="registry-panel model-panel">
          <div className="model-section-heading"><div className="model-section-icon"><Users size={17}/></div><div><h2>Grant portal access</h2><p>Assign an existing Django user to a client organization.</p></div></div>
          <form className="model-form" style={{padding:16}} onSubmit={addMember}>
            <label>Client account<select required value={selectedClient} onChange={e=>setSelectedClient(e.target.value)}><option value="">Choose a client</option>{clients.map(client=><option key={client.id} value={client.id}>{client.name}</option>)}</select></label>
            <label>Existing user ID<input required type="number" min="1" value={userId} onChange={e=>setUserId(e.target.value)} placeholder="Create the user in Django Admin first"/></label>
            <label>Access role<select value={role} onChange={e=>setRole(e.target.value)}><option value="owner">Owner</option><option value="admin">Administrator</option><option value="member">Member</option></select></label>
            <button className="primary-button" disabled={saving||!selectedClient||!userId}><Plus size={14}/> Assign portal access</button>
            <p className="field-hint">Password setup and email invitations are not yet connected. Create the user securely in Django Admin, then assign membership here.</p>
          </form>
        </section>
      </div>
      <section className="registry-panel model-panel usage-table-panel">
        <div className="model-section-heading"><div className="model-section-icon"><Building2 size={17}/></div><div><h2>Client portfolio</h2><p>Client accounts, linked projects and portal membership counts.</p></div></div>
        {loading?<div className="registry-empty">Loading client accounts…</div>:clients.length===0?<div className="registry-empty">No client accounts have been registered.</div>:<div className="usage-table-wrap"><table className="usage-table"><thead><tr><th>CLIENT</th><th>BILLING CONTACT</th><th>PROJECTS</th><th>MEMBERS</th><th>STATUS</th></tr></thead><tbody>{clients.map(client=><tr key={client.id}><td><b>{client.name}</b><br/><small>{client.legal_name||client.slug}</small></td><td>{client.billing_email||"—"}<br/><small>{client.phone}</small></td><td>{client.project_count}</td><td>{client.membership_count}</td><td>{client.status}</td></tr>)}</tbody></table></div>}
      </section>
      <section className="registry-panel model-panel usage-table-panel">
        <div className="model-section-heading"><div className="model-section-icon"><Users size={17}/></div><div><h2>Portal memberships</h2><p>Deactivate access immediately when a user no longer needs the portal.</p></div></div>
        {memberships.length===0?<div className="registry-empty">No client memberships have been assigned.</div>:<div className="usage-table-wrap"><table className="usage-table"><thead><tr><th>CLIENT</th><th>USER</th><th>ROLE</th><th>ACCESS</th><th></th></tr></thead><tbody>{memberships.map(item=><tr key={item.id}><td>{item.client_name}</td><td>{item.username} · #{item.user}</td><td>{item.role}</td><td>{item.is_active?"Active":"Disabled"}</td><td><button className="secondary-button" onClick={()=>void toggleMembership(item)}>{item.is_active?"Disable":"Enable"}</button></td></tr>)}</tbody></table></div>}
      </section>
    </div>
  </main>;
}
