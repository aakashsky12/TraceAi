"use client";
import { useEffect, useState, FormEvent } from "react";
import Investigator from "../components/Investigator";
import { Activity, ArrowRight, Box, ChevronDown, CircleCheck, Command, FolderKanban, LayoutDashboard, LogOut, Plus, Shield, Users, ScrollText, BrainCircuit, Server, Database, Radio, X, Menu, Search, Github } from "lucide-react";

type User = {id:string;name:string;email:string};
type Workspace = {id:string;name:string;role:string};
type Project = {id:string;name:string;description:string;environment:string;created_at:string};
type Member = User & {role:string};
type Event = {id:string;action:string;detail:string;created_at:string};
type Health = {status:string;checks:Record<string,boolean>};
type Tab = "Overview"|"Projects"|"Investigator"|"Members"|"Audit log";
async function api<T>(path:string, body?:unknown):Promise<T> {
  const res = await fetch("/api/v1"+path,{method:body===undefined?"GET":"POST",headers:{"Content-Type":"application/json","X-TraceAI-Request":"1"},credentials:"same-origin",cache:"no-store",...(body===undefined?{}:{body:JSON.stringify(body)})});
  const data=await res.json();
  if(!res.ok) throw new Error(typeof data.detail==="string"?data.detail:(Array.isArray(data.detail)?data.detail.map((e:{msg:string})=>e.msg).join("; "):"Request failed"));
  return data as T;
}
const formatDate=(s:string)=>new Date(s).toLocaleString(undefined,{dateStyle:"medium",timeStyle:"short"});
function Mark(){return <div className="brand"><span className="brand-icon"><Activity size={22} strokeWidth={2.6}/></span><span>trace<span className="accent">ai</span><small>INCIDENT WORKBENCH</small></span></div>}

