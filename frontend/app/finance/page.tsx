"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, Banknote, FileText, Plus, RefreshCw, Wallet } from "lucide-react";
import { apiRequest } from "@/lib/api";

type Client={id:number;name:string};
type Plan={id:number;name:string;billing_interval:string;price_usd:string;is_active:boolean};
type Subscription={id:number;client:number;client_name:string;plan:number;plan_name:string;status:string;current_period_end:string;grace_period_days:number};
type Invoice={id:number;number:string;client:number;client_name:string;status:string;issue_date:string;due_date:string;total_amount:string;amount_paid:string};
type Payment={id:number;invoice:number;invoice_number:string;client_name:string;amount:string;method:string;status:string;reference:string};
type Entry={id:number;entry_type:string;category:string;description:string;amount:string;currency:string;entry_date:string;client_name:string|null;invoice_number:string|null};
const money=(v:string)=>"$"+Number(v||0).toFixed(2);
const label=(v:string)=>v.replaceAll("_"," ").replace(/\b\w/g,c=>c.toUpperCase());
const today=()=>new Date().toISOString().slice(0,10);

export default function FinancePage(){
  const router=useRouter();
  const [clients,setClients]=useState<Client[]>([]);
  const [plans,setPlans]=useState<Plan[]>([]);
  const [subscriptions,setSubscriptions]=useState<Subscription[]>([]);
  const [invoices,setInvoices]=useState<Invoice[]>([]);
  const [payments,setPayments]=useState<Payment[]>([]);
  const [entries,setEntries]=useState<Entry[]>([]);
  const [loading,setLoading]=useState(true);
  const [saving,setSaving]=useState(false);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");

  const [planName,setPlanName]=useState("");const [planPrice,setPlanPrice]=useState("");const [planInterval,setPlanInterval]=useState("monthly");
  const [subClient,setSubClient]=useState("");const [subPlan,setSubPlan]=useState("");const [subStart,setSubStart]=useState(today());const [subEnd,setSubEnd]=useState("");
  const [invoiceClient,setInvoiceClient]=useState("");const [invoiceDescription,setInvoiceDescription]=useState("");const [invoiceAmount,setInvoiceAmount]=useState("");const [invoiceTax,setInvoiceTax]=useState("0");const [invoiceDue,setInvoiceDue]=useState("");
  const [paymentInvoice,setPaymentInvoice]=useState("");const [paymentAmount,setPaymentAmount]=useState("");const [paymentMethod,setPaymentMethod]=useState("bank_transfer");const [paymentReference,setPaymentReference]=useState("");
  const [expenseCategory,setExpenseCategory]=useState("");const [expenseDescription,setExpenseDescription]=useState("");const [expenseAmount,setExpenseAmount]=useState("");

  async function load(){
    setLoading(true);setError("");
    try{
      const [clientRows,planRows,subRows,invoiceRows,paymentRows,ledgerRows]=await Promise.all([
        apiRequest<Client[]>("/clients/"),apiRequest<Plan[]>("/service-plans/"),
        apiRequest<Subscription[]>("/subscriptions/"),apiRequest<Invoice[]>("/invoices/"),
        apiRequest<Payment[]>("/payments/"),apiRequest<Entry[]>("/finance/ledger/"),
      ]);
      setClients(clientRows);setPlans(planRows);setSubscriptions(subRows);setInvoices(invoiceRows);setPayments(paymentRows);setEntries(ledgerRows);
      if(!invoiceClient&&clientRows[0])setInvoiceClient(String(clientRows[0].id));
      if(!subClient&&clientRows[0])setSubClient(String(clientRows[0].id));
      if(!paymentInvoice&&invoiceRows.find(row=>row.status==="issued"))setPaymentInvoice(String(invoiceRows.find(row=>row.status==="issued")!.id));
    }catch(e){const text=e instanceof Error?e.message:"Could not load finance records.";setError(text);if(text.includes("401")||text.includes("403"))router.replace("/login");}
    finally{setLoading(false);}
  }
  useEffect(()=>{apiRequest<{user:{is_staff:boolean}}>("/auth/me/").then(session=>{if(!session.user.is_staff){router.replace("/portal");return;}void load();}).catch(()=>router.replace("/login"));},[router]);

  async function submit(event:FormEvent<HTMLFormElement>,path:string,body:unknown,done:()=>void){
    event.preventDefault();setSaving(true);setError("");setNotice("");
    try{await apiRequest(path,{method:"POST",body:JSON.stringify(body)});done();setNotice("Finance record saved.");await load();}
    catch(e){setError(e instanceof Error?e.message:"Could not save finance record.");}
    finally{setSaving(false);}
  }
  async function issueInvoice(invoice:Invoice){
    try{await apiRequest("/invoices/"+invoice.id+"/issue/",{method:"POST",body:"{}"});setNotice("Invoice issued.");await load();}
    catch(e){setError(e instanceof Error?e.message:"Could not issue invoice.");}
  }
  async function confirmPayment(payment:Payment){
    try{await apiRequest("/payments/"+payment.id+"/confirm/",{method:"POST",body:"{}"});setNotice("Payment confirmed and ledger updated.");await load();}
    catch(e){setError(e instanceof Error?e.message:"Could not confirm payment.");}
  }
  const income=entries.filter(e=>e.entry_type==="income").reduce((s,e)=>s+Number(e.amount),0);
  const expense=entries.filter(e=>e.entry_type==="expense").reduce((s,e)=>s+Number(e.amount),0);
  const outstanding=invoices.filter(i=>["issued","overdue"].includes(i.status)).reduce((s,i)=>s+Math.max(0,Number(i.total_amount)-Number(i.amount_paid||0)),0);

  return <main className="workspace-page">
    <header className="workspace-topbar"><Link href="/" className="back-link"><ArrowLeft size={16}/> Command centre</Link><span className="environment"><i/> FINANCE OPERATIONS</span></header>
    <div className="workspace-content model-workspace">
      <div className="workspace-breadcrumb">BC LABS <span>/</span> FINANCE & BILLING</div>
      <div className="workspace-heading"><div><div className="eyebrow"><Wallet size={14}/> FINANCE OPERATIONS</div><h1>Finance & subscriptions</h1><p>Manage service plans, client subscriptions, invoices, payment confirmation and the income and expense ledger.</p></div><button className="secondary-button" onClick={load} disabled={loading}><RefreshCw size={14}/> Refresh</button></div>
      {error&&<div className="model-alert model-alert-error">{error}</div>}{notice&&<div className="model-alert model-alert-success">{notice}</div>}
      <section className="model-overview-stats usage-stats"><div><span>CONFIRMED INCOME</span><b>{money(String(income))}</b></div><div><span>RECORDED EXPENSES</span><b>{money(String(expense))}</b></div><div><span>OUTSTANDING INVOICES</span><b>{money(String(outstanding))}</b></div><div><span>ACTIVE SUBSCRIPTIONS</span><b>{subscriptions.filter(s=>["active","trial","past_due"].includes(s.status)).length}</b></div></section>
      <div className="model-layout">
        <section className="registry-panel model-panel"><div className="model-section-heading"><div className="model-section-icon"><Banknote size={17}/></div><div><h2>Service plans</h2><p>Define recurring and one-time offers.</p></div></div>
          <form className="model-form" style={{padding:16}} onSubmit={e=>void submit(e,"/service-plans/",{name:planName,price_usd:planPrice,billing_interval:planInterval},()=>{setPlanName("");setPlanPrice("");})}>
            <label>Plan name<input required value={planName} onChange={e=>setPlanName(e.target.value)}/></label><div className="model-form-grid"><label>Price USD<input required type="number" min="0" step="0.01" value={planPrice} onChange={e=>setPlanPrice(e.target.value)}/></label><label>Interval<select value={planInterval} onChange={e=>setPlanInterval(e.target.value)}><option value="monthly">Monthly</option><option value="annual">Annual</option><option value="one_time">One time</option></select></label></div><button className="primary-button" disabled={saving||!planName||!planPrice}><Plus size={14}/> Create plan</button>
          </form><div className="registry-list">{plans.map(plan=><article className="registry-list-item" key={plan.id}><div><b>{plan.name}</b><p>{label(plan.billing_interval)}</p></div><strong>{money(plan.price_usd)}</strong></article>)}</div>
        </section>
        <section className="registry-panel model-panel"><div className="model-section-heading"><div className="model-section-icon"><Banknote size={17}/></div><div><h2>Client subscriptions</h2><p>Default grace period is seven days.</p></div></div>
          <form className="model-form" style={{padding:16}} onSubmit={e=>void submit(e,"/subscriptions/",{client:Number(subClient),plan:Number(subPlan),status:"active",starts_at:new Date(subStart+"T00:00:00").toISOString(),current_period_start:new Date(subStart+"T00:00:00").toISOString(),current_period_end:new Date(subEnd+"T23:59:59").toISOString(),grace_period_days:7},()=>{setSubPlan("");setSubEnd("");})}>
            <label>Client<select required value={subClient} onChange={e=>setSubClient(e.target.value)}><option value="">Choose client</option>{clients.map(client=><option key={client.id} value={client.id}>{client.name}</option>)}</select></label><label>Plan<select required value={subPlan} onChange={e=>setSubPlan(e.target.value)}><option value="">Choose plan</option>{plans.filter(p=>p.is_active).map(plan=><option key={plan.id} value={plan.id}>{plan.name} · {money(plan.price_usd)}</option>)}</select></label><div className="model-form-grid"><label>Start date<input required type="date" value={subStart} onChange={e=>setSubStart(e.target.value)}/></label><label>Period end<input required type="date" value={subEnd} onChange={e=>setSubEnd(e.target.value)}/></label></div><button className="primary-button" disabled={saving||!subClient||!subPlan||!subEnd}><Plus size={14}/> Activate subscription</button>
          </form><div className="registry-list">{subscriptions.map(sub=><article className="registry-list-item" key={sub.id}><div><b>{sub.client_name} · {sub.plan_name}</b><p>Until {new Date(sub.current_period_end).toLocaleDateString()} · {sub.grace_period_days}-day grace</p></div><span className="agent-status">{label(sub.status)}</span></article>)}</div>
        </section>
      </div>
      <div className="model-layout">
        <section className="registry-panel model-panel"><div className="model-section-heading"><div className="model-section-icon"><FileText size={17}/></div><div><h2>Create invoice</h2><p>Invoices are drafts until explicitly issued.</p></div></div>
          <form className="model-form" style={{padding:16}} onSubmit={e=>void submit(e,"/invoices/",{client:Number(invoiceClient),issue_date:today(),due_date:invoiceDue,tax_amount:invoiceTax,lines:[{description:invoiceDescription,quantity:"1",unit_price:invoiceAmount}]},()=>{setInvoiceDescription("");setInvoiceAmount("");setInvoiceTax("0");})}>
            <label>Client<select required value={invoiceClient} onChange={e=>setInvoiceClient(e.target.value)}><option value="">Choose client</option>{clients.map(client=><option key={client.id} value={client.id}>{client.name}</option>)}</select></label><label>Line description<input required value={invoiceDescription} onChange={e=>setInvoiceDescription(e.target.value)}/></label><div className="model-form-grid"><label>Amount USD<input required type="number" min="0.01" step="0.01" value={invoiceAmount} onChange={e=>setInvoiceAmount(e.target.value)}/></label><label>Tax USD<input type="number" min="0" step="0.01" value={invoiceTax} onChange={e=>setInvoiceTax(e.target.value)}/></label></div><label>Due date<input required type="date" value={invoiceDue} onChange={e=>setInvoiceDue(e.target.value)}/></label><button className="primary-button" disabled={saving||!invoiceClient||!invoiceDescription||!invoiceAmount||!invoiceDue}><Plus size={14}/> Save draft invoice</button>
          </form>
        </section>
        <section className="registry-panel model-panel"><div className="model-section-heading"><div className="model-section-icon"><Banknote size={17}/></div><div><h2>Record client payment</h2><p>Payment confirmation creates an income ledger entry.</p></div></div>
          <form className="model-form" style={{padding:16}} onSubmit={e=>void submit(e,"/payments/",{invoice:Number(paymentInvoice),amount:paymentAmount,method:paymentMethod,reference:paymentReference},()=>{setPaymentAmount("");setPaymentReference("");})}>
            <label>Issued invoice<select required value={paymentInvoice} onChange={e=>setPaymentInvoice(e.target.value)}><option value="">Choose invoice</option>{invoices.filter(i=>["issued","overdue"].includes(i.status)).map(invoice=><option key={invoice.id} value={invoice.id}>{invoice.number} · {invoice.client_name} · {money(invoice.total_amount)}</option>)}</select></label><div className="model-form-grid"><label>Amount USD<input required type="number" min="0.01" step="0.01" value={paymentAmount} onChange={e=>setPaymentAmount(e.target.value)}/></label><label>Method<select value={paymentMethod} onChange={e=>setPaymentMethod(e.target.value)}><option value="bank_transfer">Bank transfer</option><option value="mobile_money">Mobile money</option><option value="cash">Cash</option><option value="card">Card</option><option value="other">Other</option></select></label></div><label>Reference<input value={paymentReference} onChange={e=>setPaymentReference(e.target.value)}/></label><button className="primary-button" disabled={saving||!paymentInvoice||!paymentAmount}><Plus size={14}/> Record pending payment</button>
          </form>
        </section>
      </div>
      <section className="registry-panel model-panel usage-table-panel"><div className="model-section-heading"><div className="model-section-icon"><FileText size={17}/></div><div><h2>Invoices & payments</h2><p>Issue drafts and confirm incoming payments after checking the bank or payment provider.</p></div></div>
        {loading?<div className="registry-empty">Loading billing records…</div>:<div className="usage-table-wrap"><table className="usage-table"><thead><tr><th>INVOICE</th><th>CLIENT</th><th>TOTAL</th><th>PAID</th><th>STATUS</th><th></th></tr></thead><tbody>{invoices.map(invoice=><tr key={invoice.id}><td><b>{invoice.number}</b><br/><small>Due {invoice.due_date}</small></td><td>{invoice.client_name}</td><td>{money(invoice.total_amount)}</td><td>{money(invoice.amount_paid)}</td><td>{label(invoice.status)}</td><td>{invoice.status==="draft"&&<button className="secondary-button" onClick={()=>void issueInvoice(invoice)}>Issue</button>}</td></tr>)}</tbody></table></div>}
        <div className="usage-table-wrap"><table className="usage-table"><thead><tr><th>PAYMENT</th><th>INVOICE / CLIENT</th><th>AMOUNT</th><th>METHOD</th><th>STATUS</th><th></th></tr></thead><tbody>{payments.map(payment=><tr key={payment.id}><td>#{payment.id}<br/><small>{payment.reference||"No reference"}</small></td><td>{payment.invoice_number}<br/><small>{payment.client_name}</small></td><td>{money(payment.amount)}</td><td>{label(payment.method)}</td><td>{label(payment.status)}</td><td>{payment.status==="pending"&&<button className="secondary-button" onClick={()=>void confirmPayment(payment)}>Confirm</button>}</td></tr>)}</tbody></table></div>
      </section>
      <section className="registry-panel model-panel usage-table-panel"><div className="model-section-heading"><div className="model-section-icon"><Wallet size={17}/></div><div><h2>Finance ledger</h2><p>Confirmed client payments are posted as income. Record operating expenses below.</p></div></div>
        <form className="model-form" style={{padding:16}} onSubmit={e=>void submit(e,"/finance/ledger/",{entry_type:"expense",category:expenseCategory,description:expenseDescription,amount:expenseAmount,currency:"USD",entry_date:today()},()=>{setExpenseCategory("");setExpenseDescription("");setExpenseAmount("");})}><div className="model-form-grid"><label>Category<input required value={expenseCategory} onChange={e=>setExpenseCategory(e.target.value)} placeholder="Hosting, transport, tools…"/></label><label>Amount USD<input required type="number" min="0.01" step="0.01" value={expenseAmount} onChange={e=>setExpenseAmount(e.target.value)}/></label></div><label>Description<input required value={expenseDescription} onChange={e=>setExpenseDescription(e.target.value)}/></label><button className="secondary-button" disabled={saving||!expenseCategory||!expenseDescription||!expenseAmount}><Plus size={14}/> Record expense</button></form>
        <div className="usage-table-wrap"><table className="usage-table"><thead><tr><th>DATE</th><th>TYPE</th><th>CATEGORY / DESCRIPTION</th><th>CLIENT / INVOICE</th><th>AMOUNT</th></tr></thead><tbody>{entries.map(entry=><tr key={entry.id}><td>{entry.entry_date}</td><td>{label(entry.entry_type)}</td><td>{entry.category}<br/><small>{entry.description}</small></td><td>{entry.client_name||"—"}<br/><small>{entry.invoice_number||""}</small></td><td>{money(entry.amount)}</td></tr>)}</tbody></table></div>
      </section>
    </div>
  </main>;
}
