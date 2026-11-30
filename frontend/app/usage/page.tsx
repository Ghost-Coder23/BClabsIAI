"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, Activity, Coins, Cpu, Gauge, RefreshCw, ShieldCheck, Zap } from "lucide-react";
import { apiRequest } from "@/lib/api";

type UsageRow = { provider?:string; model?:string; agent__name?:string; agent__department__name?:string; executions:number; total_tokens:number; estimated_cost_usd:string|null };
type BudgetResponse = {
  policy: { monthly_budget_usd:string; execution_reserve_usd:string; max_output_tokens:number; block_unpriced_models:boolean; enabled:boolean; updated_at:string };
  usage: { enabled:boolean; monthly_budget_usd:string; execution_reserve_usd:string; max_output_tokens:number; block_unpriced_models:boolean; month_to_date_usd:string; reserved_and_unpriced_usd:string; available_usd:string };
};

type Usage = {
  totals:{executions:number;prompt_tokens:number;completion_tokens:number;total_tokens:number;estimated_cost_usd:string|null;average_latency_ms:number;cost_unavailable_executions:number;usage_unreported_executions:number};
  by_model:UsageRow[];
  by_agent:UsageRow[];
};

const money=(value:string|null)=>value===null?"Unknown":`$${Number(value).toFixed(6)}`;
const number=(value:number)=>value.toLocaleString();

