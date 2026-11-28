"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, Cpu, Plus, Search, ShieldCheck, Sparkles, Wifi, CheckCircle2, AlertCircle, RefreshCw, X, KeyRound, Layers3 } from "lucide-react";
import { apiRequest } from "@/lib/api";

type Provider = { id:number; name:string; slug:string; base_url:string; key_configured:boolean; masked_key:string; is_active:boolean; is_default:boolean; model_count:number };
type AIModel = { id:number; provider:number; provider_name:string; model_id:string; display_name:string; capabilities:string[]; context_window:number; input_cost_per_million:string; output_cost_per_million:string; pricing_status:"free"|"paid"|"unknown"; is_enabled:boolean; is_default:boolean };
type DiscoveredModel = { id:string; owned_by:string };
type ConnectionResult = { ok:boolean; detail:string; models:DiscoveredModel[] };

export default function ModelsPage() {
  const router = useRouter();
  const [providers,setProviders] = useState<Provider[]>([]);
  const [models,setModels] = useState<AIModel[]>([]);
  const [loading,setLoading] = useState(true);
  const [error,setError] = useState("");
  const [notice,setNotice] = useState("");
  const [saving,setSaving] = useState(false);
  const [testing,setTesting] = useState<number|null>(null);
  const [providerName,setProviderName] = useState("OpenAI");
  const [baseUrl,setBaseUrl] = useState("https://api.openai.com/v1");
  const [apiKey,setApiKey] = useState("");
  const [rotatingProvider,setRotatingProvider] = useState<number|null>(null);
  const [replacementKey,setReplacementKey] = useState("");
  const [providerDefault,setProviderDefault] = useState(true);
  const [selectedProvider,setSelectedProvider] = useState("");
  const [modelId,setModelId] = useState("");
  const [displayName,setDisplayName] = useState("");
  const [inputCost,setInputCost] = useState("0");
  const [outputCost,setOutputCost] = useState("0");
  const [pricingStatus,setPricingStatus] = useState<"free"|"paid"|"unknown">("unknown");
  const [contextWindow,setContextWindow] = useState("0");
  const [capabilities,setCapabilities] = useState("text, reasoning");
  const [available,setAvailable] = useState<Record<number,DiscoveredModel[]>>({});
  const [connection,setConnection] = useState<Record<number,string>>({});
  const [search,setSearch] = useState("");

  async function loadData() {
    setLoading(true); setError("");
    try {
      const [p,m] = await Promise.all([apiRequest<Provider[]>("/ai-providers/"),apiRequest<AIModel[]>("/ai-models/")]);
      setProviders(p); setModels(m);
      if (!selectedProvider && p.length) setSelectedProvider(String(p[0].id));
    } catch(e) {
      const message=e instanceof Error?e.message:"Could not load AI model settings.";
      if(message.includes("401")||message.includes("403")) router.replace("/login"); else setError(message);
    } finally { setLoading(false); }
  }
  useEffect(()=>{apiRequest<{authenticated:boolean}>("/auth/me/").then(loadData).catch(()=>router.replace("/login"));},[router]);

  async function createProvider(e:FormEvent<HTMLFormElement>) {
    e.preventDefault(); setSaving(true); setError(""); setNotice("");
    try {
      const created=await apiRequest<Provider>("/ai-providers/",{method:"POST",body:JSON.stringify({name:providerName,base_url:baseUrl,api_key:apiKey,is_active:true,is_default:providerDefault})});
      setApiKey(""); setSelectedProvider(String(created.id)); setNotice("Provider saved. Your API key is encrypted on the server and is never returned to the browser."); await loadData();
    } catch(e) { setError(e instanceof Error?e.message:"Could not save provider."); } finally { setSaving(false); }
  }

  async function testProvider(provider:Provider) {
    setTesting(provider.id); setError(""); setNotice(""); setConnection(v=>({...v,[provider.id]:"Testing connection…"}));
    try {
      const result=await apiRequest<ConnectionResult>(`/ai-providers/${provider.id}/test/`,{method:"POST",body:JSON.stringify({})});
      setAvailable(v=>({...v,[provider.id]:result.models})); setConnection(v=>({...v,[provider.id]:`Connected · ${result.models.length} models discovered`}));
      setNotice(result.detail);
    } catch(e) { const msg=e instanceof Error?e.message:"Connection test failed."; setConnection(v=>({...v,[provider.id]:msg})); }
    finally { setTesting(null); }
  }

  async function saveReplacementKey(provider:Provider) {
    if(!replacementKey.trim()) return;
    setSaving(true); setError(""); setNotice("");
    try {
      await apiRequest<Provider>(`/ai-providers/${provider.id}/`,{method:"PATCH",body:JSON.stringify({api_key:replacementKey})});
      setReplacementKey(""); setRotatingProvider(null); setNotice(`API key for ${provider.name} was replaced securely.`); await loadData();
    } catch(e) { setError(e instanceof Error?e.message:"Could not replace provider key."); }
    finally { setSaving(false); }
  }

  async function setDefaultProvider(provider:Provider) {
    setError(""); setNotice("");
    try { await apiRequest<Provider>(`/ai-providers/${provider.id}/`,{method:"PATCH",body:JSON.stringify({is_default:true})}); setNotice(`${provider.name} is now the default provider.`); await loadData(); }
    catch(e) { setError(e instanceof Error?e.message:"Could not update default provider."); }
  }

  async function addModel(e:FormEvent<HTMLFormElement>) {
    e.preventDefault(); setSaving(true); setError(""); setNotice("");
    try {
      await apiRequest<AIModel>("/ai-models/",{method:"POST",body:JSON.stringify({provider:Number(selectedProvider),model_id:modelId,display_name:displayName||modelId,capabilities:capabilities.split(",").map(x=>x.trim()).filter(Boolean),context_window:Number(contextWindow)||0,input_cost_per_million:inputCost,output_cost_per_million:outputCost,pricing_status:pricingStatus,is_enabled:true,is_default:models.length===0 || (providers.find(p=>p.id===Number(selectedProvider))?.is_default===true && !models.some(m=>m.provider===Number(selectedProvider)&&m.is_default))})});
      setModelId(""); setDisplayName(""); setNotice("Model added to the registry."); await loadData();
    } catch(e) { setError(e instanceof Error?e.message:"Could not add model."); } finally { setSaving(false); }
  }

  async function addDiscovered(provider:Provider, item:DiscoveredModel) {
    if(models.some(m=>m.provider===provider.id&&m.model_id===item.id)) return;
    setError(""); setNotice("");
    try {
      const id=item.id.toLowerCase();
      const inferred=["text",...(id.includes("code")||id.includes("coder")?["coding"]:[]),...(id.includes("reason")||id.includes("-r1")?["reasoning"]:[]),...(id.includes("vision")||id.includes("-vl")?["vision"]:[])];
      await apiRequest<AIModel>("/ai-models/",{method:"POST",body:JSON.stringify({provider:provider.id,model_id:item.id,display_name:item.id,capabilities:inferred,pricing_status:"unknown",is_enabled:true,is_default:models.length===0 || (provider.is_default && !models.some(m=>m.provider===provider.id&&m.is_default))})});
      setNotice(`${item.id} added to the model registry.`); await loadData();
    } catch(e) { setError(e instanceof Error?e.message:"Could not add discovered model."); }
  }

  async function setDefaultModel(model:AIModel) {
    setError(""); setNotice("");
    try { await apiRequest<AIModel>(`/ai-models/${model.id}/`,{method:"PATCH",body:JSON.stringify({is_default:true})}); setNotice(`${model.display_name||model.model_id} is now the default model.`); await loadData(); }
    catch(e) { setError(e instanceof Error?e.message:"Could not update default model."); }
  }

  const filtered=models.filter(m=>`${m.display_name} ${m.model_id} ${m.provider_name}`.toLowerCase().includes(search.toLowerCase()));
  return <main className="workspace-page">
    <header className="workspace-topbar"><Link href="/" className="back-link"><ArrowLeft size={16}/> Command centre</Link><div className="workspace-top-right"><span className="environment"><i/> DEVELOPMENT</span><div className="top-avatar">BC</div></div></header>
    <div className="workspace-content model-workspace">
      <div className="workspace-breadcrumb">BC LABS <span>/</span> AI INFRASTRUCTURE <span>/</span> MODEL MANAGEMENT</div>
      <div className="workspace-heading"><div><div className="eyebrow"><Sparkles size={14}/> INTELLIGENCE CONFIGURATION</div><h1>AI Model Management</h1><p>Connect providers, manage model availability and choose the default intelligence layer.</p></div><span className="model-security-chip"><ShieldCheck size={14}/> Encrypted credentials</span></div>
      {error&&<div className="model-alert model-alert-error"><AlertCircle size={16}/>{error}</div>}
      {notice&&<div className="model-alert model-alert-success"><CheckCircle2 size={16}/>{notice}</div>}
      <section className="model-overview-stats"><div><span>CONNECTED PROVIDERS</span><b>{providers.filter(p=>p.is_active).length}</b></div><div><span>REGISTERED MODELS</span><b>{models.length}</b></div><div><span>ENABLED MODELS</span><b>{models.filter(m=>m.is_enabled).length}</b></div><div><span>DEFAULT MODEL</span><b className="model-default-stat">{models.find(m=>m.is_default)?.display_name||"Not set"}</b></div></section>
      <div className="model-layout">
        <section className="registry-panel model-panel">
          <div className="model-section-heading"><div className="model-section-icon"><KeyRound size={17}/></div><div><h2>Provider connections</h2><p>Manage compatible AI APIs and encrypted credentials.</p></div></div>
          {loading?<div className="registry-empty">Loading provider configuration…</div>:providers.length===0?<div className="model-empty"><Cpu size={22}/><b>No AI providers connected</b><span>Add your first provider to make AI models available to the workforce.</span></div>:<div className="provider-list">{providers.map(p=><article className="provider-card" key={p.id}><div className="provider-card-top"><div className="provider-logo"><Cpu size={18}/></div><div className="provider-main"><b>{p.name}</b><span>{p.base_url}</span></div>{p.is_default&&<span className="default-pill">DEFAULT</span>}</div><div className="provider-credential"><span className={p.key_configured?"credential-dot configured":"credential-dot"}/><span>{p.key_configured?`API key · ${p.masked_key}`:"API key not configured"}</span><span className="provider-model-count">{p.model_count} models</span></div>{connection[p.id]&&<div className={connection[p.id].startsWith("Connected")?"connection-state connected":"connection-state"}>{connection[p.id]}</div>}<div className="provider-actions"><button className="secondary-button" onClick={()=>testProvider(p)} disabled={testing===p.id}>{testing===p.id?<RefreshCw size={13} className="spin-icon"/>:<Wifi size={13}/>} Test connection</button><button className="text-action" onClick={()=>{setRotatingProvider(rotatingProvider===p.id?null:p.id);setReplacementKey("");}}>{rotatingProvider===p.id?"Cancel key change":"Rotate API key"}</button>{!p.is_default&&<button className="text-action" onClick={()=>setDefaultProvider(p)}>Set as default</button>}</div>{rotatingProvider===p.id&&<div className="key-rotation-form"><input type="password" value={replacementKey} onChange={e=>setReplacementKey(e.target.value)} placeholder="Enter replacement API key" autoComplete="new-password"/><button className="secondary-button" disabled={saving||!replacementKey.trim()} onClick={()=>saveReplacementKey(p)}>{saving?"Saving…":"Save new key"}</button></div>}{available[p.id]?.length>0&&<div className="discovered-models"><b>Models discovered</b>{available[p.id].slice(0,12).map(item=><div key={item.id}><span>{item.id}</span><button disabled={models.some(m=>m.provider===p.id&&m.model_id===item.id)} onClick={()=>addDiscovered(p,item)}>{models.some(m=>m.provider===p.id&&m.model_id===item.id)?"Added":"+ Add"}</button></div>)}</div>}</article>)}</div>}
          <div className="provider-form-wrap"><div className="model-form-title"><Plus size={15}/><b>Connect a provider</b><button type="button" className="text-action" onClick={()=>{setProviderName("OpenRouter");setBaseUrl("https://openrouter.ai/api/v1");setProviderDefault(true);setNotice("OpenRouter preset loaded. Paste your API key, then save and test the connection.");}}>Use OpenRouter preset</button></div><form className="model-form" onSubmit={createProvider}><label>Provider name<input value={providerName} onChange={e=>setProviderName(e.target.value)} placeholder="e.g. OpenAI, Groq, Together AI" required maxLength={100}/></label><label>API base URL<input type="url" value={baseUrl} onChange={e=>setBaseUrl(e.target.value)} placeholder="https://api.example.com/v1" required/></label><label>API key <span className="field-hint">Sent once and encrypted by the backend</span><input type="password" value={apiKey} onChange={e=>setApiKey(e.target.value)} placeholder="Paste provider API key" autoComplete="new-password" required/></label><label className="model-checkbox"><input type="checkbox" checked={providerDefault} onChange={e=>setProviderDefault(e.target.checked)}/> Set as default provider</label><button className="primary-button" disabled={saving}>{saving?"Saving securely…":"Save provider"} <Plus size={14}/></button></form></div>
        </section>
        <section className="registry-panel model-panel">
          <div className="model-section-heading"><div className="model-section-icon"><Layers3 size={17}/></div><div><h2>Model registry</h2><p>Register available models and configure cost metadata.</p></div></div>
          <div className="model-search"><Search size={15}/><input value={search} onChange={e=>setSearch(e.target.value)} placeholder="Search models or providers…"/></div>
          {loading?<div className="registry-empty">Loading models…</div>:filtered.length===0?<div className="model-empty"><Layers3 size={22}/><b>No models registered yet</b><span>Test a provider to discover available models, then add them here.</span></div>:<div className="model-list">{filtered.map(m=><article className="model-row" key={m.id}><div className="model-row-top"><div><b>{m.display_name||m.model_id}</b><span>{m.provider_name} · {m.model_id}</span></div><div className="model-row-badges">{m.is_default&&<span className="default-pill">DEFAULT</span>}<span className={m.is_enabled?"model-enabled":"model-disabled"}>{m.is_enabled?"ENABLED":"DISABLED"}</span><span className={m.pricing_status==="free"?"model-free":m.pricing_status==="paid"?"model-paid":"model-unknown"}>{m.pricing_status.toUpperCase()} PRICING</span></div></div><div className="model-tags">{m.capabilities.map(c=><span key={c}>{c}</span>)}{m.context_window>0&&<span>{m.context_window.toLocaleString()} context</span>}</div><div className="model-pricing-control"><span>Pricing status</span><select value={m.pricing_status} onChange={async e=>{try{await apiRequest<AIModel>(`/ai-models/${m.id}/`,{method:"PATCH",body:JSON.stringify({pricing_status:e.target.value})});await loadData();}catch(err){setError(err instanceof Error?err.message:"Could not update pricing classification.");}}}><option value="unknown">Unknown</option><option value="free">Verified free</option><option value="paid">Paid</option></select></div><div className="model-costs"><span>Input <b>${Number(m.input_cost_per_million).toFixed(3)}</b> / 1M</span><span>Output <b>${Number(m.output_cost_per_million).toFixed(3)}</b> / 1M</span></div>{<div className="model-row-actions">{!m.is_default&&<button className="text-action" onClick={()=>setDefaultModel(m)}>Set as default model</button>}<button className="text-action" onClick={async()=>{try{await apiRequest<AIModel>(`/ai-models/${m.id}/`,{method:"PATCH",body:JSON.stringify({is_enabled:!m.is_enabled})});await loadData();}catch(e){setError(e instanceof Error?e.message:"Could not update model.");}}}>{m.is_enabled?"Disable model":"Enable model"}</button></div>}</article>)}</div>}
          <div className="provider-form-wrap"><div className="model-form-title"><Plus size={15}/><b>Add model manually</b></div><form className="model-form" onSubmit={addModel}><label>Provider<select value={selectedProvider} onChange={e=>setSelectedProvider(e.target.value)} required><option value="">Select provider</option>{providers.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label><div className="model-form-grid"><label>Model ID<input value={modelId} onChange={e=>setModelId(e.target.value)} placeholder="e.g. gpt-4o-mini" required/></label><label>Display name<input value={displayName} onChange={e=>setDisplayName(e.target.value)} placeholder="Optional"/></label></div><label>Capabilities<input value={capabilities} onChange={e=>setCapabilities(e.target.value)} placeholder="text, reasoning, vision"/></label><label>Context window (tokens)<input type="number" min="0" value={contextWindow} onChange={e=>setContextWindow(e.target.value)}/></label><label>Pricing classification<select value={pricingStatus} onChange={e=>setPricingStatus(e.target.value as "free"|"paid"|"unknown")}><option value="unknown">Unknown — do not assume free</option><option value="free">Free — provider confirms $0 pricing</option><option value="paid">Paid — enter token prices below</option></select></label><div className="model-form-grid"><label>Input cost / 1M USD<input type="number" min="0" step="0.000001" value={inputCost} onChange={e=>setInputCost(e.target.value)}/></label><label>Output cost / 1M USD<input type="number" min="0" step="0.000001" value={outputCost} onChange={e=>setOutputCost(e.target.value)}/></label></div><button className="primary-button" disabled={saving||!providers.length}>{saving?"Saving model…":"Add model"} <Plus size={14}/></button></form></div>
        </section>
      </div>
      <div className="model-notice"><ShieldCheck size={17}/><div><b>Credential security</b><span>API keys are encrypted before storage. The browser only receives a masked indicator; keys are never returned by the API. Keep AI_ENCRYPTION_KEY backed up securely.</span></div></div>
      <div className="model-notice model-notice-muted"><AlertCircle size={17}/><div><b>Usage and cost reporting is not live yet</b><span>Model prices are configuration metadata. Actual token usage, provider invoices, project budgets and spend enforcement will be implemented in the usage accounting milestone.</span></div></div>
    </div>
  </main>;
}