export default function Home(){
  const [user,setUser]=useState<User|null>(null),[initial,setInitial]=useState(true),[register,setRegister]=useState(false),[error,setError]=useState(""),[busy,setBusy]=useState(false);
  const [workspaces,setWorkspaces]=useState<Workspace[]>([]),[wid,setWid]=useState(""),[projects,setProjects]=useState<Project[]>([]),[members,setMembers]=useState<Member[]>([]),[events,setEvents]=useState<Event[]>([]),[health,setHealth]=useState<Health|null>(null),[tab,setTab]=useState<Tab>("Overview"),[modal,setModal]=useState<"project"|"member"|null>(null),[search,setSearch]=useState(""),[loading,setLoading]=useState(false);
  const active=workspaces.find(w=>w.id===wid);
  const canManage=active?.role==="owner"||active?.role==="admin";
  const canCreate=canManage||active?.role==="developer";
  useEffect(()=>{api<User>("/auth/me").then(setUser).catch(()=>{}).finally(()=>setInitial(false));},[]);
  useEffect(()=>{if(!user)return; let valid=true;api<Workspace[]>("/workspaces").then(w=>{if(valid){setWorkspaces(w);setWid(w[0]?.id||"");}}).catch(e=>valid&&setError(e.message));return()=>{valid=false};},[user]);
  useEffect(()=>{if(!wid)return;let valid=true;setProjects([]);setMembers([]);setEvents([]);setLoading(true);setError("");setTab("Overview");api<Project[]>("/workspaces/"+wid+"/projects").then(p=>valid&&setProjects(p)).catch(e=>valid&&setError(e.message)).finally(()=>valid&&setLoading(false));return()=>{valid=false};},[wid]);
  useEffect(()=>{if(!user)return;let valid=true;const check=()=>fetch("/api/v1/ready",{cache:"no-store"}).then(r=>r.json()).then(h=>valid&&setHealth(h)).catch(()=>valid&&setHealth(null));check();const interval=setInterval(check,30000);return()=>{valid=false;clearInterval(interval)}},[user]);
  async function authenticate(e:FormEvent<HTMLFormElement>){e.preventDefault();setError("");setBusy(true);const data=Object.fromEntries(new FormData(e.currentTarget));try{const u=await api<User>(register?"/auth/register":"/auth/login",data);setUser(u);}catch(e){setError((e as Error).message)}finally{setBusy(false)}}
  async function changeTab(t:Tab){setTab(t);setError("");try{if(t==="Members")setMembers(await api<Member[]>("/workspaces/"+wid+"/members"));if(t==="Audit log")setEvents(await api<Event[]>("/workspaces/"+wid+"/audit"));}catch(e){setError((e as Error).message)}}
  async function save(e:FormEvent<HTMLFormElement>){e.preventDefault();setBusy(true);setError("");const data=Object.fromEntries(new FormData(e.currentTarget));try{if(modal==="project"){const p=await api<Project>("/workspaces/"+wid+"/projects",data);setProjects(old=>[p,...old]);setTab("Projects");}else{await api("/workspaces/"+wid+"/members",data);setMembers(await api<Member[]>("/workspaces/"+wid+"/members"));}setModal(null);}catch(e){setError((e as Error).message)}finally{setBusy(false)}}
  async function logout(){setBusy(true);setError("");try{await api("/auth/logout",{});setUser(null);setRegister(false);setWid("");setProjects([]);setWorkspaces([]);setMembers([]);setEvents([]);setModal(null);}catch(e){setError((e as Error).message)}finally{setBusy(false)}}
  if(initial)return <main className="loading"><Mark/><p>Loading workspace…</p></main>;
  if(!user)return <main className="auth-shell">
    <header className="auth-header"><Mark/><span><Shield size={15}/> Private workspace</span></header>
    <section className="auth-panel"><div className="auth-form">
      <div className="auth-keyline"/><h2>{register?"Create your workspace":"Sign in to TraceAI"}</h2>
      <p>{register?"Create a secure workspace for your application investigations.":"Continue to your incident investigation workbench."}</p>
      <form onSubmit={authenticate}>{register&&<><label>Full name<input name="name" required maxLength={100} placeholder="Alex Morgan"/></label><label>Workspace name<input name="workspace" required maxLength={100} placeholder="Engineering team"/></label></>}<label>Email address<input name="email" type="email" required autoComplete="email" placeholder="you@company.com"/></label><label>Password<input name="password" type="password" required minLength={register?12:1} maxLength={128} autoComplete={register?"new-password":"current-password"} placeholder={register?"At least 12 characters":"Your password"}/></label>{error&&<div role="alert" className="error">{error}</div>}<button className="primary full" disabled={busy}>{busy?"Please wait…":register?"Create workspace":"Sign in"}<ArrowRight size={17}/></button></form>
      <p className="switch">{register?"Already have an account?":"New to TraceAI?"} <button onClick={()=>{setRegister(!register);setError("")}}>{register?"Sign in":"Create an account"}</button></p>
      <div className="secure-note"><Shield size={16}/> Local-first deployment · No mandatory AI subscription</div>
    </div></section><footer className="auth-footer"><span>TraceAI · v0.2.0</span><span>Local developer workspace</span></footer>
  </main>;
  const visibleProjects=projects.filter(p=>(p.name+" "+p.description+" "+p.environment).toLowerCase().includes(search.toLowerCase()));
  const nav:[Tab,typeof LayoutDashboard][]=[["Overview",LayoutDashboard],["Projects",FolderKanban],["Investigator",BrainCircuit],...(canManage?[["Members",Users],["Audit log",ScrollText]] as [Tab,typeof LayoutDashboard][]:[])];
  return <div className="app-shell">
    <header className="masthead"><div className="masthead-inner">
      <Mark/><div className="header-divider"/>
      <div className="workspace-select"><span className="workspace-avatar">{active?.name.slice(0,1).toUpperCase()||"T"}</span><div><label htmlFor="workspace">WORKSPACE</label><select id="workspace" value={wid} onChange={e=>setWid(e.target.value)}>{workspaces.map(w=><option key={w.id} value={w.id}>{w.name}</option>)}</select></div></div>
      <div className="header-right"><span className={health?.status==="ready"?"status good":"status"}><span className="dot"/>{health?.status==="ready"?"Services ready":"Services not ready"}</span><a href="http://localhost:8010/docs" target="_blank" rel="noreferrer" className="outline doc"><Command size={15}/>API docs</a><div className="profile"><span className="avatar">{user.name.slice(0,1).toUpperCase()}</span><div><strong>{user.name}</strong><small>{active?.role||"Member"}</small></div><button title="Sign out" aria-label="Sign out" disabled={busy} onClick={logout}><LogOut size={18}/></button></div></div>
    </div></header>
    <nav className="topnav" aria-label="Workspace navigation"><div className="nav-inner">{nav.map(([t,Icon])=><button key={t} className={tab===t?"nav active":"nav"} onClick={()=>changeTab(t)} aria-current={tab===t?"page":undefined}><Icon size={17}/>{t}</button>)}</div></nav>
    <main className="main">
      <div className="content">
        <div className="page-title"><div><div className="eyebrow">{active?.name||"WORKSPACE"}</div><h1>{tab==="Overview"?"Engineering overview":tab}</h1><p>{tab==="Overview"?"Manage monitored applications and check your platform foundation.":tab==="Projects"?"Organize the applications you will investigate.":tab==="Members"?"Manage access to this workspace.":tab==="Investigator"?"Analyze logs, source evidence and probable root causes.":"Review workspace and project changes."}</p></div>{(tab==="Overview"||tab==="Projects")&&canCreate&&<button className="primary" onClick={()=>{setError("");setModal("project")}}><Plus size={17}/>New project</button>}{tab==="Members"&&canManage&&<button className="primary" onClick={()=>{setError("");setModal("member")}}><Plus size={17}/>Add member</button>}</div>
        {error&&!modal&&<div className="error" role="alert">{error}</div>}
        {tab==="Overview"&&<>
          <div className="overview-hero">
            <section className="launch"><div className="launch-copy"><span className="terminal-label"><Activity size={16}/> INVESTIGATION</span><h2>From symptoms<br/>to the source.</h2><p>Analyze an application's logs, isolate anomalous behavior, and inspect supporting code.</p><button className="primary" onClick={()=>changeTab("Investigator")}>Open Investigator <ArrowRight size={18}/></button></div>
              <div className="launch-diagram" aria-label="Investigation process"><div><ScrollText size={23}/><span>Log evidence</span></div><span className="diagram-link"/><div><Activity size={23}/><span>Anomaly detection</span></div><span className="diagram-link"/><div><BrainCircuit size={23}/><span>Root cause hypotheses</span></div></div>
            </section>
            <section className="panel health-panel"><div className="panel-head"><div><h2>Infrastructure</h2><p>Live service readiness</p></div><Activity size={20}/></div><div className="health-list">{[["database","PostgreSQL",Database],["redis","Redis",Radio],["pgvector","pgvector",Activity]].map(([key,name,Icon])=>{const I=Icon as typeof Database;const ok=health?.checks?.[key as string];return <div className="health-row" key={key as string}><I size={19}/><span>{name as string}</span><span className={ok?"status good":"status"}><span className="dot"/>{ok?"Ready":health?"Unavailable":"Unknown"}</span></div>})}</div><div className="health-footer">Readiness refreshes every 30 seconds</div></section>
          </div>
          <section className="workspace-metrics"><div><Box size={19}/><strong>{loading?"—":projects.length}</strong><span>Registered applications</span></div><div><Server size={19}/><strong>{loading?"—":new Set(projects.map(p=>p.environment)).size}</strong><span>Environments</span></div><div><Shield size={19}/><strong className="capital">{active?.role||"—"}</strong><span>Workspace role</span></div></section>
          <section className="panel app-list"><div className="panel-head"><div><h2>Applications</h2><p>Projects available for investigation</p></div><button className="text-button" onClick={()=>changeTab("Projects")}>View all <ArrowRight size={15}/></button></div>{loading?<div className="empty">Loading projects…</div>:projects.length===0?<div className="empty"><div className="empty-icon"><FolderKanban size={29}/></div><h3>No projects yet</h3><p>Register your first application to begin.</p>{canCreate&&<button className="outline" onClick={()=>setModal("project")}><Plus size={15}/>Create project</button>}</div>:<div className="project-list">{projects.slice(0,4).map(p=><div className="project-row" key={p.id}><div className="project-icon"><Box size={20}/></div><div><strong>{p.name}</strong><small>{p.description||"No description"}</small></div><span className="tag">{p.environment}</span></div>)}</div>}</section>
        </>}
        {tab==="Investigator"&&<Investigator key={wid} workspace={wid} projects={projects} canWrite={!!canCreate}/>}
        {tab==="Projects"&&<section className="panel"><div className="panel-head"><h2>All projects</h2><div className="search"><Search size={16}/><input aria-label="Search projects" placeholder="Search projects" value={search} onChange={e=>setSearch(e.target.value)}/></div></div><div className="table-wrap"><table><thead><tr><th>Application</th><th>Environment</th><th>Created</th></tr></thead><tbody>{visibleProjects.map(p=><tr key={p.id}><td><strong>{p.name}</strong><small>{p.description}</small></td><td><span className="tag">{p.environment}</span></td><td>{formatDate(p.created_at)}</td></tr>)}</tbody></table>{visibleProjects.length===0&&<div className="empty">{loading?"Loading…":"No matching projects."}</div>}</div></section>}
        {tab==="Members"&&<section className="panel table-wrap"><table><thead><tr><th>Name</th><th>Email</th><th>Role</th></tr></thead><tbody>{members.map(m=><tr key={m.id}><td>{m.name}</td><td>{m.email}</td><td><span className="tag">{m.role}</span></td></tr>)}</tbody></table></section>}
        {tab==="Audit log"&&<section className="panel table-wrap"><table><thead><tr><th>Action</th><th>Resource ID</th><th>Time</th></tr></thead><tbody>{events.map(e=><tr key={e.id}><td>{e.action}</td><td className="mono">{e.detail||"—"}</td><td>{formatDate(e.created_at)}</td></tr>)}</tbody></table>{events.length===0&&<div className="empty">No audit events.</div>}</section>}
        <footer className="main-footer"><span>TraceAI · v0.2.0</span><span><Github size={15}/> Local development workspace</span></footer>
      </div>
    </main>
    {modal&&<div className="modal-backdrop" onClick={()=>!busy&&setModal(null)}><section className="modal" role="dialog" aria-modal="true" aria-label={modal==="project"?"Create project":"Add member"} onClick={e=>e.stopPropagation()}><div className="panel-head"><h2>{modal==="project"?"Create project":"Add member"}</h2><button className="icon-btn" onClick={()=>setModal(null)} disabled={busy} aria-label="Close"><X size={20}/></button></div><form onSubmit={save}>{modal==="project"?<><label>Application name<input name="name" required maxLength={100} placeholder="Billing service"/></label><label>Description<textarea name="description" maxLength={1000} placeholder="What does this application do?"/></label><label>Environment<select name="environment"><option>development</option><option>staging</option><option>production</option></select></label></>:<><p className="hint">The new member must already have a TraceAI account.</p><label>Email address<input type="email" name="email" required/></label><label>Role<select name="role"><option>viewer</option><option>developer</option>{active?.role==="owner"&&<option>admin</option>}</select></label></>}{error&&<div className="error" role="alert">{error}</div>}<button className="primary full" disabled={busy}>{busy?"Saving…":modal==="project"?"Create project":"Add member"}</button></form></section></div>}
  </div>
}