export default function AIUsagePage(){
  const router=useRouter();
  const [usage,setUsage]=useState<Usage|null>(null);
  const [budget,setBudget]=useState<BudgetResponse|null>(null);
  const [budgetSaving,setBudgetSaving]=useState(false);
  const [budgetMessage,setBudgetMessage]=useState("");
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState("");
  async function load(){
    setLoading(true);setError("");
    try{const [usageData,budgetData]=await Promise.all([apiRequest<Usage>("/usage/summary/"),apiRequest<BudgetResponse>("/budget/policy/")]);setUsage(usageData);setBudget(budgetData);}
    catch(e){const message=e instanceof Error?e.message:"Could not load AI usage.";if(message.includes("401")||message.includes("403"))router.replace("/login");else setError(message);}
    finally{setLoading(false);}
  }

  async function saveBudget(event:FormEvent<HTMLFormElement>){
    event.preventDefault();if(!budget)return;setBudgetSaving(true);setBudgetMessage("");
    try{
      const updated=await apiRequest<BudgetResponse>("/budget/policy/",{method:"PATCH",body:JSON.stringify(budget.policy)});
      setBudget(updated);setBudgetMessage("Budget controls saved.");
    }catch(e){setBudgetMessage(e instanceof Error?e.message:"Could not save budget controls.");}
    finally{setBudgetSaving(false);}
  }
  useEffect(()=>{apiRequest<{authenticated:boolean}>("/auth/me/").then(load).catch(()=>router.replace("/login"));},[router]);
  const t=usage?.totals;
  return <main className="workspace-page">
    <header className="workspace-topbar"><Link href="/" className="back-link"><ArrowLeft size={16}/> Command centre</Link><div className="workspace-top-right"><span className="environment"><i/> DEVELOPMENT</span><div className="top-avatar">BC</div></div></header>
    <div className="workspace-content model-workspace">
      <div className="workspace-breadcrumb">BC LABS <span>/</span> AI INFRASTRUCTURE <span>/</span> USAGE & COSTS</div>
      <div className="workspace-heading"><div><div className="eyebrow"><Activity size={14}/> AI OPERATIONS INTELLIGENCE</div><h1>Usage & Cost Accounting</h1><p>Track execution volume, token consumption, estimated provider costs and model selection.</p></div><button className="secondary-button" onClick={load} disabled={loading}><RefreshCw size={14}/> Refresh</button></div>
      {error&&<div className="model-alert model-alert-error">{error}</div>}
      <div className="model-notice"><ShieldCheck size={17}/><div><b>How cost estimates work</b><span>Costs are calculated from the model pricing you configure. Free models are $0 only when explicitly classified as free. Unknown pricing is kept separate and is never silently treated as free. Providers that do not return token usage are marked as usage unavailable.</span></div></div>
      <section className="registry-panel model-panel usage-table-panel">
        <div className="model-section-heading"><div className="model-section-icon"><ShieldCheck size={17}/></div><div><h2>Company AI spending controls</h2><p>Set the monthly company cap and the maximum reserved spend per execution.</p></div></div>
        {budget&&<div className="usage-token-grid"><div><span>MONTH-TO-DATE</span><b>{money(budget.usage.month_to_date_usd)}</b></div><div><span>AVAILABLE</span><b>{money(budget.usage.available_usd)}</b></div><div><span>RESERVED / UNKNOWN</span><b>{money(budget.usage.reserved_and_unpriced_usd)}</b></div></div>}
        {budget&&<form className="model-form" style={{padding:"16px 18px"}} onSubmit={saveBudget}>
          <div className="model-form-grid">
            <label>Monthly company cap (USD)<input type="number" min="0" step="0.01" value={budget.policy.monthly_budget_usd} onChange={e=>setBudget({...budget,policy:{...budget.policy,monthly_budget_usd:e.target.value}})} /></label>
            <label>Maximum reserve per execution (USD)<input type="number" min="0" step="0.0001" value={budget.policy.execution_reserve_usd} onChange={e=>setBudget({...budget,policy:{...budget.policy,execution_reserve_usd:e.target.value}})} /></label>
            <label>Maximum output tokens per model call<input type="number" min="1" max="16000" step="1" value={budget.policy.max_output_tokens} onChange={e=>setBudget({...budget,policy:{...budget.policy,max_output_tokens:Number(e.target.value)}})} /></label>
          </div>
          <label className="model-checkbox"><input type="checkbox" checked={budget.policy.enabled} onChange={e=>setBudget({...budget,policy:{...budget.policy,enabled:e.target.checked}})} /> Enforce company and project budgets</label>
          <label className="model-checkbox"><input type="checkbox" checked={budget.policy.block_unpriced_models} onChange={e=>setBudget({...budget,policy:{...budget.policy,block_unpriced_models:e.target.checked}})} /> Block models without verified pricing</label>
          <button className="primary-button" type="submit" disabled={budgetSaving}>{budgetSaving?"Saving…":"Save spending controls"}</button>
          {budgetMessage&&<div className={budgetMessage.includes("saved")?"model-alert model-alert-success":"model-alert model-alert-error"}>{budgetMessage}</div>}
        </form>}
      </section>
      {loading&&!usage?<div className="registry-empty">Loading usage records…</div>:<>
        <section className="model-overview-stats usage-stats">
          <div><span>SUCCESSFUL EXECUTIONS</span><b>{number(t?.executions||0)}</b></div>
          <div><span>TOTAL TOKENS</span><b>{number(t?.total_tokens||0)}</b></div>
          <div><span>ESTIMATED COST USD</span><b>{money(t?.estimated_cost_usd??null)}</b></div>
          <div><span>AVERAGE LATENCY</span><b>{number(t?.average_latency_ms||0)} ms</b></div>
        </section>
        <div className="usage-breakdown">
          <section className="registry-panel model-panel">
            <div className="model-section-heading"><div className="model-section-icon"><Cpu size={17}/></div><div><h2>Token consumption</h2><p>Usage reported by completed provider requests.</p></div></div>
            <div className="usage-token-grid"><div><span>INPUT TOKENS</span><b>{number(t?.prompt_tokens||0)}</b></div><div><span>OUTPUT TOKENS</span><b>{number(t?.completion_tokens||0)}</b></div><div><span>COST UNAVAILABLE</span><b>{number(t?.cost_unavailable_executions||0)}</b></div></div>
          </section>
          <section className="registry-panel model-panel">
            <div className="model-section-heading"><div className="model-section-icon"><Gauge size={17}/></div><div><h2>Routing & reliability</h2><p>How the configured model router is performing.</p></div></div>
            <div className="usage-token-grid"><div><span>AVG RESPONSE TIME</span><b>{number(t?.average_latency_ms||0)} ms</b></div><div><span>COMPLETED RUNS</span><b>{number(t?.executions||0)}</b></div><div><span>USAGE NOT REPORTED</span><b>{number(t?.usage_unreported_executions||0)}</b></div></div>
          </section>
        </div>
        <section className="registry-panel model-panel usage-table-panel">
          <div className="model-section-heading"><div className="model-section-icon"><Coins size={17}/></div><div><h2>Usage by model and provider</h2><p>Successful executions, reported tokens and estimated costs.</p></div></div>
          {usage?.by_model.length?<div className="usage-table-wrap"><table className="usage-table"><thead><tr><th>PROVIDER</th><th>MODEL</th><th>EXECUTIONS</th><th>TOKENS</th><th>EST. COST</th></tr></thead><tbody>{usage.by_model.map((row,i)=><tr key={`${row.provider}-${row.model}-${i}`}><td>{row.provider||"Environment"}</td><td>{row.model||"—"}</td><td>{number(row.executions)}</td><td>{number(row.total_tokens||0)}</td><td>{money(row.estimated_cost_usd)}</td></tr>)}</tbody></table></div>:<div className="model-empty"><Zap size={20}/><b>No completed AI executions yet</b><span>Once agents execute tasks, their usage and cost records will appear here.</span></div>}
        </section>
        <section className="registry-panel model-panel usage-table-panel">
          <div className="model-section-heading"><div className="model-section-icon"><Activity size={17}/></div><div><h2>Usage by agent</h2><p>Identify which departments and agents consume model capacity.</p></div></div>
          {usage?.by_agent.length?<div className="usage-table-wrap"><table className="usage-table"><thead><tr><th>AGENT</th><th>DEPARTMENT</th><th>EXECUTIONS</th><th>TOKENS</th><th>EST. COST</th></tr></thead><tbody>{usage.by_agent.map((row,i)=><tr key={`${row.agent__name}-${i}`}><td>{row.agent__name||"—"}</td><td>{row.agent__department__name||"—"}</td><td>{number(row.executions)}</td><td>{number(row.total_tokens||0)}</td><td>{money(row.estimated_cost_usd)}</td></tr>)}</tbody></table></div>:<div className="model-empty"><b>No agent usage recorded</b><span>Agent-level accounting will populate when executions complete.</span></div>}
        </section>
      </>}
      <div className="model-notice model-notice-muted"><Activity size={17}/><div><b>Accounting scope</b><span>Usage totals cover successful agent executions and provider-reported token usage. The budget guard reserves a configured amount before execution, applies a per-call output-token limit, blocks unpriced models when enabled, and holds unknown costs against the monthly cap until reconciled. Provider-side charges not reported by the model API may still differ from estimates.</span></div></div>
    </div>
  </main>;
}
