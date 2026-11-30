"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, Command, Eye, EyeOff, LockKeyhole, ShieldCheck } from "lucide-react";
import { signIn } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoading(true);
    setError("");
    try {
      const session = await signIn(username, password);
      router.replace(session.user.is_staff ? "/" : "/portal");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to sign in. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  return <main className="auth-shell">
    <section className="auth-art">
      <div className="auth-brand"><div className="brand-mark"><Command size={21}/></div><div><b>BC LABS</b><span>ARTIFICIAL INTELLIGENCE</span></div></div>
      <div className="auth-art-copy">
        <div className="hero-kicker"><span/> THE INTELLIGENT OPERATING SYSTEM</div>
        <h1>Lead with clarity.<br/><em>Build with intelligence.</em></h1>
        <p>Your company, your projects and your AI workforce — coordinated in one command centre.</p>
      </div>
      <div className="auth-art-orbit"><div className="auth-orbit-ring ring-a"/><div className="auth-orbit-ring ring-b"/><div className="auth-orbit-core"><Command size={32}/></div><span className="auth-orbit-dot dot-a"/><span className="auth-orbit-dot dot-b"/><span className="auth-orbit-dot dot-c"/></div>
      <div className="auth-art-footer">TECHNOLOGY THAT WORKS FOR BUSINESS <span>EST. BC LABS</span></div>
    </section>
    <section className="auth-form-side">
      <div className="auth-form-wrap">
        <div className="auth-mobile-brand"><div className="brand-mark"><Command size={21}/></div><b>BC LABS AI</b></div>
        <div className="auth-form-eyebrow"><LockKeyhole size={14}/> SECURE WORKSPACE ACCESS</div>
        <h2>Welcome back.</h2>
        <p className="auth-subtitle">Sign in to access your BC Labs workspace or client portal.</p>
        <form className="auth-form" onSubmit={handleSubmit}>
          <label htmlFor="username">Username</label>
          <input id="username" autoComplete="username" value={username} onChange={(e)=>setUsername(e.target.value)} placeholder="Your Chairman username" required/>
          <div className="password-label"><label htmlFor="password">Password</label></div>
          <div className="password-input"><input id="password" type={showPassword?"text":"password"} autoComplete="current-password" value={password} onChange={(e)=>setPassword(e.target.value)} placeholder="Enter your password" required/><button type="button" aria-label={showPassword?"Hide password":"Show password"} onClick={()=>setShowPassword(!showPassword)}>{showPassword?<EyeOff size={17}/>:<Eye size={17}/>}</button></div>
          {error && <div className="auth-error" role="alert">{error}</div>}
          <button className="auth-submit" disabled={loading}>{loading?"Signing in…":"Sign in securely"} <ArrowRight size={17}/></button>
        </form>
        <div className="auth-security-note"><ShieldCheck size={16}/><span>Protected access for authorized BC Labs staff and registered client members.</span></div>
        <div className="auth-help">Need access? Ask your BC Labs account administrator to invite you.</div>
      </div>
      <div className="auth-copyright">© 2026 BC Labs AI <span>PRIVATE OPERATIONS PLATFORM</span></div>
    </section>
  </main>;
}
