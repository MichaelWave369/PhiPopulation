import React,{useEffect,useState} from 'react';
import {createRoot} from 'react-dom/client';
import './style.css';
type Dict = Record<string, unknown>;
type Person = {id:string,label:string,policy:string,home:number,location:number,participating:boolean,preferences:Record<string,number>,capability:string,memory:number[]};
type Startup = {token:string,scenario:{name:string,seed:number,size:number},model:string};
type Run = {run:string,summary:{tick:number,population:number,participating:number,state_sha256:string,chain_sha256:string,mode:string,parent:Dict|null},entities:Person[],timeline:Dict[],social:Dict[],institution:Dict[],ledger:{genesis:number,balances:Record<string,number>,contracts:Record<string,{reserved:number}>},receipts:Dict[],resource_balance:number[],unmet:number};
const views = ['Atlas','Timeline','Social','Agreements','Institutions','Evidence'] as const;
type View=typeof views[number];
const show=(v:unknown)=>v==null?'—':typeof v==='object'?JSON.stringify(v):String(v);
function Grid({data,fields}:{data:Dict[],fields:string[]}) {
  if (!data.length) return <p>No records yet.</p>;
  return <div className="sheet" tabIndex={0} aria-label="Scrollable evidence table"><table><thead><tr>{fields.map(k=><th scope="col" key={k}>{k.replaceAll('_',' ')}</th>)}</tr></thead><tbody>{data.map((row,i)=><tr key={i}>{fields.map(k=><td key={k}>{show(row[k])}</td>)}</tr>)}</tbody></table></div>;
}
function Observatory() {
  const [startup,setStartup]=useState<Startup|null>(null);
  const [run,setRun]=useState<Run|null>(null);
  const [last,setLast]=useState(()=>{try{return localStorage.getItem('phipopulation.last')??'';}catch{return '';}});
  const [seed,setSeed]=useState('369'),[size,setSize]=useState('27');
  const [busy,setBusy]=useState(false),[error,setError]=useState(''),[status,setStatus]=useState('No run started.');
  const [view,setView]=useState<View>('Atlas'),[query,setQuery]=useState(''),[page,setPage]=useState(0),[inspect,setInspect]=useState('');
  useEffect(()=>{fetch('/api/startup').then(r=>{if(!r.ok)throw Error('Local Observatory unavailable');return r.json()}).then((s:Startup)=>{setStartup(s);setSeed(String(s.scenario.seed));setSize(String(s.scenario.size))}).catch((e:Error)=>setError(e.message));},[]);
  async function operate(body:Dict) {
    if (!startup || busy) return;
    setBusy(true);setError('');
    try {
      const response=await fetch('/api/operate',{method:'POST',headers:{'Content-Type':'application/json','X-Phi-Local':startup.token},body:JSON.stringify(body)});
      if (!response.ok) throw Error((await response.json()).error || 'Operation refused');
      if (body.op==='export') {
        const url=URL.createObjectURL(await response.blob());
        const a=document.createElement('a'); a.href=url;a.download='phipopulation-rule-snapshot.json';a.click();
        setTimeout(()=>URL.revokeObjectURL(url),2000);
        setStatus('Rule snapshot exported.');
      } else {
        const data:Run=await response.json();
        setRun(data);setLast(data.run);try{localStorage.setItem('phipopulation.last',data.run);}catch{/* optional browser storage */}setStatus('Tick '+data.summary.tick+' · '+data.summary.mode+' · operation verified');
        if (['start','branch','import'].includes(String(body.op))) {setPage(0);setInspect('');}
      }
    } catch (e) {setError(e instanceof Error?e.message:'Operation failed');}
    finally {setBusy(false);}
  }
  async function readBundle(file:File|undefined) {
    if (!file) return;
    try {if(file.size>30000)throw Error('Snapshot exceeds size limit.');await operate({op:'import',bundle:JSON.parse(await file.text())});}
    catch(e){setError(e instanceof Error?e.message:'Snapshot could not be read');}
  }
  const match=run?.entities.filter(e=>[e.label,e.id,e.policy,e.capability].some(x=>x.toLowerCase().includes(query.toLowerCase())))??[];
  const selected=run?.entities.find(e=>e.id===inspect);
  const byNode=Array.from({length:9},(_,i)=>match.filter(p=>p.location===i).length);
  function world(op:string,cursor=false){if(run)void operate({op,run:run.run,...(cursor?{tick:run.summary.tick}:{})});}
  return <main><header><p className="tag"><span>●</span> LOCAL OBSERVATORY / RULE SIMULATION</p><h1>ΦPopulation</h1><p className="deck">What happens when nobody has to clock in?</p><p>Fictional participants can take part, decline, or leave. No money, no live authority.</p></header>
    <section className="controls" aria-labelledby="world-controls"><h2 id="world-controls">Open a world</h2><form onSubmit={e=>{e.preventDefault();if(!Number.isSafeInteger(Number(seed))||!Number.isInteger(Number(size)))setError('Invalid seed or size.');else void operate({op:'start',seed:Number(seed),size:Number(size)});}}>
    <label>Seed <input type="number" min="0" max="9007199254740991" value={seed} required onChange={e=>setSeed(e.target.value)}/></label>
    <label>Population <input type="number" min="3" max="369" value={size} required onChange={e=>setSize(e.target.value)}/></label>
    <button type="submit" disabled={busy||!startup}>Start world</button>{last&&!run&&<button type="button" disabled={busy||!startup} onClick={()=>void operate({op:'view',run:last})}>Reopen last world</button>}<label className="file">Import snapshot <input type="file" accept=".json,application/json" disabled={busy||!startup} onChange={e=>{void readBundle(e.target.files?.[0]);e.currentTarget.value='';}}/></label></form>
    <p role="status">{busy?'Working locally…':status}</p>{error&&<p role="alert" className="warn">{error}</p>}
    {run&&<div className="actions"><button disabled={busy||run.summary.tick>=100} onClick={()=>world('step',true)}>Step once</button><button disabled={busy||run.summary.tick>=100} onClick={()=>world('resume',true)}>Run five ticks</button><button disabled={busy} onClick={()=>world('pause')}>Pause</button><button disabled={busy} onClick={()=>world('replay')}>Verify replay</button><button disabled={busy} onClick={()=>world('branch')}>Fork world</button><button disabled={busy} onClick={()=>world('export')}>Export snapshot</button></div>}</section>
    {!run?<section><h2>Before the first tick</h2><p>Worlds start from a reproducible seed. The rule engine needs no GPU or model. The current model status is {startup?.model??'waiting for local startup'}.</p></section>:<>
    <div className="stats" aria-label="Live rule run"><article><b>{run.summary.population}</b> entities</article><article><b>{run.summary.tick}</b> rule ticks</article><article><b>{run.summary.participating}</b> currently participating</article><article><b>{run.unmet}</b> unmet units in social fixture</article></div>
    <nav aria-label="Observatory views">{views.map(k=><button aria-pressed={view===k} key={k} onClick={()=>setView(k)}>{k}</button>)}</nav>
    {view==='Atlas'&&<section><h2>Population atlas</h2><label>Find a participant or policy <input type="search" value={query} onChange={e=>{setQuery(e.target.value);setPage(0);}}/></label><p>{match.length} of {run.summary.population} participants</p>
      <ol className="nodes" aria-label="Location counts">{byNode.map((n,i)=><li key={i}>Node {i+1}<strong>{n}</strong></li>)}</ol>
      <div className="tiles">{match.slice(page*18,page*18+18).map(e=><button className="tile" key={e.id} onClick={()=>setInspect(e.id)} aria-pressed={inspect===e.id}>{e.label}<small>{e.policy} · node {e.location+1}</small></button>)}</div>
      <div className="actions"><button disabled={page===0} onClick={()=>setPage(page-1)}>Previous</button><button disabled={(page+1)*18>=match.length} onClick={()=>setPage(page+1)}>Next</button></div>
      {selected&&<article><h3>{selected.label}</h3><p>{selected.capability} · {selected.policy} · {selected.participating?'participating':'not participating'}</p><p>Modeled preferences: {Object.entries(selected.preferences).map(([k,v])=>k+' '+v).join(', ')}. Genesis memory entries: {selected.memory.length}.</p></article>}</section>}
    {view==='Timeline'&&<section><h2>Rule timeline</h2><p>Recent durable ticks; verified from genesis. {run.summary.parent?'This is a fork.':'Original run.'}</p><Grid data={run.timeline} fields={['sequence','admissions','pin']}/></section>}
    {view==='Social'&&<section><h2>Social interaction fixture</h2><p>Collaboration, refusal and finite supply. These are recorded fixture events, separate from the rule clock.</p><Grid data={run.social} fields={['sequence','kind','actor','target','status','text']}/><p>Available resources by node: {run.resource_balance.join(' · ')}</p></section>}
    {view==='Agreements'&&<section><h2>Simulated ANC receipts</h2><p>Genesis {run.ledger.genesis}; available {Object.values(run.ledger.balances).reduce((a,b)=>a+b,0)}; reserved {Object.values(run.ledger.contracts).reduce((a,b)=>a+b.reserved,0)}. No cash value.</p><Grid data={run.receipts.map(r=>({...r,...(r.value as Dict)}))} fields={['sequence','command','actor','status','acceptances','terms_sha256','sha256']}/></section>}
    {view==='Institutions'&&<section><h2>Institution comparisons</h2><p>One paired seed; uncertainty is not estimated from this fixture.</p><Grid data={run.institution} fields={['policy','affirmative','dissent','no_ballot','helpers_units_proxy','overhead_units','unmet_simulated_resource_units']}/></section>}
    {view==='Evidence'&&<section><h2>Integrity and boundaries</h2><p>Rule state digest <code>{run.summary.state_sha256}</code></p><p>Chain digest <code>{run.summary.chain_sha256}</code></p><p>Model path: {startup?.model}. Integrity checks do not identify an author or grant trust.</p></section>}
    </>}
  </main>
}
const root=document.getElementById('root');
if (!root) throw Error('Missing Studio root');
createRoot(root).render(<Observatory/>);
