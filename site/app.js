(function(){
'use strict';
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const MN={'Features-LR':'特徵邏輯迴歸','Elo-LR':'Elo','XGBoost':'XGBoost','Poisson':'Poisson','Elo (raw)':'原始 Elo','Market':'莊家賠率','Avg':'模型平均','Blend':'融合（盤口+模型）','Blend-Plus':'融合加強版','Auto':'自動加權','Dixon-Coles':'Dixon-Coles','Bivariate-Poisson':'雙變量 Poisson','Shots-xG':'射門 xG','Pi-LR':'Pi 評分','LightGBM':'LightGBM','Goals-LR':'入球迴歸','Ridge':'嶺迴歸','Margin-Ridge':'分差迴歸'};
const MODELS={football:['Features-LR','Elo-LR','XGBoost','Poisson','Avg'],nba:['Features-LR','Elo-LR','XGBoost','Elo (raw)','Avg']};
const WD=['日','一','二','三','四','五','六'];
let DATA=null;
// 盤口自相矛盾（兩邊賠率反推合共 <100%，或 ±0.5 讓球同勝負盤差 12% 以上）就唔俾入選：清走 ev 同賠率，標記 bad
function mktSanity(){const M=(DATA&&DATA.markets)||{};[...(M.football||[]),...(M.nba||[])].forEach(r=>{const X=r.mkts||[],g=(m,s)=>X.find(x=>x.m===m&&x.s===s);
  const kill=(L,why)=>L.forEach(x=>{if(!x)return;x.bad=why;x.ev=null;x.o0=x.o;x.o=null;});
  [['讓球','主','客'],['大小','大','小']].forEach(([m,a,b])=>{const A=g(m,a),B=g(m,b);if(!A||!B||!A.o||!B.o)return;
    if(1/A.o+1/B.o<1){kill([A,B],'盤口矛盾：兩邊賠率反推合共 '+Math.round(100/A.o+100/B.o)+'%');return;}
    if(m==='讓球'&&r.sport!=='nba'&&A.line!=null&&Math.abs(Math.abs(A.line)-.5)<1e-9){const H=g('勝負','主勝'),D=g('勝負','和'),C=g('勝負','客勝');
      if(H&&D&&C&&H.o&&D.o&&C.o){const t=1/H.o+1/D.o+1/C.o,pr=A.line<0?(1/H.o)/t:(1/H.o+1/D.o)/t,pa=(1/A.o)/(1/A.o+1/B.o);if(Math.abs(pa-pr)>.12)kill([A,B],'盤口矛盾：讓球同勝負盤對唔上');}}});
  const W=['主勝','和','客勝'].map(s=>g('勝負',s));if(W.every(x=>x&&x.o)&&W.reduce((a,x)=>a+1/x.o,0)<1)kill(W,'盤口矛盾：三邊賠率反推合共 <100%');});}
const S={sport:'football',model:'Features-LR',lg:'全部',sort:'time',tab:'fixtures'};
const charts={};
const zh=n=>(window.ZH&&ZH[n])||n;
const fmtP=x=>(x*100).toFixed(1)+'%';
const fmtN=(x,d=2)=>Number(x).toFixed(d);
const hk=iso=>new Date(iso);
const hkParts=d=>{const f=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Hong_Kong',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false,weekday:'short'}).formatToParts(d);const o={};f.forEach(p=>o[p.type]=p.value);return o};
const hkDate=d=>{const p=hkParts(d);return p.year+'-'+p.month+'-'+p.day};
const hkTime=d=>{const p=hkParts(d);return (p.hour==='24'?'00':p.hour)+':'+p.minute};
const hkDay=d=>{const p=hkParts(d);const dt=new Date(p.year+'-'+p.month+'-'+p.day+'T00:00:00Z');return p.month+'月'+p.day+'日 週'+WD[dt.getUTCDay()]};

function probs(m,model,sport){
  const src=m.probs;
  let v;
  if(model==='Avg'){
    const ks=Object.keys(src).filter(k=>k!=='Market');
    if(sport==='nba'){v=ks.reduce((a,k)=>a+src[k],0)/ks.length;}
    else{v=[0,0,0].map((_,i)=>ks.reduce((a,k)=>a+src[k][i],0)/ks.length);}
  }else v=src[model];
  return sport==='nba'?[v,1-v]:v;
}
function fillSel(sel,sport,val){
  sel.innerHTML=MODELS[sport].map(k=>`<option value="${k}">${MN[k]}${k==='Features-LR'?'（回測最佳）':''}</option>`).join('');
  sel.value=MODELS[sport].includes(val)?val:'Features-LR';
}
function barHTML(p,sport){
  const mx=Math.max(...p);
  const cls=sport==='nba'?['h','a']:['h','d','a'];
  return '<div class="bar">'+p.map((x,i)=>`<div class="${cls[i]}${x===mx?' pick':''}" style="width:${x*100}%">${x>=0.12?Math.round(x*100):''}</div>`).join('')+'</div>';
}
const TAB2=new Set(['test','sum','rec','board','review','backtest','lab','about','ai','live']);const DT=new Set(['board','review','backtest','lab','rec']);
function setTab(t){
  if(t==='log'&&window.PKBUILD)setTimeout(window.PKBUILD,0);
  const t2=$('#tabs2'),mb=$('#tabs button[data-tab="more"]');
  if(t==='more'){const o=t2.hidden;t2.hidden=!o;mb.setAttribute('aria-expanded',o);return;}
  t2.hidden=!TAB2.has(t);mb.setAttribute('aria-expanded',TAB2.has(t));
  S.tab=t;
  $$('#tabs button').forEach(b=>b.classList.toggle('on',b.dataset.tab===t||(b.dataset.tab==='more'&&TAB2.has(t))));
  $$('.panel').forEach(p=>p.classList.toggle('on',p.id==='tab-'+t));
  $$('.dnav button').forEach(b=>b.classList.toggle('on',b.dataset.dt===t));$$('#tabs2 button').forEach(b=>b.classList.toggle('on',b.dataset.tab===t||(b.dataset.tab==='backtest'&&DT.has(t))));
  if(t==='review')renderReview();
  if(t==='sum')renderSum();
  if(t==='backtest')renderBacktest();
  if(t==='log')renderLog();
  if(t==='rec')renderRec();
  if(t==='board')renderBoard();
  if(t==='lab')renderLab();
  if(t==='about')renderShop();
  if(t==='pick')renderPick();
  if(t==='ai')renderAI();
  window.scrollTo(0,0);
}
function setSport(sp){
  S.sport=sp;
  ['#sport-seg','#sport-seg2','#sport-seg3'].forEach(id=>$$(id+' button').forEach(b=>b.classList.toggle('on',b.dataset.sport===sp)));
  if(!MODELS[sp].includes(S.model))S.model='Features-LR';
  fillSel($('#model-sel'),sp,S.model);fillSel($('#model-sel2'),sp,S.model);
  S.lg='全部';
  const lgs=sp==='football'?['全部',...new Set(DATA.football.fixtures.map(f=>f.lg))]:[];
  $('#lg-sel').innerHTML=lgs.map(l=>`<option>${l}</option>`).join('');
  $('#lg-wrap').style.display=sp==='football'?'':'none';
  renderFixtures();
  if(S.tab==='review')renderReview();
  if(S.tab==='backtest')renderBacktest();
}

/* ---------- Fixtures ---------- */
const BASKET=[];const openSet=new Set();const oddsMem={};
function fxMkt(f,sp){return ((DATA.markets||{})[sp]||[]).find(m=>m.utc===f.utc&&m.home===f.home&&m.away===f.away)||null;}
function fxVerdict(m,sp){
  if(!m)return {k:'na',t:'未有賠率',s:'通常開賽前 1–3 日先有賠率。'};
  m.sport=sp;
  const c=m.mkts.filter(r=>r.o&&PRIMS.has(r.pb)&&r.ev!=null).map(r=>aiwAdj(sp,m,pkBest(m,r)));
  if(!c.length){const w=m.mkts.filter(r=>r.m==='勝負'&&r.ps!=null).sort((a,b)=>b.ps-a.ps)[0];
    return {k:'na',t:'未有賠率',s:w?`模型睇好 ${recLabel(m,w)}（勝率 ${fmtP(w.ps)}）。賠率通常開賽前 1–3 日先有。`:'通常開賽前 1–3 日先有賠率。'};}
  const ok=r=>!(sp==='football'&&r.m==='大小'&&m.xg&&r.line!=null&&pkOU(m,r)<0.5);
  const safe=c.filter(r=>r.ps>=0.5&&ok(r)).sort((a,b)=>b.ev-a.ev);
  const mk=(r,extra)=>Object.assign({m,main:r,alt:c.filter(z=>z!==r).sort((a,b)=>b.ev-a.ev)[0],avoid:null,conf:pkConf(r)},extra||{});
  const go=safe.find(r=>r.ev>0);
  if(go){const st=Math.floor(PK.bank*Math.min(0.08,pkKelly(go)/4)/10)*10;
    return {k:'go',t:`建議落：${go.m} ${recLabel(m,go)}`,s:`賠率 ${go.o.toFixed(2)} 或以上${go.bk?'（'+go.bk+'）':''}，勝率 ${fmtP(go.ps)}，期望值 +${(go.ev*100).toFixed(1)}%`,ev:go.ev,x:mk(go,{stake:st})};}
  const dg=c.filter(isDog).sort((a,b)=>b.ev-a.ev)[0];
  if(dg){const st=Math.max(10,Math.floor(PK.bank*0.005/10)*10);
    return {k:'dog',t:`冷門細注：${recLabel(m,dg)}`,s:`賠率 ${dg.o.toFixed(2)}，勝率只有 ${fmtP(dg.ps)}（多數會輸），想玩只宜細注`,ev:dg.ev,x:mk(dg,{stake:0})};}
  const nr=safe.find(r=>r.ev>-0.01);
  if(nr)return {k:'near',t:`接近打和：${recLabel(m,nr)}`,s:`賠率 ${nr.o.toFixed(2)}，期望值 ${(nr.ev*100).toFixed(1)}%，賠率再升少少先抵，唔落都得`,ev:nr.ev,x:mk(nr,{stake:0})};
  const b=safe[0]||c.sort((a,b)=>b.ps-a.ps)[0];
  return {k:'no',t:'唔建議落：賠率唔抵',s:`最大機會係 ${recLabel(m,b)}（勝率 ${fmtP(b.ps)}），但賠率 ${b.o.toFixed(2)} 太低，要 ${(1.02/b.ps).toFixed(2)} 或以上先值得`,ev:b.ev,x:mk(b,{stake:0})};}
const AIREQ=new Map();  // 場次 → 幾時要求（伺服器有記，重新載入都仲喺度）
// 賽程：有 AI 分析就顯示；冇就畀你自己撳掣要求（開波前 24 小時內、有賠率先得）
function fxAI(sp,f,id){const m=(DATA.markets&&DATA.markets[sp]||[]).find(x=>x.utc===f.utc&&x.home===f.home&&x.away===f.away);
  if(m&&m.ai){m.sport=sp;const c=aiConsTxt(m);return `<div class="fx-ai"><p class="small"><b>AI 共識：</b>${esc(c||'冇 AI 有傾向')}</p><details class="fold"><summary>睇 AI 分析</summary>${aiBlock(m)}</details></div>`;}
  return aiReqHTML(id,m,f.utc);}
document.addEventListener('click',e=>{if(!(e.target.closest&&e.target.closest('.dog-res')))return;RVK='dog';RVP='all';RVB='0-1.01';const v=$('#rv-view');if(v)v.value='pk';RV.view='pk';setTab('review');window.scrollTo(0,0);});
// 要求 AI 分析嘅掣：賽程、今日精選卡同詳情共用
function aiWaitTxt(k){const t=AIREQ.get(k),n=t?Math.max(0,Math.floor((Date.now()-t)/60000)):null;
  return n==null?'通常 15–30 分鐘有結果':n<1?'啱啱收到，通常 15–30 分鐘有結果':n<=45?`已等 ${n} 分鐘，通常 15–30 分鐘有結果`:`已等 ${n} 分鐘，比平時耐，系統會繼續試`;}
const aiWaitIn=k=>`<span class="ai-spin" aria-hidden="true"></span><b>AI 分析中…</b><span class="small mut" data-wt="${esc(k)}">${aiWaitTxt(k)}</span>`;
const aiFind=k=>{const [sp,utc,home,away]=k.split('|'),m=((DATA.markets||{})[sp]||[]).find(x=>x.utc===utc&&x.home===home&&x.away===away);if(m)m.sport=sp;return m||null;};
const aiPend=()=>[...AIREQ.keys()].filter(k=>+hk(k.split('|')[1])>Date.now()&&!(aiFind(k)||{}).ai);
// 今日精選最頂：你要求過、未開賽嘅場次，分析中定係有結果
function aiReqBox(){const el=$('#ai-reqs');if(!el||!DATA)return;const L=[...AIREQ.keys()].filter(k=>+hk(k.split('|')[1])>Date.now());
  el.hidden=!L.length;el.innerHTML=L.length?`<h3>你要求嘅 AI 分析</h3>`+L.map(k=>{const m=aiFind(k),[,,h,w]=k.split('|');
    return `<div class="air"><b>${esc(zh(h))} vs ${esc(zh(w))}</b>${m&&m.ai?`<div class="ai-reqb"><span class="pos">有結果</span><button type="button" class="ai-req-see" data-k="${esc(k)}">睇結果</button></div>`:`<div class="ai-reqb">${aiWaitIn(k)}</div>`}</div>`;}).join(''):'';}
function aiRedraw(){if(window.PKBUILD)window.PKBUILD();if($('#pk-body'))renderPick();renderFixtures();if(S.tab==='ai')renderAI();aiReqBox();}
async function aiReqLoad(){try{const r=await api('/api/ai_req');(r.list||[]).forEach(x=>{if(x.k)AIREQ.set(x.k,x.t?Date.parse(x.t):AIREQ.get(x.k)||null);});}catch(e){return;}if(AIREQ.size)aiRedraw();}
// 有場次等緊先會定時攞新數據；有新一輪就重畫，唔使自己重新整理
let aiPolling=false;
async function aiPoll(){$$('[data-wt]').forEach(e=>{e.textContent=aiWaitTxt(e.dataset.wt);});if(aiPolling||document.hidden||!aiPend().length)return;aiPolling=true;
  try{const r=await fetch(DATA_URL+'?w=1',{cache:'no-cache'});if(r.ok){const D=await r.json();if(D.generated_at&&D.generated_at>(DATA.generated_at||'')){const was=aiPend();dataPrep(D);aiRedraw();
    const mo=$('#pk-modal'),w=mo&&!mo.hidden&&mo.querySelector('[data-wt]'),k=w&&w.dataset.wt;if(k&&was.includes(k)&&(aiFind(k)||{}).ai)aiSee(k);}}}catch(e){}aiPolling=false;}
function aiSee(k){const m=aiFind(k);if(!m)return;const x=(window._PK||[]).find(z=>z.m===m)||fxVerdict(m,m.sport).x;if(x)return pkDetail(x,null);setTab('fixtures');setSport(m.sport);openSet.add(k);renderFixtures();const e=$$('#fx-list .match').find(z=>z.dataset.id===k);if(e)e.scrollIntoView({block:'start'});}
document.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('.ai-req-see');if(b)aiSee(b.dataset.k);});
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&DATA)aiPoll();});
function aiReqHTML(id,m,utc){
  if(AIREQ.has(id)||((DATA.markets&&DATA.markets.ai_req)||[]).includes(id))return `<div class="ai-reqb">${aiWaitIn(id)}</div>`;
  const h=(+hk(utc)-Date.now())/3600e3;if(h<=0)return '';
  if(h>24||!m||!(m.mkts||[]).some(r=>r.o))return `<div class="ai-reqb small mut">AI 分析：${h>24?'開賽前 24 小時內先可以要求':'未有賠率，暫時未可以要求'}</div>`;
  return `<div class="ai-reqb"><button type="button" class="ai-req" data-k="${esc(id)}">要 AI 分析呢場</button><span class="small mut ai-req-s" role="status">每日最多 10 場</span></div>`;}
document.addEventListener('click',async e=>{const b=e.target.closest&&e.target.closest('.ai-req');if(!b)return;e.stopPropagation();e.preventDefault();if(b.disabled)return;
  const k=b.dataset.k,st=b.parentNode.querySelector('.ai-req-s');b.disabled=true;b.textContent='傳送中…';let r={};
  try{r=await api('/api/ai_req',{method:'POST',body:JSON.stringify({k})});}catch(err){r={ok:false,msg:'傳送失敗，遲啲再試'};}
  if(r.ok){if(!AIREQ.has(k))AIREQ.set(k,Date.now());$$('.ai-req').filter(x=>x.dataset.k===k).forEach(x=>{x.parentNode.innerHTML=aiWaitIn(k);});aiReqBox();}
  else{b.disabled=false;b.textContent='要 AI 分析呢場';st.className='small neg ai-req-s';st.textContent=r.msg||'傳送失敗，遲啲再試';}},true);
function renderFixtures(){
  const sp=S.sport;let list=DATA[sp].fixtures.filter(f=>sp==='nba'||S.lg==='全部'||f.lg===S.lg);
  $('#fx-hint').innerHTML='<span class="fv-key go">綠＝建議落</span><span class="fv-key dog">黃＝冷門細注</span><span class="fv-key no">灰＝唔好落</span>撳一場睇原因。時間係香港時間。';
  if(+S.ps)$('#fx-hint').innerHTML+=' 勝率高唔等於值博：賠率太低嘅話，期望值都可以係負數。';
  let items=list.map(f=>{const m=fxMkt(f,sp),v=fxVerdict(m,sp);const w=m&&m.mkts.filter(r=>r.m==='勝負'&&r.ps!=null);
    const p=w&&w.length===(sp==='nba'?2:3)?(sp==='nba'?[w.find(r=>r.s==='主勝').ps,w.find(r=>r.s==='客勝').ps]:['主勝','和','客勝'].map(k=>w.find(r=>r.s===k).ps)):probs(f,S.model,sp);
    return {f,d:hk(f.utc),p,v};});
  if(S.show==='bet')items=items.filter(x=>x.v.k==='go'||x.v.k==='dog');
  const PT=+S.ps||0;if(PT){items=items.map(x=>{const m=fxMkt(x.f,sp);if(m)m.sport=sp;const h=m?m.mkts.filter(r=>r.o&&r.ps!=null&&r.ev!=null&&PRIMS.has(r.pb)).map(r=>aiwAdj(sp,m,pkBest(m,r))).filter(r=>r.ps>=PT&&!(sp==='football'&&r.m==='大小'&&m.xg&&r.line!=null&&pkOU(m,r)<0.5)).sort((a,b)=>b.ps-a.ps):[];return Object.assign(x,{hp:h.length?{m,r:h[0],n:h.length}:null});}).filter(x=>x.hp);}
  if(!items.length){$('#fx-list').innerHTML=`<div class="empty">${PT?`暫時冇勝率 ${Math.round(PT*100)}% 或以上、已開賠率嘅選項。`:S.show==='bet'?'暫時冇建議落或者冷門細注嘅場次。':'沒有符合的賽事'}</div>`;return;}
  const RK={go:0,dog:1,near:2,no:3,na:4};
  if(S.sort==='conf')items.sort((a,b)=>RK[a.v.k]-RK[b.v.k]||(b.v.ev||-9)-(a.v.ev||-9)||a.d-b.d);
  else items.sort((a,b)=>a.d-b.d);
  let html='',lastDay='';
  items.forEach(({f,d,p,v,hp},i)=>{
    const day=hkDay(d);
    if(S.sort==='time'&&day!==lastDay){html+=`<div class="day">${day}</div>`;lastDay=day;}
    const id=sp+'|'+f.utc+'|'+f.home+'|'+f.away;
    const sub=sp==='football'?f.lg:'';
    html+=`<div class="match${openSet.has(id)?' open':''}" data-id="${id}" data-i="${i}">
      <div class="m-head" tabindex="0" role="button" aria-expanded="${openSet.has(id)}">
        <div class="m-time">${hkTime(d)}${S.sort==='conf'?`<small>${hkDay(d)}</small>`:''}${sub?`<small>${sub}</small>`:''}</div>
        <div class="m-teams"><span>${zh(f.home)} <em>主</em></span><span class="vs">對 ${zh(f.away)} <em>客</em>　${f.home===zh(f.home)?'':f.home+' / '+f.away}</span></div>
        ${barHTML(p,sp)}${hp?`<div class="fx-hp small"><b class="amber">${esc(hp.r.m)}：${esc(recLabel(hp.m,hp.r))} ${fmtP(hp.r.ps)}</b>　賠率 ${hp.r.o.toFixed(2)}　<span class="${hp.r.ev>0?'pos':'neg'}">期望值 ${hp.r.ev>0?'+':''}${(hp.r.ev*100).toFixed(1)}%</span>${hp.n>1?`　<span class="mut">另有 ${hp.n-1} 個</span>`:''}</div>`:''}
        <div class="chev">›</div>
        <div class="fv ${v.k}"><b>${esc(v.t)}</b><span>${esc(v.s)}</span></div>
      </div>
      <div class="m-body">${fxAI(sp,f,id)}${v.x?`<p class="fv-why">${esc(pkWhy(v.x))}</p><button type="button" class="more fv-open">睇完整分析／記錄</button>`:''}
        <details class="fold"><summary>各模型勝率＋用自己見到嘅賠率計</summary>${bodyHTML(f,sp)}</details></div></div>`;
  });
  $('#fx-list').innerHTML=(sp==='football'?`<div class="legend"><span><i style="background:var(--home)"></i>主勝</span><span><i style="background:var(--draw)"></i>和</span><span><i style="background:var(--away)"></i>客勝</span></div>`:`<div class="legend"><span><i style="background:var(--home)"></i>主隊勝</span><span><i style="background:var(--away)"></i>客隊勝</span></div>`)+html;
  $$('#fx-list .match').forEach(el=>{
    const items2=items;const it=items2[+el.dataset.i];
    const head=el.querySelector('.m-head');
    const toggle=()=>{const o=el.classList.toggle('open');head.setAttribute('aria-expanded',o);o?openSet.add(el.dataset.id):openSet.delete(el.dataset.id);};
    head.addEventListener('click',toggle);
    head.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();toggle();}});
    wireCalc(el,it.f,sp,el.dataset.id);
    const fo=el.querySelector('.fv-open');if(fo)fo.addEventListener('click',()=>pkDetail(it.v.x,null));
  });
}
function bodyHTML(f,sp){
  const ks=MODELS[sp].filter(k=>k!=='Avg').concat(['Avg']);
  const heads=sp==='football'?['主勝','和','客勝']:['主隊勝','客隊勝'];
  let t=`<table class="mtable"><tr><th>模型</th>${heads.map(h=>`<th>${h}</th>`).join('')}</tr>`;
  ks.forEach(k=>{const p=probs(f,k,sp);t+=`<tr><td>${MN[k]}</td>${p.map(x=>`<td>${fmtP(x)}</td>`).join('')}</tr>`;});
  t+='</table>';
  const outs=sp==='football'?[['主勝',f.home+' 勝'],['和','和局'],['客勝',f.away+' 勝']]:[['主隊勝',f.home+' 勝'],['客隊勝',f.away+' 勝']];
  t+='<div class="calc">'+outs.map((o,i)=>`<div class="opt" data-i="${i}"><h4>${o[1]}</h4>
    <label>賠率 <input type="number" class="odds-in" min="1.01" step="any" inputmode="decimal" placeholder="例 2.10" aria-label="${o[1]} 賠率"></label>
    <div class="res mut">輸入賠率後顯示淨優勢</div>
    <button type="button" class="rec" hidden>記錄此注</button> <button type="button" class="addleg" hidden>加入串關</button></div>`).join('')+'</div>';
  return t;
}
function wireCalc(el,f,sp,id){
  el.querySelectorAll('.opt').forEach(opt=>{
    const inp=opt.querySelector('.odds-in'),res=opt.querySelector('.res'),btn=opt.querySelector('.rec'),btn2=opt.querySelector('.addleg');
    const i=+opt.dataset.i;
    const upd=()=>{
      const o=parseFloat(inp.value);
      if(!(o>1)){res.className='res mut';res.textContent='輸入賠率後顯示淨優勢';btn.hidden=true;btn2.hidden=true;return;}
      const p=probs(f,S.model,sp)[i],be=1/o,edge=p-be,ev=p*o-1;
      res.className='res';
      res.innerHTML=`保本勝率 ${fmtP(be)}<br>模型勝率 ${fmtP(p)}<br>淨優勢 <b class="${edge>0?'pos':'neg'}">${edge>0?'+':''}${(edge*100).toFixed(1)}%</b>　期望值 <b class="${ev>0?'pos':'neg'}">${ev>0?'+':''}${(ev*100).toFixed(1)}%</b>`;
      btn.hidden=false;btn2.hidden=false;
    };
    const mk=id+'#'+i;if(oddsMem[mk])inp.value=oddsMem[mk];
    inp.addEventListener('input',()=>{oddsMem[mk]=inp.value;upd();});
    btn2.addEventListener('click',()=>{const o=parseFloat(inp.value);const names=sp==='football'?['主勝','和','客勝']:['主隊勝','客隊勝'];
      BASKET.push({date:hkDate(hk(f.utc)),sport:sp==='nba'?'NBA':'足球',match:f.home+' vs '+f.away,pick:names[i],odds:o,status:'待定',p:+probs(f,S.model,sp)[i].toFixed(4)});
      btn2.textContent='已加入（'+BASKET.length+'）';setTimeout(()=>btn2.textContent='加入串關',1400);});
    upd();
    btn.addEventListener('click',()=>{
      const o=parseFloat(inp.value);const names=sp==='football'?['主勝','和','客勝']:['主隊勝','客隊勝'];
      $('#b-date').value=hkDate(hk(f.utc));$('#b-sport').value=sp==='nba'?'NBA':'足球';
      $('#b-match').value=f.home+' vs '+f.away;$('#b-pick').value=names[i];$('#b-odds').value=o;$('#b-stake').value='';$('#b-prob').value=(probs(f,S.model,sp)[i]*100).toFixed(1);
      setTab('log');openBF();
    });
  });
}

/* ---------- Review ---------- */
function reviewRows(){
  const sp=S.sport;
  return DATA[sp].review.map(r=>{
    const p=probs(r,S.model,sp);
    let pick,hit;
    if(sp==='nba'){pick=p[0]>0.5?0:1;hit=(pick===0)===(r.res===1);}
    else{pick=p.indexOf(Math.max(...p));hit=pick===r.res;}
    return {...r,p,pick,hit};
  });
}
let RV_N=60;
function renderReview(){
  if(DATA&&DATA.markets)fillLg();
  $('#sport-seg2').style.display='';document.querySelectorAll('#tab-review .toolbar label').forEach(l=>{if(l.querySelector('#rv-res,#rv-band'))l.style.display='';});
  const v=RV.view;$('#rv-model-wrap').style.display=v==='ml'?'':'none';$('#rv-mkt-wrap').style.display=v==='ml'?'none':'';$('#rv-lg-wrap').style.display=S.sport==='football'?'':'none';$('#rv-chart-box').style.display=v==='ml'?'':'none';$('#rv-date-wrap').style.display=$('#rv-src-wrap').style.display=v==='tr'?'':'none';if(v!=='tr')$('#rv-daily').innerHTML='';
  if(v==='pk')return renderReviewPk();
  if(v==='hl')return renderReviewHl();
  $('#rv-hint').textContent=v==='ml'?'本季賽果。每場預測都是用該場之前的數據滾動計算，不含賽後資訊。':v==='mk'?'本季每場在勝負、讓球、大小三個盤口中，融合模型勝率最高的一邊，用收盤賠率計算。這是滾動回測（只用賽前數據），不是當時實際發出的建議。':'實盤追蹤：每次自動更新時保存開賽前最後一次的預測，開賽後不再改動，完場後自動結算。這才是真正「事前」的記錄。';
  if(v==='mk')return renderReviewMk();
  if(v==='tr')return renderReviewTr();
  const sp=S.sport,sd=DATA[sp].season_to_date;let rows=reviewRows();
  if(sp==='football'&&RV.lg!=='全部')rows=rows.filter(r=>r.lg===RV.lg);
  if(RV.band!=='all')rows=rows.filter(r=>inB(r.p[r.pick],RV.band));
  if(RV.res!=='all')rows=rows.filter(r=>RV.res==='hit'?r.hit:!r.hit);
  if(!rows.length){$('#rv-cards').innerHTML='';$('#rv-list').innerHTML='<div class="empty">沒有符合篩選的場次。</div>';return;}
  const names=sp==='football'?['主勝','和','客勝']:['主隊勝','客隊勝'];
  const cur=sd.find(x=>x.model===(S.model==='Avg'?'Features-LR':S.model));
  const mkt=sd.find(x=>x.model==='Market');
  const hits=rows.filter(r=>r.hit).length;
  let cards=`<div class="card"><div class="k">本季命中率（${MN[S.model]==='模型平均'?'特徵邏輯迴歸':MN[S.model]}）</div><div class="v">${fmtP(cur.acc)}</div><div class="s">${cur.n} 場</div></div>`;
  if(mkt)cards+=`<div class="card"><div class="k">本季命中率（莊家賠率）</div><div class="v">${fmtP(mkt.acc)}</div><div class="s">基準</div></div>`;
  cards+=`<div class="card"><div class="k">下表近 ${rows.length} 場</div><div class="v">${fmtP(hits/rows.length)}</div><div class="s">${hits} / ${rows.length}（${MN[S.model]}）</div></div>`;
  if(sp==='football')cards+=`<div class="card"><div class="k">本季對數損失</div><div class="v">${fmtN(cur.logloss,3)}</div><div class="s">越低越準；莊家 ${mkt?fmtN(mkt.logloss,3):'-'}</div></div>`;
  else cards+=`<div class="card"><div class="k">本季對數損失</div><div class="v">${fmtN(cur.logloss,3)}</div><div class="s">越低越準</div></div>`;
  $('#rv-cards').innerHTML=cards;
  // rolling chart over chronological order
  const chron=rows.slice().reverse(),W=40,labels=[],vals=[];
  for(let i=W;i<=chron.length;i+=5){const w=chron.slice(i-W,i);labels.push(w[w.length-1].date.slice(5));vals.push(w.filter(r=>r.hit).length/W*100);}
  drawChart('rv',$('#rv-chart'),{type:'line',data:{labels,datasets:[{label:'滾動命中率 %',data:vals,borderColor:'#3ecf8e',backgroundColor:'#3ecf8e22',fill:true,tension:.25,pointRadius:2},{label:'隨機基準',data:labels.map(()=>sp==='football'?33.3:50),borderColor:'#6b7886',borderDash:[4,4],pointRadius:0}]},options:chartOpts({y:{suggestedMin:30,suggestedMax:80,ticks:{callback:v=>v+'%'}}})});
  const pn=sp==='football'?['主勝','和局','客勝']:['主勝','客勝'];
  const mono=n=>{let h=0;for(const c of n)h=(h*31+c.charCodeAt(0))%360;return `<span class="crest" style="background:hsl(${h} 45% 32%)">${esc(n.replace(/[^A-Za-z]/g,'').slice(0,2)||n.slice(0,1))}</span>`};
  const team=(n,side)=>`<span class="tm">${mono(n)}<span class="tn"><b>${zh(n)} <em>(${side})</em></b><small>${n}</small></span></span>`;
  const shown=rows.slice(0,RV_N);
  $('#rv-list').innerHTML=shown.map(r=>`<div class="rcard">
    <div class="r1"><span class="badge">${sp==='football'?'足球 · '+r.lg:'NBA'}</span><span class="rdate">${r.date}</span>
      <div class="rt">${team(r.home,'主')}<span class="rvs">vs</span>${team(r.away,'客')}</div>
      <span class="stat ${r.hit?'ok':'bad'}">${r.hit?'✓ 命中':'✗ 未中'}</span></div>
    <div class="r2"><span class="rp">賽前首選：${pn[r.pick]} ・ 賽前預測勝率 ${fmtP(r.p[r.pick])}</span><span class="fin">最終比分 ${r.score.replace('-',' : ')}</span></div></div>`).join('')
    +(rows.length>RV_N?'<button class="more" id="rv-more">顯示更多</button>':'');
  const mb=$('#rv-more');if(mb)mb.addEventListener('click',()=>{RV_N+=60;renderReview();});
}

/* ---------- Backtest ---------- */
function renderBacktest(){
  const sp=S.sport,d=DATA[sp];
  $('#bt-hint').textContent=sp==='football'
    ?`17 個聯賽 2021-22 至 2026-27 本季至今共 ${d.n_test.toLocaleString()} 場，按賽季滾動：測試某季只用之前賽季訓練。結論：所有自製模型都輸給莊家賠率。`
    :`NBA 2021-22 至 2026-27 本季至今共 ${d.n_test.toLocaleString()} 場，按賽季滾動。命中率明顯高於永遠選主隊（約 55%），但沒有歷史盤口，無法判斷是否勝過莊家。`;
  let t='<tr><th>模型</th><th class="n">場數</th><th class="n">命中率</th><th class="n">對數損失</th><th class="n">Brier</th></tr>';
  const best=Math.min(...d.summary.filter(x=>x.model!=='Market').map(x=>x.logloss));
  d.summary.slice().sort((a,b)=>a.logloss-b.logloss).forEach(x=>{
    t+=`<tr><td>${MN[x.model]}${x.model==='Market'?'（基準）':''}</td><td class="n">${x.n.toLocaleString()}</td><td class="n">${fmtP(x.acc)}</td><td class="n ${x.logloss===best?'pos':''}">${fmtN(x.logloss,4)}</td><td class="n">${fmtN(x.brier,4)}</td></tr>`;
  });
  $('#bt-sum').innerHTML=t;
  const seasons=[...new Set(d.by_season.map(x=>x.season))],models=[...new Set(d.by_season.map(x=>x.model))];
  const col={'Market':'#f0b429','Features-LR':'#3ecf8e','Elo-LR':'#5aa9ff','XGBoost':'#b48cff','Poisson':'#ef8a5b','Elo (raw)':'#6b7886'};
  drawChart('bts',$('#bt-season'),{type:'bar',data:{labels:seasons,datasets:models.map(m=>({label:MN[m],backgroundColor:col[m],data:seasons.map(s=>{const r=d.by_season.find(x=>x.season===s&&x.model===m);return r?+(r.acc*100).toFixed(1):null})}))},options:chartOpts({y:{min:sp==='football'?46:55,ticks:{callback:v=>v+'%'}}})});
  $('#cal-title').textContent=sp==='football'?'校準：莊家宣稱勝率 vs 實際命中':'校準：特徵邏輯迴歸宣稱勝率 vs 實際命中';
  drawChart('btc',$('#bt-cal'),{type:'line',data:{labels:d.calibration.map(c=>c.bin+'（'+c.n+'）'),datasets:[{label:'宣稱',data:d.calibration.map(c=>+(c.stated*100).toFixed(1)),borderColor:'#6b7886',borderDash:[4,4],pointRadius:3},{label:'實際',data:d.calibration.map(c=>+(c.actual*100).toFixed(1)),borderColor:'#3ecf8e',pointRadius:4}]},options:chartOpts({y:{ticks:{callback:v=>v+'%'}}})});
  if(sp==='football'){
    let b='<tr><th>模型</th><th class="n">門檻</th><th class="n">注數</th><th class="n">命中率</th><th class="n">盈虧</th><th class="n">回報率</th></tr>';
    d.betting.forEach(x=>{b+=`<tr><td>${MN[x.model]}</td><td class="n">${Math.round(x.th*100)}%</td><td class="n">${x.bets.toLocaleString()}</td><td class="n">${fmtP(x.hit)}</td><td class="n ${x.profit>=0?'pos':'neg'}">${x.profit.toFixed(0)}</td><td class="n ${x.roi>=0?'pos':'neg'}">${(x.roi*100).toFixed(1)}%</td></tr>`;});
    $('#bt-bet').innerHTML=b;$('#bet-box .hint').style.display='';
  }else{
    $('#bt-bet').innerHTML='<tr><td class="mut">沒有 NBA 歷史賠率，無法做模擬投注。要補盤口數據才能公平比較莊家。</td></tr>';$('#bet-box .hint').style.display='none';
  }
}

/* ---------- Bet log ---------- */
// 自己網址（GitHub Pages）：直接用 Supabase，自己記住呢部機嘅編號；舊網址（Perplexity）照用原本後台（後台再轉發去 Supabase）
const OWN=/github\.io$/.test(location.hostname);
const VID=(()=>{if(!OWN)return null;const m=document.cookie.match(/(?:^|; )smw_vid=([a-z0-9]+)/);let v=m&&m[1];if(!v){v='g'+Array.from(crypto.getRandomValues(new Uint8Array(12)),b=>b.toString(16).padStart(2,'0')).join('');}document.cookie='smw_vid='+v+'; max-age=34560000; path=/; SameSite=Lax; Secure';return v;})();
const API=(()=>{if(OWN)return 'https://gcdlnuluzfrusxjdfybt.supabase.co/functions/v1/api';const raw=window.__API_BASE__||'';if(raw.startsWith('__PORT_'))return ['localhost','127.0.0.1'].includes(location.hostname)?'http://localhost:8000':'';return raw;})();
let BETS=[],apiOk=true;
async function api(path,opt){const h={'Content-Type':'application/json'};if(VID)h['x-visitor-id']=VID;const r=await fetch(API+path,Object.assign({headers:h},opt||{}));if(!r.ok)throw new Error(r.status);return r.json();}
async function wireSync(){const el=$('#acct');if(!el||!apiOk)return;let me={};try{me=await api('/api/me');}catch(e){return;}
  if(me.user){el.className='acct in';el.innerHTML=`<span class="small">已登入：<b>${esc(me.user)}</b>　${me.expires?`限時體驗，到 ${new Date(me.expires*1000).toLocaleString('zh-HK',{timeZone:'Asia/Hong_Kong',month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit',hour12:false})} 自動失效。`:'手機、電腦、iPad 登入同一個帳戶都會見到呢份記錄。'}</span><button type="button" id="acct-out" class="lnk">登出</button>`;
    $('#acct-out').onclick=async()=>{if(!confirm('登出之後，呢部機會睇唔到帳戶入面嘅記錄（記錄唔會刪除，再登入就見返）。確定登出？'))return;try{await api('/api/logout',{method:'POST'});}catch(e){}location.reload();};return;}
  el.className='acct';el.innerHTML=`<p class="small"><b>登入帳戶</b>　登入之後，手機、電腦、iPad 都會見到同一份記錄。每部機只需要登入一次。</p>
    <div class="acct-f"><input type="text" id="acct-n" placeholder="帳戶名" autocomplete="username" autocapitalize="off"><input type="password" id="acct-p" placeholder="密碼（最少 6 個字）" autocomplete="current-password"></div>
    <div class="acct-b"><button type="button" class="primary" id="acct-in">登入</button></div>
    <p class="small mut" id="acct-msg">${me.n?`呢部機而家有 ${me.n} 張注單，登入後會自動併入帳戶。`:'用網站主人畀你嘅帳戶名同密碼登入。'}</p>`;
  const go=async(path)=>{const n=$('#acct-n').value.trim(),pw=$('#acct-p').value;if(!n||!pw){$('#acct-msg').textContent='請輸入帳戶名同密碼。';return;}
    $('#acct-msg').textContent='處理緊…';try{const r=await api(path,{method:'POST',body:JSON.stringify({name:n,pw})});if(!r.ok){$('#acct-msg').textContent=r.err||'失敗，請再試。';return;}renderLog();}catch(e){$('#acct-msg').textContent='連線失敗，請再試。';}};
  $('#acct-in').onclick=()=>go('/api/login');
  $('#acct-p').onkeydown=e=>{if(e.key==='Enter')go('/api/login');};}
async function loadBets(){try{const all=await api('/api/bets');BETS=all.filter(b=>b.kind!=='lt');window.APPPICKS=all.filter(b=>b.kind==='lt');window.APPBETS=BETS;apiOk=true;}catch(e){apiOk=false;}}
window.APPAPI=(p,o)=>api(p,o);window.APPDATE=()=>hkDate(new Date());window.APPRELOAD=async()=>{await loadBets();try{renderLog();}catch(e){}};
window.APPLOADBETS=loadBets;
const effOdds=b=>b.kind==='parlay'?b.legsArr.filter(l=>l.status!=='走盤').reduce((a,l)=>a*l.odds,1):b.odds;
const legMult=l=>({'贏':l.odds,'贏半':(1+l.odds)/2,'走盤':1,'輸半':0.5,'輸':0})[l.status];
const pnl=b=>{if(b.kind==='parlay'&&b.legsArr&&b.legsArr.length&&b.status!=='待定'&&b.legsArr.every(l=>legMult(l)!=null))return b.stake*(b.legsArr.reduce((a,l)=>a*legMult(l),1)-1);
  const o=effOdds(b);return b.status==='贏'?b.stake*(o-1):b.status==='贏半'?b.stake*(o-1)/2:b.status==='輸半'?-b.stake/2:b.status==='輸'?-b.stake:0;};
const parlayStatus=legs=>{if(legs.some(l=>l.status==='輸'))return '輸';if(legs.some(l=>l.status==='待定'))return '待定';const x=legs.reduce((a,l)=>a*legMult(l),1);return Math.abs(x-1)<1e-9?'走盤':x>1?'贏':'輸半';};
const WINS=new Set(['贏','贏半']),DONE=new Set(['贏','贏半','輸','輸半','走盤']);
/* --- 自動結算：用網站已有嘅賽果 --- */
function parsePick(pick,home,away){const p=String(pick||'').trim().replace(/([+-]?)\s*(\d+(?:\.\d+)?)\s*\/\s*(\d+(?:\.\d+)?)/g,(_,sg,a,b)=>{const v=(+a+ +b)/2;return (sg==='-'?'-':sg)+v;}).replace(/細/g,'小');let mk=(/^(勝負|讓球|大小)/.exec(p)||[])[1]||null;const rest=mk?p.slice(2).trim():p;
  const num=rest.match(/([+-]?\d+(?:\.\d+)?)\s*$/);const iH=home?rest.indexOf(home):-1,iA=away?rest.indexOf(away):-1;
  const side=()=>iH>=0&&iA<0?'H':iA>=0&&iH<0?'A':iH>=0&&iA>=0?(home.length>=away.length?'H':'A'):null;
  const ou=rest.match(/^(大|小)\s*(\d+(?:\.\d+)?)/);if((mk==='大小'||!mk)&&ou)return {m:'大小',s:ou[1],line:+ou[2]};
  if(mk==='讓球'||(!mk&&num&&side())){const sd=side();if(!num||!sd)return null;return {m:'讓球',s:sd==='H'?'主':'客',line:+num[1]};}
  if(mk&&mk!=='勝負')return null;
  if(/和/.test(rest))return {m:'勝負',s:'和'};if(/^主(隊)?勝/.test(rest))return {m:'勝負',s:'主勝'};if(/^客(隊)?勝/.test(rest))return {m:'勝負',s:'客勝'};
  const sd=side();return sd?{m:'勝負',s:sd==='H'?'主勝':'客勝'}:null;}
function modelProb(match,pick){if(!DATA||!DATA.markets)return null;const [h,a]=String(match||'').split(' vs ').map(x=>(x||'').trim());if(!h||!a)return null;
  for(const sp of ['football','nba'])for(const m of DATA.markets[sp]||[]){if(m.home!==h||m.away!==a)continue;const r=parsePick(pick,m.home,m.away);if(!r)return null;
    const z=m.mkts.find(x=>x.m===r.m&&x.s===r.s&&(r.line==null||x.line==null||Math.abs(+x.line-r.line)<1e-6));return z&&z.ps!=null?+z.ps.toFixed(4):null;}
  return null;}
function settleJS(m,s,line,hs,as_){if(m==='勝負'){const w={'主勝':hs>as_,'客勝':as_>hs,'和':hs===as_}[s];return w?'贏':'輸';}
  const base=m==='讓球'?(s==='主'?hs-as_:as_-hs):(s==='大'?hs+as_:-(hs+as_));const ln=m==='讓球'?+line:(s==='大'?-line:+line);
  const q=Math.round(ln*4)%2!==0,parts=q?[ln-.25,ln+.25]:[ln];let w=0,l=0;parts.forEach(h=>{const d=base+h;if(d>1e-9)w++;else if(d<-1e-9)l++;});
  if(parts.length===1)return w?'贏':l?'輸':'走盤';return w===2?'贏':l===2?'輸':w===1&&l===0?'贏半':l===1&&w===0?'輸半':'走盤';}
function findRes(match,date){const T=(DATA&&DATA.track&&DATA.track.matches)||{};const [h,a]=String(match||'').split(' vs ').map(x=>(x||'').trim());if(!h||!a)return null;
  const dd=date?Date.parse(date+'T12:00:00+08:00'):null;let best=null;
  for(const x of Object.values(T)){if(!x.res||x.home!==h||x.away!==a)continue;const t=+hk(x.utc);if(dd&&Math.abs(t-dd)>1.6*864e5)continue;best=x;}
  return best;}
function autoLeg(l,fallbackDate){const x=findRes(l.match,l.date||fallbackDate);if(!x)return null;const r=parsePick(l.pick,x.home,x.away);if(!r)return null;return settleJS(r.m,r.s,r.line,x.res[0],x.res[1]);}
async function autoSettle(){let n=0;
  for(const b of BETS.map(prep)){
    if(b.kind==='parlay'){let ch=false;b.legsArr.forEach(l=>{if(l.status==='待定'){const st=autoLeg(l,b.date);if(st){l.status=st;ch=true;}}});
      if(ch){try{await api('/api/bets/'+b.id,{method:'PATCH',body:JSON.stringify({status:parlayStatus(b.legsArr),legs:JSON.stringify(b.legsArr)})});n++;}catch(e){}}}
    else if(b.status==='待定'){const st=autoLeg({match:b.match,pick:b.pick,date:b.date});if(st){try{await api('/api/bets/'+b.id,{method:'PATCH',body:JSON.stringify({status:st})});n++;}catch(e){}}}}
  return n;}
function prep(b){if(b.kind==='parlay'){try{b.legsArr=JSON.parse(b.legs||'[]');}catch(e){b.legsArr=[];}}return b;}
function updFab(){const f=$('#pl-fab');if(!f)return;f.hidden=!BASKET.length||document.querySelector('#tabs button.on')?.dataset.tab==='log';$('#pl-fab-n').textContent=BASKET.length;}
function openBF(){const d=$('#bf-fold');if(d)d.open=true;setTimeout(()=>{const s=$('#b-stake');if(s){s.focus();s.scrollIntoView({block:'center'});}},50);}
function renderDraft(){return;/* 串關已刪除 */updFab();
  const el=$('#pl-legs');
  if(!BASKET.length)el.innerHTML='<div class="empty small">還沒有腿。可在賽程預測點開一場輸入賠率後按「加入串關」，或用下面的欄位手動新增。</div>';
  else el.innerHTML=BASKET.map((l,i)=>`<div class="leg"><span>${l.sport}</span><span class="lm">${esc(l.match)}</span><span>${esc(l.pick)}</span><label class="lo-w">@<input class="lo mono" type="number" inputmode="decimal" step="0.01" min="1.01" value="${l.odds}" data-i="${i}" aria-label="實際賠率"></label><button class="del" data-i="${i}" aria-label="移除">×</button></div>`).join('')+'<p class="small mut">賠率可以直接改做你實際買到嘅賠率。</p>';
  $$('#pl-legs .del').forEach(x=>x.addEventListener('click',()=>{BASKET.splice(+x.dataset.i,1);renderDraft();}));
  $$('#pl-legs .lo').forEach(x=>x.addEventListener('input',()=>{const v=parseFloat(x.value);if(v>1){BASKET[+x.dataset.i].odds=v;plTot();}}));
  plTot();}
function plCombos(n,k){const out=[],c=[];(function go(i){if(c.length===k){out.push(c.slice());return;}for(let j=i;j<n;j++){c.push(j);go(j+1);c.pop();}})(0);return out;}
const nCk=(n,k)=>{let r=1;for(let i=1;i<=k;i++)r=r*(n-k+i)/i;return Math.round(r);};
function plTypes(n){if(n<2)return [];const T=[{sz:[n]}];
  for(let k=n-1;k>=1;k--){T.push({sz:[k]});T.push({sz:Array.from({length:n-k+1},(_,i)=>k+i)});}
  const seen=new Set();return T.map(t=>{const c=t.sz.reduce((a,k)=>a+nCk(n,k),0);return Object.assign(t,{id:t.sz.join('-'),c,name:`${n} 串 ${c}`+(t.sz.length===1&&t.sz[0]===n?'':'（'+t.sz.map(k=>k===1?'單場':k+' 串 1').join('＋')+'）')});}).filter(t=>!(t.sz.length===1&&t.sz[0]===1&&n>1&&false)&&!seen.has(t.c+'|'+t.id)&&seen.add(t.c+'|'+t.id)&&!(t.sz.length===1&&t.sz[0]===1));}
function plSel(){const el=$('#pl-type');if(!el)return null;const T=plTypes(BASKET.length),cur=el.value;
  const html=T.map(t=>`<option value="${t.id}">${t.name}</option>`).join('');if(el.dataset.h!==html){el.innerHTML=html;el.dataset.h=html;if(T.some(t=>t.id===cur))el.value=cur;}
  return T.find(t=>t.id===el.value)||T[0]||null;}
function plBets(t){if(!t)return [];return t.sz.flatMap(k=>plCombos(BASKET.length,k).map(ix=>ix.map(i=>BASKET[i])));}
function plTot(){
  const t=plSel(),B=plBets(t),st=parseFloat($('#pl-stake').value)||0;
  const full=B.reduce((a,legs)=>a+legs.reduce((x,l)=>x*l.odds,1),0);
  $('#pl-cnt').textContent=B.length?`${B.length} 注${st?' / HK$ '+(st*B.length).toFixed(0):''}`:'-';
  $('#pl-odds').textContent=B.length?BASKET.reduce((a,l)=>a*l.odds,1).toFixed(2):'-';
  $('#pl-ret').textContent=B.length&&st?('HK$ '+(st*full).toFixed(0)+'（盈 '+(st*full-st*B.length).toFixed(0)+'）'):'-';
  $('#pl-create').disabled=BASKET.length<2;
  $('#pl-create').textContent=BASKET.length<2?'建立串關（最少 2 關）':`建立 ${t?t.name.split('（')[0]:''}（${B.length} 張注單）`;
}
const LG={date:'all',band:'all',kind:'all',res:'all'};
function renderCost(){const el=$('#cost-box');if(!el)return;const C=(DATA&&DATA.cost)||{},D=C.days||{},ks=Object.keys(D).sort().reverse();
  if(!ks.length){el.innerHTML='<summary><h3>AI 費用</h3></summary><p class="small mut">未有記錄，下一次更新後就會出現。</p>';return;}
  const tot=d=>Object.values(D[d]||{}).reduce((a,v)=>a+v[1],0),cnt=d=>Object.values(D[d]||{}).reduce((a,v)=>a+v[0],0),y=v=>'¥'+v.toFixed(2);
  const today=new Date(Date.now()+8*3600e3).toISOString().slice(0,10),t0=tot(today),w=ks.slice(0,7),wk=w.reduce((a,d)=>a+tot(d),0);
  const rows=w.map(d=>`<tr><td>${d.slice(5)}</td><td class="mono">${cnt(d)}</td><td class="mono">${y(tot(d))}</td></tr>`).join('');
  const bm=Object.entries(D[today]||{}).sort((a,b)=>b[1][1]-a[1][1]).map(([m,v])=>`<tr><td>${esc(m)}</td><td class="mono">${v[0]}</td><td class="mono">${y(v[1])}</td></tr>`).join('');
  const SP=C.split||{},KN={search:'上網搵資料',ana:'主 AI 分析',arena:'擂台（7 個 AI 分析）',xp_news:'試驗：只睇新聞',xp_data:'試驗：只睇數據',other:'其他（賽後檢討、學習員等）'};
  const sk=Object.keys(SP).sort().reverse().slice(0,7),sum7={};sk.forEach(d=>Object.entries(SP[d]).forEach(([k,v])=>{sum7[k]=(sum7[k]||[0,0]);sum7[k][0]+=v[0];sum7[k][1]+=v[1];}));
  const sp7=Object.entries(sum7).sort((a,b)=>b[1][1]-a[1][1]).map(([k,v])=>`<tr><td>${esc(KN[k]||k)}</td><td class="mono">${v[0]}</td><td class="mono">${y(v[1])}</td><td class="mono">${y(v[1]/sk.length)}</td></tr>`).join('');
  const spT=Object.entries(SP[today]||{}).sort((a,b)=>b[1][1]-a[1][1]).map(([k,v])=>`<tr><td>${esc(KN[k]||k)}</td><td class="mono">${v[0]}</td><td class="mono">${y(v[1])}</td></tr>`).join('');
  const spH=sp7?`<p class="small"><b>按用途分（近 ${sk.length} 日）</b></p><div class="table-wrap"><table class="mini"><thead><tr><th>用途</th><th>次數</th><th>費用</th><th>每日</th></tr></thead><tbody>${sp7}</tbody></table></div>${spT?`<p class="small"><b>今日按用途分</b></p><div class="table-wrap"><table class="mini"><thead><tr><th>用途</th><th>次數</th><th>費用</th></tr></thead><tbody>${spT}</tbody></table></div>`:''}<p class="small mut">由 12 月 14 日起先有呢個分類。「上網搵資料」同「主 AI 分析」都係用 Gemini Flash，系統按每次呼叫嘅時間對返扣費記錄嚟分。</p>`:'<p class="small mut">按用途分（上網搵資料／AI 分析／擂台）：下一次更新後開始記錄。</p>';
  el.innerHTML=`<summary><h3>AI 費用　今日 ${y(t0)}</h3></summary><p class="small mut">按 tiantoken 扣費記錄計（香港時間），每次更新自動加。近 7 日共 ${y(wk)}，平均每日 ${y(wk/w.length)}。更新時間 ${esc(C.asof||'')}。</p>
  <div class="table-wrap"><table class="mini"><thead><tr><th>日期</th><th>次數</th><th>費用</th></tr></thead><tbody>${rows}</tbody></table></div>
  ${bm?`<p class="small"><b>今日按 AI 分</b></p><div class="table-wrap"><table class="mini"><thead><tr><th>AI</th><th>次數</th><th>費用</th></tr></thead><tbody>${bm}</tbody></table></div>`:''}${spH}`;}
async function renderLog(reload=true){try{renderCost();}catch(e){}
  if(reload){await loadBets();if(apiOk){const n=await autoSettle();if(n){await loadBets();window._AUTO_N=(window._AUTO_N||0)+n;}}}
  renderDraft();
  const allB=BETS.map(prep);const bets=allB.filter(b=>inD(b.date,LG.date)&&inB(b.prob==null?null:+b.prob,LG.band)&&(LG.kind==='all'||(b.kind||'single')===LG.kind)&&(LG.res==='all'||b.status===LG.res)).sort((a,b)=>b.date.localeCompare(a.date)||b.id-a.id);
  const fNote=bets.length!==allB.length?`<div class="small mut" style="grid-column:1/-1">篩選後 ${bets.length} / ${allB.length} 張注單</div>`:'';
  wireSync();
  $('#store-note').textContent=apiOk?(window._AUTO_N?`已按賽果自動結算 ${window._AUTO_N} 張注單（可以手動改返）。`:''):'無法連線到記錄資料庫，目前的新增不會被保存，請稍後重試。';
  const settled=bets.filter(b=>DONE.has(b.status)&&b.status!=='走盤'),staked=settled.reduce((a,b)=>a+b.stake,0),profit=bets.reduce((a,b)=>a+pnl(b),0);
  const wins=settled.filter(b=>WINS.has(b.status)).length,pend=bets.filter(b=>b.status==='待定');
  const DY={};bets.forEach(b=>{const d=DY[b.date]||(DY[b.date]={p:0,open:0,n:0});d.n++;if(b.status==='待定')d.open++;else d.p+=pnl(b);});
  const dDone=Object.values(DY).filter(d=>!d.open&&d.n),dWin=dDone.filter(d=>d.p>0.005).length,dLose=dDone.filter(d=>d.p<-0.005).length;
  $('#log-cards').innerHTML=fNote+`
   <div class="card"><div class="k">總盈虧</div><div class="v ${profit>=0?'pos':'neg'}">${profit>=0?'+':''}${profit.toFixed(0)}</div><div class="s">HK$</div></div>
   <div class="card"><div class="k">回報率</div><div class="v ${profit>=0?'pos':'neg'}">${staked?(profit/staked*100).toFixed(1)+'%':'-'}</div><div class="s">已結算注額 ${staked.toFixed(0)}</div></div>
   <div class="card"><div class="k">命中率</div><div class="v">${settled.length?fmtP(wins/settled.length):'-'}</div><div class="s">${wins} / ${settled.length}</div></div>${hitCards(bets)}
   <div class="card"><div class="k">按日命中</div><div class="v">${dDone.length?fmtP(dWin/dDone.length):'-'}</div><div class="s">賺 ${dWin} 日 / 蝕 ${dLose} 日${dDone.length-dWin-dLose?' / 打和 '+(dDone.length-dWin-dLose)+' 日':''}${(()=>{const f=(((DATA||{}).markets||{}).backtest||{}).filters;const q=f&&f.find(x=>x.dn);return q?`<br>回測（足球勝負）：${fmtP(q.dwin/q.dn)}（${q.dn} 日）`:'';})()}</div></div>
   <div class="card"><div class="k">待定</div><div class="v">${pend.length}</div><div class="s">注額 ${pend.reduce((a,b)=>a+b.stake,0).toFixed(0)}</div></div>`;renderMyRev();
  const chron=bets.filter(b=>b.status!=='待定').slice().sort((a,b)=>a.date.localeCompare(b.date)||a.id-b.id);let cum=0;
  const B0=PK.bank||1000,bk=[B0];chron.forEach(b=>bk.push(+(B0+(cum+=pnl(b))).toFixed(2)));
  {let pk=B0,dd=0,ls=0,lsM=0;bk.forEach(v=>{pk=Math.max(pk,v);dd=Math.max(dd,pk-v);});chron.forEach(b=>{if(b.status==='輸'||b.status==='輸半'){ls++;lsM=Math.max(lsM,ls);}else if(WINS.has(b.status))ls=0;});
   const now_=bk[bk.length-1],e=$('#log-bk');if(e)e.innerHTML=chron.length?`而家 <b class="${now_>=B0?'pos':'neg'}">${now_.toFixed(0)}</b>（起始 ${B0}）　最高 ${pk.toFixed(0)}　最大回落 <b class="${dd/pk>0.2?'neg':''}">${dd.toFixed(0)}（${(dd/pk*100).toFixed(0)}%）</b>　最長連輸 ${lsM} 注${(()=>{const ps=allB.filter(b=>b.status==='待定').reduce((a,b)=>a+b.stake,0);return ps?`<br>待定中 <b>${ps.toFixed(0)}</b>　可用 <b>${(now_-ps).toFixed(0)}</b>（即係永樂顯示嘅餘額）`:'';})()}${now_<=B0*0.7?`<br><b class="neg">已跌到停損線（${(B0*0.7).toFixed(0)}），建議停注幾日先。</b>`:''}${dd/pk>0.2?'<br><span class="neg">回落超過兩成，建議減細注碼或者停一停。</span>':''}`:'未有已結算注單。';}
  drawChart('log',$('#log-chart'),{type:'line',data:{labels:['起始'].concat(chron.map(b=>b.date.slice(5))),datasets:[{label:'本金',data:bk,borderColor:'#3ecf8e',backgroundColor:'#3ecf8e22',fill:true,stepped:true,pointRadius:2},{label:'起始本金',data:bk.map(()=>B0),borderColor:'#8d9aa8',borderDash:[4,4],pointRadius:0,fill:false}]},options:chartOpts({})});
  const gD={};bets.forEach(b=>{(gD[b.date]=gD[b.date]||[]).push(b);});
  const dk=Object.keys(gD).sort().reverse().slice(0,30);
  $('#log-daily').innerHTML=dk.length?`<div class="table-wrap"><table class="mini"><thead><tr><th>日期</th><th>注單</th><th>贏</th><th>輸</th><th>待定</th><th>注額</th><th>盈虧</th><th>回報率</th></tr></thead><tbody>${dk.map(d=>{const L=gD[d],st=L.filter(b=>b.status==='贏'||b.status==='輸'),sk=st.reduce((a,b)=>a+b.stake,0),pr=L.reduce((a,b)=>a+pnl(b),0);
    return `<tr><td>${hkDay(new Date(d+'T04:00:00Z'))}</td><td class="mono">${L.length}</td><td class="mono">${L.filter(b=>WINS.has(b.status)).length}</td><td class="mono">${L.filter(b=>b.status==='輸'||b.status==='輸半').length}</td><td class="mono">${L.filter(b=>b.status==='待定').length}</td><td class="mono">${L.reduce((a,b)=>a+b.stake,0).toFixed(0)}</td><td class="mono ${pr>0?'pos':pr<0?'neg':''}">${(pr>0?'+':'')+pr.toFixed(0)}</td><td class="mono ${pr>0?'pos':'neg'}">${sk?sgn(pr/sk):'—'}</td></tr>`;}).join('')}</tbody></table></div>`:'<div class="empty small">沒有符合篩選的記錄。</div>';
  if(!bets.length&&allB.length){$('#log-table').innerHTML='<div class="empty">沒有符合篩選的注單。</div>';return;}
  if(!bets.length){$('#log-table').innerHTML='<div class="empty">還沒有記錄。</div>';return;}
  const opts=(cur)=>['待定','贏','贏半','走盤','輸半','輸'].map(s=>`<option${s===cur?' selected':''}>${s}</option>`).join('');
  let t='';
  bets.slice().sort((a,b)=>(b.status==='待定')-(a.status==='待定')).forEach(b=>{const p=pnl(b),isP=b.kind==='parlay';
    const cls=WINS.has(b.status)?'bw':(b.status==='輸'||b.status==='輸半')?'bl':b.status==='待定'?'bp':'bd';
    const mcell=isP?b.legsArr.map((l,i)=>`<div class="lg">${esc(l.match)}</div>`).join(''):esc(b.match);
    const pcell=isP?b.legsArr.map((l,i)=>`<div class="lg">${esc(l.pick)} @<input class="lgo mono" type="number" inputmode="decimal" step="0.01" min="1.01" value="${l.odds}" data-id="${b.id}" data-i="${i}" aria-label="實際賠率"> <select class="legst" data-id="${b.id}" data-i="${i}">${opts(l.status)}</select></div>`).join(''):`<b>${esc(b.pick)}</b> @<input class="eo mono" type="number" inputmode="decimal" step="0.01" min="1.01" value="${b.odds}" data-id="${b.id}" aria-label="實際賠率">`;
    t+=`<div class="bc ${cls}"><div class="bc1"><span class="mut small">${b.date.slice(5)} ・ ${isP?(b.legsArr.length===1?'單場':'串關 '+b.legsArr.length+' 關'):b.sport}</span><button class="del" data-id="${b.id}" aria-label="刪除">×</button></div>
     <div class="bc2">${mcell}</div><div class="bc3">${pcell}</div>
     <div class="bc4"><label class="small mut">注碼 <input class="es mono" type="number" inputmode="decimal" step="1" min="0" value="${b.stake}" data-id="${b.id}" aria-label="注碼"></label>${isP?`<b class="${cls==='bw'?'ok':cls==='bl'?'bad':'mut'}">${b.status}</b>`:`<select data-id="${b.id}" class="st">${opts(b.status)}</select>`}<b class="bcp ${p>0?'pos':p<0?'neg':'mut'}">${b.status==='待定'?'待定':(p>0?'+':'')+p.toFixed(0)}</b></div></div>`;});
  $('#log-table').innerHTML=t;
  $$('#log-table .st').forEach(s=>s.addEventListener('change',async()=>{try{await api('/api/bets/'+s.dataset.id,{method:'PATCH',body:JSON.stringify({status:s.value})});}catch(e){}renderLog();}));
  const sib=(b,i)=>{const L=b.legsArr[i];if(!L.g)return [[b,i]];const out=[];BETS.forEach(x=>{if(x.kind!=='parlay')return;prep(x).legsArr.forEach((l,j)=>{if(l.g===L.g&&l.match===L.match&&l.pick===L.pick)out.push([x,j]);});});return out;};
  $$('#log-table .legst').forEach(s=>s.addEventListener('change',async()=>{const b=BETS.find(x=>x.id==s.dataset.id);prep(b);
    for(const [x,j] of sib(b,+s.dataset.i)){x.legsArr[j].status=s.value;try{await api('/api/bets/'+x.id,{method:'PATCH',body:JSON.stringify({status:parlayStatus(x.legsArr),legs:JSON.stringify(x.legsArr)})});}catch(e){}}
    renderLog();}));
  const pf=async(id,body)=>{try{await api('/api/bets/'+id,{method:'PATCH',body:JSON.stringify(body)});}catch(e){}renderLog();};
  $$('#log-table .eo').forEach(s=>s.addEventListener('change',()=>{const v=parseFloat(s.value);if(v>1)pf(s.dataset.id,{odds:v});}));
  $$('#log-table .es').forEach(s=>s.addEventListener('change',()=>{const v=parseFloat(s.value);if(v>=0)pf(s.dataset.id,{stake:v});}));
  $$('#log-table .lgo').forEach(s=>s.addEventListener('change',()=>{const v=parseFloat(s.value);if(!(v>1))return;const b=BETS.find(x=>x.id==s.dataset.id);const legs=prep(b).legsArr;legs[+s.dataset.i].odds=v;
    (async()=>{for(const [x,j] of sib(b,+s.dataset.i)){x.legsArr[j].odds=v;const o=x.legsArr.reduce((a,l)=>a*l.odds,1);try{await api('/api/bets/'+x.id,{method:'PATCH',body:JSON.stringify({legs:JSON.stringify(x.legsArr),odds:Math.round(o*1000)/1000})});}catch(e){}}renderLog();})();}));
  $$('#log-table .del').forEach(s=>s.addEventListener('click',async()=>{try{await api('/api/bets/'+s.dataset.id,{method:'DELETE'});}catch(e){}renderLog();}));
}
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
function csvEsc(v){v=String(v);return /[",\n]/.test(v)?'"'+v.replace(/"/g,'""')+'"':v}
function parseCSV(txt){const rows=[];let r=[],c='',q=false;for(let i=0;i<txt.length;i++){const ch=txt[i];if(q){if(ch==='"'){if(txt[i+1]==='"'){c+='"';i++}else q=false}else c+=ch}else if(ch==='"')q=true;else if(ch===','){r.push(c);c=''}else if(ch==='\n'||ch==='\r'){if(ch==='\r'&&txt[i+1]==='\n')i++;r.push(c);c='';if(r.length>1||r[0]!=='')rows.push(r);r=[]}else c+=ch}
  if(c!==''||r.length){r.push(c);rows.push(r)}return rows}

/* ---------- Charts ---------- */
function chartOpts(scales){
  const grid={color:'#232d38'};
  return {responsive:true,maintainAspectRatio:true,interaction:{mode:'index',intersect:false},plugins:{legend:{labels:{color:'#8d9aa8',boxWidth:10,font:{size:11}}}},scales:{x:{grid:{display:false},ticks:{color:'#8d9aa8',maxTicksLimit:10,font:{size:11}}},y:Object.assign({grid,ticks:{color:'#8d9aa8',font:{size:11}}},scales.y||{})}};
}
function drawChart(key,canvas,cfg){
  if(typeof Chart==='undefined'){canvas.replaceWith(Object.assign(document.createElement('p'),{className:'hint',textContent:'圖表載入失敗，請檢查網絡。'}));return;}
  if(charts[key])charts[key].destroy();
  cfg.options.animation=false;
  charts[key]=new Chart(canvas,cfg);
}


/* ---------- Recommendations ---------- */
const RS={sport:'football',mkt:'全部',view:'match',min:0};
const BTN={football:{ml:'勝負 (1X2)',ou:'大小球 2.5',ah:'讓球 (亞洲盤)'},nba:{ml:'獨贏',spread:'讓分',total:'總分大小'}};
const fmtL=l=>l==null?'':(l>0?'+':'')+l;
function recLabel(m,r){
  const sp=m.sport;
  if(r.m==='勝負') return sp==='nba'?(r.s==='主勝'?zh(m.home)+' 勝':zh(m.away)+' 勝'):(r.s==='主勝'?zh(m.home)+' 勝':r.s==='客勝'?zh(m.away)+' 勝':'和局');
  if(r.m==='讓球') return (r.s==='主'?zh(m.home):zh(m.away))+' '+fmtL(r.line);
  return (r.s==='大'?'大 ':'小 ')+r.line;
}
function recSummary(sp){
  const bt=DATA.markets.backtest[sp],nm=BTN[sp];
  const rows=Object.keys(nm).map(k=>{
    const L=bt[k]||[],mk=L.find(x=>x.model==='Market'),bl=L.find(x=>x.model==='Blend');
    const b3=bl&&bl.bets.find(x=>x.th===0.03);
    const single=L.filter(x=>!['Market','Blend','Avg'].includes(x.model)).map(x=>{const q=x.bets.find(z=>z.th===0.03);return q?{m:x.model,roi:q.roi,n:q.bets}:null}).filter(Boolean);
    const bs=single.sort((a,b)=>b.roi-a.roi)[0];
    const pc=x=>x==null||Number.isNaN(x)?'—':fmtP(x);
    return `<tr><td>${nm[k]}</td><td class="mono">${bl?bl.n:''}</td><td class="mono">${pc(mk&&mk.acc)}</td><td class="mono">${pc(bl&&bl.acc)}</td><td class="mono">${b3?b3.bets+' 注 / 命中 '+fmtP(b3.hit)+' / '+(b3.roi>=0?'+':'')+(b3.roi*100).toFixed(1)+'%':'—'}</td><td class="mono">${bs?(bs.roi>=0?'+':'')+(bs.roi*100).toFixed(1)+'%（'+MN[bs.m]+'）':'—'}</td></tr>`;
  }).join('');
  return `<div class="table-wrap"><table><thead><tr><th>盤口</th><th>驗證場數</th><th>莊家盤口選邊命中</th><th>融合模型選邊命中</th><th>融合模型 EV&gt;3% 模擬</th><th>單一模型最佳 ROI（EV&gt;3%）</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}
function tagsFor(m,rows){
  const byM={};rows.forEach(r=>{(byM[r.m]=byM[r.m]||[]).push(r)});
  Object.values(byM).forEach(g=>{const mx=Math.max(...g.map(r=>r.ps));g.forEach(r=>{r.top=r.ps===mx;});});
}
function renderRec(){
  const el=$('#rec-body');if(!el||!DATA.markets)return;
  renderParlays();
  const sp=RS.sport,L=(sp==='nba'?DATA.markets.nba:DATA.markets.football);
  $('#rec-sum').innerHTML=recSummary(sp);$('#rec-lg-wrap').style.display=sp==='football'?'':'none';
  const now=Date.now();
  fillLg();$('#rec-q-wrap').style.display=sp==='football'?'':'none';$('#lq-box').style.display=sp==='football'?'':'none';renderLQ();renderFLT();$('#flt-box').style.display=sp==='football'?'':'none';
  let items=L.filter(m=>hk(m.utc).getTime()>now-3*3600e3&&(sp!=='football'||!RS.lg||RS.lg==='全部'||m.lg===RS.lg)&&(sp!=='football'||qOk(m))).map(m=>{m.sport=sp;tagsFor(m,m.mkts);return m;}).sort((a,b)=>a.utc.localeCompare(b.utc));
  const wantM=RS.mkt;
  if(RS.view==='rank'){
    const all=[];items.forEach(m=>m.mkts.forEach(r=>{if(r.ev!=null&&(wantM==='全部'||r.m===wantM)&&recOk(m,r))all.push({m,r});}));
    all.sort((a,b)=>b.r.ev-a.r.ev);
    const pos=all.filter(x=>x.r.ev>=0.03&&x.r.ag>=Math.ceil(x.r.n/2));
    let h=`<p class="hint">按「融合模型期望值」由高到低排序。標記為「模型認為值博」的條件：期望值 3% 或以上，而且至少一半模型同意。共 ${pos.length} 項符合；沒有符合不代表出錯，通常代表賠率已經貼近真實機率。</p>`;
    h+='<div class="rk">'+all.slice(0,25).map(({m,r})=>recRow(m,r,true)).join('')+'</div>';
    el.innerHTML=h;wireRec(el,items);return;
  }
  if(!items.length){el.innerHTML='<div class="empty">暫時沒有賽程。</div>';return;}
  let day='',h='';
  items.forEach((m,idx)=>{
    const d=hk(m.utc),dd=hkDay(d);
    const groups=['勝負','讓球','大小'].filter(g=>wantM==='全部'||wantM===g).map(g=>{
      const rs=m.mkts.filter(r=>r.m===g&&recOk(m,r));if(!rs.length)return '';
      const head=g==='勝負'?(sp==='nba'?'獨贏':'勝負 (1X2)'):g==='讓球'?(sp==='nba'?'讓分':'讓球'):(sp==='nba'?'總分大小':'大小球');
      return `<div class="mg"><h4>${head}</h4>${rs.map(r=>recRow(m,r,false)).join('')}</div>`;
    }).join('');
    if(!groups.trim())return;
    if(dd!==day){day=dd;h+=`<h3 class="dayh">${dd}</h3>`;}
    const hasOdds=m.mkts.some(r=>r.o);
    let info='';
    if(sp==='nba'){info=`<div class="pinfo">模型預測：${esc(zh(m.home))} ${m.pred.margin>0?'贏':'輸'} ${Math.abs(m.pred.margin).toFixed(1)} 分，總分約 ${m.pred.total.toFixed(1)}。${m.src?'盤口來源 '+esc(m.src)+'。':'<span class="mut">賠率未開出，ESPN 通常在開賽前一天內才有 NBA 盤口。</span>'}</div>`;
      const ij=t=>{const L=(m.inj[t]||[]).filter(x=>['Out','Doubtful','Questionable'].includes(x.st));return L.length?`<div><b>${esc(zh(t==='home'?m.home:m.away))}</b>：`+L.slice(0,6).map(x=>`${esc(x.n)}（${x.st==='Out'?'缺陣':x.st==='Doubtful'?'成疑':'存疑'}）`).join('、')+'</div>':'';};
      const av=m.avail;if(av&&(av.home.d.length||av.away.d.length)){const w=x=>x.w>=1?'缺陣':x.w>=.75?'成疑':x.w>=.4?'存疑':'每日觀察';const side=t=>av[t].d.length?`${esc(zh(t==='home'?m.home:m.away))}：`+av[t].d.map(x=>`${esc(x.n)}（${w(x)}，價值 ${x.v}）`).join('、'):'';
        info+=`<div class="pinfo avl">缺陣調整：模型讓分因傷病變動 <b class="mono ${av.adj>0?'pos':av.adj<0?'neg':''}">${av.adj>0?'+':''}${av.adj.toFixed(1)}</b> 分（以主隊計）。${[side('home'),side('away')].filter(Boolean).join('；')}</div>`;}
      const a=ij('home')+ij('away');if(a)info+=`<details class="inj"><summary>ESPN 傷兵名單</summary>${a}</details>`;
      {const ex=m.pred.ex,mc=m.pred.mc,H=esc(zh(m.home)),A=esc(zh(m.away)),pc=x=>(x*100).toFixed(0)+'%';let b='';
        if(mc)b+=`<div><b>模擬 ${mc.n.toLocaleString()} 次</b>：${H} 贏 ${pc(mc.win)}；平均比分 ${mc.hp} : ${mc.ap}。分差 80% 落喺 ${mc.m[0]>0?'+':''}${mc.m[0]} 至 ${mc.m[2]>0?'+':''}${mc.m[2]}（以 ${H} 計），總分 80% 落喺 ${mc.t[0]} 至 ${mc.t[2]}。${mc.cov!=null?`主隊贏盤 ${pc(mc.cov)}。`:''}${mc.ov!=null?`大分 ${pc(mc.ov)}。`:''}</div>`;
        if(ex){const ld=ex.load,one=(n,x)=>`${n}：${x.b2b?'<b class="amber">背靠背</b>、':''}${x.rest!=null?`休息 ${x.rest>=7?'7 日或以上':x.rest-1+' 日'}`:''}、7 日內 ${x.g7} 場${x.smin?`、正選近 7 日平均 ${x.smin} 分鐘`:''}`;
          b+=`<div><b>體能</b>：${one(H,ld.home)}；${one(A,ld.away)}</div>`;
          b+=`<div><b>最近交手</b>：${ex.h2h.length?ex.h2h.map(x=>`${x.d.slice(5)} ${esc(zh(x.home))} ${x.hp}:${x.ap} ${esc(zh(x.away))}`).join('；'):'近兩季未有'}</div>`;}
        if(b)info+=`<details class="inj"><summary>交手、體能、模擬</summary>${b}<div class="mut small">交手同體能只供參考：回測加入模型冇變準，所以冇計入勝率。</div></details>`;}
    }else{info=`<div class="pinfo">模型預期入球：${esc(zh(m.home))} ${m.xg[0]}　${esc(zh(m.away))} ${m.xg[1]}。${m.src?'賠率來源 '+esc(m.src)+'。':'<span class="mut">暫無賠率。</span>'}</div>`;}
    const det=booksBlock(m)+`<details class="mdl"><summary>各模型勝率</summary>${modelTable(m)}</details>`;
    h+=`<article class="rc"><header><span class="rt-time">${hkTime(d)}</span><span class="lgchip">${sp==='nba'?'NBA':m.lg}</span>${sp==='football'?qChip(m):''}<b>${esc(zh(m.home))} <em>vs</em> ${esc(zh(m.away))}</b></header>${sp==='football'?qLine(m):''}${info}${aiBlock(m)}<div class="mgs">${groups}</div>${det}</article>`;
  });
  el.innerHTML=h||'<div class="empty">沒有符合篩選的選項。</div>';wireRec(el,items);wireBooks(el,items);
}

/* ---------- Stage 4: AI view + parlays ---------- */
function aiP(m,l){const a=m.ai;if(!a)return null;
  if(l.m==='勝負'){if(m.sport==='nba'&&a.ml)return l.s==='主勝'?a.ml[0]:a.ml[1];if(a.p3)return l.s==='主勝'?a.p3[0]:l.s==='客勝'?a.p3[2]:a.p3[1];}
  if(l.m==='大小'&&a.ou)return l.s==='大'?a.ou.over:1-a.ou.over;return null;}
function aiRow(m,l){const rs=m.mkts.filter(r=>r.m===l.m&&r.s===l.s&&(l.m!=='大小'||!m.ai.ou||r.line===m.ai.ou.line));return rs[0];}
function aiChg(m){const a=m.ai;if(!a||!a.prev)return null;const f=L=>(L||[]).map(l=>l.m+' '+l.s).sort().join('、');const A=f(a.prev.lean),B=f(a.lean);return A===B?{same:1,a:A,t:a.prev.asof}:{a:A||'冇明確傾向',b:B||'冇明確傾向',t:a.prev.asof};}
function aiWhen(m,asof,stage){if(!asof)return '';const t=new Date(String(asof).slice(0,16).replace(' ','T')+':00+08:00');if(isNaN(t))return esc(asof);
  const h=(hk(m.utc)-t)/3600e3,lb=stage==='bed'?'瞓前分析':stage==='late'?'臨場分析':stage==='fill'?'補做':'首次分析';
  const p=n=>String(n).padStart(2,'0'),d=new Date(t.getTime()+8*3600e3);
  return `<span class="aiwhen"><b>${lb}</b>　${p(d.getUTCMonth()+1)}-${p(d.getUTCDate())} ${p(d.getUTCHours())}:${p(d.getUTCMinutes())}　${h>0?'開波前 '+(h<1?Math.round(h*60)+' 分鐘':h.toFixed(1)+' 小時'):'開波後'}</span>`;}
function aiBlock(m){const a=m.ai;if(!a)return '';
  const chips=a.lean.length?a.lean.map(l=>{const r=aiRow(m,l),p=aiP(m,l);const ev=r&&r.o&&p!=null?p*r.o-1:null;
    return `<span class="aichip"><b>${esc(l.m)}：${esc(recLabel(m,r||{m:l.m,s:l.s,line:a.ou&&a.ou.line}))}</b>　信心 ${esc(l.conf)}${p!=null?'　AI 參考勝率 '+fmtP(p):''}${ev!=null?'　'+(r&&r.o?(l.o&&Math.abs(l.o-r.o)>=0.005?'賠率 '+l.o.toFixed(2)+' → <b>'+r.o.toFixed(2)+'</b>':'賠率 '+r.o.toFixed(2)):'')+'　以最新賠率計期望值 <span class="'+(ev>0?'pos':'neg')+'">'+(ev>0?'+':'')+(ev*100).toFixed(1)+'%</span>':''}</span>`;}).join(''):'<span class="aichip">這場沒有明確傾向</span>';
  return `<div class="aiv"><div class="aih"><b>AI 分析</b></div><p class="small">${aiWhen(m,a.asof||DATA.markets.ai_asof,a.stage)}</p><p class="small mut">${a.by?esc(a.by):''}${a.lu?'，已按首發陣容':''}</p><p>${esc(a.summary)}</p><div class="aic">${chips}</div>${(()=>{const c=aiChg(m);const lb=m.ai.stage==='bed'?'瞓前':'臨場';return !c?'':c.same?`<p class="small mut">${lb}再分析：同 ${esc(c.t)} 嗰次意見一樣。</p>`:`<p class="small"><b class="amber">${lb}改口</b>　${esc(c.t)} 嗰次傾向「${esc(c.a)}」，${lb}改為「${esc(c.b)}」。</p>`;})()}${a.dog?`<p class="small aidog"><b>冷門判斷</b>（${esc(a.dog.s)}）：<span class="${a.dog.view==='值博'?'pos':a.dog.view==='不值博'?'neg':'mut'}">${esc(a.dog.view)}</span>　${esc(a.dog.why)}</p>`:''}<p class="small mut">風險：${esc(a.risk)}</p><p class="small mut">資料來源：${a.src.map(s=>`<a href="${esc(s.u)}" target="_blank" rel="noopener">${esc(s.t)}</a>`).join('、')}</p></div>`+arenaHTML(m);}
function allRecItems(){const now=Date.now(),out=[];['football','nba'].forEach(sp=>(DATA.markets[sp]||[]).forEach(m=>{if(hk(m.utc).getTime()>now-3*3600e3){m.sport=sp;out.push(m);}}));return out;}
function parlayCard(title,note,legs,tag){
  const O=legs.reduce((a,l)=>a*l.r.o,1),P=legs.reduce((a,l)=>a*l.r.ps,1),EV=P*O-1;
  const id='pc'+Math.random().toString(36).slice(2,8);
  return `<div class="pcard" id="${id}"><div class="pch"><b>${esc(title)}</b>${tag?`<span class="tg a">${esc(tag)}</span>`:''}</div><p class="small mut">${esc(note)}</p>`+
   legs.map(l=>`<div class="leg"><span class="lm">${hkDay(hk(l.m.utc))} ${esc(zh(l.m.home))} vs ${esc(zh(l.m.away))}</span><span>${esc(recLabel(l.m,l.r))}</span><span class="mono">@${l.r.o.toFixed(2)}</span><span class="mono amber">${fmtP(l.r.ps)}</span></div>`).join('')+
   `<div class="psum"><span>合併賠率 <b class="mono">${O.toFixed(2)}</b></span><span>模型合併勝率 <b class="mono amber">${fmtP(P)}</b></span><span>期望值 <b class="mono ${EV>0?'pos':'neg'}">${EV>0?'+':''}${(EV*100).toFixed(1)}%</b></span><button type="button" class="addpar">全部加入串關</button></div></div>`;}
function renderParlays(){const _e=$('#rec-parl');if(_e)_e.innerHTML='';return;/* 串關已停用 */
  const el=$('#rec-parl');if(!el||!DATA.markets)return;
  const items=allRecItems().filter(m=>hk(m.utc).getTime()<Date.now()+72*3600e3),byKey={};items.forEach(m=>byKey[m.home+'|'+m.away]=m);
  const cards=[];
  (DATA.markets.ai_parlays||[]).forEach(p=>{
    const legs=p.legs.map(([h,a,mk,s])=>{const m=byKey[h+'|'+a];if(!m)return null;const r=m.mkts.find(x=>x.m===mk&&x.s===s);return r&&r.o?{m,r}:null;});
    if(legs.every(Boolean))cards.push({html:parlayCard(p.name,p.note,legs,'AI 精選'),legs});});
  // AI 同模型一致
  const ag=[];items.forEach(m=>{if(!m.ai)return;const v=fxVerdict(m,m.sport);if(aiAgree(m,v))ag.push({m,r:v.x.main});});
  ag.sort((a,b)=>b.r.ps-a.r.ps);
  if(ag.length>=2)cards.unshift({html:parlayCard(`AI＋模型一致 ${Math.min(ag.length,3)} 串`,'AI 同模型都建議嘅場次，每場一項。',ag.slice(0,3),'AI＋模型'),legs:ag.slice(0,3)});
  // model pool: best-probability option per match
  const pool=[];items.forEach(m=>{const rs=m.mkts.filter(r=>r.o&&r.o>=1.25&&PRIMS.has(r.pb));if(!rs.length)return;const r=rs.reduce((a,b)=>b.ps>a.ps?b:a);pool.push({m,r});});
  pool.sort((a,b)=>b.r.ps-a.r.ps);
  const tiers=[['穩健 2 串','模型勝率最高的兩項，每場只取一項。',pool.slice(0,2)],['平衡 3 串','勝率最高的三項。',pool.slice(0,3)],['高賠 3 串','只在賠率 1.8 或以上的選項中，選勝率最高的三場。',(()=>{const q=[];items.forEach(m=>{const rs=m.mkts.filter(r=>r.o&&r.o>=1.8&&PRIMS.has(r.pb));if(rs.length)q.push({m,r:rs.reduce((a,b)=>b.ps>a.ps?b:a)});});return q.sort((a,b)=>b.r.ps-a.r.ps).slice(0,3);})()]];
  tiers.forEach(([t,n,l])=>{if(l.length>=(t.startsWith('穩')?2:3))cards.push({html:parlayCard(t,n,l,'模型組合'),legs:l});});
  el.innerHTML=`<div class="chart-box"><h3>串關建議</h3><p class="hint">「AI＋模型」＝AI 同模型都睇好；「模型組合」＝只按模型勝率湊。串關會將每關嘅抽水乘埋，期望值通常比單關差，兩種都未證明長期贏到錢，只用細注玩。</p>${DATA.markets.ai_enabled===false?'<p class="hint small">自動 AI 分析未啟用：在 GitHub 儲存庫加入 API key 後，每日會自動分析未來 36 小時內已開賠率的場次。目前顯示的是之前人手整理的分析。</p>':''}${cards.length?cards.map(c=>c.html).join(''):'<div class="empty small">目前沒有足夠已開賠率的場次組成串關。</div>'}</div>`;
  el.querySelectorAll('.pcard').forEach((pc,i)=>{pc.querySelector('.addpar').addEventListener('click',e=>{cards[i].legs.forEach(({m,r})=>BASKET.push({date:hkDate(hk(m.utc)),sport:m.sport==='nba'?'NBA':'足球',match:m.home+' vs '+m.away,pick:r.m+' '+recLabel(m,r).replace(zh(m.home),m.home).replace(zh(m.away),m.away),odds:r.o,status:'待定'}));e.target.textContent='已加入，請到「我的記錄」確認';updFab();});});
}
function modelTable(m){
  const ks=[...new Set(m.mkts.flatMap(r=>Object.keys(r.p)))];
  return `<div class="table-wrap"><table class="mini"><thead><tr><th>選項</th>${ks.map(k=>`<th>${MN[k]||k}</th>`).join('')}</tr></thead><tbody>`+m.mkts.map(r=>`<tr><td>${esc(r.m)} ${esc(recLabel(m,r))}</td>${ks.map(k=>`<td class="mono">${r.p[k]!=null?fmtP(r.p[k]):'—'}</td>`).join('')}</tr>`).join('')+'</tbody></table></div>';
}
/* ---------- 賠率比較 + 馬會賠率輸入 ---------- */
function bkPrice(row,r,nba){
  if(r.m==='勝負'&&row.ml){let i={'主勝':0,'和':1,'客勝':2}[r.s];if(nba)i=i===0?0:i===2?1:null;return i==null?null:row.ml[i];}
  if(r.m==='大小'&&row.tot&&r.line!=null&&Math.abs(row.tot[0]-r.line)<1e-9)return row.tot[r.s==='大'?1:2];
  if(r.m==='讓球'&&row.sp&&r.line!=null){const hl=r.s==='主'?r.line:-r.line;if(Math.abs(row.sp[0]-hl)<1e-9)return row.sp[r.s==='主'?1:2];}
  return null;}
function booksBlock(m){
  const B=m.books||[],nba=m.sport==='nba';if(!B.length)return '';
  const groups=['勝負','讓球','大小'].map(g=>{const rs=m.mkts.filter(r=>r.m===g);if(!rs.length)return '';
    const rows=B.map(b=>{const ps=rs.map(r=>bkPrice(b,r,nba));if(ps.every(x=>x==null))return '';
      const ov=ps.filter(Boolean).reduce((a,x)=>a+1/x,0);const full=ps.every(x=>x!=null);
      return `<tr${b.b==='最高價'||b.b==='平均價'?' class="agg"':''}><td>${esc(b.b)}</td>${ps.map((x,i)=>{const best=rs[i].ob&&x&&Math.abs(x-rs[i].ob)<1e-6&&b.b===rs[i].bb;return `<td class="mono${best?' bestp':''}">${x?x.toFixed(2):'—'}</td>`;}).join('')}<td class="mono mut">${full?((ov-1)*100).toFixed(1)+'%':''}</td></tr>`;}).join('');
    const fair=`<tr class="fair"><td>模型公平賠率</td>${rs.map(r=>`<td class="mono">${r.ps>0?(1+(1-r.ps-(r.pp||0))/r.ps).toFixed(2):'—'}</td>`).join('')}<td></td></tr>`;
    const hk=`<tr class="hkrow"><td>馬會（自行輸入）</td>${rs.map((r,i)=>`<td><input type="number" step="0.01" min="1.01" inputmode="decimal" class="hkin" data-g="${g}" data-i="${i}" placeholder="—"><div class="hkev mono small"></div></td>`).join('')}<td></td></tr>`;
    const head=rs.map(r=>esc(recLabel(m,r).replace(zh(m.home),'主').replace(zh(m.away),'客'))).join('</th><th>');
    return `<div class="bkg"><h5>${g==='勝負'?(nba?'獨贏':'主客和'):g==='讓球'?(nba?'讓分':'讓球'):(nba?'總分大小':'大小球')}</h5><div class="tw"><table class="bk"><thead><tr><th>莊家</th><th>${head}</th><th>抽水</th></tr></thead><tbody>${rows}${fair}${hk}</tbody></table></div></div>`;}).join('');
  const n=B.filter(b=>b.b!=='最高價'&&b.b!=='平均價').length;
  return `<details class="books" data-k="${esc((nba?'N':'F')+m.utc+m.home+m.away)}"><summary>賠率比較（${n} 間莊家）＋ 馬會賠率計算</summary>${groups}<p class="small mut">綠色為最高賠率。「抽水」= 各選項隱含機率總和減 100%。輸入馬會賠率後，以融合模型勝率即時計算期望值。讓球及大小只會比較同一盤口線。</p></details>`;}
function wireBooks(el,items){
  el.querySelectorAll('details.books').forEach(d=>{const m=items.find(x=>(x.sport==='nba'?'N':'F')+x.utc+x.home+x.away===d.dataset.k);if(!m)return;
    d.querySelectorAll('.hkin').forEach(inp=>inp.addEventListener('input',()=>{const rs=m.mkts.filter(r=>r.m===inp.dataset.g),r=rs[+inp.dataset.i],o=+inp.value,out=inp.nextElementSibling;
      if(!(o>1)){out.textContent='';return;}const ev=r.ps*(o-1)-(1-r.ps-(r.pp||0));out.className='hkev mono small '+(ev>0?'pos':'neg');out.textContent='期望值 '+(ev>0?'+':'')+(ev*100).toFixed(1)+'%';}));});}
function renderShop(){const el=$('#ab-shop');const S_=DATA&&DATA.markets&&DATA.markets.backtest&&DATA.markets.backtest.shop;if(!el||!S_)return;
  const cols=['Bet365','平均價','最高價','Betfair 交易所','Pinnacle','馬會（估算）'];
  const f=v=>v==null?'—':`<span class="${v>0?'pos':'neg'}">${v>0?'+':''}${(v*100).toFixed(1)}%</span>`;
  el.innerHTML=`<table><thead><tr><th>盤口</th><th>選注條件</th>${cols.map(c=>`<th>${c}</th>`).join('')}</tr></thead><tbody>${S_.map(r=>`<tr><td>${esc(r.mkt)}</td><td>${esc(r.rule)}</td>${cols.map(c=>`<td class="mono" title="${r[c+'_n']||0} 注">${f(r[c])}<br><small class="mut">${r[c+'_n']||0} 注</small></td>`).join('')}</tr>`).join('')}</tbody></table>`;}
function isDog(r){return r.m==='勝負'&&r.o>=2.5&&r.ev!=null&&r.ev>0&&PRIMS.has(r.pb);}
function recRow(m,r,showMatch){
  const val=r.ev!=null&&r.ev>=0.03&&r.ag>=Math.ceil(r.n/2);
  const evc=r.ev==null?'':r.ev>0?'pos':'neg';
  const key=(m.sport==='nba'?'N':'F')+m.utc+m.home+m.away+r.m+r.s;
  return `<div class="rr${r.top?' top':''}${val?' val':''}" data-k="${esc(key)}">
    ${showMatch?`<div class="rmatch">${hkDay(hk(m.utc))} ${hkTime(hk(m.utc))}　${esc(zh(m.home))} vs ${esc(zh(m.away))}　<span class="mut">${esc(r.m)}</span></div>`:''}
    <div class="rl"><b>${esc(recLabel(m,r))}</b>${r.top?'<span class="tg a">勝率最高</span>':''}${val?'<span class="tg v">模型認為值博</span>':''}${isDog(r)?'<span class="tg d" title="賠率 2.5 或以上，融合模型認為勝率被低估（期望值為正）。冷門命中率低、波動大">冷門值博</span>':''}</div>
    <div class="rn"><span class="k">賠率</span><span class="mono">${r.o?r.o.toFixed(2):'—'}</span></div>
    <div class="rn"><span class="k">莊家隱含</span><span class="mono">${r.pm!=null?fmtP(r.pm):'—'}</span></div>
    <div class="rn"><span class="k">${MN[r.pb]||r.pb}勝率</span><span class="mono amber">${fmtP(r.ps)}</span></div>
    <div class="rn"><span class="k">期望值</span><span class="mono ${evc}">${r.ev!=null?(r.ev>0?'+':'')+(r.ev*100).toFixed(1)+'%':'—'}</span></div>
    ${r.ob?`<div class="rn"><span class="k" title="所有已收集莊家之中最高的賠率（交易所已扣 5% 佣金）">最佳價</span><span class="mono">${r.ob.toFixed(2)} <small class="mut">${esc(r.bb)}</small> <span class="${r.evb>0?'pos':'neg'}">${(r.evb>0?'+':'')+(r.evb*100).toFixed(1)}%</span></span></div>`:''}
    <div class="rn"><span class="k" title="單一模型各自算出的勝率，扣除賠率後期望值為正的數目。回測中這些單一模型長期虧損，所以只作參考">單模型看好</span><span class="mono">${r.ag!=null?r.ag+'/'+r.n:'—'}</span></div>
    <div class="ra">${r.o?'<button type="button" class="addrec">加入串關</button><button type="button" class="logrec">記錄此注</button>':''}</div>
  </div>`;
}
function wireRec(el,items){
  const find=k=>{for(const m of items)for(const r of m.mkts){const key=(m.sport==='nba'?'N':'F')+m.utc+m.home+m.away+r.m+r.s;if(key===k)return {m,r};}};
  el.querySelectorAll('.rr').forEach(row=>{
    const a=row.querySelector('.addrec'),b=row.querySelector('.logrec');if(!a)return;
    const get=()=>{const {m,r}=find(row.dataset.k);return {m,r,match:m.home+' vs '+m.away,pick:r.m+' '+recLabel(m,r).replace(zh(m.home),m.home).replace(zh(m.away),m.away)};};
    a.addEventListener('click',()=>{const g=get();BASKET.push({date:hkDate(hk(g.m.utc)),sport:g.m.sport==='nba'?'NBA':'足球',match:g.match,pick:g.pick,odds:g.r.o,status:'待定',p:g.r.ps});a.textContent='已加入（'+BASKET.length+'）';updFab();setTimeout(()=>a.textContent='加入串關',1400);});
    b.addEventListener('click',()=>{const g=get();$('#b-date').value=hkDate(hk(g.m.utc));$('#b-sport').value=g.m.sport==='nba'?'NBA':'足球';$('#b-match').value=g.match;$('#b-pick').value=g.pick;$('#b-odds').value=g.r.o;$('#b-stake').value='';$('#b-prob').value=g.r.ps!=null?(g.r.ps*100).toFixed(1):'';setTab('log');openBF();});
  });
}

/* ---------- Stage 5: tracking review, leaderboards, strategy lab ---------- */
const DBASE='https://raw.githubusercontent.com/kongchunhoi0802-jpg/sports-model-workbench/main/data/';
let BTR=null,BTRp=null;
function loadBTR(){
  if(BTR)return Promise.resolve(BTR);
  if(!BTRp)BTRp=(async()=>{let j;try{const r=await fetch(DBASE+'bt_rows.json?t='+Math.floor(Date.now()/600000),{cache:'no-store'});if(!r.ok)throw 0;j=await r.json();}catch(e){const r=await fetch('bt_rows.json');j=await r.json();}BTR=j;return j;})();
  return BTRp;
}
const MK3=['勝負','讓球','大小'];
const SIDE={0:{0:'主勝',1:'和',2:'客勝'},1:{0:'主',1:'客'},2:{0:'大',1:'小'}};
function btLabel(sp,m,s,ln,home,away){
  if(m===0)return s===0?zh(home)+' 勝':s===2?zh(away)+' 勝':'和局';
  if(m===1)return (s===0?zh(home):zh(away))+' '+fmtL(ln/4);
  return (s===0?'大 ':'小 ')+(ln/4);
}
const resOf=p=>p==null?'pend':p>1e-9?'win':p<-1e-9?'loss':'push';
const resTag=r=>r==='win'?'<span class="stat ok">✓ 命中</span>':r==='loss'?'<span class="stat bad">✗ 未中</span>':r==='push'?'<span class="stat">走盤</span>':'<span class="stat">待定</span>';
const resMini=p=>{const r=resOf(p);return r==='win'?'<b class="pos">✓</b>':r==='loss'?'<b class="neg">✗</b>':r==='push'?'<b class="mut">走</b>':'<b class="mut">…</b>';};
function agg(list){ // list of {pnl,o,p}; half win/loss counted as 0.5
  let w=0,l=0,pu=0,pn=0,pr=0,os=0,ps=0,pc=0;
  list.forEach(x=>{if(x.pnl==null){pn++;return;}pr+=x.pnl;os+=x.o;if(x.p!=null){ps+=x.p;pc++;}
    const full=Math.max(x.o-1,1e-9);
    if(x.pnl>1e-9){const f=Math.min(1,x.pnl/full);w+=f>0.75?1:.5;pu+=f>0.75?0:.5;}
    else if(x.pnl<-1e-9){const f=-x.pnl;l+=f>0.75?1:.5;pu+=f>0.75?0:.5;}
    else pu++;});
  const n=list.length-pn;return {n,w,l,pu,pn,hit:(w+l)?w/(w+l):null,roi:n?pr/n:null,pr,ao:n?os/n:null,ap:pc?ps/pc:null};
}
const BANDS={lt50:[0,.5],ge50:[.5,2],b5060:[.5,.6],b6070:[.6,.7],ge70:[.7,2],ge80:[.8,2]};
const inB=(p,b)=>b==='all'||(b==='none'?p==null:(p!=null&&p>=BANDS[b][0]&&p<BANDS[b][1]));
const dDiff=d=>Math.round((Date.parse(hkDate(new Date()))-Date.parse(d))/864e5);
const inD=(d,f)=>{if(f==='all')return true;const x=dDiff(d);return f==='today'?x===0:f==='yday'?x===1:f==='d7'?x<=6:x<=29;};
const PRIMS=new Set(['Blend','Blend-Plus','Auto']);
const pctS=x=>x==null?'—':(x*100).toFixed(1)+'%';
const sgn=(x,d=1)=>x==null?'—':(x>0?'+':'')+(x*100).toFixed(d)+'%';
const unit=x=>x==null?'—':(x>0?'+':'')+x.toFixed(2);
/* --- review: multi-market (this season, backtest) --- */
const RV={view:'pk',lg:'全部',mkt:'全部',res:'all',band:'all',date:'all',src:'all'};let RVN2=40;
async function renderReviewMk(){
  const sp=S.sport;$('#rv-list').innerHTML='<div class="empty small">載入中…</div>';
  const B=await loadBTR(),X=B[sp];if(!X){$('#rv-list').innerHTML='<div class="empty">沒有數據。</div>';return;}
  const byM={};
  for(let i=0;i<X.m.length;i++){if(X.mi[i]<0||!X.t[i])continue;(byM[X.mi[i]]=byM[X.mi[i]]||[]).push(i);}
  const wantM=RV.mkt==='全部'?null:MK3.indexOf(RV.mkt);
  let ms=Object.keys(byM).map(Number).map(j=>{const mt=X.matches[j];return {j,mt,rows:byM[j]};});
  if(sp==='football'&&RV.lg!=='全部')ms=ms.filter(x=>x.mt[1]===RV.lg);
  ms=ms.filter(x=>{x.all=x.rows.filter(i=>(wantM==null||X.m[i]===wantM)&&inB(X.ps[i]/1000,RV.band));let rs=x.all;if(RV.res!=='all')rs=rs.filter(i=>(RV.res==='hit')===(X.pnl[i]>0));x.sel=rs;return x.all.length;});
  const msAll=ms;ms=ms.filter(x=>x.sel.length);
  ms.sort((a,b)=>b.mt[0].localeCompare(a.mt[0]));
  // summary per market
  const cards=[0,1,2].map(m=>{const L=[];msAll.forEach(x=>x.all.forEach(i=>{if(X.m[i]===m)L.push({pnl:X.pnl[i]/1000,o:X.o[i]/100,p:X.ps[i]/1000});}));const a=agg(L);
    return L.length?`<div class="card"><div class="k">${MK3[m]}首選命中率</div><div class="v">${pctS(a.hit)}</div><div class="s">${a.n} 注 ・ 回報率 <span class="${a.roi>0?'pos':'neg'}">${sgn(a.roi)}</span></div></div>`:'';}).join('');
  $('#rv-cards').innerHTML=cards||'';
  const mono=n=>{let h=0;for(const c of n)h=(h*31+c.charCodeAt(0))%360;return `<span class="crest" style="background:hsl(${h} 45% 32%)">${esc(n.replace(/[^A-Za-z]/g,'').slice(0,2)||n.slice(0,1))}</span>`};
  const team=(n,side)=>`<span class="tm">${mono(n)}<span class="tn"><b>${esc(zh(n))} <em>(${side})</em></b><small>${esc(n)}</small></span></span>`;
  $('#rv-list').innerHTML=ms.slice(0,RVN2).map(x=>{const [d,lg,h,a,hs,as_]=x.mt;
    return `<div class="rcard"><div class="r1"><span class="badge">${sp==='football'?'足球 · '+esc(lg):'NBA'}</span><span class="rdate">${d}</span><div class="rt">${team(h,'主')}<span class="rvs">vs</span>${team(a,'客')}</div><span class="fin">最終比分 ${hs} : ${as_}</span></div>
    <div class="mkrow">${x.sel.map(i=>`<span class="mkc ${X.pnl[i]>0?'w':X.pnl[i]<0?'l':''}"><span class="mut">${MK3[X.m[i]]}</span> <b>${esc(btLabel(sp,X.m[i],X.s[i],X.ln[i],h,a))}</b> ${pctS(X.ps[i]/1000)} @${(X.o[i]/100).toFixed(2)} ${resMini(X.pnl[i]/1000)}</span>`).join('')}</div></div>`;}).join('')
    +(ms.length>RVN2?'<button class="more" id="rv-more2">顯示更多</button>':'')+(ms.length?'':'<div class="empty">沒有符合篩選的場次。</div>');
  const mb=$('#rv-more2');if(mb)mb.addEventListener('click',()=>{RVN2+=40;renderReviewMk();});
}
/* --- review: live tracking --- */
function trackList(spF){
  const T=DATA.track;if(!T)return [];
  const L=T.picks.map(p=>({k:p[0],src:p[1],m:p[2],s:p[3],line:p[4],o:p[5],p:p[6],pnl:p[7],conf:p[8],clv:p[9],qev:p[10],mt:T.matches[p[0]]})).filter(x=>x.mt&&(spF==='all'||x.mt.sp===spF));
  const mp={};L.forEach(x=>{if(x.src==='模型首選'&&x.p!=null)mp[x.k+'|'+x.m+'|'+x.s]=x.p;});
  L.forEach(x=>{if(x.src==='AI 傾向'&&x.p==null){const v=mp[x.k+'|'+x.m+'|'+x.s];if(v!=null)x.p=v;else if(x.m!=='勝負')x.p=0.49;}});  // 兩邊盤口：AI 揀咗模型唔睇好嗰邊 → 模型勝率 <50%
  return L;
}
function trLabel(x){return recLabel({sport:x.mt.sp,home:x.mt.home,away:x.mt.away},{m:x.m,s:x.s,line:x.line});}
function renderReviewHl(){
  ['#rv-model-wrap','#rv-mkt-wrap','#rv-lg-wrap','#rv-chart-box'].forEach(s=>{const e=$(s);if(e)e.style.display='none';});
  document.querySelectorAll('#tab-review .toolbar label').forEach(l=>{if(l.querySelector('#rv-res,#rv-band'))l.style.display='none';});$('#sport-seg2').style.display='none';
  $('#rv-hint').textContent='每次更新自動計。固定睇五個數：數據有冇問題、概率準唔準、講 60% 係咪真係贏 60%、攞唔攞到好過收市嘅價、精選實盤賺定蝕。';
  const H=(DATA.track||{}).health_wk;$('#rv-cards').innerHTML='';$('#rv-daily').innerHTML='';
  if(!H){$('#rv-list').innerHTML='<div class="empty">下次自動更新後會出現。</div>';return;}
  const W=H.d7,A=H.all,hm=DATA.markets.health||{},age=DATA.generated_at?Math.round((Date.now()-hk(DATA.generated_at))/60000):null;
  const iss=[];if(hm.n24!=null&&hm.o24!=null&&hm.n24>hm.o24)iss.push(`${hm.n24-hm.o24} 場 24 小時內開波但未有賠率`);if((hm.miss||[]).length)iss.push(`${hm.miss.length} 場就開波但未有 AI 分析`);if(hm.ai_streak)iss.push(`主分析連續 ${hm.ai_streak} 次失敗`);if(hm.ar_streak)iss.push(`擂台連續 ${hm.ar_streak} 次失敗`);if(age!=null&&age>45)iss.push(`數據 ${age} 分鐘冇更新`);
  const box=(n,t,body,ok)=>`<div class="chart-box"><h3>${n}. ${t}　<span class="${ok==null?'mut':ok?'pos':'neg'}">${ok==null?'樣本未夠':ok?'正常':'要留意'}</span></h3>${body}</div>`;
  const tb=(h,rows)=>`<div class="table-wrap"><table class="mini"><thead><tr>${h.map(x=>`<th>${x}</th>`).join('')}</tr></thead><tbody>${rows.join('')}</tbody></table></div>`;
  const f4=x=>x==null?'—':x.toFixed(3);
  let s=box(1,'數據異常',iss.length?`<p class="small">${iss.map(esc).join('；')}</p>`:'<p class="small">冇異常：24 小時內嘅場次都有賠率，AI 分析正常，數據準時更新。</p>',!iss.length);
  const pr=sp=>{const nm=sp==='football'?'足球勝負':'NBA 勝負';return [W,A].map((X,i)=>{const z=X[sp];return z?`<tr><td>${nm}（${i?'全部':'近 7 日'}）</td><td class="mono">${z.n}</td><td class="mono ${z.br<z.brm?'pos':'neg'}">${f4(z.br)}</td><td class="mono">${f4(z.brm)}</td><td class="mono ${z.ll<z.llm?'pos':'neg'}">${f4(z.ll)}</td><td class="mono">${f4(z.llm)}</td></tr>`:'';}).join('');};
  const nA=((A.football||{}).n||0)+((A.nba||{}).n||0);
  s+=box(2,'概率準唔準（越低越好）',tb(['盤口','場數','模型 Brier','莊家 Brier','模型對數損失','莊家對數損失'],[pr('football'),pr('nba')])+'<p class="small mut">綠色代表模型準過莊家收市賠率。少過 200 場主要係運氣。</p>',nA<200?null:((A.football||{}).ll<(A.football||{}).llm));
  const cr=(X,lab)=>(X.cal||[]).map(b=>{const d=b.actual-b.stated;return `<tr><td>${lab} ${b.bin}</td><td class="mono">${b.n}</td><td class="mono">${pctS(b.stated)}</td><td class="mono">${pctS(b.actual)}</td><td class="mono ${Math.abs(d)<.05?'pos':'neg'}">${d>0?'+':''}${(d*100).toFixed(1)}</td></tr>`;}).join('');
  const CB=((DATA.markets||{}).calib||{}).rep||{};
  const bt=Object.entries(CB).map(([k,r])=>{const [sp,m]=k.split('|');return `<tr><td>${sp==='nba'?'NBA':'足球'}${m}</td><td class="mono">${r.n_test}</td><td class="mono">${f4(r.ll_raw)}</td><td class="mono">${f4(r.ll_cal)}</td><td class="${r.on?'pos':'mut'}">${r.on?'已套用':'唔使改'}</td></tr>`;}).join('');
  const calN=(A.cal||[]).reduce((t,b)=>t+b.n,0);
  s+=box(3,'校準：講 60% 係咪真係贏 60%',tb(['實盤勝率區間','注數','模型講','實際','差（百分點）'],[cr(A,'')])+`<p class="small mut">實盤只計勝負同大小、模型勝率 50% 以上嘅選項（走盤唔計）。要每格 100 注以上先有意思。</p><h3 style="margin-top:10px">回測校準（最近一季做測試）</h3>`+tb(['盤口','測試場數','原本對數損失','校準後','結果'],[bt])+'<p class="small mut">用過往季度學校準，再用最近一季測試；只有測試時真係準咗先會套用。足球本身已經校得準，所以唔使改；NBA 勝負有輕微改善，已套用。</p>',calN<400?null:(A.cal||[]).every(b=>Math.abs(b.actual-b.stated)<.05));
  const cv=X=>X.clv&&X.clv.n?`<tr><td>${X===W?'近 7 日':'全部'}</td><td class="mono">${X.clv.n}</td><td class="mono ${X.clv.avg>0?'pos':'neg'}">${sgn(X.clv.avg)}</td><td class="mono">${pctS(X.clv.beat)}</td></tr>`:'';
  s+=box(4,'平均收市賠率比較（CLV）',tb(['期間','注數','平均','跑贏收市比率'],[cv(W),cv(A)])+'<p class="small mut">正數代表落注時攞到好過開波前最後嘅價。長期係正數先算有真本事；長期負數就唔好加注碼。</p>',A.clv&&A.clv.n>=100?A.clv.avg>0:null);
  const pk=X=>X.pk&&X.pk.n?`<tr><td>${X===W?'近 7 日':'全部'}</td><td class="mono">${X.pk.n}</td><td class="mono">${pctS(X.pk.hit)}</td><td class="mono ${X.pk.pnl>0?'pos':'neg'}">${unit(X.pk.pnl)}</td><td class="mono">${sgn(X.pk.roi)}</td><td class="mono neg">−${X.pk.dd.toFixed(2)}</td></tr>`:'';
  s+=box(5,'精選實盤回報同最大回撤',tb(['期間','注數','命中','盈虧（單位）','回報率','最大回撤'],[pk(W),pk(A)])+'<p class="small mut">每注 1 單位，用入榜時賠率。最大回撤 = 由最高位跌落最低位嘅單位數，用嚟估要預留幾多本金頂得住連輸。</p>',A.pk&&A.pk.n>=100?A.pk.roi>0:null);
  const VD=(DATA.track||{}).verdict||{},VN={'football|勝負':'足球勝負','football|大小':'足球大小','football|讓球':'足球讓球','nba|勝負':'NBA 勝負','nba|大小':'NBA 大小','nba|讓球':'NBA 讓分'};
  const VS={wait:['mut','樣本未夠'],good:['pos','有用，繼續'],mixed:['amber','未分勝負'],off:['neg','已停推']};
  const vr=Object.keys(VN).filter(k=>VD[k]).map(k=>{const v=VD[k],t=VS[v.st]||VS.wait;return `<tr><td>${VN[k]}${k==='nba|讓球'?'<br><span class="small mut">（本身唔入精選）</span>':''}</td><td class="n">${v.n} / ${v.need}</td><td class="n">${v.hit!=null?pctS(v.hit):'—'}</td><td class="n">${v.roi!=null?sgn(v.roi):'—'}</td><td class="n">${v.clv!=null?sgn(v.clv):'—'}</td><td class="n">${v.ll!=null?`<span class="${v.ll<v.llm?'pos':'neg'}">${v.ll.toFixed(3)}</span> / ${v.llm.toFixed(3)}`:'—'}</td><td><b class="${t[0]}">${t[1]}</b></td></tr>`;}).join('');
  s=`<div class="chart-box"><h3>每個盤口結論</h3><p class="small mut">只計符合精選條件嘅選項（分析時勝率 50% 以上、期望值正數）。夠 100 注就自動判斷：回報同 CLV 都係負數，呢個盤口會自動停止入精選；兩樣都係正數就係「有用」。對數損失：左邊模型、右邊莊家，越低越準，綠色即係模型準過莊家。</p><div class="table-wrap"><table class="mini"><thead><tr><th>盤口</th><th class="n">注數</th><th class="n">命中</th><th class="n">回報</th><th class="n">CLV</th><th class="n">對數損失</th><th>結論</th></tr></thead><tbody>${vr||'<tr><td colspan="7" class="mut">下次更新後會出現</td></tr>'}</tbody></table></div></div>`+s;
  $('#rv-list').innerHTML=s;
}
let RVP='all',RVK='pick',RVB='0-1.01';  // RVB＝模型勝率範圍（下限-上限，唔包上限）
// 冷門細注每注輸贏，轉成同精選一樣嘅格式，按香港日期分組
function dogDays(){const o={};trackList('all').filter(x=>x.src==='冷門細注').forEach(x=>{const d=hkDate(hk(x.mt.utc));(o[d]=o[d]||[]).push([x.k,x.m,x.s,x.line,x.o,x.p,x.qev,x.pnl,x.conf==='值博'?'yes':x.conf==='不值博'||x.conf==='不確定'?'no':'none']);});Object.values(o).forEach(L=>L.sort((a,b)=>a[0].split('|')[1].localeCompare(b[0].split('|')[1])));return o;}
function renderReviewPk(){
  ['#rv-model-wrap','#rv-mkt-wrap','#rv-lg-wrap','#rv-chart-box'].forEach(s=>{const e=$(s);if(e)e.style.display='none';});
  document.querySelectorAll('#tab-review .toolbar label').forEach(l=>{if(l.querySelector('#rv-res,#rv-band'))l.style.display='none';});$('#sport-seg2').style.display='none';
  const DG=RVK==='dog';
  $('#rv-hint').textContent=DG?'賠率 2.5 或以上、期望值正數嘅冷門，用第一次符合條件嗰陣嘅賠率計，每注 1 單位。':'每晚曾經入過「今日精選」頭 6 名（勝率 50%+、期望值正數）嘅場次，用第一次入榜嗰陣嘅賠率計，每注 1 單位。「AI 同意」即係主分析加擂台多數 AI 認為呢個選項值博。';
  const P0=DG?dogDays():(DATA.track||{}).pkday||{},P={};
  const both=['football|','nba|'].every(t=>Object.values(P0).some(L=>L.some(z=>z[0].startsWith(t))));if(!both)RVP='all';  // 冷門暫時全部係足球，唔使分
  const [b0,b1]=RVB.split('-').map(Number),BD=DG?[['0-0.25','25% 以下'],['0.25-0.35','25–35%'],['0.35-1.01','35% 或以上']]:[['0.5-0.55','50–55%'],['0.55-0.6','55–60%'],['0.6-0.7','60–70%'],['0.7-1.01','70% 或以上'],['0.55-1.01','55% 或以上（合計）'],['0.6-1.01','60% 或以上（合計）']];
  Object.keys(P0).forEach(d=>{const L=P0[d].filter(z=>(RVP==='all'||z[0].startsWith(RVP+'|'))&&(RVB==='0-1.01'||(z[5]>=b0&&z[5]<b1)));if(L.length)P[d]=L;});const ds=Object.keys(P).sort().reverse();
  const seg=`<div class="seg rvp-seg">${[['pick','精選'],['dog','冷門細注']].map(([k,t])=>`<button type="button" data-rvk="${k}" class="${RVK===k?'on':''}">${t}</button>`).join('')}</div>${both?`<div class="seg rvp-seg">${[['all','全部'],['football','足球'],['nba','籃球']].map(([k,t])=>`<button type="button" data-rvp="${k}" class="${RVP===k?'on':''}">${t}</button>`).join('')}</div>`:''}<label class="rvp-seg rvb">模型勝率<select id="rvb">${[['0-1.01','全部'],...BD].map(([k,t])=>`<option value="${k}"${RVB===k?' selected':''}>${t}</option>`).join('')}</select></label>`;
  const bind=()=>{$$('#rv-cards [data-rvp]').forEach(b=>b.addEventListener('click',()=>{RVP=b.dataset.rvp;renderReviewPk();}));
  $$('#rv-cards [data-rvk]').forEach(b=>b.addEventListener('click',()=>{RVK=b.dataset.rvk;RVB='0-1.01';renderReviewPk();}));
  $('#rvb').addEventListener('change',e=>{RVB=e.target.value;renderReviewPk();});};
  if(!ds.length){$('#rv-cards').innerHTML=seg;bind();$('#rv-daily').innerHTML='';$('#rv-list').innerHTML='<div class="empty">呢個範圍未有紀錄。</div>';return;}
  const ag=L=>{const g=L.filter(z=>z[7]!=null),w=g.filter(z=>z[7]>0).length,pr=g.reduce((t,z)=>t+z[7],0);return {n:g.length,w,hit:g.length?w/g.length:null,pr,roi:g.length?pr/g.length:null};};
  const all=ds.flatMap(d=>P[d]),G=DG?{yes:'AI 話值博',no:'AI 話唔值博',none:'未有 AI'}:{yes:'AI 同意',no:'AI 唔同意',none:'未有 AI'};
  const card=(k,a)=>`<div class="card"><div class="k">${k}</div><div class="v">${a.n?a.w+' / '+a.n:'—'}</div><div class="s">命中率 ${a.n?pctS(a.hit):'—'} ・ 回報 ${a.n?`<span class="${a.roi>0?'pos':'neg'}">${sgn(a.roi)}</span>`:'—'}</div></div>`;
  $('#rv-cards').innerHTML=seg+card({all:'全部',football:'足球',nba:'籃球'}[RVP]+(DG?'冷門':'精選'),ag(all))+(both&&RVP==='all'?card('足球',ag(all.filter(z=>z[0].startsWith('football|'))))+card('籃球',ag(all.filter(z=>z[0].startsWith('nba|')))):'')+card(G.yes,ag(all.filter(z=>z[8]==='yes')))+card(G.no,ag(all.filter(z=>z[8]==='no')));bind();
  const hf=a=>a.n?`${a.w}/${a.n}`:'—';
  $('#rv-daily').innerHTML='';
  $('#rv-list').innerHTML=`<p class="hint small">一組未夠 100 注就未可以作準。撳日期可以睇返每一場。</p>`+ds.map(d=>{const L=P[d],a=ag(L),y=ag(L.filter(z=>z[8]==='yes')),n=ag(L.filter(z=>z[8]==='no'));
    const rows=L.map(z=>{const [sp,u,h,w]=z[0].split('|'),rs=((DATA.track.matches||{})[z[0]]||{}).res,pl=z[7],lab=z[1]==='勝負'?(z[2]==='和'?'和':(z[2]==='主勝'?zh(h):zh(w))+' 勝'):z[1]==='大小'?z[2]+' '+z[3]:z[2]+' '+(z[3]>0?'+':'')+z[3];
      return `<div class="ps-row"><div><b>${esc(zh(h))} vs ${esc(zh(w))}</b>${rs?` <b class="mono">${rs[0]}:${rs[1]}</b>`:''}<span>${hkTime(hk(u))}　${sp==='nba'?'NBA':'足球'}　${G[z[8]]}${z[10]?`（${z[9]}/${z[10]}）`:''}</span></div><div class="ps-bet"><b>${esc(lab)} @${(+z[4]).toFixed(2)}</b><span>勝率 ${fmtP(z[5])} ・ ${pl==null?'<span class="mut">待定</span>':pl>0?`<span class="pos">中 ${unit(pl)}</span>`:pl<0?`<span class="neg">輸 ${unit(pl)}</span>`:'走盤'}</span></div></div>`;}).join('');
    return `<details class="chart-box"><summary><b>${hkDay(new Date(d+'T04:00:00Z'))}</b>　${L.length} ${DG?'注':'場'}　命中 ${hf(a)}${a.n?`（${pctS(a.hit)}）　<span class="${a.pr>0?'pos':a.pr<0?'neg':''}">${unit(a.pr)}</span>`:''}<br><small class="mut">${G.yes} ${hf(y)}　${G.no} ${hf(n)}</small></summary>${rows}</details>`;}).join('');
}
function renderReviewTr(){
  const T=DATA.track;
  if(!T){$('#rv-cards').innerHTML='';$('#rv-list').innerHTML='<div class="empty">追蹤數據未載入（需要讀取 GitHub 上的最新數據）。</div>';return;}
  const sp=S.sport;let L=trackList(sp);
  if(sp==='football'&&RV.lg!=='全部')L=L.filter(x=>x.mt.lg===RV.lg);
  if(RV.mkt!=='全部')L=L.filter(x=>x.m===RV.mkt);
  L=L.filter(x=>inB(x.p,RV.band)&&inD(hkDate(hk(x.mt.utc)),RV.date)&&(RV.src==='all'||x.src===RV.src));
  if(RV.res!=='all')L=L.filter(x=>RV.res==='hit'?x.pnl>0:x.pnl<0);
  const by={};L.forEach(x=>{(by[x.k]=by[x.k]||[]).push(x);});
  const keys=Object.keys(by).sort((a,b)=>{const A=T.matches[a],B=T.matches[b];return (B.res?1:0)-(A.res?1:0)||(A.res?B.utc.localeCompare(A.utc):A.utc.localeCompare(B.utc));});
  const settled=Object.values(T.matches).filter(m=>m.res&&m.sp===sp).length,pend=Object.values(T.matches).filter(m=>!m.res&&m.sp===sp).length;
  const srcs=['模型首選','模型值博','冷門細注','AI 冷門值博','AI 傾向','莊家熱門'];
  $('#rv-cards').innerHTML=`<div class="card"><div class="k">追蹤開始</div><div class="v">${esc(T.since)}</div><div class="s">已結算 ${settled} 場 ・ 待定 ${pend} 場</div></div>`+srcs.map(s=>{const a=agg(L.filter(x=>x.src===s));return `<div class="card"><div class="k">${s}</div><div class="v">${pctS(a.hit)}</div><div class="s">${a.n} 注已結算 ・ 回報率 ${a.n?`<span class="${a.roi>0?'pos':'neg'}">${sgn(a.roi)}</span>`:'—'}</div></div>`;}).join('');
  const byD={};L.forEach(x=>{const d=hkDate(hk(x.mt.utc));(byD[d]=byD[d]||[]).push(x);});
  const dA=Object.fromEntries(Object.entries(byD).map(([d,xs])=>[d,agg(xs)]));
  const dRows=Object.keys(byD).sort().reverse().filter(d=>dA[d].n).slice(0,30);
  $('#rv-daily').innerHTML=dRows.length?`<div class="chart-box"><h3>每日戰績（按目前篩選）</h3><div class="table-wrap"><table class="mini"><thead><tr><th>日期</th><th>已結算</th><th>命中</th><th>命中率</th><th>回報率</th><th>盈虧（單位）</th></tr></thead><tbody>${dRows.map(d=>{const a=dA[d];return `<tr><td>${hkDay(new Date(d+'T04:00:00Z'))}</td><td class="mono">${a.n}</td><td class="mono">${a.w}</td><td class="mono">${pctS(a.hit)}</td><td class="mono ${a.roi>0?'pos':'neg'}">${sgn(a.roi)}</td><td class="mono ${a.pr>0?'pos':a.pr<0?'neg':''}">${unit(a.pr)}</td></tr>`;}).join('')}</tbody></table></div><p class="hint small">每注 1 單位。只計已完場的選項；同一場可能有幾個盤口和來源，所以注數多過場數。</p></div>`:'';
  let lastD='';
  $('#rv-list').innerHTML=keys.slice(0,80).map(k=>{const mt=T.matches[k],xs=by[k];const d=hk(mt.utc);const dk=hkDate(d);let dh='';if(dk!==lastD){lastD=dk;const a=dA[dk];dh=`<div class="dayh"><b>${hkDay(d)}</b><span>${a.n?`已結算 ${a.n} 注 ・ 命中率 ${pctS(a.hit)} ・ <span class="${a.pr>0?'pos':'neg'}">${unit(a.pr)} 單位</span>`:'未完場'}${a.pn?` ・ 待定 ${a.pn}`:''}</span></div>`;}
    const rows=[...new Set(xs.map(x=>x.m))].map(m=>`<div class="trm"><span class="mut">${m}</span>`+xs.filter(x=>x.m===m).map(x=>`<span class="trp ${x.pnl>0?'w':x.pnl<0?'l':''}"><small>${x.src}${x.conf?'（'+esc(x.conf)+'）':''}</small> ${esc(trLabel(x))} @${Number(x.o).toFixed(2)}${x.p!=null?' ・ '+pctS(x.p):''} ${resMini(x.pnl)}</span>`).join('')+'</div>').join('');
    return dh+`<div class="rcard"><div class="r1"><span class="badge">${mt.sp==='football'?'足球 · '+esc(mt.lg):'NBA'}</span><span class="rdate">${hkDate(d)} ${hkTime(d)}</span><div class="rt"><b>${esc(zh(mt.home))}</b><span class="rvs">vs</span><b>${esc(zh(mt.away))}</b></div><span class="fin">${mt.res?'最終比分 '+mt.res[0]+' : '+mt.res[1]:'未完場'}</span></div><div class="trw">${rows}</div><div class="small mut">賽前快照：${esc(mt.snap.replace('T',' ').replace('Z',' UTC'))}</div></div>`;}).join('')||'<div class="empty">沒有符合篩選的追蹤記錄。</div>';
}
/* --- leaderboard --- */
const BD={sport:'all',mkt:'全部',band:'all',date:'all',cmp:'same'};
function renderBoard(){
  const T=DATA.track;let L0=trackList(BD.sport);if(BD.mkt!=='全部')L0=L0.filter(x=>x.m===BD.mkt);L0=L0.filter(x=>inD(hkDate(hk(x.mt.utc)),BD.date));
  const Lall=L0.filter(x=>inB(x.p,BD.band));let L=Lall;
  const AIk=new Set(Lall.filter(x=>x.src==='AI 傾向').map(x=>x.k+'|'+x.m));
  if(BD.cmp==='same')L=L0.filter(x=>AIk.has(x.k+'|'+x.m)&&(x.src!=='AI 傾向'||inB(x.p,BD.band)));
  $('#bd-tr-hint').innerHTML=T?`由 ${esc(T.since)} 開始，每次自動更新時保存開賽前最後一次的預測（開賽後不再改動），完場後自動結算。樣本會隨時間增加；少於約 200 注前，排名主要反映運氣。`:'追蹤數據未載入。';
  const srcs=['模型首選','模型值博','冷門細注','AI 冷門值博','AI 傾向','莊家熱門'];
  const rows=srcs.map(s=>({s,a:agg(L.filter(x=>x.src===s))})).sort((x,y)=>(y.a.n?y.a.roi:-9)-(x.a.n?x.a.roi:-9));
  const desc={'模型首選':'每個盤口選融合模型勝率最高的一邊','模型值博':'融合模型期望值 ≥ 3% 且一半或以上單模型同意','AI 傾向':'AI 分析給出的方向','冷門細注':'模型冷門（賠率 2.5 或以上、期望值正數），按第一次符合條件時的賠率計','AI 冷門值博':'AI 判斷「值博」的冷門，按 AI 分析當刻的賠率計','莊家熱門':'每個盤口買賠率最低的一邊（基準）'};
  const cmpNote=BD.cmp==='same'?`<p class="small cmp-note"><b>同場比較：</b>只計 AI 有揀嘅 ${AIk.size} 個場次盤口，其他方法都喺同一批盤口度比，咁先公平。${AIk.size<30?'樣本仲好少，結果主要係運氣。':''}</p>`:`<p class="small cmp-note"><b>全部場次：</b>AI 只揀佢有信心嘅場次，其他方法就每個盤口都計，所以命中率唔可以直接比，要睇回報率，或者轉做「同場比較」。</p>`;
  $('#bd-tr').innerHTML=cmpNote+rows.map((r,i)=>`<div class="lbrow"><div class="lbl"><span class="lbn">${r.a.n?i+1:'—'}</span><div><b>${r.s}</b><div class="small mut">${desc[r.s]}</div><div class="small mut">命中 ${r.a.w} ・ 未中 ${r.a.l} ・ 走盤 ${r.a.pu} ・ 待定 ${r.a.pn} ・ 平均賠率 ${r.a.ao?r.a.ao.toFixed(2):'—'}</div></div></div>
    <div class="lbs"><div><span class="k">已結算</span><b class="mono">${r.a.n}</b></div><div><span class="k">命中率</span><b class="mono">${pctS(r.a.hit)}</b></div><div><span class="k">回報率</span><b class="mono ${r.a.roi>0?'pos':r.a.roi<0?'neg':''}">${sgn(r.a.roi)}</b></div><div><span class="k">盈虧</span><b class="mono ${r.a.pr>0?'pos':r.a.pr<0?'neg':''}">${r.a.n?unit(r.a.pr):'—'}</b></div></div></div>`).join('');
  // AI by confidence
  const ai=L.filter(x=>x.src==='AI 傾向');
  if(ai.length){const cs=[...new Set(ai.map(x=>x.conf||'—'))];$('#bd-tr').innerHTML+='<p class="small mut">AI 按信心分組：'+cs.map(c=>{const a=agg(ai.filter(x=>(x.conf||'—')===c));return `${esc(c)} ${a.n} 注，命中率 ${pctS(a.hit)}，回報率 ${sgn(a.roi)}`;}).join('；')+'</p>';}
  // parlays
  const P=(T&&T.parlays||[]).filter(p=>(BD.sport==='all'||p.legs.every(l=>l.k.startsWith(BD.sport)))&&inD(hkDate(hk((T.matches[p.legs[0].k]||{utc:new Date().toISOString()}).utc)),BD.date)).sort((a,b)=>b.k.localeCompare(a.k));
  const pa=agg(P.map(p=>({pnl:p.pnl==null?null:p.pnl,o:p.legs.reduce((a,l)=>a*l.o,1),p:p.legs.reduce((a,l)=>a*(l.ps||0),1)})));
  $('#bd-pl').innerHTML=P.length?`<p class="small mut">已結算 ${pa.n} 張 ・ 贏 ${pa.w} ・ 回報率 ${sgn(pa.roi)} ・ 待定 ${pa.pn} 張</p>`+P.slice(0,30).map(p=>{const O=p.legs.reduce((a,l)=>a*l.o,1);const st=p.pnl==null?'pend':p.pnl>0?'win':p.pnl<0?'loss':'push';
    return `<div class="pcard"><div class="pch"><b>${esc(p.name)}</b><span class="tg a">${esc(p.src)}</span>${resTag(st)}<span class="mono">合併賠率 ${O.toFixed(2)}</span>${p.pnl!=null?`<span class="mono ${p.pnl>0?'pos':'neg'}">${unit(p.pnl)} 單位</span>`:''}</div>`+p.legs.map((l,i)=>{const mt=T.matches[l.k];if(!mt)return '';const pl=p.legs_pnl?p.legs_pnl[i]:(mt.res?null:null);return `<div class="leg"><span class="lm">${hkDay(hk(mt.utc))} ${esc(zh(mt.home))} vs ${esc(zh(mt.away))}${mt.res?'（'+mt.res[0]+':'+mt.res[1]+'）':''}</span><span>${esc(recLabel({sport:mt.sp,home:mt.home,away:mt.away},l))}</span><span class="mono">@${Number(l.o).toFixed(2)}</span><span>${p.legs_pnl?resMini(pl):'<b class="mut">…</b>'}</span></div>`;}).join('')+'</div>';}).join(''):'<div class="empty small">暫時沒有串關追蹤記錄。</div>';
  // backtest leaderboard
  const BTm=DATA.markets&&DATA.markets.backtest;let bh='';
  const sps=BD.sport==='all'?['football','nba']:[BD.sport];
  sps.forEach(sp=>{Object.entries(BTN[sp]).forEach(([k,label])=>{const mname={ml:'勝負',ou:'大小',ah:'讓球',spread:'讓球',total:'大小'}[k];if(BD.mkt!=='全部'&&BD.mkt!==mname)return;
    const rs=(BTm[sp][k]||[]).slice();const useMae=rs.some(r=>r.mae!=null)&&rs.every(r=>r.logloss==null);
    rs.sort((a,b)=>useMae?(a.mae-b.mae):(a.logloss-b.logloss));
    bh+=`<h4>${sp==='nba'?'NBA':'足球'} ・ ${label}</h4><div class="table-wrap"><table class="mini"><thead><tr><th>#</th><th>模型</th><th>樣本</th><th>命中率</th><th>${useMae?'平均誤差（分）':'對數損失'}</th><th>注數（EV≥3%）</th><th>回報率</th></tr></thead><tbody>`+rs.map((r,i)=>{const b=(r.bets||[]).find(x=>x.th===0.03);const isM=r.model==='Market';
      return `<tr class="${isM?'mkt':''}"><td>${i+1}</td><td>${MN[r.model]||r.model}${isM?' <span class="small mut">基準</span>':''}</td><td class="mono">${r.n}</td><td class="mono">${r.acc!=null&&!isNaN(r.acc)?pctS(r.acc):'—'}</td><td class="mono">${useMae?(r.mae!=null?r.mae.toFixed(2):'—'):(r.logloss!=null?r.logloss.toFixed(4):'—')}</td><td class="mono">${b?b.bets:'—'}</td><td class="mono ${b&&b.roi>0?'pos':b?'neg':''}">${b?sgn(b.roi):'—'}</td></tr>`;}).join('')+'</tbody></table></div>';});});
  $('#bd-bt').innerHTML=bh;
  renderLearn();renderDogT(Lall);renderArena();
  renderMyBoard();
}
function streaks(L){const S=L.filter(x=>x.pnl!=null).sort((a,b)=>a.mt.utc.localeCompare(b.mt.utc));let cur=0,mx=0;S.forEach(x=>{if(x.pnl<0){cur++;mx=Math.max(mx,cur);}else if(x.pnl>0)cur=0;});return {cur,mx};}
function clvS(L){const all=L.filter(x=>x.clv!=null&&Date.parse(x.mt.utc)<Date.now()).map(x=>x.clv);return all.length?{n:all.length,avg:all.reduce((a,b)=>a+b,0)/all.length,beat:all.filter(v=>v>0).length/all.length}:{n:0};}
function dogRowHTML(t,L,desc){const a=agg(L),c=clvS(L),k=streaks(L);
  return `<tr><td><b>${t}</b><div class="small mut">${desc}</div></td><td class="mono">${a.n}${a.pn?`<small class="mut"> +${a.pn} 待定</small>`:''}</td><td class="mono">${pctS(a.hit)}</td><td class="mono ${a.roi>0?'pos':a.roi<0?'neg':''}">${sgn(a.roi)}</td><td class="mono ${c.avg>0?'pos':c.avg<0?'neg':''}">${c.n?sgn(c.avg):'—'}${c.n?`<br><small class="mut">${(c.beat*100).toFixed(0)}% 跑贏</small>`:''}</td><td class="mono">${k.cur} / ${k.mx}</td></tr>`;}
function renderDogT(L){const el=$('#bd-dog');if(!el)return;const D=L.filter(x=>x.src==='冷門細注'),A=L.filter(x=>x.src==='AI 冷門值博');const G=(DATA.track||{}).dogl||{};
  const dec={insufficient:`樣本未夠（模型冷門已結算 ${(G.all||{}).n||0} 注，AI 話值博嘅 ${(G.ai_yes||{}).n||0} 注，兩樣都要 100 注或以上先判斷）。期間 AI 意見只作參考。`,ai_helps:'數據顯示 AI 有幫助：AI 話值博嘅模型冷門，回報同收市賠率比較都明顯好過全部模型冷門。今日精選會優先顯示 AI 都同意嘅冷門。',ai_no_help:'數據顯示 AI 冇幫助：加入 AI 意見之後冇明顯改善，所以揀冷門時唔理 AI。'}[G.decision||'insufficient'];
  el.innerHTML=`<p class="hint small">冷門命中率通常得 25% 左右，連輸 10 場都好正常，所以只可以落細注。最快睇得出有冇真本事嘅係「收市賠率比較」：你落注時嘅賠率高過開波前最後賠率，即係你早過市場（大約 50 至 100 注就睇得出）；淨係睇輸贏要幾百注。</p>
  <div class="table-wrap"><table class="mini"><thead><tr><th>類別</th><th>已結算</th><th>命中率</th><th>回報率</th><th>收市賠率比較</th><th>而家連輸 / 最長連輸</th></tr></thead><tbody>
  ${dogRowHTML('全部模型冷門',D,'賠率 2.5 或以上、期望值正數')}
  ${dogRowHTML('模型冷門＋AI 話值博',D.filter(x=>x.conf==='值博'),'模型同 AI 都睇好')}
  ${dogRowHTML('模型冷門＋AI 唔睇好',D.filter(x=>x.conf==='不值博'||x.conf==='不確定'),'AI 話唔值博或者唔確定')}
  ${dogRowHTML('模型冷門（期望值 5% 或以上）',D.filter(x=>(x.qev||0)>=0.05),'回測 860 注回報約 +4.6%，但誤差大')}
  ${dogRowHTML('只計 AI 話值博',A,'AI 自己揀嘅冷門（唔理模型）')}
  </tbody></table></div><p class="small"><b>AI 有冇用：</b>${dec}</p><p class="small mut">收市賠率比較 = 落注賠率 ÷ 開波前最後賠率 − 1，正數代表你攞到好過收市嘅價。</p>`;}
function renderArena(){const el=$('#bd-arena');if(!el)return;const R=(DATA.track||{}).arena||[];
  const intro=`<p class="hint small">Gemini 先上網搜尋最新消息，之後將同一份資料（模型數據、賠率、新聞、首發）交俾 DeepSeek Pro、GPT、Grok、Claude Sonnet、GPT Astra 同 Gemini Pro 各自分析，完場後比較邊個估得準。只分析今日精選同冷門場次（每日最多 12 場，精選都計在內，按時間先後），費用每場約 ¥0.03–0.05（另加 Grok 按次收費）。</p>`;
  if(!R.length){el.innerHTML=intro+'<div class="empty small">未有已完場嘅擂台場次，賽果出咗之後會自動出現。</div>';return;}
  el.innerHTML=intro+`<div class="table-wrap"><table class="mini"><thead><tr><th>#</th><th>AI</th><th>場數</th><th>對數損失</th><th>對比莊家</th><th>首選命中</th><th>傾向回報</th><th>冷門值博</th></tr></thead><tbody>${R.map((r,i)=>{const d=r.ll-r.llm;
    return `<tr><td>${i+1}</td><td><b>${esc(r.name)}</b></td><td class="mono">${r.n}</td><td class="mono">${r.ll.toFixed(4)}</td><td class="mono ${d<0?'pos':'neg'}">${d<0?'準過':'差過'} ${Math.abs(d).toFixed(4)}</td><td class="mono">${pctS(r.hit)}</td><td class="mono ${r.lroi>0?'pos':r.lroi<0?'neg':''}">${r.ln?sgn(r.lroi)+`<br><small class="mut">${r.ln} 注</small>`:'—'}</td><td class="mono ${r.droi>0?'pos':r.droi<0?'neg':''}">${r.dn?sgn(r.droi)+`<br><small class="mut">${r.dn} 注${r.dclv!=null?'，收市 '+sgn(r.dclv):''}</small>`:'—'}</td></tr>`;}).join('')}</tbody></table></div>
  <p class="small mut">對數損失越低越準；「對比莊家」用同一批場次比較，綠色代表準過莊家賠率。少過 50 場嘅排名主要係運氣。</p>`;}
function arenaHTML(m){const A=m.ai&&m.ai.arena;const nba=m.sport==='nba';
  if(!A||!Object.keys(A).length){const a=m.ai,p=a&&(nba?a.ml:a.p3);if(!p)return '';  // 冇擂台都照顯示主 AI 估嘅主／和／客
    return `<div class="aiv"><div class="aih"><b>AI 估勝率</b><span class="mut">（主 AI Gemini）</span></div><div class="table-wrap"><table class="mini"><thead><tr><th>${nba?'主 / 客':'主 / 和 / 客'}</th></tr></thead><tbody><tr><td class="mono">${p.map(x=>Math.round(x*100)+'%').join(' / ')}</td></tr></tbody></table></div><p class="small mut">呢場未有擂台（擂台每日最多 12 場，「只揀」優先，夜晚 11 點至朝早 8 點唔做）。</p></div>`;}
  const P=v=>{const p=nba?v.ml:v.p3;return p?p.map(x=>Math.round(x*100)+'%').join(' / '):'—';};
  const lead=v=>(v.lean||[]).map(l=>esc(recLabel(m,{m:l.m,s:l.s,line:l.m==='大小'&&v.ou?v.ou.line:null}))+'（'+esc(l.conf)+'）').join('、')||'冇明確傾向';
  const rows=[['Gemini',m.ai],...Object.entries(A)].map(([n,v])=>`<tr><td><b>${esc(n)}</b></td><td class="mono">${P(v)}</td><td>${lead(v)}</td><td class="${v.dog&&v.dog.view==='值博'?'pos':v.dog&&v.dog.view==='不值博'?'neg':'mut'}">${v.dog?esc(v.dog.s+' '+v.dog.view):'—'}</td></tr>`).join('');
  const sums=Object.entries(A).filter(([,v])=>v.summary).map(([n,v])=>`<p class="small"><b>${esc(n)}：</b>${esc(v.summary)}</p>`).join('');
  return `<div class="aiv"><div class="aih"><b>AI 擂台</b><span class="mut">（同一份資料，各自判斷）</span></div>${m.ai.arena_asof?`<p class="small">${aiWhen(m,m.ai.arena_asof,m.ai.arena_asof===m.ai.asof?m.ai.stage:'fill')}</p>`:''}<div class="table-wrap"><table class="mini"><thead><tr><th>AI</th><th>${nba?'主 / 客':'主 / 和 / 客'}</th><th>傾向</th><th>冷門</th></tr></thead><tbody>${rows}</tbody></table></div>${sums?`<div class="ar-sum"><p class="small mut">各 AI 自己嘅分析（冇睇模型數字）：</p>${sums}</div>`:''}</div>`;}
function pkDogs(){if(!DATA||!DATA.markets)return [];const now=Date.now(),end=now+PK.win*3600e3,out=[];
  ['football','nba'].forEach(sp=>{if(PK.sp!=='all'&&PK.sp!==sp)return;(DATA.markets[sp]||[]).forEach(m=>{const t=+hk(m.utc);if(!(t>now&&t<=end))return;m.sport=sp;
    m.mkts.filter(r=>isDog(r)).forEach(r=>out.push({m,r:pkBest(m,r)}));});});return out.sort((a,b)=>b.r.ev-a.r.ev);}
function aiDogView(m,r){const d=m.ai&&m.ai.dog;if(!d)return null;const ss=d.s&&(d.s.includes('和')?'和':d.s.includes('客')?'客勝':d.s.includes('主')?'主勝':null);return ss===r.s?d.view:null;}
function pkDogHTML(){const L=pkDogs(),st=Math.max(10,Math.floor(PK.bank*0.005/10)*10),G=(DATA.track||{}).dogl||{},helps=G.decision==='ai_helps';
  const now=Date.now(),end=now+PK.win*3600e3;const aiOnly=[];['football','nba'].forEach(sp=>(DATA.markets[sp]||[]).forEach(m=>{const t=+hk(m.utc);if(!(t>now&&t<=end)||!m.ai||!m.ai.dog||m.ai.dog.view!=='值博'||!m.ai.dog.o||m.ai.dog.o<2.5)return;const r=m.mkts.find(z=>z.m==='勝負'&&z.s===m.ai.dog.s);if(r&&!isDog(r))aiOnly.push({m,r});}));
  const a=agg(trackList('all').filter(x=>x.src==='冷門細注')),c=clvS(trackList('all').filter(x=>x.src==='冷門細注'));
  const sum=`<p class="small mut">冷門細注至今：已結算 ${a.n} 注，命中率 ${pctS(a.hit)}，回報率 ${sgn(a.roi)}${c.n?`，收市賠率比較 ${sgn(c.avg)}（${(c.beat*100).toFixed(0)}% 跑贏）`:''}。</p><button type="button" class="more dog-res">睇冷門每場輸贏</button>`;
  const rows=L.map(({m,r})=>{const vv=aiVotes(m,r);
    const skip=helps&&vv&&vv.n>vv.y;
    return `<div class="ps-row"><div><b>${esc(zh(m.home))} vs ${esc(zh(m.away))}</b><span>${pkTime(m)}　${m.sport==='nba'?'NBA':esc(m.lg)}</span></div><div class="ps-bet"><b>${esc(pkLab(m,r))} @${r.o.toFixed(2)}${r.bk?'（'+esc(r.bk)+'）':''}</b><span>勝率 ${fmtP(r.ps)}　EV <i class="pos">+${(r.ev*100).toFixed(1)}%</i>　</span>${aiShort(m,r)}<span class="${skip?'neg':'pos'}">${skip?'AI 唔睇好，而數據顯示 AI 有用，今次唔建議':'只宜細注'}</span></div>
    <div class="ra pk-acts">${pkFullBtn(m,r)}</div>${skip?'':pkActs(m,r,st)}</div>`;}).join('');
  const ao=aiOnly.length?`<p class="small mut">只有 AI 話值博（模型唔同意，唔建議落，只係記錄）：${aiOnly.map(({m,r})=>esc(zh(m.home))+' vs '+esc(zh(m.away))+' '+esc(pkLab(m,r))+' @'+r.o.toFixed(2)).join('；')}</p>`:'';
  return `<div class="pk-safe"><h3>冷門細注（賠率 2.5 或以上）</h3>${rows||`<p class="small mut">未來 ${PK.win} 小時冇期望值正數嘅冷門。</p>`}${ao}${sum}<p class="small mut">冷門大約 4 場中 1 場，好容易連輸 10 場，每注只落只宜細注，唔好追。</p></div>`;}
function renderLearn(){const el=$('#bd-learn');if(!el)return;const L=DATA.markets&&DATA.markets.backtest&&DATA.markets.backtest.learn;
  if(!L){el.innerHTML='<div class="empty small">下次自動更新後會出現。</div>';return;}
  const MK={ml:'勝負',ou:'大小 2.5',ah:'讓球'};const nm=k=>MN[k]||k;
  const top=w=>Object.entries(w).sort((a,b)=>b[1]-a[1]).filter(x=>x[1]>=0.01).map(([k,v])=>`${esc(nm(k))} ${(v*100).toFixed(0)}%`).join('、');
  const cmp=(c,p)=>`<table class="mini"><thead><tr><th>候選</th><th>最近兩季對數損失</th></tr></thead><tbody>${Object.entries(c).sort((a,b)=>a[1]-b[1]).map(([k,v])=>`<tr${k===p?' style="font-weight:600"':''}><td>${esc(nm(k))}${k===p?' <span class="small pos">使用中</span>':''}</td><td class="mono">${v.toFixed(4)}</td></tr>`).join('')}</tbody></table>`;
  let h=`<p class="hint small">每次自動更新（每 15 分鐘）都會用最新賽果重新訓練全部模型，再用「之前季度學權重、下一季驗證」的方法比較。新方法要在最近兩季明顯比原融合模型準（對數損失越低越準），系統才會自動換用。最後更新：${esc(L.updated)}。</p>`;
  h+='<div class="grid2">'+Object.keys(MK).map(k=>{const F=L.football[k];return `<div><h4>足球・${MK[k]}</h4><div class="small">目前使用：<b>${esc(nm(L.primary[k]))}</b></div><div class="small mut">自動加權學到的比重：${top(F.final)}</div><div class="table-wrap">${cmp(L.compare[k],L.primary[k])}</div></div>`;}).join('')+(L.nba?`<div><h4>NBA・勝負</h4><div class="small">目前使用：<b>${esc(nm(L.primary_nba))}</b></div><div class="small mut">自動加權學到的比重：${top(L.nba.ml.final)}</div><div class="table-wrap">${cmp(L.compare_nba,L.primary_nba)}</div></div>`:'')+'</div>';
  const P=L.params||{};h+=`<p class="small mut">Dixon-Coles 低比分修正 ρ = ${P.rho}（負數代表 0-0、1-1 比純 Poisson 估計多）；雙變量 Poisson 入球相關係數 ${P.bp_c}。今日精選的「合理比分」已改用 Dixon-Coles。</p>`;
  const R=L.rules;if(R&&R.wf){h+=`<h4>規則自動揀（逐季驗證）</h4><div class="table-wrap"><table class="mini"><thead><tr><th>季度</th><th>用之前季度揀中的規則</th><th>該季注數</th><th>該季回報率</th></tr></thead><tbody>${R.wf.map(r=>`<tr><td>${esc(r.season)}</td><td>${esc(r.rule)}</td><td class="mono">${r.n}</td><td class="mono ${r.roi>0?'pos':'neg'}">${r.roi==null?'—':sgn(r.roi)}</td></tr>`).join('')}</tbody></table></div><p class="small mut">合共 ${R.n} 注，回報率 <b class="${R.roi>0?'pos':'neg'}">${R.roi==null?'—':sgn(R.roi)}</b>。目前歷史表現最好的規則：${esc(R.now||'—')}。${R.roi!=null&&R.roi<0?'自動揀出來的規則去到下一季未能保持盈利，所以暫時只作參考，不會自動用來落注。':''}</p>`;}
  el.innerHTML=h;}
// 單場 vs 串關命中率（走盤唔計）
function hitCards(L){const one=b=>b.kind!=='parlay'||(b.legsArr||[]).length===1;const f=(nm,A)=>{const d=A.filter(b=>DONE.has(b.status)&&b.status!=='走盤'),w=d.filter(b=>WINS.has(b.status)).length,st=d.reduce((a,b)=>a+b.stake,0),pr=d.reduce((a,b)=>a+pnl(b),0);
  return `<div class="card"><div class="k">${nm}命中</div><div class="v">${d.length?fmtP(w/d.length):'-'}</div><div class="s">${w} / ${d.length}${st?`　回報 <span class="${pr>0?'pos':pr<0?'neg':''}">${sgn(pr/st)}</span>`:''}</div></div>`;};
  return f('單場',L.filter(one));}
async function renderMyBoard(){
  const el=$('#bd-me');if(!BETS.length&&apiOk){await loadBets();}
  const bets=BETS.map(prep).filter(b=>DONE.has(b.status)&&(BD.sport==='all'||(BD.sport==='nba'?b.sport==='NBA':b.sport==='足球')));
  if(!bets.length){el.innerHTML='<div class="empty small">還沒有已結算的投注。在「投注記錄」把結果改為贏、輸或走盤後，這裏會自動統計。</div>';return;}
  const mk=b=>b.kind==='parlay'?'串關':(/^(勝負|讓球|大小)/.exec(b.pick)||[])[1]||'其他';
  const ob=b=>{const o=effOdds(b);return o<1.5?'< 1.50':o<2?'1.50–1.99':o<3?'2.00–2.99':'≥ 3.00';};
  const groups=[['項目',b=>b.sport],['類型 / 盤口',mk],['賠率區間',ob]];
  el.innerHTML=groups.map(([t,f])=>{const g={};bets.forEach(b=>{const k=f(b);(g[k]=g[k]||[]).push(b);});
    return `<h4>按${t}</h4><div class="table-wrap"><table class="mini"><thead><tr><th>${t}</th><th>注數</th><th>贏</th><th>勝率</th><th>投注額</th><th>盈虧</th><th>回報率</th></tr></thead><tbody>`+Object.entries(g).map(([k,L])=>{const st=L.reduce((a,b)=>a+b.stake,0),pr=L.reduce((a,b)=>a+pnl(b),0),w=L.filter(b=>WINS.has(b.status)).length,dec=L.filter(b=>b.status!=='走盤').length;
      return {k,n:L.length,w,hit:dec?w/dec:null,st,pr,roi:st?pr/st:null};}).sort((a,b)=>(b.roi??-9)-(a.roi??-9)).map(r=>`<tr><td>${esc(r.k)}</td><td class="mono">${r.n}</td><td class="mono">${r.w}</td><td class="mono">${pctS(r.hit)}</td><td class="mono">${r.st.toFixed(0)}</td><td class="mono ${r.pr>0?'pos':r.pr<0?'neg':''}">${(r.pr>0?'+':'')+r.pr.toFixed(0)}</td><td class="mono ${r.roi>0?'pos':'neg'}">${sgn(r.roi)}</td></tr>`).join('')+'</tbody></table></div>';}).join('');
}
/* --- strategy lab --- */
const LB={sport:'football'};
function labSides(){const m=+$('#lab-mkt').value,sp=LB.sport;const o=m===0?(sp==='nba'?[['all','全部'],[0,'主勝'],[2,'客勝']]:[['all','全部'],[0,'主勝'],[1,'和'],[2,'客勝']]):m===1?[['all','全部'],[0,'主'],[1,'客']]:[['all','全部'],[0,'大'],[1,'小']];
  $('#lab-side').innerHTML=o.map(([v,t])=>`<option value="${v}">${t}</option>`).join('');}
async function renderLab(){
  const out=$('#lab-out');const B=await loadBTR().catch(()=>null);if(!B){out.innerHTML='<div class="empty">歷史數據載入失敗。</div>';return;}
  const sp=LB.sport,X=B[sp];
  $('#lab-lg-wrap').style.display=sp==='football'?'':'none';
  if(sp==='football'&&!$('#lab-lg').options.length)$('#lab-lg').innerHTML='<option value="all">全部</option>'+X.lgs.map((l,i)=>`<option value="${i}">${l}</option>`).join('');
  const m=+$('#lab-mkt').value,sv=$('#lab-side').value,side=sv==='all'?null:+sv,lg=sp==='football'?$('#lab-lg').value:'all',pick=$('#lab-pick').value;
  const pmin=(+$('#lab-pmin').value||0)/100,omin=+$('#lab-omin').value||1,omax=+$('#lab-omax').value||99,evmin=+$('#lab-ev').value,edge=(+$('#lab-edge').value)/100;
  const sel=[];
  for(let i=0;i<X.m.length;i++){
    if(X.m[i]!==m)continue;if(side!=null&&X.s[i]!==side)continue;if(lg!=='all'&&X.lg[i]!==+lg)continue;
    if(pick==='top'&&!X.t[i])continue;if(pick==='fav'&&!X.f[i])continue;
    const ps=X.ps[i]/1000,o=X.o[i]/100,pm=X.pm[i]/1000;
    if(ps<pmin||o<omin||o>omax||ps*o-1<evmin||ps-pm<edge)continue;
    sel.push(i);
  }
  const A=agg(sel.map(i=>({pnl:X.pnl[i]/1000,o:X.o[i]/100,p:X.ps[i]/1000})));
  const nAll=X.m.filter(v=>v===m).length;
  const seasons=X.seasons.map((s,k)=>({s,a:agg(sel.filter(i=>X.se[i]===k).map(i=>({pnl:X.pnl[i]/1000,o:X.o[i]/100,p:X.ps[i]/1000})))}));
  const pos=seasons.filter(x=>x.a.n>=20&&x.a.roi>0).length,valid=seasons.filter(x=>x.a.n>=20).length,last=seasons[seasons.length-1];
  // breakeven
  const be=A.ao?1/A.ao:null;
  let verdict='';
  if(A.n<100)verdict='<div class="warn small">樣本少於 100 注，結果主要是運氣，不建議據此下結論。</div>';
  else if(A.roi>0&&pos===valid&&valid>=3)verdict='<div class="okbox small">每一季都有盈利。仍要小心：這可能是因為你調整了很多條件剛好配合過去的數據。</div>';
  else if(A.roi>0)verdict=`<div class="warn small">整體有盈利，但只有 ${pos}/${valid} 季為正，表現不穩定，很可能是運氣。</div>`;
  else verdict='<div class="warn small">這套條件在歷史上是虧損的。</div>';
  const buckets=[[0,.4],[.4,.5],[.5,.55],[.55,.6],[.6,.65],[.65,.7],[.7,.8],[.8,1.01]];
  const bk=buckets.map(([a,b])=>{const L=sel.filter(i=>X.ps[i]/1000>=a&&X.ps[i]/1000<b);return {a,b,x:agg(L.map(i=>({pnl:X.pnl[i]/1000,o:X.o[i]/100,p:X.ps[i]/1000})))};}).filter(r=>r.x.n);
  out.innerHTML=`<div class="cards">
    <div class="card"><div class="k">符合條件</div><div class="v">${A.n}</div><div class="s">注（共 ${nAll} 個選項）</div></div>
    <div class="card"><div class="k">命中率</div><div class="v">${pctS(A.hit)}</div><div class="s">模型平均預測 ${pctS(A.ap)} ・ 保本需要 ${pctS(be)}</div></div>
    <div class="card"><div class="k">回報率</div><div class="v ${A.roi>0?'pos':'neg'}">${sgn(A.roi)}</div><div class="s">平均賠率 ${A.ao?A.ao.toFixed(2):'—'}</div></div>
    <div class="card"><div class="k">總盈虧</div><div class="v ${A.pr>0?'pos':'neg'}">${unit(A.pr)}</div><div class="s">單位（每注 1 單位）</div></div></div>${verdict}
    <div class="chart-box"><h3>累計盈虧（按時間）</h3><canvas id="lab-chart" height="110"></canvas></div>
    <div class="grid2"><div class="chart-box"><h3>每季表現（看是否穩定）</h3><div class="table-wrap"><table class="mini"><thead><tr><th>季度</th><th>注數</th><th>命中率</th><th>回報率</th><th>盈虧</th></tr></thead><tbody>${seasons.map(x=>`<tr${x===last?' class="mkt"':''}><td>${x.s}${x===last?' <span class="small mut">本季</span>':''}</td><td class="mono">${x.a.n}</td><td class="mono">${pctS(x.a.hit)}</td><td class="mono ${x.a.roi>0?'pos':x.a.roi<0?'neg':''}">${x.a.n?sgn(x.a.roi):'—'}</td><td class="mono">${x.a.n?unit(x.a.pr):'—'}</td></tr>`).join('')}</tbody></table></div></div>
    <div class="chart-box"><h3>按模型勝率分組（宣稱 vs 實際）</h3><div class="table-wrap"><table class="mini"><thead><tr><th>模型勝率</th><th>注數</th><th>平均宣稱</th><th>實際命中</th><th>回報率</th></tr></thead><tbody>${bk.map(r=>`<tr><td>${Math.round(r.a*100)}–${Math.min(100,Math.round(r.b*100))}%</td><td class="mono">${r.x.n}</td><td class="mono">${pctS(r.x.ap)}</td><td class="mono">${pctS(r.x.hit)}</td><td class="mono ${r.x.roi>0?'pos':'neg'}">${sgn(r.x.roi)}</td></tr>`).join('')}</tbody></table></div><p class="hint small">如果「實際命中」和「平均宣稱」接近，代表模型的勝率可信；但勝率準不等於能贏錢，因為賠率已經扣了莊家水錢。</p></div></div>`;
  let c=0;const pts=sel.map(i=>{c+=X.pnl[i]/1000;return +c.toFixed(2);});const step=Math.max(1,Math.floor(pts.length/300));
  const lab=[],val=[];pts.forEach((v,k)=>{if(k%step===0||k===pts.length-1){lab.push(k+1);val.push(v);}});
  drawChart('lab',$('#lab-chart'),{type:'line',data:{labels:lab,datasets:[{label:'累計盈虧（單位）',data:val,borderColor:'#d9a441',backgroundColor:'#d9a44122',fill:true,pointRadius:0,tension:.2}]},options:chartOpts({x:{ticks:{maxTicksLimit:8}}})});
}
function labPreset(p){
  const set=(id,v)=>{$(id).value=v;};
  set('#lab-pmin',0);set('#lab-omin',1.01);set('#lab-omax',20);set('#lab-ev','-9');set('#lab-edge',-50);set('#lab-pick','any');$('#lab-side').value='all';
  if(p==='hi')set('#lab-pmin',65);
  if(p==='val')set('#lab-ev','0.03');
  if(p==='fav')set('#lab-pick','fav');
  if(p==='leg'){set('#lab-omin',1.25);set('#lab-omax',1.6);set('#lab-pick','top');}
  if(p==='dog')set('#lab-omin',3);
  renderLab();
}
function wireStage5(){
  $('#rv-view').addEventListener('change',e=>{RV.view=e.target.value;renderReview();});
  [['#rv-lg','lg'],['#rv-mkt','mkt'],['#rv-res','res']].forEach(([id,k])=>$(id).addEventListener('change',e=>{RV[k]=e.target.value;RVN2=40;renderReview();}));
  [['#rv-band','band'],['#rv-date','date'],['#rv-src','src']].forEach(([id,k])=>$(id).addEventListener('change',e=>{RV[k]=e.target.value;RVN2=40;renderReview();}));
  $$('#bd-seg button').forEach(b=>b.addEventListener('click',()=>{BD.sport=b.dataset.sport;$$('#bd-seg button').forEach(x=>x.classList.toggle('on',x===b));renderBoard();}));
  $('#bd-mkt').addEventListener('change',e=>{BD.mkt=e.target.value;renderBoard();});
  $('#bd-band').addEventListener('change',e=>{BD.band=e.target.value;renderBoard();});$('#bd-cmp').addEventListener('change',e=>{BD.cmp=e.target.value;renderBoard();});$('#bd-date').addEventListener('change',e=>{BD.date=e.target.value;renderBoard();});
  [['#lg-date','date'],['#lg-band','band'],['#lg-res','res']].forEach(([id,k])=>$(id).addEventListener('change',e=>{LG[k]=e.target.value;renderLog(false);}));
  $$('#lab-seg button').forEach(b=>b.addEventListener('click',()=>{LB.sport=b.dataset.sport;$$('#lab-seg button').forEach(x=>x.classList.toggle('on',x===b));labSides();renderLab();}));
  $('#lab-mkt').addEventListener('change',()=>{labSides();renderLab();});
  ['#lab-side','#lab-lg','#lab-pick','#lab-ev'].forEach(id=>$(id).addEventListener('change',renderLab));
  ['#lab-pmin','#lab-omin','#lab-omax','#lab-edge'].forEach(id=>$(id).addEventListener('input',()=>{clearTimeout(LB.t);LB.t=setTimeout(renderLab,250);}));
  $$('.presets button').forEach(b=>b.addEventListener('click',()=>labPreset(b.dataset.p)));
  labSides();
  ['#rec-lg','#rec-min','#rec-only','#rec-q'].forEach(id=>$(id).addEventListener('change',e=>{RS[{'#rec-lg':'lg','#rec-min':'min','#rec-only':'only','#rec-q':'q'}[id]]=id==='#rec-min'?+e.target.value:e.target.value;renderRec();}));
}
/* ---------- 優質賽事 ---------- */
function lgOrder(){const B=(DATA.markets.backtest||{}).leagues||[];const seen=new Set(B.map(r=>r.lg));const rest=[...new Set((DATA.markets.football||[]).map(m=>m.lg))].filter(l=>!seen.has(l));return [...B.map(r=>r.lg),...rest];}
function fillLg(){['#rec-lg','#rv-lg'].forEach(id=>{const el=$(id);if(!el||el.options.length>1)return;el.innerHTML='<option>全部</option>'+lgOrder().map(l=>`<option>${esc(l)}</option>`).join('');});}
function qOk(m){const q=RS.q||'all',t=m.q||{};if(q==='good')return !!t.good;if(q==='strict')return !!t.strict;if(q==='noavoid')return t.tier!=='避開';return true;}
function qChip(m){const t=(m.q||{}).tier;if(!t)return '';return `<span class="qchip q-${t==='優質'?'good':t==='避開'?'bad':'mid'}" title="按該聯賽過去幾季的滾動回測評級">${t==='優質'?'優質聯賽':t==='避開'?'避開聯賽':'一般聯賽'}</span>`;}
function dogLine(m){const d=(m.q||{}).dog;if(!d)return '';const lab=recLabel(m,{m:d.m,s:d.s,line:d.line});return `<div class="qline dog"><b>冷門值博</b>：${esc(lab)}，賠率 ${d.o.toFixed(2)}，融合勝率 ${fmtP(d.ps)}，期望值 <span class="pos">+${(d.ev*100).toFixed(1)}%</span><span class="mut">（約每 ${Math.max(2,Math.round(1/d.ps))} 場中 1 場）</span></div>`;}
function qLine(m){const dl=dogLine(m),q=m.q;if(!q||!q.pick)return dl;const p=q.pick;const lab=recLabel(m,{m:p.m,s:p.s,line:p.line});
  return `<div class="qline ${q.good?'good':''}"><b>優質賽事</b>${q.strict?'（優質聯賽）':''}：${esc(p.m)} ${esc(lab)}，融合勝率 ${fmtP(p.ps)}，賠率 ${p.o.toFixed(2)}，期望值 <span class="${p.ev>0?'pos':'neg'}">+${(p.ev*100).toFixed(1)}%</span></div>`+dl;}
function lqWF(){const W=(DATA.markets.backtest||{}).leagues_wf;if(!W||!W.length)return '';const pc=x=>x==null?'—':(x>=0?'+':'')+(x*100).toFixed(1)+'%';
  const tg=W.reduce((a,w)=>a+w.n_good,0),tr=W.reduce((a,w)=>a+w.n_rest,0),rg=W.reduce((a,w)=>a+(w.roi_good||0)*w.n_good,0)/Math.max(tg,1),rr=W.reduce((a,w)=>a+(w.roi_rest||0)*w.n_rest,0)/Math.max(tr,1);
  return `<div class="honest"><b>老實說：</b>「揀聯賽」本身未證明有用。每季只用之前季度的結果評級，再看下一季：優質聯賽合共 ${tg} 注回報 ${pc(rg)}，其他聯賽 ${tr} 注回報 ${pc(rr)}。所以聯賽評級只作參考，「只看優質賽事」主要靠單場規則。</div>
  <div class="table-wrap"><table class="bk"><thead><tr><th>測試季度</th><th>當時評為優質（只用之前季度）</th><th>優質聯賽 注數 / 回報</th><th>其他聯賽 注數 / 回報</th><th>全部 回報</th></tr></thead><tbody>${W.map(w=>`<tr><td>${w.season}</td><td>${w.good.map(esc).join('、')||'—'}</td><td class="mono">${w.n_good} / ${pc(w.roi_good)}</td><td class="mono">${w.n_rest} / ${pc(w.roi_rest)}</td><td class="mono">${pc(w.roi_all)}</td></tr>`).join('')}</tbody></table></div><h4 style="margin:14px 0 6px">各聯賽評級（用全部已完成季度）</h4>`;}
function renderFLT(){const el=$('#flt-body');const F=(DATA.markets.backtest||{}).filters;if(!el||!F)return;const pc=x=>{const v=(x*100).toFixed(1);return v==='-0.0'||v==='0.0'?'0.0%':(x>0?'+':'')+v+'%';};
  el.innerHTML=`<p class="hint small">17 個聯賽主客和，2021-22 季起滾動回測（只用賽前資料），每注 1 單位，Bet365 價結算。「誤差」= 一個標準誤，回報要明顯大過兩倍誤差才算有證據；「賺錢季度」= 幾多季回報是正數。</p>
  <div class="honest"><b>重點：</b>勝率越高，命中率越高，但賠率越低，回報不會因此變好。例如勝率≥70% 全買，命中率接近八成，但回報仍然約打和。目前沒有一種篩選的回報大過兩倍誤差，即是未有可靠證據。相對最有希望的是「開盤價」：賠率一開出就落注，因為開盤價未被大量資金修正。</div>
  <div class="table-wrap"><table class="bk"><thead><tr><th>篩選方法</th><th>注數</th><th>命中率</th><th>平均賠率</th><th>回報</th><th>誤差</th><th>賺錢季度</th></tr></thead><tbody>${F.map(r=>`<tr><td>${esc(r.name)}${r.note?'<div class="small mut">'+esc(r.note)+'</div>':''}</td><td class="mono">${r.n}</td><td class="mono">${(r.hit*100).toFixed(1)}%</td><td class="mono">${r.odds.toFixed(2)}</td><td class="mono ${r.roi>=0?'pos':'neg'}">${pc(r.roi)}</td><td class="mono">±${(r.se*100).toFixed(1)}%</td><td class="mono">${r.pos}/${r.ns}</td></tr>`).join('')}</tbody></table></div>`;}
function renderLQ(){const el=$('#lq-body');const B=(DATA.markets.backtest||{}).leagues;if(!el||!B)return;
  const pc=x=>x==null?'—':(x>=0?'+':'')+(x*100).toFixed(1)+'%';
  el.innerHTML=`<p class="hint small"><b>優質賽事</b> = 本場有「融合模型勝率 ≥ 50% 而且期望值 &gt; 0」的主客和或大小 2.5 選項。下表用同一規則、Bet365 收盤價、只用賽前資料按聯賽滾動回測（2021-22 季起）。「評分」把樣本少的聯賽向 -3% 拉近，避免偶然好運被當成優勢；評分 ≥ 0 而且模型準確度不差於莊家 = 優質聯賽，評分 &lt; -2.5% = 避開。</p>${lqWF()}
  <div class="table-wrap"><table class="bk"><thead><tr><th>聯賽</th><th>評級</th><th>驗證場數</th><th>模型比莊家準</th><th>莊家抽水</th><th>主客和 注數 / 回報</th><th>大小 注數 / 回報</th><th>合計回報</th><th>評分</th></tr></thead><tbody>${B.map(r=>`<tr><td>${esc(r.lg)}</td><td><span class="qchip q-${r.tier==='優質'?'good':r.tier==='避開'?'bad':'mid'}">${r.tier}</span></td><td class="mono">${r.n}</td><td class="mono ${r.edge>=0?'pos':'neg'}">${r.edge>=0?'是':'否'}（${(r.edge*1000).toFixed(1)}‰）</td><td class="mono">${(r.vig*100).toFixed(1)}%</td><td class="mono">${r.bets} / ${pc(r.roi)}</td><td class="mono">${r.ou_bets} / ${pc(r.ou_roi)}</td><td class="mono">${r.all_bets} / ${pc(r.all_roi)}</td><td class="mono ${r.score>=0?'pos':'neg'}">${pc(r.score)}</td></tr>`).join('')}</tbody></table></div>`;}
function recOk(m,r){
  if(RS.min&&!(r.ps>=RS.min))return false;
  const o=RS.only||'all';
  if(o==='top'&&!r.top)return false;
  if(o==='val'&&!(r.ev!=null&&r.ev>=0.03&&r.ag>=Math.ceil(r.n/2)))return false;
  if(o==='ai'&&!(m.ai&&(m.ai.lean||[]).some(l=>l.m===r.m&&l.s===r.s)))return false;
  if(o==='odds'&&!r.o)return false;
  if(o==='dog'&&!isDog(r))return false;
  return true;
}

/* ---------- Init ---------- */
/* ---------- 今日精選：每日投注指南 ---------- */
const PK={win:24,n:6,bank:1000,mode:'kelly',sp:'all'};
function pkPois(l,k){let p=Math.exp(-l);for(let i=1;i<=k;i++)p*=l/i;return p;}
function pkScores(xg){const L=[];for(let h=0;h<=5;h++)for(let a=0;a<=5;a++)L.push([h+'-'+a,pkPois(xg[0],h)*pkPois(xg[1],a)]);return L.sort((x,y)=>y[1]-x[1]).slice(0,4);}
function pkOU(m,r){let po=0;for(let h=0;h<=10;h++)for(let a=0;a<=10;a++)if(h+a>r.line)po+=pkPois(m.xg[0],h)*pkPois(m.xg[1],a);return r.s==='大'?po:1-po;}
function pkConf(r){if(r.ev>=0.03&&r.ag>=Math.ceil(r.n/2))return '中高';if(r.ev>0)return '中等';if(r.ev>-0.02)return '偏低';return '低';}
function pkStyle(m,r){const nba=m.sport==='nba';if(r.m==='勝負')return nba?'獨贏':'普通勝負';if(r.m==='讓球')return nba?'讓分較佳':'亞洲較佳';
  if(nba)return r.s==='大'?'高得分':'低得分';const t=m.xg?m.xg[0]+m.xg[1]:2.6;return r.s==='大'?(t>=3?'入球多':'大球'):(t<2.4?'低節奏':'小球');}
function pkKelly(r){const b=r.o-1,q=1-r.ps-(r.pp||0);const f=(r.ps*b-q)/b;return Math.max(0,f);}
function pkBest(m,r){if(r.ob&&r.evb!=null&&r.evb>r.ev)return Object.assign({},r,{o:r.ob,ev:r.evb,bk:r.bb,o0:r.o,bk0:r.sb||m.src||''});return Object.assign({},r,{bk:r.sb||m.src||'',bk0:r.sb||m.src||''});}
function lrnRule(sp,m,r){const C=((DATA.track||{}).learn||{}).cats||{};const a=C[sp+'|'+r.m],b=sp==='football'?C['football|'+r.m+'|'+(m.lg||'')]:null;
  const R=[a,b].filter(x=>x&&x.rule!=='wait'&&x.rule!=='ok').map(x=>x.rule);return R.includes('block')?'block':R.includes('raise')?'raise':'';}
function lrnRuleL(sp,m,r){const R=(((DATA.track||{}).learner||{}).rules||[]).filter(x=>x.on&&x.sp===sp&&x.m===r.m&&(!x.s||x.s===r.s)&&(!x.lg||x.lg===m.lg)&&r.ps>=(x.ps_min??0)&&r.ps<=(x.ps_max??1)&&r.o>=(x.odds_min??1)&&r.o<=(x.odds_max??99)).map(x=>x.action);return R.includes('block')?'block':R.includes('raise')?'raise':'';}
function vdOff(sp,r){const V=((DATA.track||{}).verdict||{})[sp+'|'+r.m];return !!(V&&V.st==='off');}
function lrnOK(sp,m,r){if(vdOff(sp,r))return false;const a=lrnRule(sp,m,r),b=lrnRuleL(sp,m,r),k=(a==='block'||b==='block')?'block':(a||b);return k==='block'?false:k==='raise'?r.ev>=0.03:true;}
function aiwAdj(sp,m,r){const W=((DATA.track||{}).learner||{}).aiw;if(!W||!W.on||!W.w||r.m!=='勝負'||!m.ai)return r;const nba=sp==='nba',ks=nba?['主勝','客勝']:['主勝','和','客勝'],j=ks.indexOf(r.s);if(j<0)return r;
  const P=[m.ai].concat(Object.values(m.ai.arena||{})).map(v=>v&&v[nba?'ml':'p3']).filter(p=>p&&p.length===ks.length);if(!P.length)return r;const ap=P.reduce((t,p)=>t+p[j],0)/P.length,ps=(1-W.w)*r.ps+W.w*ap;return Object.assign({},r,{ps,ev:ps*r.o-1});}
function clvHTML(){const C=(DATA.track||{}).clv;if(!C)return '';const G=C.g||{};const sg=v=>(v>=0?'+':'')+(v*100).toFixed(1)+'%';
  const row=(lb,v)=>`<tr><td>${lb}</td><td class="mono">${v&&v.n||0}</td><td class="mono">${v&&v.n?fmtP(v.beat):'—'}</td><td class="mono ${v&&v.n?(v.avg>=0?'pos':'neg'):''}">${v&&v.n?sg(v.avg):'—'}</td></tr>`;
  const need=30,V=G['值博']||{},J=G['精選']||{};const big=[V,J].filter(v=>v.n>=need);
  const vd=!big.length?`未夠數據：要累積約 ${need} 注先開始有參考價值，50 至 100 注先比較可靠（而家值博 ${V.n||0} 注、精選 ${J.n||0} 注）。`:
    big.some(v=>v.avg>0.01&&v.beat>0.5)?'<span class="pos">模型揀嘅注多數買到比收盤更好嘅價，代表似係真係搵到價值。</span>':big.every(v=>v.avg<-0.01)?'<span class="neg">模型揀嘅注多數輸畀收盤價，即使暫時贏錢，都可能只係好彩。</span>':'<span class="amber">同收盤價差唔多，暫時睇唔出模型搵到額外價值。</span>';
  const E=C.early_late||{},L=C.late_close||{};const tm=E.n>=need?(E.avg>0.005?'分析一出就買通常抵過等臨場。':E.avg<-0.005?'等臨場（開波前約 1.5 小時）先買通常價錢較好。':'早買定臨場買分別唔大。'):`早買定臨場買：要約 ${need} 注先有結論（而家 ${E.n||0} 注）。`;
  const rc=(C.recent||[]).slice(0,8).map(z=>{const x=((DATA.track||{}).matches||{})[z[0]]||{};return `<tr><td>${esc((x.home||'')+' 對 '+(x.away||''))}<br><span class="mut">${esc(z[1])} ${esc(z[2])}${z[3]!=null?' '+esc(String(z[3])):''}</span></td><td class="mono">${z[4]}→${z[6]}</td><td class="mono ${z[7]>=0?'pos':'neg'}">${sg(z[7])}</td></tr>`;}).join('');
  return `<details class="pk-safe fold"><summary><h3>收盤價比較（CLV）</h3></summary><p class="small mut">比較 AI 分析出嚟嗰刻（你最早可以落注）嘅賠率同開波前最後嘅賠率。買到嘅價比收盤高就係「贏收盤」。呢個唔使等賽果，比睇輸贏更快分到模型係有實力定靠運氣。收盤價係多間莊家嘅價，唔係馬會；馬會抽水較高，贏收盤都未必代表用馬會價會賺。${C.since?`由 ${esc(C.since.slice(0,10))} 開始記錄。`:''}</p>
    <p class="small"><b>結論</b>　${vd}</p><p class="small">${tm}</p>
    <div class="table-wrap"><table class="mini"><thead><tr><th>類別</th><th>注數</th><th>贏收盤</th><th>平均 CLV</th></tr></thead><tbody>${row('模型值博',V)}${row('今日精選',J)}${row('AI 傾向',G['AI'])}${row('臨場價 vs 收盤',L)}</tbody></table></div>
    ${rc?`<p class="small"><b>最近</b></p><div class="table-wrap"><table class="mini"><thead><tr><th>場次</th><th>賠率</th><th>CLV</th></tr></thead><tbody>${rc}</tbody></table></div>`:''}</details>`;}
function elHTML(){const E=(DATA.track||{}).el||{};const A=E['全部']||{};const need=30,sg=v=>v==null?'—':(v>=0?'+':'')+(v*100).toFixed(1)+'%';
  const vd=!A.n||A.n<need?`未夠數據：要約 ${need} 場重做過嘅已完場賽事先有結論（而家 ${A.n||0} 場）。`:
    (A.ll1<A.ll0-0.01?'<span class="pos">重做（瞓前／臨場）嘅意見明顯準啲，有改口就跟改口後嘅意見，可以等重做先落注。</span>':A.ll1>A.ll0+0.01?'<span class="neg">早分析反而準啲，改口未必值得跟，可以照早分析落注。</span>':'<span class="amber">早分析同重做準確度差唔多，唔使特登等重做先落注。</span>');
  const row=(g,t)=>t&&t.n?`<tr><td>${g}</td><td class="mono">${t.n}</td><td class="mono">${t.ll0.toFixed(3)} → <b class="${t.ll1<t.ll0?'pos':t.ll1>t.ll0?'neg':''}">${t.ll1.toFixed(3)}</b></td><td class="mono">${fmtP(t.h0)} → ${fmtP(t.h1)}</td><td class="mono">${sg(t.r0)} → ${sg(t.r1)}</td></tr>`:'';
  return `<details class="pk-safe fold"><summary><h3>早分析定臨場分析準</h3></summary><p class="small mut">同一場波，比較 AI 第一次分析同之後瞓前或臨場重做嘅意見，邊次準啲。只計有重做過、已完場嘅場次。「預測誤差」越細越準，莊家水平大約係 ${A.n?A.llm.toFixed(3):'—'}。</p>
    <p class="small"><b>結論</b>　${vd}</p>
    ${A.n?`<div class="table-wrap"><table class="mini"><thead><tr><th></th><th>場數</th><th>預測誤差</th><th>首選命中</th><th>傾向回報</th></tr></thead><tbody>${row('全部',A)}${row('瞓前',E['瞓前'])}${row('臨場',E['臨場'])}</tbody></table></div><p class="small">箭咀左邊係早分析，右邊係重做。改口 ${A.chg} 場：早意見中 ${A.cw0} 場，改口後中 ${A.cw1} 場。</p>`:''}</details>`;}
function learnerHTML(){const L=(DATA.track||{}).learner;if(!L)return '';
  const dy=(L.diary||[]).slice(0,3).map(d=>`<p class="small"><b>${esc(d.day)}</b>　${esc(d.txt)}</p>`).join('');
  const nt=(L.notes||[]).map(n=>{const b=n.bt&&n.bt.n>=30?`回測同類推介 ${n.bt.n} 注，回報 ${n.bt.roi>=0?'+':''}${(n.bt.roi*100).toFixed(1)}%`:'';
    const st=n.st==='bt_no'?`<span class="neg">回測唔支持，唔會用</span>`:n.st==='ok'?`<span class="pos">夠證據，賽前 AI 會參考</span>`:`<span class="amber">觀察中（${n.n||0}/5 場）</span>`;
    return `<li>${st}　${esc(n.text)}${b?`<br><span class="mut">${b}</span>`:''}</li>`;}).join('');
  const nm=p=>`${p.sp==='nba'?'NBA':'足球'}${p.lg?' '+esc(p.lg):''} ${esc(p.m)}${p.s?' '+esc(p.s):''}${p.odds_min?` 賠率≥${p.odds_min}`:''}${p.odds_max?` 賠率≤${p.odds_max}`:''}${p.ps_min?` 勝率≥${Math.round(p.ps_min*100)}%`:''}${p.ps_max?` 勝率≤${Math.round(p.ps_max*100)}%`:''}：${p.action==='block'?'暫停推介':'收緊'}`;
  const on=(L.rules||[]).filter(r=>r.on).map(r=>`<li><span class="pos">已採用</span> ${nm(r)}<br><span class="mut">${esc(r.res||'')}</span></li>`).join('');
  const pr=(L.props||[]).filter(p=>!p.ok).slice(0,5).map(p=>`<li><span class="mut">未採用</span> ${nm(p)}<br><span class="mut">${esc(p.why||'')}；驗證：${esc(p.res||'')}</span></li>`).join('');
  const W=L.aiw||{};const aw=W.on?`AI 意見而家佔勝負盤勝率 ${Math.round(W.w*100)}%（由 ${W.n} 場實盤計出，咁樣估得最準）。`:`AI 意見暫時唔計入勝率：要 ${W.need||150} 場有 AI 分析嘅實盤結果先可以計（而家 ${W.n||0} 場）。`;
  return `<details class="pk-safe fold"><summary><h3>學習員日記</h3></summary><p class="small mut">學習員係一個獨立 AI，每日睇一次已完場推介嘅技術統計（射正、撲救、紅牌、命中率等），自己判斷每注係運氣定模型估錯，再寫低規律。筆記要有 5 場或以上支持、而且歷史回測（足球 6 季、NBA 4 季）唔相反，先會交畀賽前 AI 參考。佢提出嘅改善會先用歷史回測同實盤驗證，過關先會用；之後每日重新檢查，變差就自動取消。</p>
    ${dy||'<p class="small mut">學習員未寫日記（每日更新一次）。</p>'}${nt?`<p class="small"><b>學習筆記</b></p><ul class="small">${nt}</ul>`:''}${on||pr?`<p class="small"><b>改善建議</b></p><ul class="small">${on}${pr}</ul>`:''}<p class="small"><b>AI 比重</b>　${aw}</p></details>`;}
function learnHTML(){const Lr=(DATA.track||{}).learn;if(!Lr)return '';const C=Lr.cats||{};const MK={'football':'足球','nba':'NBA'};
  const rows=Object.entries(C).filter(([k])=>k.split('|').length===2).sort((a,b)=>b[1].n-a[1].n).map(([k,v])=>{const [sp,mk]=k.split('|');
    const st=v.rule==='block'?'<span class="neg">已暫停推介</span>':v.rule==='raise'?'<span class="amber">已收緊</span>':v.rule==='ok'?'<span class="pos">正常</span>':`<span class="mut">儲緊 ${v.n}/${Lr.min_n}</span>`;
    return `<tr><td>${MK[sp]||sp} ${esc(mk)}</td><td class="mono">${v.n}</td><td class="mono">${fmtP(v.hit)}</td><td class="mono ${v.roi>=0?'pos':'neg'}">${v.roi>=0?'+':''}${(v.roi*100).toFixed(1)}%</td><td>${st}</td></tr>`;}).join('');
  const lg=Object.entries(C).filter(([k,v])=>k.split('|').length===3&&(v.rule==='raise'||v.rule==='block')).map(([k,v])=>`${esc(k.split('|')[2])} ${esc(k.split('|')[1])}：${v.rule==='block'?'已暫停':'已收緊'}`);
  const ls=(Lr.lessons||[]).slice(0,5).map(x=>`<li>${esc(x.txt)}</li>`).join('');
  return `<details class="pk-safe fold"><summary><h3>模型學習進度</h3></summary><p class="small mut">網站會用實盤結果同賽後檢討自動調整：某類推介累積到 ${Lr.min_n} 注後，如果長期蝕、而且輸嘅多數係「模型估錯」，就會收緊（要更高期望值先推介）；累積到 ${Lr.block_n} 注仍然明顯蝕就暫停推介。AI 賽前分析亦會參考下面嘅實盤成績同檢討教訓。模型本身每次更新都會用最新賽果重新訓練。</p>
    <div class="table-wrap"><table class="mini"><thead><tr><th>類別</th><th>注數</th><th>命中</th><th>回報</th><th>狀態</th></tr></thead><tbody>${rows||'<tr><td colspan="5" class="mut">未有已結算推介</td></tr>'}</tbody></table></div>
    ${lg.length?`<p class="small">聯賽層面：${lg.join('；')}</p>`:''}${ls?`<p class="small"><b>AI 記住嘅教訓</b></p><ul class="small">${ls}</ul>`:''}</details>`;}
function pkBuild(){
  if(!DATA||!DATA.markets)return [];const now=Date.now(),end=now+PK.win*3600e3;const out=[];
  ['football','nba'].forEach(sp=>{if(PK.sp!=='all'&&PK.sp!==sp)return;(DATA.markets[sp]||[]).forEach(m=>{const t=+hk(m.utc);if(!(t>now&&t<=end))return;
    const c=m.mkts.filter(r=>r.o&&PRIMS.has(r.pb)&&r.ev!=null&&!(sp==='nba'&&r.m==='讓球')).map(r=>pkBest(m,r));if(!c.length)return;  // NBA 讓分回測只有 49% 命中，唔推
    const ok=r=>!(sp==='football'&&r.m==='大小'&&m.xg&&r.line!=null&&pkOU(m,r)<0.5);  // 比分模型方向相反的大小球不做主推
    const main=c.filter(r=>r.ps>=0.5&&r.ev>0&&ok(r)&&lrnOK(sp,m,r)).sort((a,b)=>b.ev-a.ev)[0];if(!main)return;  // 期望值唔係正數就唔入精選
    const alt=c.filter(r=>r.m!==main.m).sort((a,b)=>b.ev-a.ev)[0]||c.filter(r=>r!==main).sort((a,b)=>b.ev-a.ev)[0];
    const avoid=c.filter(r=>r!==main&&r!==alt).sort((a,b)=>a.ev-b.ev)[0];
    out.push({m,main,alt,avoid,conf:pkConf(main)});});});
  out.sort((a,b)=>b.main.ev-a.main.ev);const L=PK.n?out.slice(0,PK.n):out;
  // AI 否決咗嘅注：唔分配注碼、唔入「今日建議落注」（紙上照記錄，用嚟測試否決準唔準）
  L.forEach(x=>{const X=aiVeto(x.m,x.main);x.veto=!!(X&&X.on);});
  // 資金分配
  const W={'中高':1.3,'中等':1,'偏低':0,'低':0};
  if(PK.mode==='kelly'){L.forEach(x=>{x.stake=x.veto?0:Math.floor(PK.bank*Math.min(0.08,pkKelly(x.main)/4)/10)*10;});}
  else{const tw=L.reduce((a,x)=>a+(x.veto?0:W[x.conf]),0);L.forEach(x=>{x.stake=tw&&!x.veto?Math.floor(PK.bank*Math.min(0.25,W[x.conf]/tw)/10)*10:0;});}
  return L;}
function pkLab(m,r){return recLabel(m,r);}
function pkSafe(){if(!DATA||!DATA.markets)return [];const now=Date.now(),end=now+PK.win*3600e3,out=[];
  ['football','nba'].forEach(sp=>{if(PK.sp!=='all'&&PK.sp!==sp)return;(DATA.markets[sp]||[]).forEach(m=>{const t=+hk(m.utc);if(!(t>now&&t<=end))return;
    m.mkts.filter(r=>r.m==='勝負'&&r.o&&PRIMS.has(r.pb)&&r.ps>=0.7&&r.ev!=null).forEach(r=>out.push({m,r:pkBest(m,r)}));});});
  return out.sort((a,b)=>b.r.ps-a.r.ps);}
function pkNearHTML(L){const N=L.filter(x=>x.main.ev>-0.01&&!x.stake);if(!N.length)return '';const st=Math.max(10,Math.floor(PK.bank*0.01/10)*10);
  return `<div class="pk-safe"><h3>接近打和（娛樂細注）</h3>${N.map(x=>`<div class="ps-row"><div><b>${esc(zh(x.m.home))} vs ${esc(zh(x.m.away))}</b><span>${pkTime(x.m)}　${x.m.sport==='nba'?'NBA':esc(x.m.lg)}</span></div><div class="ps-bet"><b>${esc(pkLab(x.m,x.main))} @${x.main.o.toFixed(2)}${x.main.bk?'（'+esc(x.main.bk)+'）':''}</b><span>勝率 ${fmtP(x.main.ps)}　EV <i class="${x.main.ev>0?'pos':'neg'}">${(x.main.ev>0?'+':'')+(x.main.ev*100).toFixed(1)}%</i></span><span class="mut">想落只宜細注</span></div>${pkActs(x.m,x.main,st)}</div>`).join('')}
  <p class="small mut">期望值喺 −1% 至 +1% 之間，即係長遠大約打和，冇優勢，亦唔計入上面嘅建議。只係俾你想睇波落少少嘅時候有得揀；唔落都冇損失。</p></div>`;}
function pkSafeHTML(){const L=pkSafe(),st=Math.floor(PK.bank*0.03/10)*10;
  const BT={football:'足球同類 3,532 注：命中 79%，平均賠率 1.27，長期回報 −0.4%（約打和）',nba:'NBA 同類 1,780 注：命中 81%，平均賠率 1.21，長期回報 −3.1%（蝕）'};
  if(!L.length)return `<div class="pk-safe"><h3>高勝率穩膽（勝率 70% 或以上）</h3><p class="small mut">未來 ${PK.win} 小時冇勝率 70% 或以上嘅選項。</p></div>`;
  const rows=L.map(({m,r})=>{const nba=m.sport==='nba',okb=!nba&&r.ev>-0.01;const be=(1/r.o*100).toFixed(0);
    return `<div class="ps-row"><div><b>${esc(zh(m.home))} vs ${esc(zh(m.away))}</b><span>${pkTime(m)}　${nba?'NBA':esc(m.lg)}</span></div>
    <div class="ps-bet"><b>${esc(pkLab(m,r))} @${r.o.toFixed(2)}</b><span>勝率 ${fmtP(r.ps)}　要中 ${be}% 先打和　EV <i class="${r.ev>0?'pos':'neg'}">${(r.ev>0?'+':'')+(r.ev*100).toFixed(1)}%</i></span>
    <span class="${okb?'pos':'neg'}">${okb?'可以細注':(nba?'NBA 穩膽回測長期蝕，唔建議':'賠率太低（EV 低過 −1%），唔建議')}</span></div>${okb?pkActs(m,r,st):''}</div>`;}).join('');
  const lose=L.length?(1/(L[0].r.o-1)).toFixed(1):'4';
  return `<div class="pk-safe"><h3>高勝率穩膽（勝率 70% 或以上）</h3>${rows}
   <p class="small">回測：${BT.football}；${BT.nba}。</p>
   <p class="small mut">命中率高唔等於賺錢：賠率 ${L[0].r.o.toFixed(2)} 輸一次，要再贏大約 ${lose} 次先追得返。長期大約打和，唔係穩定利息；馬會賠率通常再低啲，結果會更差。每注只用只宜細注，唔好加注追數。</p></div>`;}
function oddsMove(r){const cur=r.o0||r.o,o1=r.o1;if(!o1||!cur)return null;let path=`${o1.toFixed(2)} → ${cur.toFixed(2)}`;if(r.oh&&r.oh.length>2&&Math.abs(r.oh[r.oh.length-1]-cur)<0.005){let h=r.oh.slice();if(h.length>4)h=[h[0],'…'].concat(h.slice(-2));path=h.map(x=>typeof x==='number'?x.toFixed(2):x).join(' → ');}const ch=cur/o1-1,pc=(ch>0?'+':'')+(ch*100).toFixed(1)+'%',bn=r.bk0?r.bk0+' ':'';
  if(Math.abs(ch)<0.02)return {k:'flat',t:`${bn}賠率平穩：${o1.toFixed(2)} → ${cur.toFixed(2)}`,h:'市場冇乜郁，唔使急。'};
  if(ch<0)return {k:'down',t:`${bn}賠率跌緊：${path}（${pc}）`,h:'市場同模型同一方向，想落就早啲落，遲落通常攞到更低賠率。'};
  return {k:'up',t:`${bn}賠率升咗：${path}（${pc}）`,h:'市場同模型唔同方向，有人知道啲模型唔知嘅嘢（例如傷兵），要小心。'};}
function moveHTML(r,full){const v=oddsMove(r);if(!v)return '';return `<div class="mv mv-${v.k}"><b>${esc(v.t)}</b>${full?`<span>${esc(v.h)}</span><span class="mut">用網站參考嘅主要莊家計，左邊係網站第一次見到嘅賠率，唔一定係開盤價；上面推介用嘅係最好價，所以數字可能唔同。</span>`:`<span>${esc(v.h)}</span>`}</div>`;}
function pkWhy(x){const {m,main:r}=x,nba=m.sport==='nba',pp=r.pp||0,oe=r.ps>0?1+(r.ev+1-r.ps-pp)/r.ps:r.o,be=(1-pp)/oe,d=(r.ps-be)*100,net=Math.abs(oe-r.o)>0.01;
  let s=`融合模型估「${pkLab(m,r)}」勝率 ${fmtP(r.ps)}；賠率 ${r.o.toFixed(2)}${r.bk?'（'+r.bk+'）':''}${net?`，扣佣金後實際約 ${oe.toFixed(2)}`:''}，要 ${fmtP(be)} 先保本，模型${d>=0?'高出':'低過'} ${Math.abs(d).toFixed(1)} 個百分點，所以期望值 ${(r.ev>0?'+':'')+(r.ev*100).toFixed(1)}%。`;
  if(r.pp>0.02)s+=`讓球有走盤保護（走盤機率約 ${fmtP(r.pp)}）。`;
  if(!nba&&r.m==='大小'&&m.xg&&r.line!=null){let po=0;for(let h=0;h<=10;h++)for(let a=0;a<=10;a++)if(h+a>r.line)po+=pkPois(m.xg[0],h)*pkPois(m.xg[1],a);const pp=r.s==='大'?po:1-po;
    if(pp<0.5)s+=`注意：單看預期入球（泊松模型），「${pkLab(m,r)}」只有 ${fmtP(pp)}，方向同主推相反，融合模型主要受盤口影響。`;}
  if(r.ev<=0)s+='期望值不是正數，代表賠率未有足夠補償，只作參考，不建議落注。';
  else if(x.conf==='中等')s+=(r.ev>=0.03?'不過單一模型之間意見不一致，所以注碼要細。':'優勢細，所以注碼要細。');
  return s;}
function pkPoints(x){const {m,main:r}=x,nba=m.sport==='nba',P=[];
  if(!nba){if(m.q&&m.q.tier)P.push(`聯賽回測評級：${m.q.tier}`);if(m.xg)P.push(r.m==='大小'?`模型預計總入球：${(m.xg[0]+m.xg[1]).toFixed(2)}`:`模型預期入球：${zh(m.home)} ${m.xg[0]}，${zh(m.away)} ${m.xg[1]}`);
    const w=m.mkts.filter(z=>z.m==='勝負'&&z.o);if(r.m!=='大小'&&w.length===3)P.push('莊家隱含（主/和/客）：'+w.map(z=>fmtP(z.pm)).join(' / ')+'；融合模型：'+w.map(z=>fmtP(z.ps)).join(' / '));}
  else{P.push(r.m==='大小'?`模型預計總分約 ${m.pred.total.toFixed(1)}`:`模型預計 ${zh(m.home)} ${m.pred.margin>0?'贏':'輸'} ${Math.abs(m.pred.margin).toFixed(1)} 分，總分約 ${m.pred.total.toFixed(1)}`);
    if(m.avail&&r.m!=='大小')P.push(`傷病調整：主隊讓分變動 ${m.avail.adj>0?'+':''}${m.avail.adj.toFixed(1)} 分`);
    if(m.inj){['home','away'].forEach(sd=>{const o=(m.inj[sd]||[]).filter(i=>i.st==='Out').map(i=>i.n).slice(0,4);if(o.length)P.push(`${zh(m[sd])} 缺陣：${o.join('、')}`);});}}
  P.push(`單一模型看好數目：${r.ag}/${r.n}（只作參考，單一模型回測長期虧損）`);
  if(r.ob)P.push(`最高賠率：${r.ob.toFixed(2)}（${r.bb}），期望值 ${(r.evb>0?'+':'')+(r.evb*100).toFixed(1)}%`);
  if(r.m!=='大小'&&m.ai&&m.ai.summary)P.push('AI：'+m.ai.summary);
  if(r.m!=='大小'&&m.ai&&m.ai.dog)P.push(`AI 冷門判斷（${m.ai.dog.s}）：${m.ai.dog.view}，${m.ai.dog.why}`);
  return P;}
function pkScoreTxt(m){if(m.sport==='nba'){const h=(m.pred.total+m.pred.margin)/2,a=m.pred.total-h;return `約 ${Math.round(h)}-${Math.round(a)}`;}if(m.sc&&m.sc.top)return m.sc.top.map(z=>z[0]+'-'+z[1]).join(' / ')+`（3 球或以上 ${Math.round(m.sc.o3*100)}%）`;if(!m.xg)return '—';const o=pkOU(m,{s:'大',line:2.5});return pkScores(m.xg).map(z=>z[0]).join(' / ')+`（3 球或以上 ${Math.round(o*100)}%）`;}
const pkCC=c=>c==='中高'?'c-hi':c==='中等'?'c-mid':'c-lo';
function pkTime(m){const d=hk(m.utc);return `${hkDay(d)} ${hkTime(d)}`;}
const AIS={f:'lean'};
// 合埋 Gemini 同擂台所有 AI 嘅傾向，搵最多 AI 揀嘅一項
function aiCons(m){const a=m.ai;if(!a)return null;const E=aiDedup([['Gemini',a],...Object.entries(a.arena||{})]).E.map(x=>x[1]);const C={};
  E.forEach(v=>{const seen=new Set();(v.lean||[]).forEach(l=>{const k=l.m+'|'+l.s;if(seen.has(k))return;seen.add(k);(C[k]=C[k]||{m:l.m,s:l.s,n:0}).n++;});});
  const T=Object.values(C).sort((x,y)=>y.n-x.n);if(!T.length)return {n:0,t:E.length};return Object.assign({t:E.length},T[0]);}
function aiConsTxt(m){const c=aiCons(m);if(!c||!c.n)return '';const r=aiRow(m,c)||{m:c.m,s:c.s,line:m.ai.ou&&m.ai.ou.line};return `${c.m} ${recLabel(m,r)}（${c.n}/${c.t} 個 AI）`;}
const aiHasLean=m=>{const c=aiCons(m);return c&&c.t>1?c.n>=Math.ceil(c.t/2):(m.ai.lean||[]).length>0;};
function aiAgree(m,v){const a=m.ai;if(!a||!v.x||v.k!=='go')return false;const r=v.x.main;const sd=x=>x.includes('主')?'h':x.includes('客')?'a':x;const hv=x=>x==='勝負'||x==='讓球';return (a.lean||[]).some(l=>(l.m===r.m&&l.s===r.s)||(hv(l.m)&&hv(r.m)&&sd(l.s)===sd(r.s)&&sd(l.s).length===1));}
function aiLeanTxt(m){const a=m.ai;if(!a||!(a.lean||[]).length)return '冇明確傾向';
  return a.lean.map(l=>{const r=aiRow(m,l);return `${l.m} ${recLabel(m,r||{m:l.m,s:l.s,line:a.ou&&a.ou.line})}（信心${l.conf}）`;}).join('、');}
function aiScoreHTML(){const A=(DATA.track||{}).aiscore;if(!A||!A.rows)return '';const U=A.rule||{},stN={on:'使用中',off:'已停用',trial:'試用中',cut:'已停用（慳錢）'};
  const rows=[...A.rows].sort((a,b)=>(a.core?-1:b.core?1:0)||((a.g??9)-(b.g??9))).map(r=>{const g=r.g==null?'未夠場':`${r.g<0?'好過':'差過'}市場 ${Math.abs(r.g).toFixed(3)}（${r.n} 場）`;
    const v=r.vn?`否決 ${r.vn} 注，其中 ${r.vw} 注其實贏；照買會 ${r.vp>=0?'+':''}${r.vp.toFixed(1)} 注（${r.vp<0?'否決幫到手':'否決冇幫到'}）`:`睇過 ${r.pn} 注精選，未否決過`;
    const tag=r.core?'主 AI，唔會停':(r.warn?(r.st==='off'?'':'⚠ 而家計會被停用'):'');
    return `<div class="as-row"><div class="as-top"><b>${esc(r.name)}</b><span class="as-st as-${r.st}">${stN[r.st]||r.st}</span>${tag?`<span class="small ${r.warn?'neg':'mut'}">${tag.replace('⚠ ','')}</span>`:''}</div><div class="small mut">勝負判斷：${g}<br>${v}${r.st==='off'&&r.off?`<br>${r.off.slice(5).replace('-','月')}日停用，${U.OFF_DAYS} 日後自動試用返`:''}${r.st==='trial'?`<br>${r.since.slice(5).replace('-','月')}日開始試用，重新計分`:''}</div>${(r.cal||[]).length?`<details class="small"><summary>校準表（佢講幾多 %，實際發生幾多 %）</summary><table class="mini"><tr><th>佢講</th><th>次數</th><th>平均講</th><th>實際</th></tr>${r.cal.map(c=>`<tr><td>${c.bin}</td><td>${c.n}</td><td>${Math.round(c.say*100)}%</td><td class="${c.n>=20?(Math.abs(c.act-c.say)>.1?'neg':'pos'):'mut'}">${Math.round(c.act*100)}%</td></tr>`).join('')}</table><span class="mut">實際同講嘅差唔多＝校準得好；實際明顯低過講嘅＝過度自信。每格要 20 次或以上先有參考價值。</span></details>`:''}</div>`;}).join('');
  const lg=(A.log||[]).length?A.log.slice(0,10).map(l=>`<li>${l.d.slice(5).replace('-','月')}日　<b>${esc(l.ai)}</b>：${stN[l.from]||l.from} → ${stN[l.to]||l.to}。${esc(l.why||'')}</li>`).join(''):'<li>暫時冇 AI 被停用或者恢復。</li>';
  const gr=(U.RESET?`<p class="small">擂台改版由 ${U.RESET.slice(5).replace('-','月')}日開始，所有 AI 由嗰日起重新計分，之前用唔同方法嘅成績唔計。</p>`:'')+(U.GRACE&&A.day<U.GRACE?`<p class="small">而家係觀察期，${U.GRACE.slice(5).replace('-','月')}日之前唔會自動停用任何 AI，只會標「而家計會被停用」。</p>`:'');
  return `<details class="card as-card"><summary><b>AI 成績表</b>　<span class="small mut">每次更新（約 15 分鐘）重新計；${A.rows.filter(r=>r.st==='off'||r.st==='cut').length?A.rows.filter(r=>r.st==='off'||r.st==='cut').map(r=>r.name).join('、')+' 已停用':'全部使用中'}</span></summary>
  <p class="small mut">勝負判斷：用 log loss 同市場（莊家賠率）比，「好過市場」先算有用。否決：AI 叫你唔好買嘅精選，賽後睇返照買會點。每個 AI 會見到自己嘅成績，用嚟校準。</p>${gr}
  <p class="small mut">自動停用規則：勝負判斷 ${U.N_MIN} 場或以上而平均差過市場 ${U.BAD_LL}，而且否決冇幫到手；或者否決 ${U.V_MIN} 次或以上，而嗰啲注照買反而淨賺 3 注本金或以上（例如否決 10 注、其中大約 7 注其實贏；否決得越多，要求越寬，例如 30 注要淨賺 5.5 注先停）。停用 ${U.OFF_DAYS} 日後自動試用返，試用 ${U.N_MIN} 場合格就恢復。停用嘅 AI 唔會再收費。</p>
  ${rows}${(A.err||[]).length?`<p class="small"><b>否決錯嘅原因（學習員分類）</b></p><ul class="small as-log">${A.err.map(e=>`<li>${esc(e.cat)}：${e.n} 次，走漏 ${e.loss.toFixed(1)} 注本金${e.ex.length?'<br><span class="mut">例如：'+e.ex.map(esc).join('；')+'</span>':''}</li>`).join('')}</ul><p class="small mut">錯得最多、損失最大嗰類會先修。</p>`:'<p class="small mut">否決錯嘅原因：未有（AI 否決錯咗先會有，學習員每日分類一次）。</p>'}
  ${(A.ver||[]).length?`<p class="small"><b>提示詞版本</b>（每次改 AI 嘅指示就自動有新版本，成績分開計）</p><ul class="small as-log">${A.ver.map(v=>`<li>${esc(v.pv)}（${v.d.slice(5).replace('-','月')}日起）：分析咗 ${v.n} 場；否決 ${v.vn} 注${v.vn?`，其中 ${v.vw} 注其實贏，照買 ${v.vp>=0?'+':''}${v.vp.toFixed(1)} 注`:''}</li>`).join('')}</ul>`:''}<p class="small"><b>停用／恢復記錄</b></p><ul class="small as-log">${lg}</ul></details>`;}
function renderAI(){const el=$('#ai-list');if(!el||!DATA||!DATA.markets)return;{const z=$('#ai-score');if(z)z.innerHTML=aiScoreHTML();}renderParlays();
  const T=(DATA.track||{}).arena||[];
  $('#ai-rec').innerHTML=T.length?`<div class="pk-safe"><h3>AI 過往戰績</h3>${T.map(a=>`<div class="ps-row"><div><b>${esc(a.name)}</b><span>已完場 ${a.n} 場${a.n<30?'（樣本太少，未有參考價值）':''}</span></div><div class="ps-bet"><span>首選命中 ${a.hit!=null?fmtP(a.hit):'—'}<small class="mut">（佢估最大機會嘅賽果）</small></span><span class="small mut">跟佢傾向落 ${a.ln} 注${a.lhit!=null?'，中 '+fmtP(a.lhit):''}，回報 ${a.lroi!=null?((a.lroi>0?'+':'')+(a.lroi*100).toFixed(1)+'%'):'—'}</span></div></div>`).join('')}<p class="small mut">要累積到 100 場以上先知 AI 係咪真係幫到手。未夠數之前，唔好單靠 AI 落重注。</p></div>`:'';
  const now=Date.now();let L=[];
  ['football','nba'].forEach(sp=>(DATA.markets[sp]||[]).forEach(m=>{if(!m.ai)return;if(+hk(m.utc)<now-2*3600e3)return;m.sport=sp;L.push({m,v:fxVerdict(m,sp)});}));
  L.sort((a,b)=>hk(a.m.utc)-hk(b.m.utc));
  if(AIS.f==='lean')L=L.filter(x=>aiHasLean(x.m)).sort((x,y)=>(aiCons(y.m).n/aiCons(y.m).t)-(aiCons(x.m).n/aiCons(x.m).t));
  if(AIS.f==='agree')L=L.filter(x=>aiAgree(x.m,x.v));
  if(AIS.f==='dog')L=L.filter(x=>x.m.ai.dog&&x.m.ai.dog.view==='值博');
  if(!L.length){el.innerHTML=`<div class="empty">${AIS.f==='lean'?'暫時冇一半或以上 AI 有同一個傾向嘅場次，可以撳「全部」睇晒。':AIS.f==='all'?'暫時未有 AI 分析（今日精選同冷門會喺開波前 24 小時內自動分析）。':'暫時冇符合嘅場次。'}</div>`;return;}
  el.innerHTML=L.map(({m,v})=>{const a=m.ai,ag=aiAgree(m,v),d=a.dog;
    const badge=ag?'<span class="tg ok">AI 同模型都建議</span>':v.k==='go'?'<span class="tg mut">只係模型建議</span>':(a.lean||[]).length?'<span class="tg mut">只係 AI 有傾向</span>':'';
    return `<article class="aic-card">
      <header><b>${esc(zh(m.home))} <em>vs</em> ${esc(zh(m.away))}</b><span class="pk-meta">${pkTime(m)}　${m.sport==='nba'?'NBA':esc(m.lg)}</span></header>
      <div class="aic-row"><small>AI 共識</small><b>${esc(aiConsTxt(m)||'冇 AI 有傾向')}</b></div>
      <div class="aic-row"><small>Gemini</small><span>${esc(aiLeanTxt(m))}</span></div>
      <div class="aic-row"><small>模型</small><b class="fvk ${v.k}">${esc(v.t)}</b></div>
      ${d?`<div class="aic-row"><small>冷門</small><span>${esc(d.s)}：<b class="${d.view==='值博'?'pos':d.view==='不值博'?'neg':'mut'}">${esc(d.view)}</b></span></div>`:''}
      <div>${badge}</div>
      <p class="aic-sum">${esc(a.summary||'')}</p>
      <details class="fold"><summary>詳細（風險、來源、其他 AI 意見）</summary>${aiBlock(m)}</details>
    </article>`;}).join('');}
function aiPS(m,v,r){const nba=m.sport==='nba';if(r.m==='勝負'){const p=nba?v.ml:v.p3;if(!p)return null;const ix=nba?{主勝:0,客勝:1}:{主勝:0,和:1,客勝:2};return ix[r.s]!=null?p[ix[r.s]]:null;}
  if(r.m==='大小'&&v.ou&&v.ou.line===r.line&&v.ou.over!=null)return r.s==='大'?v.ou.over:1-v.ou.over;return null;}
function aiVotes(m,r){const a=m.ai;if(!a)return null;const E=aiDedup([['Gemini',a],...Object.entries(a.arena||{})]).E;const sd=x=>x.includes('主')?'h':x.includes('客')?'a':x,hv=x=>x==='勝負'||x==='讓球';let y=0,n=0,c=0;const W=[];
  E.forEach(([nm,v])=>{const L=v.lean||[];const p=aiPS(m,v,r);let k;
    if(p!=null&&r.ps!=null&&Math.abs(p-r.ps)<.006&&!v.ind)k='c';
    else if(p!=null&&r.o)k=p*r.o>1?'y':'n';
    else if(L.some(l=>(l.m===r.m&&l.s===r.s)||(hv(l.m)&&hv(r.m)&&sd(l.s||'')===sd(r.s)&&sd(r.s).length===1)))k='y';
    else if(L.some(l=>l.m===r.m||(hv(l.m)&&hv(r.m))))k='n';else k='c';
    if(k==='y')y++;else if(k==='n')n++;else c++;W.push([nm,k,p]);});return {y,n,c,t:E.length,W};}
// AI 新角色：搵模型漏咗嘅事實，只可以否決，唔可以加注
// 馬會要高過「公平價」先抵買（Pinnacle／交易所扣水後嘅勝率）
function fairSrc(m){return m.fair_src==='平均價'?'多莊家平均價':(m.fair_src||'');}
function luHTML(m,r){const Lg=((DATA.track||{}).lineup||{}).log||{},x=Lg[`football|${m.utc}|${m.home}|${m.away}`];if(m.sport!=='football'||!x)return '';
  const side=['主勝','主'].includes(r.s)?'h':['客勝','客'].includes(r.s)?'a':null,f=(t,v)=>`${esc(zh(t))} 冇上 ${v.miss.length} 個主力${v.miss.length?'：'+v.miss.slice(0,5).map(esc).join('、'):''}`;
  const bad=side&&x[side].miss.length>=2;return `<div class="pk-fair small ${bad?'neg':'mut'}">首發已公佈：${f(m.home,x.h)}；${f(m.away,x.a)}${bad?'。你買嗰邊缺咗 2 個或以上主力，要小心':''}</div>`;}
function luSum(){const U=(DATA.track||{}).lineup;if(!U||!U.n_log)return '';const f=(l,x)=>x&&x.n?`${l}：${x.n} 注，中 ${pctS(x.hit)}，回報 ${sgn(x.roi)}`:`${l}：未有`;
  return `<details class="pk-safe fold"><summary><h3>首發測試（決定值唔值得俾錢買傷兵資料）</h3></summary><p class="small mut">用 ESPN 免費數據：開波前約 1 小時首發公佈後，同每隊最近 ${U.rule.NLAST} 場比較，最近 ${U.rule.NLAST} 場正選 ${U.rule.NCORE} 場或以上但今場冇上，就算「主力冇上」。已記錄 ${U.n_log} 場。</p>
  <p class="small">精選入面：${f('買嗰邊缺 2 個或以上主力',U.mine)}；${f('買嗰邊冇乜缺',U.ok)}；${f('對手缺 2 個或以上主力',U.opp)}。</p>
  <p class="small">${U.decision==='useful'?'<b class="pos">結論：主力缺陣資料有用</b>，缺主力嗰組明顯差啲，值得考慮俾錢買早一日知嘅傷兵資料（API-Football 每月 US$19）。':U.decision==='not_useful'?'<b>結論：主力缺陣資料幫唔到手</b>，兩組成績差唔多，唔使俾錢。':`「缺主力」嗰組要夠 30 注先有結論（而家 ${U.mine.n||0} 注）。`}</p></details>`;}
function fairHTML(m,r){if(!r.fo)return '<div class="pk-fair small mut">馬會價：冇 Pinnacle 賠率，對唔到</div>';
  return `<div class="pk-fair small">馬會賠率要 <b class="amber mono">${r.fo.toFixed(2)}</b> 或以上先抵買<span class="mut">（${esc(fairSrc(m))} 公平價；低過就係買貴咗）</span></div>`;}
function aiNone(m){return m&&m.ai&&m.ai.nd?'AI：搵唔到最新消息，今次冇意見':'AI：今次冇分析';}
function aiDedup(E){const S={},D=[],N=[];const out=E.filter(([n,v])=>{if(v.nd){N.push(n);return false;}const p=v.p3||v.ml;if(!p)return true;const k=JSON.stringify(p);if(S[k]){D.push([n,S[k]]);return false;}S[k]=n;return true;});return {E:out,D,N};}
function aiVeto(m,r){const a=m.ai;if(!a||!('flags' in a))return null;const Q=aiDedup([['Gemini',a],...Object.entries(a.arena||{}).filter(([n])=>!['Qwen','Qwen Max','Claude','DeepSeek','GLM'].includes(n))]);const E=Q.E;
  const hit=v=>(v.flags||[]).some(f=>f.ok!==false)&&(v.veto||[]).some(z=>z.m===r.m&&z.s===r.s);const H=E.filter(([,v])=>hit(v));
  const on=E.length>0&&((!a.nd&&hit(a))||2*H.length>=E.length);const w=H.length?(H[0][1].veto||[]).find(z=>z.m===r.m&&z.s===r.s):null;
  const F=[];E.forEach(([,v])=>(v.flags||[]).forEach(f=>{if(F.length<4&&!F.some(g=>g.fact===f.fact))F.push(f);}));
  const C=[];E.forEach(([n,v])=>{if(v.conflict&&C.length<2)C.push(n+'：'+v.conflict);});
  return {on,none:!E.length,n:H.length,t:E.length,why:w?w.why:'',flags:F,late:a.stage==='late'||a.lu,D:Q.D,N:Q.N,C};}
const aiKey=m=>[m.sport,m.utc,m.home,m.away].join('|');
function aiShort(m,r){const X=aiVeto(m,r);
  if(X){if(X.none)return `<div class="pk-ai mut">${aiNone(m)}</div>`;if(X.on)return `<div class="pk-ai"><b class="neg">AI 否決：建議唔買</b> <span class="small">${esc(X.why)}（${X.n}/${X.t} 個 AI）</span></div>`;
    if(r.m==='大小'){const P=ouAIs(m,r).filter(x=>!x.obs).map(x=>x.p);if(P.length){const be=ouBE(r),lo=Math.min(...P),hi=Math.max(...P),y=P.filter(p=>p>be).length;return `<div class="pk-ai"><b class="${2*y>P.length?'pos':2*y<P.length?'neg':'mut'}">AI 估「${esc(recLabel(m,r))}」${fmtP(lo)}${hi-lo>.001?' 至 '+fmtP(hi):''}</b><span class="small mut">，打和要 ${fmtP(be)}</span></div>`;}}
    if(X.flags.length)return `<div class="pk-ai"><b class="amber">AI 發現：</b><span class="small">${esc(X.flags[0].fact)}</span>${X.flags.length>1?`<span class="small mut">（另有 ${X.flags.length-1} 項）</span>`:''}</div>`;
    return '<div class="pk-ai mut">AI 檢查：冇發現模型漏咗嘢</div>';}
const v=aiVotes(m,r);if(!v)return m.sport==='nba'?aiReqHTML(aiKey(m),m,m.utc):'<div class="pk-ai mut">AI：未分析</div>';const k=v.y+v.n;
  if(!k)return '<div class="pk-ai mut">AI：冇獨立意見</div>';const c=v.y>v.n?'pos':v.n>v.y?'neg':'mut';const g=aiChg(m);return `<div class="pk-ai"><b class="${c}">AI：${v.y} 同意、${v.n} 唔同意</b>${v.c?`<span class="small mut">（${v.c} 個冇講呢個盤）</span>`:''}${g&&!g.same?` <span class="amber small">${m.ai.stage==='bed'?'瞓前':'臨場'}改口</span>`:''}</div>`;}
function pkWhy1(x){const t=pkWhy(x),i=t.indexOf('。');return i>0?t.slice(0,i+1):t;}
// 幾個 AI 講同一單新聞：中文字兩兩一組，同之前某條重疊 60% 以上就當重複
function aiFlagDedup(F){const bg=t=>{const c=(t||'').replace(/[^\u4e00-\u9fff]/g,'');const S=new Set();for(let i=0;i<c.length-1;i++)S.add(c.slice(i,i+2));return S;};const K=[];
  return (F||[]).filter(f=>{const b=bg(f.fact);if(!b.size)return true;if(K.some(k=>[...b].filter(x=>k.has(x)).length/b.size>=.6))return false;K.push(b);return true;});}
// 小總結：將每條消息嘅影響換做「主隊淨球數」再加埋（主 +x 或 客 -x 都係對主隊有利）
function aiFlagRng(f){const t=f.rng||'',m=t.match(/(主|客)\s*([+\-−]?\d*\.?\d+)\s*至\s*([+\-−]?\d*\.?\d+)/);if(!m)return null;const n=v=>parseFloat(v.replace('−','-'));let a=n(m[2]),b=n(m[3]);if(m[1]==='客'){a=-a;b=-b;}return [Math.min(a,b),Math.max(a,b)];}
function aiFlagSum(m,F){const R=aiFlagDedup(F).filter(f=>f.ok!==false).map(aiFlagRng).filter(Boolean);if(!R.length)return '';
  const lo=R.reduce((a,r)=>a+r[0],0),hi=R.reduce((a,r)=>a+r[1],0),mid=(lo+hi)/2,f=v=>(v>=0?'+':'')+(+v.toFixed(2)).toString();
  const who=Math.abs(mid)<0.05?'大致打和，冇明顯偏向':mid>0?`偏向主隊（${esc(zh(m.home))}）`:`偏向客隊（${esc(zh(m.away))}）`;
  return `<p class="small"><b>小總結：${who}</b>，以主隊淨球數計大約 ${f(lo)} 至 ${f(hi)} 球${Math.max(Math.abs(lo),Math.abs(hi))<0.2?'，影響好細':''}（${R.length} 條消息加埋）。</p>`;}
// 大細推介專用：只講總入球／總分，唔講主客隊邊個贏
const ouTot=f=>Array.isArray(f.tot)&&f.tot.length===2&&f.tot.every(Number.isFinite)?f.tot:null;
const ouF=v=>(v>=0?'+':'')+(+v.toFixed(2)).toString();
function ouDir(lo,hi,nba){const mid=(lo+hi)/2,e=nba?.5:.05;return Math.abs(mid)<e?'冇明顯偏大或偏小':mid>0?'偏大':'偏小';}
function ouBE(r){const pp=r.pp||0,oe=r.ps>0&&r.ev!=null?1+(r.ev+1-r.ps-pp)/r.ps:r.o;return (1-pp)/oe;}
function ouAIs(m,r){const a=m.ai;if(!a)return [];const E=[['Gemini',a],...Object.entries(a.arena||{}).filter(([n])=>!['Qwen','Qwen Max','Claude','DeepSeek','GLM'].includes(n))].filter(([,v])=>!v.nd);
  return E.map(([n,v])=>({n,p:aiPS(m,v,r),why:v.ou_why||'',obs:!!v.obs})).filter(x=>x.p!=null);}
function ouFlagSum(m,F){const nba=m.sport==='nba',R=aiFlagDedup(F).filter(f=>f.ok!==false).map(ouTot).filter(Boolean);if(!R.length)return '';
  const lo=R.reduce((a,x)=>a+x[0],0),hi=R.reduce((a,x)=>a+x[1],0);
  return `<p class="small"><b>小總結：消息${ouDir(lo,hi,nba)}</b>，總${nba?'分':'入球'}大約 ${ouF(lo)} 至 ${ouF(hi)} ${nba?'分':'球'}（${R.length} 條消息加埋）。</p>`;}
function ouBox(m,r){const nba=m.sport==='nba',be=ouBE(r),A=ouAIs(m,r),t=nba?(m.pred&&m.pred.total):(m.xg?m.xg[0]+m.xg[1]:null),c=p=>p>be?'pos':'neg';
  const why=A.filter(x=>x.why),row=(n,p,x)=>`<tr><td>${n}</td><td class="mono ${c(p)}">${fmtP(p)}</td><td class="${c(p)}">${p>be?'夠':'唔夠'}${x||''}</td></tr>`;
  return `<div class="pkm-box ou-box"><h4>大細重點</h4>${t!=null?`<p>模型預計總${nba?'分':'入球'} <b class="mono">${t.toFixed(nba?1:2)}</b>，盤口 <b class="mono">${r.line}</b></p>`:''}<p>打和要 <b class="mono amber">${fmtP(be)}</b></p>
  <table class="mini"><thead><tr><th></th><th>估「${esc(recLabel(m,r))}」</th><th>夠唔夠打和</th></tr></thead><tbody>${row('模型',r.ps)}${A.map(x=>row(esc(x.n),x.p,x.obs?' <span class="mut">觀察中</span>':'')).join('')}</tbody></table>
  ${why.map(x=>`<p class="small"><b>${esc(x.n)}：</b>${esc(x.why)}</p>`).join('')}${m.ai?`<p class="small mut">${aiWhen(m,m.ai.asof||DATA.markets.ai_asof,m.ai.stage)}${why.length?'':'<br>AI 大細理由要下次分析先有。'}</p>`:'<p class="small mut">AI：未分析'+(nba?'':'')+'</p>'}</div>`;}
function aiVoteHTML(m,r){const ou=r.m==='大小';const X=aiVeto(m,r);const ck=X?`<div class="pk-ai"><b class="${X.on?'neg':X.flags.length?'amber':'mut'}">${X.on?'AI 否決：建議唔買呢注':X.none?aiNone(m):X.flags.length?'AI 發現模型可能漏咗：':'AI 檢查：冇發現模型漏咗嘢'}</b>${X.on&&X.why?`<br><span class="small">${esc(X.why)}（${X.n}/${X.t} 個 AI 否決）</span>`:''}${X.flags.length?(ou?ouFlagSum(m,X.flags):aiFlagSum(m,X.flags)):''}${X.flags.length||X.C.length||X.D.length||X.N.length?`<details class="fold"><summary>AI 消息 ${aiFlagDedup(X.flags).length} 條（撳睇）</summary>`:''}${X.flags.length?'<ul class="small">'+aiFlagDedup(X.flags).map(f=>`<li>${esc(f.fact)}（${ou?(ouTot(f)?`${ouDir(...ouTot(f),m.sport==='nba')}：總${m.sport==='nba'?'分':'入球'} ${ouF(f.tot[0])} 至 ${ouF(f.tot[1])}`:'未有大細影響'):`${esc(f.side)}，影響${esc(f.impact)}${f.rng?'：'+esc(f.rng):''}`}${f.src?'，'+esc(f.src):''}${f.date&&f.date!=='不明'?'，'+esc(f.date):''}）${f.ok===false?' <span class="amber">冇日期或太舊，唔計否決</span>':''}</li>`).join('')+'</ul>':''}${X.C.length?`<div class="small amber">資料有矛盾：${X.C.map(esc).join('；')}</div>`:''}${X.D.length?`<div class="small mut">${X.D.map(([a,b])=>esc(a)+' 同 '+esc(b)).join('、')} 概率完全一樣，當一票計。</div>`:''}${X.N.length?`<div class="small mut">${X.N.map(esc).join('、')} 話資料不足，唔計票。</div>`:''}${X.flags.length||X.C.length||X.D.length||X.N.length?'</details>':''}<span class="small mut">${X.late?'開波前臨場分析（有首發）':'早段分析，未有首發，開波前 1 小時會再查'}。AI 只會叫你唔買，唔會叫你加注。</span></div>`:'';
  if(ou)return ouBox(m,r)+ck;
  return X?ck+`<details class="fold"><summary>各 AI 估嘅勝率（只供參考，唔好跟）</summary>${aiVoteOld(m,r)}</details>`:aiVoteOld(m,r);}
function aiVoteOld(m,r){const v=aiVotes(m,r);if(!v)return '<div class="pk-ai mut">AI：未分析</div>';
  const c=v.y>v.n?'pos':v.n>v.y?'neg':'mut',t=v.y+v.n===0?'AI 冇獨立意見':v.y>v.n?'AI 多數同意':v.n>v.y?'AI 多數唔同意':'AI 意見一半半';
  const who=v.W.map(([nm,k,p])=>`${esc(nm)} ${k==='y'?'同意':k==='n'?'唔同意':'跟模型'}${p!=null?' '+(p*100).toFixed(1)+'%':''}`).join('、');
  return `<div class="pk-ai"><b class="${c}">${t}</b>：${v.y} 個同意、${v.n} 個唔同意${v.c?`、${v.c} 個跟模型`:''}<br><span class="small mut">${who}（保本要 ${r.o?(100/r.o).toFixed(1):'—'}%）</span></div>`;}
function verHTML(P){const V=P.ver,O=P.v1;if(!V)return '';const f=(l,x)=>x&&x.n?`${l} ${x.n} 注，回報 ${sgn(x.roi)}`:`${l} 冇記錄`;
  const g=O&&O.g?Object.entries(O.g).map(([n,v])=>`${n} 差過市場 ${v.toFixed(3)}`).join('、'):'';
  return `<p class="small pk-aisum"><b>而家用緊新版 ${V.v}（${V.from.slice(5).replace('-','月')}日起）</b>：${V.chg.join('；')}。之後命中率、回報、log loss、否決表現只用新版數據判斷。</p>`+(O?`<p class="small mut pk-aisum">舊版 ${O.v}（${O.span||O.from}）只作對照，唔加埋：${f('被否決',O.veto)}；${f('冇否決',O.pass_)}${g?`。各 AI 勝負機會率：${g}`:''}${O.arena_ll?`。擂台 ${O.arena_ll.n} 場 log loss ${O.arena_ll.arena}，市場 ${O.arena_ll.mkt}`:''}。12月27日檢討會新舊並排比較。</p>`:'');}
function pkAiSum(){const P=(DATA.track||{}).pkai;if(!P)return '';const f=(l,x)=>x&&x.n?`${l} ${x.n} 注，命中 ${pctS(x.hit)}，回報 ${sgn(x.roi)}`:`${l} 未有結果`;
  return verHTML(P)+`<p class="small mut pk-aisum">新版 v2 AI 否決（12月14日改版起）：${f('被否決',P.veto)}；${f('冇否決',P.pass)}。被否決要夠 50 注先知準唔準，詳細睇「更多 › 結論總覽」。</p>`+(P.sup?`<p class="small mut pk-aisum">AI 意見分三組（12月14日改版起：主 AI＋GPT Astra＋GPT，之前嘅唔計）：${f('支持',P.sup)}；${f('冇表態',P.neu)}；${f('多數反對',P.opp)}。每組要夠 50 注先比較得到。</p>`:'')+xpHTML(P.xp,P.xp_ll);}
let REVS=null,REVp=null;
function loadRevs(){if(!REVp)REVp=(async()=>{try{const r=await fetch(DBASE+'reviews.json?t='+Math.floor(Date.now()/600000),{cache:'no-store'});if(!r.ok)throw 0;REVS=await r.json();}catch(e){try{const r=await fetch('reviews.json');REVS=r.ok?await r.json():[];}catch(e2){REVS=[];}}return REVS;})();return REVp;}
function revPickStr(v,p){const m={home:v.home,away:v.away,sport:v.sp};return p.m+' '+recLabel(m,p).replace(zh(v.home),v.home).replace(zh(v.away),v.away);}
function myReviews(){if(!REVS||!REVS.length)return [];const legs=[];
  BETS.forEach(b=>{if(b.status==='待定')return;let L=[];if(b.kind==='parlay'){try{L=JSON.parse(b.legs||'[]');}catch(e){}}else L=[{match:b.match,pick:b.pick}];L.forEach(l=>legs.push(l));});
  const norm=t=>String(t||'').replace(/\s+/g,' ').trim().toLowerCase();
  const out=[];REVS.forEach(v=>{const mk=norm(v.home+' vs '+v.away);const mine=legs.filter(l=>norm(l.match)===mk);if(!mine.length)return;
    const want=new Set(mine.map(l=>norm(l.pick)));let ps=v.picks.filter(p=>want.has(norm(revPickStr(v,p))));
    // 盤口線唔同（例如你買 大 2.5/3、模型檢討 大 2.5）：同一盤口同一邊就用模型嗰條檢討，註明你買嘅線
    const nl=t=>norm(t).replace(/[+\-−]?\d+(\.\d+)?(\/[+\-−]?\d+(\.\d+)?)?/g,'').replace(/\s+/g,' ').trim();
    const nm=t=>nl(t).replace(/^(勝負|大小|讓球)\s*/,'').replace(/\s+/g,'');
    mine.filter(l=>!ps.some(p=>norm(revPickStr(v,p))===norm(l.pick))).forEach(l=>{const p=v.picks.find(p=>nm(revPickStr(v,p))===nm(l.pick)&&!ps.includes(p));if(p){const n=(String(l.pick).match(/\d+(\.\d+)?(\/\d+(\.\d+)?)?/)||[''])[0],same=n===''||(p.line!=null&&n===String(Math.abs(p.line)));ps.push(Object.assign({},p,same?{}:{mine:l.pick}));}});
    const bs=BETS.filter(b=>b.kind!=='parlay'&&norm(b.match)===mk&&(b.status==='贏'||b.status==='輸'));
    out.push({v,picks:ps,unk:ps.length?[]:mine.map(l=>l.pick),w:bs.filter(b=>b.status==='贏').length,l:bs.filter(b=>b.status==='輸').length});});return out;}
function reviewHTML(list){if(!list||!list.length)return '';
  const TC={'運氣':'rv-luck','模型估錯':'rv-bad','正常波動':'rv-mid','中得穩陣':'rv-ok','中得有啲運氣':'rv-ok','中咗':'rv-ok'};
  const LJ=((DATA.track||{}).learner||{}).judge||{},L=list.flatMap(x=>x.picks.filter(p=>p.pnl<0).map(p=>((LJ[[x.v.sp,x.v.utc,x.v.home,x.v.away,p.m,p.s].join('|')]||{}).v)||p.tag)),cnt=t=>L.filter(g=>g===t).length;
  const SB=(BETS||[]).filter(b=>b.kind!=='parlay'&&(b.status==='贏'||b.status==='輸')&&b.prob>0),ew=SB.reduce((a,b)=>a+b.prob,0),aw=SB.filter(b=>b.status==='贏').length;
  const exp=SB.length?`<p class="small"><b>你落過 ${SB.length} 注已完場：模型賽前估平均會中 ${ew.toFixed(1)} 注，實際中咗 ${aw} 注</b>${Math.abs(aw-ew)<=Math.max(1,Math.sqrt(ew*(1-ew/SB.length)))?'，同預期差唔多，即係模型冇失準，輸嗰啲係本身估咗會輸嘅部分':aw<ew?'，比預期少，要再觀察多啲注先知係唔係模型問題':'，比預期多，有少少運氣'}。</p>`:'';
  const top=exp+(L.length?`<p class="small">你最近輸咗 ${L.length} 注：運氣 ${cnt('運氣')}、正常波動 ${cnt('正常波動')}、模型估錯 ${cnt('模型估錯')}。「模型估錯」係指嗰場推介嗰邊踢得差過對手，單場唔代表模型壞；同一類情況重複出現先要改。</p>`:'');
  const nba=v=>v.sp==='nba',S=(v,k)=>`${esc(v.st.h[k]??'—')} : ${esc(v.st.a[k]??'—')}`;
  const rows=list.map(({v,picks,unk,w,l})=>{const m={home:v.home,away:v.away,sport:v.sp};
    const st=nba(v)?[['命中率 %','fieldGoalPct'],['三分 %','threePointFieldGoalPct'],['籃板','totalRebounds'],['失誤','turnovers']]:[['射門','totalShots'],['射正','shotsOnTarget'],['角球','wonCorners'],['控球 %','possessionPct'],['撲救','saves']];
    const ps=picks.map(p=>`<div class="rv-p"><span class="rv-r ${p.pnl>0?'pos':p.pnl<0?'neg':'mut'}">${p.pnl>0?'贏':p.pnl<0?'輸':'走盤'}</span><b>${esc(p.m)} ${esc(recLabel(m,p))}</b><span class="small mut">模型 ${Math.round(p.ps*100)}%</span><span class="rv-t ${TC[p.tag]||'rv-mid'}">${esc(p.tag)}</span>${p.mine?`<p class="small mut">你買嘅係「${esc(p.mine)}」，盤口線唔同，用模型「${esc(p.m)} ${esc(recLabel(m,p))}」嚟檢討</p>`:''}<p class="small">${esc(p.why)}</p>${(()=>{const J=(((DATA.track||{}).learner||{}).judge||{})[[v.sp,v.utc,v.home,v.away,p.m,p.s].join('|')];return J?`<p class="small"><b>學習員判斷：${esc(J.v)}</b>　${esc(J.why)}</p>`:'';})()}</div>`).join('')+(unk.length?`<p class="small mut">你買咗：${unk.map(esc).join('、')}（呢個盤口冇自動檢討，可以參考下面嘅技術統計）</p>`:'');
    const gl=(v.ev||[]).length?`<p class="small mut">${v.ev.map(e=>esc(e[0]+' '+(e[1].includes('Red')?'紅牌':'入球')+'：'+e[2])).join('<br>')}</p>`:'';
    const ai=v.ai?`<div class="rv-ai"><b>AI 檢討（模型推介）：</b>${esc(v.ai.why)}${v.ai.lesson?`<br><span class="mut">下次留意：${esc(v.ai.lesson)}</span>`:''}</div>`:'';
    const lost=l!=null?l>0:picks.some(p=>p.pnl<0);
    return `<details class="rv${lost?' lost':''}"><summary><b>${esc(zh(v.home))} ${v.res[0]} : ${v.res[1]} ${esc(zh(v.away))}</b><span class="small mut">${pkTime({utc:v.utc})}　${nba(v)?'NBA':esc(v.lg)}　${w??picks.filter(p=>p.pnl>0).length} 贏 ${l??picks.filter(p=>p.pnl<0).length} 輸</span></summary>${ps}
      <table class="mini rv-st"><thead><tr><th></th><th>${esc(zh(v.home))} : ${esc(zh(v.away))}</th></tr></thead><tbody>${st.filter(([,k])=>v.st.h[k]!=null).map(([n,k])=>`<tr><td>${n}</td><td class="mono">${S(v,k)}</td></tr>`).join('')}</tbody></table>${gl}${ai}</details>`;}).join('');
  return `<details class="pk-safe fold rv-box" open><summary><h3>賽後檢討（你買過嘅）　${list.length} 場</h3></summary><p class="small mut">只檢討你記錄咗、已經完場嘅注，用 ESPN 技術統計睇點解贏／輸。保留最近 7 日。</p>${top}${rows}</details>`;}
async function renderMyRev(){const el=$('#log-review');if(!el)return;await loadRevs();el.innerHTML=reviewHTML(myReviews())+learnHTML()+clvHTML()+elHTML()+learnerHTML();}
function pkParl(L){return '';/* 串關已停用 */const G=L.filter(x=>x.main.ev>0&&x.main.ps>=0.5).map(x=>({m:x.m,r:x.main}));const C=[];
  if(G.length>=2)C.push(['精選 2 串 1','今日精選頭兩注（期望值正數、勝率 50% 以上）。',G.slice(0,2)]);
  if(G.length>=3)C.push(['精選 3 串 1','今日精選頭三注。',G.slice(0,3)]);
  const N=G.filter(x=>x.m.sport==='nba'),F=G.filter(x=>x.m.sport!=='nba');
  if(PK.sp==='all'&&N.length&&F.length)C.push(['足球＋NBA 2 串 1','足球同 NBA 各揀最好一注。',[F[0],N[0]]]);
  if(!C.length)return '';const cards=C.map(([t,n,l])=>({html:parlayCard(t,n,l,'今日精選'),legs:l}));window._PKP=cards;
  return `<div class="pk-safe pk-parl"><h3>今日精選串關</h3><p class="small mut">串關要每關都中，合併勝率一定低過 50%，例如兩關各 60% 合埋只有 36%。期望值正數唔代表大機會中，只宜細注；撳「全部加入」會放入「我的記錄」嘅串關籃，記錄後會自動結算。</p>${cards.map(c=>c.html).join('')}</div>`;}
function pkParlBind(){const cards=window._PKP||[];$$('#pk-body .pk-parl .pcard').forEach((pc,i)=>{const b=pc.querySelector('.addpar');if(!b||!cards[i])return;b.addEventListener('click',e=>{cards[i].legs.forEach(({m,r})=>BASKET.push({date:hkDate(hk(m.utc)),sport:m.sport==='nba'?'NBA':'足球',match:m.home+' vs '+m.away,pick:r.m+' '+recLabel(m,r).replace(zh(m.home),m.home).replace(zh(m.away),m.away),odds:r.o,status:'待定'}));e.target.textContent='已加入，請到「我的記錄」確認';updFab();});});}
let _PKA=[];
function pkActs(m,r,stake){const i=_PKA.push({m,r,stake})-1;return `<div class="ra pk-acts"><button type="button" class="pa-log" data-a="${i}">記錄此注</button><button type="button" class="pa-add" data-a="${i}">加入串關</button></div>`;}
function pkAct(e){e.stopPropagation();e.preventDefault();const b=e.currentTarget,it=_PKA[+b.dataset.a];if(!it)return;const {m,r,stake}=it;
  const pick=r.m+' '+recLabel(m,r).replace(zh(m.home),m.home).replace(zh(m.away),m.away);
  if(b.classList.contains('pa-add')){BASKET.push({date:hkDate(hk(m.utc)),sport:m.sport==='nba'?'NBA':'足球',match:m.home+' vs '+m.away,pick,odds:r.o,status:'待定',p:r.ps});b.textContent='已加入（'+BASKET.length+'）';updFab();setTimeout(()=>b.textContent='加入串關',1600);return;}
  $('#b-date').value=hkDate(hk(m.utc));$('#b-sport').value=m.sport==='nba'?'NBA':'足球';$('#b-match').value=m.home+' vs '+m.away;$('#b-pick').value=pick;$('#b-odds').value=r.o;$('#b-stake').value='';$('#b-prob').value=r.ps!=null?(r.ps*100).toFixed(1):'';setTab('log');openBF();}
// 跌出榜：曾經入過今日精選頭 6 名（期望值正數），之後跌出咗
// 由一場比賽同一個選項砌返完整分析（同上面精選一樣）
let _PKD=[];
function pkFullX(m,r0){const c=m.mkts.filter(r=>r.o&&PRIMS.has(r.pb)&&r.ev!=null).map(r=>pkBest(m,r));const main=c.find(r=>r.m===r0.m&&r.s===r0.s&&r.line===r0.line)||pkBest(m,r0);
  const alt=c.filter(r=>r.m!==main.m).sort((a,b)=>b.ev-a.ev)[0]||null;const avoid=c.filter(r=>r!==main&&r!==alt).sort((a,b)=>a.ev-b.ev)[0]||null;return {m,main,alt,avoid,conf:pkConf(main)};}
function pkFullBtn(m,r){const i=_PKD.push([m,r])-1;return `<button type="button" class="pa-full" data-d="${i}">睇完整分析 ›</button>`;}
function pkFindM(x){const L=(DATA.markets||{})[x.sp]||[];const m=L.find(z=>z.utc===x.utc&&z.home===x.home&&z.away===x.away);if(m)m.sport=x.sp;return m||null;}
function pkDropHTML(){const cur=new Set(pkBuild().map(x=>`${x.m.sport}|${x.m.utc}|${x.m.home}|${x.m.away}`));const L=((DATA&&DATA.pk_drop)||[]).filter(x=>+new Date(x.utc)>Date.now()&&(PK.sp==='all'||PK.sp===x.sp)&&!cur.has(x.k));if(!L.length)return '';
  const ev=v=>v==null?'—':`<i class="${v>0?'pos':'neg'}">${v>0?'+':''}${(v*100).toFixed(1)}%</i>`;
  return `<details class="pk-safe fold pk-drop"><summary><h3>跌出榜（之前有推介）　${L.length} 場</h3></summary><p class="small mut">呢啲場次早前入過頭 6 名，之後因為賠率或者勝率變咗、或者被其他更抵嘅場次擠出而跌出（仲喺上面精選入面嘅唔會再喺度出現）。唔代表唔睇好，只係而家個價冇咁抵。早前已經用較高賠率買咗係好事；未買就唔好追低價。</p>${L.map(x=>{const m={sport:x.sp,home:x.home,away:x.away},r={m:x.m,s:x.s,line:x.line};const t=hk(x.utc);
    return `<div class="ps-row"><div><b>${esc(zh(x.home))} vs ${esc(zh(x.away))}</b><span>${hkDay(t)} ${hkTime(t)}　${x.sp==='nba'?'NBA':esc(x.lg||'')}</span></div><div class="ps-bet"><b>${esc(recLabel(m,r))}</b><span>之前（${x.in?hkTime(hk(x.in.replace(/Z$/,':00Z'))):''}）：賠率 ${x.o0.toFixed(2)}　勝率 ${fmtP(x.ps0)}　EV ${ev(x.ev0)}</span><span>而家（${DATA.generated_at?hkTime(hk(DATA.generated_at)):''}）：賠率 ${x.o!=null?x.o.toFixed(2):'—'}　勝率 ${x.ps!=null?fmtP(x.ps):'—'}　EV ${ev(x.ev)}</span>${x.why&&x.why.length?`<span class="mut">原因：${esc(x.why.join('；'))}</span>`:''}</div>${(()=>{const mm=pkFindM(x),rr=mm&&mm.mkts.find(z=>z.m===x.m&&z.s===x.s&&z.line===x.line);return mm&&rr?`<div class="ra pk-acts">${pkFullBtn(mm,rr)}</div>`:'';})()}</div>`;}).join('')}</details>`;}
function pkFullBind(){$$('#pk-body .pa-full').forEach(b=>b.addEventListener('click',e=>{e.stopPropagation();const d=_PKD[+b.dataset.d];if(d)pkDetail(pkFullX(d[0],d[1]),null);}));}
function pkFold(h){if(!h)return '';const n=(h.match(/class="ps-row"/g)||[]).length;
  h=h.replace('<div class="pk-safe"><h3>','<details class="pk-safe fold"><summary><h3>').replace('</h3>',`${n?'　'+n+' 場':'　冇'}</h3></summary>`);
  const k=h.lastIndexOf('</div>');return h.slice(0,k)+'</details>'+h.slice(k+6);}
// 「今日只揀呢幾注」：足球、模型勝率 55% 或以上、期望值正數、賠率 2.5 以下、AI 冇否決、唔低過公平價；最多 3 注
const SH={ps:.55,omax:2.5,n:3};
function shortOK(m,r){if(m.sport!=='football'||!r||!r.o||(r.ps||0)<SH.ps||(r.ev||0)<=0||r.o>SH.omax)return false;const X=aiVeto(m,r);if(X&&X.on)return false;if(r.fo&&r.o<r.fo)return false;return true;}
// 今日一場（12/20 起）：後台 pk_drop.py 揀同鎖定，最多 2 場
function oneHTML(){const O=DATA.one;if(!O)return '';const N=O.now||[],R=O.rec||{},lab=v=>pkLab({home:v.home,away:v.away,sport:v.sp},v);
  const fb=v=>{const m=((DATA.markets||{})[v.sp]||[]).find(x=>x.utc===v.utc&&x.home===v.home&&x.away===v.away),r=m&&m.mkts.find(z=>z.m===v.m&&z.s===v.s&&z.line===v.line);return r?pkFullBtn(m,r):'';};
  const row=v=>{const ai=v.ai_now||[];const dn=v.o_now&&v.o_now<v.o-.005;return `<div class="pv-row"><div><b>${esc(zh(v.home))} vs ${esc(zh(v.away))}</b><span>${pkTime(v)}　${v.sp==='nba'?'NBA':esc(v.lg||'')}</span></div><div class="pv-bet"><b>${esc(v.m)}：${esc(lab(v))}</b><span>勝率 ${Math.round(v.ps*100)}%　賠率 ${v.o.toFixed(2)} 或以上${v.bk?'（'+esc(v.bk)+'）':''}${v.fo?`　馬會要 ${v.fo.toFixed(2)}`:''}</span>${dn?`<span class="amber small">賠率已跌到 ${v.o_now.toFixed(2)}，低過就唔好落</span>`:''}${v.no?`<span class="neg small">${ai[0]==='bad'?esc(ai[1]):esc(v.no)}，建議唔落</span>`:''}<span class="small mut">${(v.ck_now||v.ck||[]).map(c=>`${c[1]?'✓':'✗'} ${esc(c[2])}`).join('　')}</span>${fb(v)}</div></div>`;};
  const rec=R.n?`至今 ${R.n} 注，中 ${R.win}${R.push?`、走 ${R.push}`:''}，${R.pnl>=0?'賺':'蝕'} ${Math.abs(R.pnl).toFixed(1)} 注本金（回報 ${sgn(R.pnl/R.n)}）`:'新規則 12/22 晚開始記錄，未有結果';
  const R1=O.rec1||{},old=R1.n?`舊規則（分開計）${R1.n} 注中 ${R1.win}。`:'',g=O.night||{},hn=new Date(Date.now()+288e5),nd=new Date(+hn-(hn.getUTCHours()<11?864e5:0)).toISOString().slice(0,10);
  const nt=g.t&&g.d===nd?`今晚最後檢查：${hkTime(hk(g.t.replace(/Z$/,':00Z')))} 已完成`:'今晚最後檢查：9 點半後出，會通知你';
  return `<div class="pk-verdict ${N.length&&N.every(v=>v.no)?'no':'go'} pk-short"><h2>${N.some(v=>!v.no)?`今日一場：${N.filter(v=>!v.no).length} 注`:N.length?'今日一場：冇（原本揀咗嗰注唔再合條件）':'今日一場：冇'}</h2>${N.length?N.map(row).join(''):'<p>今日冇一場夠晒條件，唔落都得。</p>'}<p class="small"><b>${nt}</b></p><p class="small mut">勝率 55%+、賠率 1.70–2.50、AI 冇否決，再要模型一致、市場同向、AI 支持（兼冇壞消息）三樣中兩樣。${rec}。${old}</p></div>`;}
// 已開波嘅精選：開波後到大約完場（足球 115 分鐘、NBA 150 分鐘）
function pkLiveHTML(){return '<div class="fw-box"></div>';}  // 走地跟進卡由 follow.js 畫
// 開波後都搵得返賽前分析：先搵而家資料，冇賠率就用開波前快照
function pkSnap(k){const [sp,utc,home,away]=k.split('|');const m=pkFindM({sp,utc,home,away});if(m&&m.mkts.some(r=>r.o))return m;const f=((DATA||{}).pk_full||{})[k];if(f){f.sport=sp;return f;}return null;}
window.APPLIVE={zh,lab:v=>pkLab({home:v.home,away:v.away,sport:v.sp},v),snap:pkSnap,
  best:m=>m.mkts.filter(r=>r.o&&PRIMS.has(r.pb)&&r.ev!=null&&(r.ps||0)>=.5).map(r=>pkBest(m,r)).sort((a,b)=>b.ev-a.ev)[0]||null,
  open:(k,p)=>{const m=pkSnap(k);if(!m)return false;const r=(p&&m.mkts.find(z=>z.o&&z.m===p.m&&z.s===p.s&&z.line===p.line))||window.APPLIVE.best(m)||m.mkts.find(z=>z.o);if(!r)return false;pkDetail(pkFullX(m,r),null);return true;}};
function shortHTML(L){const S=L.filter(x=>shortOK(x.m,x.main)).sort((a,b)=>b.main.ps-a.main.ps).slice(0,SH.n);
  const R=Object.values((DATA.track||{}).pkday||{}).flat().filter(z=>z[0].startsWith('football')&&z[7]!=null&&z[5]>=SH.ps&&z[4]<=SH.omax&&!(z.length>11&&z[11]));
  const n=R.length,w=R.filter(z=>z[7]>0).length,p=R.reduce((a,z)=>a+z[7],0);
  const rec=n?`呢套揀法至今（過往精選照計）：${n} 注，中 ${w} 注，${p>=0?'賺':'蝕'} ${Math.abs(p).toFixed(1)} 注本金（回報 ${sgn(p/n)}）。樣本仲細，要 100 注先有說服力。`:'呢套揀法未有結果。';
  return `<div class="pk-verdict go pk-short"><h2>${S.length?`唔知點揀？今日只揀呢 ${S.length} 注`:'唔知點揀？今日只揀：冇'}</h2>${S.length?S.map(x=>`<div class="pv-row"><div><b>${esc(zh(x.m.home))} vs ${esc(zh(x.m.away))}</b><span>${pkTime(x.m)}　${esc(x.m.lg)}</span></div><div class="pv-bet"><b>${esc(x.main.m)}：${esc(pkLab(x.m,x.main))}</b><span>勝率 ${Math.round(x.main.ps*100)}%　賠率 ${x.main.o.toFixed(2)}${x.main.fo?`（馬會要 ${x.main.fo.toFixed(2)} 或以上）`:''}</span></div></div>`).join(''):'<p>今日冇一注夠晒條件，唔落都得。</p>'}
  <p class="small">條件：只揀足球；模型勝率 55% 或以上；賠率 2.5 以下（唔買冷門）；AI 冇否決；馬會賠率唔低過公平價。按勝率排，最多 ${SH.n} 注，每注同一個金額。下面其他精選、跌出榜、冷門都可以唔理。所有測試嘅結論集中喺「更多 › 結論總覽」。</p><p class="small mut">${rec}</p></div>`;}
// 上網試驗（12/14 起）：只睇新聞／只睇數據／兩樣一齊，各自否決嘅精選賽後點
const XPN={news:'只睇新聞',data:'只睇數據',both:'兩樣一齊'};
function xpN(X){X=X||{};return Math.min(...['news','data','both'].map(a=>((X[a]||{}).veto||{}).n||0));}
function xpA(X){X=X||{};const f=v=>v&&v.n?`${v.n} 注，中 ${pctS(v.hit)}，回報 ${sgn(v.roi)}${v.clv!=null?'，賠率變動 '+sgn(v.clv):''}`:'未有';
  return ['news','data','both'].map(a=>`${XPN[a]}：否決 ${f((X[a]||{}).veto)}；冇否決 ${f((X[a]||{}).pass)}`).join('<br>');}
function xpR(X){const g=a=>{const v=(X[a]||{}).veto||{},p=(X[a]||{}).pass||{};return (p.roi??0)-(v.roi??0);};const b=['news','data','both'].sort((a,c)=>g(c)-g(a));
  return g(b[0])>.05?`${XPN[b[0]]}最準（被佢否決嘅注明顯差過冇否決嘅）`:'三組都唔準：否決冇幫到手，可以考慮減少 AI';}
function xpHTML(X,L){if(!X||!Object.keys(X).length)return '<p class="small mut pk-aisum">上網試驗（12月14日起）：分三組否決精選，「只睇新聞」、「只睇數據」、「兩樣一齊」。未有完場結果。</p>';
  return `<p class="small mut pk-aisum"><b>上網試驗（12月14日起）</b><br>${xpA(X)}${xpLL(L)}<br>12月27日檢討一次：否決有幾多次就報幾多次，唔夠數就照講未夠。被否決嘅注回報要低過冇否決最少 10 個百分點，兼睇賠率變動同注數，先算新聞有用；log loss 每組夠 100 場先比較。「賠率變動」正數＝分析嗰陣嘅賠率好過收盤；被否決嘅注如果係負數，即係市場之後都唔睇好，否決有道理。</p>`;}
function xpLL(L){if(!L||!L.both||!L.both.n)return '<br>勝負準確度（log loss，越低越準）：未有完場結果。';return `<br>勝負準確度（log loss，越低越準，${L.both.n} 場）：只睇數據 ${L.data.ll?.toFixed(3)}；兩樣一齊 ${L.both.ll?.toFixed(3)}；市場 ${L.mkt.ll?.toFixed(3)}${L.both.n<100?'（未夠 100 場）':''}`;}
// 結論總覽：所有測試集中一頁
function renderSum(){const el=$('#sum-body');if(!el||!DATA)return;const T=DATA.track||{},P=T.pkai||{},U=T.lineup||{},A=T.aiscore||{},V=T.verdict||{},W=(T.learner||{}).aiw||{};
  const r=(x)=>x&&x.n?`${x.n} 注，中 ${pctS(x.hit)}，回報 ${sgn(x.roi)}`:'未有';
  const SR=Object.values(T.pkday||{}).flat().filter(z=>z[0].startsWith('football')&&z[7]!=null&&z[5]>=SH.ps&&z[4]<=SH.omax&&!(z.length>11&&z[11])),sn=SR.length,sp=SR.reduce((a,z)=>a+z[7],0),sw=SR.filter(z=>z[7]>0).length;
  const vb=Object.entries(V).filter(([,v])=>v.n).sort((a,b)=>b[1].n-a[1].n)[0];const vd=Object.entries(V).filter(([,v])=>v.st&&v.st!=='wait');
  const ar=A.rows||[],aoff=ar.filter(x=>x.st==='off'||x.st==='cut'),awarn=ar.filter(x=>x.warn&&x.st!=='off'),an=Math.max(0,...ar.filter(x=>!x.core).map(x=>x.n||0));
  const I=[
   (()=>{const O=(DATA.one||{}).rec||{},n=O.n||0;return {q:'照「今日一場」落注，長遠賺唔賺？',a:n?`${n} 注，中 ${O.win} 注，${O.pnl>=0?'賺':'蝕'} ${Math.abs(O.pnl).toFixed(1)} 注本金`:'新規則 12/22 晚開始記錄，未有',n,need:60,done:n>=60,res:n>=60?(O.pnl>0?'賺：繼續照呢套揀':'蝕：要改揀法'):'',todo:'照住落，每注同金額',where:'今日精選最頂'};})(),
   {q:'上網搵資料定 AI 分析，邊樣否決得準啲？',a:(xpA(P.xp)+xpLL(P.xp_ll)).replace(/<br>/g,'；').replace(/^；/,''),n:((P.xp_ll||{}).both||{}).n||0,need:100,done:(((P.xp_ll||{}).both||{}).n||0)>=100,res:(((P.xp_ll||{}).both||{}).n||0)>=100?xpR(P.xp):'',todo:'12月27日檢討一次；未夠數之前三組照記錄，唔改做法',where:'更多 › 結論總覽'},
   {q:'AI 支持、冇表態、多數反對，邊組回報好啲？',a:`支持 ${r(P.sup)}；冇表態 ${r(P.neu)}；多數反對 ${r(P.opp)}`,n:Math.min((P.sup||{}).n||0,(P.opp||{}).n||0),need:50,done:Math.min((P.sup||{}).n||0,(P.opp||{}).n||0)>=50,res:Math.min((P.sup||{}).n||0,(P.opp||{}).n||0)>=50?(((P.sup||{}).roi??0)>((P.opp||{}).roi??0)+.05?'支持組明顯好過多數反對組：AI 意見有用':'兩組差唔多：AI 意見未見有用'):'',todo:'未夠樣本之前，「冇人否決」唔等於 AI 支持，唔好因此加注',where:'精選回顧「AI 意見分三組」'},
   {q:'AI 否決（叫你唔好買）準唔準？',a:`被否決 ${r(P.veto)}；冇否決 ${r(P.pass)}`,n:(P.veto||{}).n||0,need:50,done:((P.veto||{}).n||0)>=50,res:((P.veto||{}).n||0)>=50?(((P.veto||{}).roi??0)<((P.pass||{}).roi??0)-.05?'準：AI 否決嘅注真係差啲，聽佢':'唔準：唔使理 AI 否決'):'',todo:'AI 否決咗就唔好買（系統已經自動剔走）',where:'精選卡「AI 檢查」'},
   {q:'邊個 AI 有用？',a:aoff.length?`已停用：${aoff.map(x=>x.name).join('、')}`:awarn.length?`表現差（觀察中）：${awarn.map(x=>x.name).join('、')}`:'全部使用中',n:an,need:(A.rule||{}).N_MIN||40,done:aoff.length>0,res:aoff.length?`已停用 ${aoff.length} 個（${aoff.filter(x=>x.st==='cut').length?'你批准慳錢停用':'系統自動停用'}）`:'',todo:'唔使做嘢；擂台只留 GPT Astra 同 GPT，其他 AI 每月 20 號起輪換挑戰，只作觀察',where:'更多 › AI 分析 › AI 成績表'},
   {q:'主力冇上嘅資料值唔值得俾錢買？',a:`缺主力 ${r(U.mine)}；冇乜缺 ${r(U.ok)}`,n:(U.mine||{}).n||0,need:30,done:U.decision&&U.decision!=='wait',res:U.decision==='useful'?'值得：考慮俾 US$19／月':U.decision==='not_useful'?'唔值得：唔使俾錢':'',todo:'唔使做嘢，等結論',where:'今日精選最底「首發測試」'},
   {q:'模型邊類盤口真係有優勢？',a:vd.length?vd.map(([k,v])=>`${k.replace('football|','足球 ').replace('nba|','NBA ')}：${v.st}`).join('；'):vb?`最多注係 ${vb[0].replace('football|','足球 ').replace('nba|','NBA ')}：${r(vb[1])}`:'未有',n:vb?vb[1].n:0,need:100,done:vd.length>0,res:vd.length?'有結果，睇模型數據':'',todo:'唔使做嘢',where:'更多 › 數據'},
   {q:'模型應唔應該參考 AI 估嘅勝率？',a:W.n?`改版 AI 由 12月14日起試咗 ${W.n} 場，最佳權重 ${W.w_best??0}（0 即係唔用）`:'未有',n:W.n||0,need:W.need||150,done:!!W.on,res:W.on?'用緊':'',todo:'唔使做嘢，系統自動決定',where:'模型數據 › 模型學習進度'}];
  const nd=I.filter(x=>x.done).length;
  el.innerHTML=`<div class="pk-verdict ${nd?'go':'no'}"><h2>${I.length} 個測試，${nd} 個有結論</h2><p>${nd?'有結論嘅測試已經標綠色，跟住「你要做咩」做就得。':'全部都未夠數，暫時唔好理任何結論。'}12月14日擂台改版（新版 v2），所有同 AI 有關嘅測試都由嗰日重新計，舊版數據只作對照、唔加埋；舊嘅「AI 同唔同意」測試已經拎走。未有結論之前，你只需要做一樣嘢：照「今日精選」最頂「今日一場」落，每注同一個金額。</p></div>`+I.map(x=>`<div class="card sum-row${x.done?' sum-done':''}"><b>${x.q}</b>
   <div class="sum-bar"><i style="width:${Math.min(100,Math.round(x.n/x.need*100))}%"></i></div><p class="small mut">${x.done?'<b class="pos">有結論：'+esc(x.res)+'</b>':`未夠數：${x.n} / ${x.need}`}</p><p class="small">而家：${esc(x.a)}</p><p class="small">你要做咩：${esc(x.todo)}</p><p class="small mut">詳細：${esc(x.where)}</p></div>`).join('')+`<div class="card"><h3>AI 同測試詳細數據</h3>${pkAiSum()}</div>`;}
function renderPick(){const el=$('#pk-body');if(!el||!DATA)return;_PKA=[];_PKD=[];const L=pkBuild();window._PK=L;
  if(!L.length){el.innerHTML=pkLiveHTML()+`<div class="empty">未來 ${PK.win} 小時內沒有勝率 50% 或以上、而且期望值正數的選項。可以把時間範圍調長。</div>`+pkFold(pkDogHTML())+pkDropHTML();$$('#pk-body .pa-log,#pk-body .pa-add').forEach(b=>b.addEventListener('click',pkAct));pkFullBind();if(window.FW)window.FW.draw();return;}
  const tot=L.reduce((a,x)=>a+x.stake,0),pos=L.filter(x=>x.main.ev>0).length;
  const rank=L.map((x,i)=>`<span>#${i+1} ${x.main.m==='大小'?esc(zh(x.m.home))+' ':''}${esc(pkLab(x.m,x.main))}</span>`).join('<i>›</i>');
  const buy=L.filter(x=>x.stake>0);
  const short=shortHTML(L);
  const verdict=buy.length?`<div class="pk-verdict go"><h2>今日建議落注 ${buy.length} 注</h2>${buy.map(x=>`<div class="pv-row"><div><b>${esc(zh(x.m.home))} vs ${esc(zh(x.m.away))}</b><span>${pkTime(x.m)}　${x.m.sport==='nba'?'NBA':esc(x.m.lg)}</span></div><div class="pv-bet"><b>${esc(x.main.m)}：${esc(pkLab(x.m,x.main))}</b><span>賠率 ${x.main.o.toFixed(2)} 或以上${x.main.bk?'（'+esc(x.main.bk)+'）':''}</span></div></div>`).join('')}<p>其餘場次期望值唔係正數，或者優勢太細，唔建議落。開賽前賠率如果跌咗，期望值可能變負，就唔好落。</p></div>`
    :`<div class="pk-verdict no"><h2>今日冇值得落嘅注，建議唔落</h2><p>未來 ${PK.win} 小時入面，勝率 50% 或以上嘅選項，賠率全部都唔夠高（期望值唔係正數）。可以將「時間」改做 48 或 72 小時再睇。</p></div>`;
  const vt=L.filter(x=>x.veto),vth=vt.length?`<p class="small neg">另有 ${vt.length} 注被 AI 否決，已經唔分配注碼：${vt.map(x=>esc(zh(x.m.home))+' '+esc(pkLab(x.m,x.main))).join('、')}。系統照樣紙上記錄結果，用嚟測試否決準唔準。</p>`:'';
  el.innerHTML=oneHTML()+pkLiveHTML()+vth+`<p class="small mut">排名方法：只計模型勝率 50% 以上、期望值正數嘅選項，按期望值由高到低排。AI 票數只作參考，唔影響排名。賠率用各莊家之中最高嗰間（有寫莊家名），所以可能同詳情頁嘅主賠率唔同。以下賠率係 ${DATA.generated_at?hkTime(hk(DATA.generated_at)):'—'} 嘅快照（香港時間）。</p><div class="pk-grid">${L.map((x,i)=>{const {m,main:r,alt,avoid}=x;return `<article class="pk" data-i="${i}" tabindex="0" role="button">
    <header><span class="pk-n">#${i+1}</span><b>${esc(zh(m.home))} <em>vs</em> ${esc(zh(m.away))}</b></header>
    <div class="pk-meta">${pkTime(m)}　${m.sport==='nba'?'NBA':esc(m.lg)}</div>
    <div class="pk-tags"><span class="pkc ${pkCC(x.conf)}">${x.conf}</span><span class="pks">${pkStyle(m,r)}</span>${isDog(r)?'<span class="tg d">冷門值博</span>':''}</div>
    <div class="pk-main"><div><small>主推</small><b>${esc(pkLab(m,r))}</b><small class="${x.veto?'neg':x.stake?'pos':'mut'}">${x.veto?'AI 否決，唔好買':x.stake?'建議落':(r.ev>0?'優勢太細，唔建議':'不建議落注')}</small></div><div class="pk-o"><small>賠率 / 勝率</small><b class="mono">${r.o.toFixed(2)}</b><small class="amber">${fmtP(r.ps)}</small></div></div>${fairHTML(m,r)}${luHTML(m,r)}
    <p class="pk-why">${esc(pkWhy1(x))}</p>
    ${aiShort(m,r)}
    <div class="pk-more">撳入睇詳情、AI 意見同記錄 ›</div>
  </article>`;}).join('')}</div>
  
  <h3 class="pk-sub">其他選擇（撳開睇）</h3>${pkFold(pkDogHTML())}${pkDropHTML()}${luSum()}`;
  $$('#pk-body .pk').forEach(c=>{const f=()=>pkDetail(L[+c.dataset.i],+c.dataset.i);c.addEventListener('click',f);c.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.target.closest('button'))f();});});
  $$('#pk-body .pa-log,#pk-body .pa-add').forEach(b=>b.addEventListener('click',pkAct));pkFullBind();if(window.FW)window.FW.draw();}
function pkDetail(x,i){const {m,main:r}=x,box=$('#pk-modal'),ouOk=z=>z&&(r.m!=='大小'||z.m==='大小')?z:null,alt=ouOk(x.alt),avoid=ouOk(x.avoid);
  box.innerHTML=`<div class="pkm"><button type="button" class="pkm-x" aria-label="關閉">×</button>
   ${i==null?'':`<div class="pk-n">第 ${i+1} 場</div>`}<h2>${esc(zh(m.home))} vs ${esc(zh(m.away))}</h2><div class="pk-meta">${m.sport==='nba'?'NBA':esc(m.lg)}｜${pkTime(m)} 香港時間</div>
   <div class="pk-tags"><span class="pkc ${pkCC(x.conf)}">${x.conf}</span><span class="pks">${pkStyle(m,r)}</span></div>
   <div class="pk-main big"><div><small>主推</small><b>${esc(pkLab(m,r))}</b><small class="${x.veto?'neg':x.stake?'pos':'mut'}">${x.veto?'AI 否決，唔好買':x.stake?'建議落':(r.ev>0?'優勢太細，唔建議':'不建議落注')}</small></div><div class="pk-o"><small>賠率</small><b class="mono">${r.o.toFixed(2)}</b></div></div>
   <h3>為什麼這樣揀</h3><p>${esc(pkWhy(x))}</p>${moveHTML(r,1)}${aiVoteHTML(m,r)}${!m.ai&&m.sport==='nba'?aiReqHTML(aiKey(m),m,m.utc):''}${m.ai?(r.m==='大小'?`<details class="fold"><summary>主客隊分析（同呢注冇直接關係）</summary>${aiBlock(m)}</details>`:aiBlock(m)):''}
   <div class="pkm-box"><h4>重點數據</h4><ul>${pkPoints(x).map(t=>`<li>${esc(t)}</li>`).join('')}</ul></div>
   ${alt?`<div class="pkm-box"><h4 class="b">次選　${esc(pkLab(m,alt))} @${alt.o.toFixed(2)}</h4><p class="small mut">融合勝率 ${fmtP(alt.ps)}，期望值 ${(alt.ev>0?'+':'')+(alt.ev*100).toFixed(1)}%。</p></div>`:''}
   ${avoid?`<div class="pkm-box"><h4 class="r">避開　${esc(pkLab(m,avoid))}${avoid.o>=2.5?' 高賠':''}</h4><p class="small mut">融合勝率 ${fmtP(avoid.ps)}，期望值 ${(avoid.ev*100).toFixed(1)}%，是本場最差的選項。${avoid.o>=2.5?'高賠不等於值博。':''}</p></div>`:''}
   <div class="pkm-box"><h4>${m.sport==='nba'?'預計比分':'合理比分（按預期入球）'}</h4><p class="mono">${pkScoreTxt(m)}</p></div>
   <div class="ra"><button type="button" class="pk-add">加入串關</button><button type="button" class="pk-log">記錄此注</button></div>
   <p class="small mut">下注前確認賠率未大幅變動；如果主推賠率下跌太多，就減少金額或放棄。</p></div>`;
  box.hidden=false;document.body.classList.add('noscroll');
  const close=()=>{box.hidden=true;document.body.classList.remove('noscroll');};
  box.querySelector('.pkm-x').onclick=close;box.onclick=e=>{if(e.target===box)close();};
  const pick=r.m+' '+recLabel(m,r).replace(zh(m.home),m.home).replace(zh(m.away),m.away);
  box.querySelector('.pk-add').onclick=e=>{BASKET.push({date:hkDate(hk(m.utc)),sport:m.sport==='nba'?'NBA':'足球',match:m.home+' vs '+m.away,pick,odds:r.o,status:'待定',p:r.ps});e.target.textContent='已加入（'+BASKET.length+'）';updFab();};
  box.querySelector('.pk-log').onclick=()=>{close();$('#b-date').value=hkDate(hk(m.utc));$('#b-sport').value=m.sport==='nba'?'NBA':'足球';$('#b-match').value=m.home+' vs '+m.away;$('#b-pick').value=pick;$('#b-odds').value=r.o;$('#b-stake').value='';$('#b-prob').value=r.ps!=null?(r.ps*100).toFixed(1):'';setTab('log');openBF();};}
function wirePick(){const g=(id,k,num)=>{const e=$(id);if(!e)return;e.addEventListener(e.tagName==='INPUT'?'input':'change',()=>{PK[k]=num?+e.value:e.value;renderPick();});};
  g('#pk-win','win',1);g('#pk-n','n',1);g('#pk-bank','bank',1);g('#pk-mode','mode');g('#pk-sp','sp');$$('#pk-seg button').forEach(b=>b.addEventListener('click',()=>{const sel=$('#pk-sp');sel.value=b.dataset.sp;if(b.dataset.sp==='nba'&&PK.win<48){$('#pk-win').value='48';PK.win=48;}sel.dispatchEvent(new Event('change'));$$('#pk-seg button').forEach(x=>x.classList.toggle('on',x===b));}));
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('#pk-modal').hidden){$('#pk-modal').hidden=true;document.body.classList.remove('noscroll');}});}

function arenaAsk(H){const T=DATA.track||{},R=((T.aiscore||{}).rows||[]).filter(r=>r.name==='GPT Astra'||r.name==='GPT'),K=T.pkai||{};
  const g=R.map(r=>`${r.name} ${r.n} 場${r.g<0?'好過':'差過'}市場 ${Math.abs(r.g).toFixed(3)}`).join('、'),o=K.opp,u=K.sup;
  const best=Math.min(...R.map(r=>r.g)),gap=o&&u&&o.n>=5&&u.n>=5?u.roi-o.roi:null;
  const v=best<0||(gap!=null&&gap>=.1)?'有用，建議繼續':best>=.005&&(gap==null||gap<.1)?'睇落冇乜用，建議等下個月先再開':'未夠數講，可以照你預算決定';
  const tail=H.arena_hard_hit?`已到安全上限 ¥${H.arena_hard}，擂台而家暫停咗；要繼續就同我講。`:`擂台仍然做緊（唔會自動暫停），到 ¥${H.arena_hard} 先會停。要繼續定暫停，同我講一聲就得。`;
  return `AI 擂台本月費用 ¥${H.arena_mtd}，已過 ¥${H.arena_cap} 預算。成績：${g||'未有'}${gap!=null?`；AI 支持嘅注回報 ${sgn(u.roi)}，多數反對 ${sgn(o.roi)}`:''}。判斷：${v}。${tail}`;}
function healthBar(){const el=$('#hlbar');if(!el||!DATA)return;const H=(DATA.markets||{}).health||{},P=[];
  const mi=DATA.generated_at?Math.round((Date.now()-hk(DATA.generated_at))/60000):0;
  if(mi>90)P.push(`數據已經 ${mi>=120?Math.floor(mi/60)+' 小時':mi+' 分鐘'}冇更新，賠率同推介可能過時，落注前請自己再核對。`);
  if(H.arena_cap_hit)P.push(arenaAsk(H));
  {const A=(DATA.track||{}).aiscore,lim=new Date(Date.now()-3*864e5+8*36e5).toISOString().slice(0,10),TO={cut:'停用（你批准，慳錢）',off:'自動停用',trial:'開始試用返',on:'恢復使用'},G={};
   for(const l of ((A&&A.log)||[]).filter(l=>l.d>=lim)){const k=l.d+'|'+l.to;(G[k]=G[k]||[]).push(l);}
   for(const [k,L] of Object.entries(G)){const [d,to]=k.split('|');  // 同日同類合做一行，撳開先睇原因
     P.push(`<details class="hl-fold"><summary>AI 成績表：${d.slice(5).replace('-','月')}日${TO[to]||to}：${L.map(l=>esc(l.ai)).join('、')}（撳睇原因）</summary>${L.map(l=>`<span class="small">${esc(l.ai)}：${esc((l.why||'').split('。')[0].replace(/^你批准停用（慳錢）：/,''))}</span>`).join('<br>')}<br><span class="small mut">詳情喺 AI 分析頁「AI 成績表」</span></details>`);}}
  if(H.enabled){if(H.nobal)P.push('AI 服務餘額不足，AI 分析暫停咗。');
    else if((H.ai_streak||0)>=3)P.push(`AI 分析連續失敗 ${H.ai_streak} 次${H.ai_ok?'（上次成功：'+hkDate(hk(H.ai_ok)).slice(5).replace('-','月')+'日 '+hkTime(hk(H.ai_ok))+'）':''}，新場次可能未有 AI 意見。`);
    if((H.nd_streak||0)>=5)P.push(`AI 連續 ${H.nd_streak} 場搵唔到最新消息，可能係新聞來源壞咗，暫時唔好靠 AI 意見。`);
    if((H.ar_streak||0)>=3)P.push(`AI 擂台連續 ${H.ar_streak} 次全部冇回覆。`);
    if((H.miss||[]).length)P.push(`今日精選有 ${H.miss.length} 場 3 小時內開波但未有 AI 分析：${H.miss.map(z=>Array.isArray(z)?esc(zh(z[0]))+' vs '+esc(zh(z[1])):esc(z)).join('、')}。`);}
  if(H.n24>=3&&!H.o24)P.push('未來 24 小時嘅場次全部冇賠率，賠率來源可能出咗問題。');
  el.hidden=!P.length;el.innerHTML=P.length?'<b>系統提示</b>'+P.map(x=>x.startsWith('<details')?x:`<p>${x}</p>`).join(''):'';}
const DATA_URL='https://raw.githubusercontent.com/kongchunhoi0802-jpg/sports-model-workbench/main/data/data.json';
function dataPrep(D){DATA=D;
  mktSanity();window.APPDATA=DATA;
  {const OLD=new Set(['Qwen','Qwen Max','Claude','DeepSeek','GLM']);if(DATA.track&&DATA.track.arena)DATA.track.arena=DATA.track.arena.filter(a=>!OLD.has(a.name));
   for(const sp of ['football','nba'])for(const m of ((DATA.markets||{})[sp]||[]))if(m.ai&&m.ai.arena)for(const n of Object.keys(m.ai.arena))if(OLD.has(n))delete m.ai.arena[n];}}
async function init(){
  const LIVE=DATA_URL;
  let live=false;
  try{const r=await fetch(LIVE+'?t='+Math.floor(Date.now()/600000),{cache:'no-store'});if(!r.ok)throw 0;DATA=await r.json();live=true;}
  catch(e){try{const r=await fetch('data.json');DATA=await r.json();}catch(e2){$('main').innerHTML='<div class="empty">數據載入失敗。</div>';return;}}
  dataPrep(DATA);
  const stamp=()=>{const e=$('#stamp');if(!e)return;if(!DATA.generated_at){e.textContent='數據快照 '+DATA.generated;return;}const t=hk(DATA.generated_at),mi=Math.max(0,Math.round((Date.now()-t)/60000));
    const ago=mi<1?'啱啱':mi<60?mi+' 分鐘前':Math.floor(mi/60)+' 小時 '+(mi%60)+' 分鐘前';e.className='stamp'+(mi>45?' old':'');
    e.textContent=`上次更新：${hkDate(t).slice(5).replace('-','月')}日 ${hkTime(t)}（${ago}）${live?'　每 15 分鐘自動更新':''}${mi>45?'　更新遲咗，可能 GitHub 排隊緊':''}`;};
  healthBar();
  stamp();clearInterval(window._stT);window._stT=setInterval(()=>{stamp();healthBar();aiPoll();},60000);setTimeout(async()=>{await aiReqLoad();aiPoll();},0);
  $$('#tabs button').forEach(b=>b.addEventListener('click',()=>setTab(b.dataset.tab)));$$('.dnav button').forEach(b=>b.addEventListener('click',()=>setTab(b.dataset.dt)));
  $$('#rec-seg button').forEach(b=>b.addEventListener('click',()=>{RS.sport=b.dataset.sport;$$('#rec-seg button').forEach(x=>x.classList.toggle('on',x===b));renderRec();}));
  $('#rec-mkt').addEventListener('change',e=>{RS.mkt=e.target.value;renderRec();});
  $('#rec-view').addEventListener('change',e=>{RS.view=e.target.value;renderRec();});
  wireStage5();
  ['#sport-seg','#sport-seg2','#sport-seg3'].forEach(id=>$$(id+' button').forEach(b=>b.addEventListener('click',()=>setSport(b.dataset.sport))));
  const onModel=e=>{S.model=e.target.value;$('#model-sel').value=S.model;$('#model-sel2').value=S.model;renderFixtures();if(S.tab==='review')renderReview();};
  $('#model-sel').addEventListener('change',onModel);$('#model-sel2').addEventListener('change',onModel);
  $('#lg-sel').addEventListener('change',e=>{S.lg=e.target.value;renderFixtures()});
  $('#sort-sel').addEventListener('change',e=>{S.sort=e.target.value;renderFixtures()});
  $('#fx-show').addEventListener('change',e=>{S.show=e.target.value;renderFixtures()});
  $('#fx-ps').addEventListener('change',e=>{S.ps=e.target.value;renderFixtures()});
  $$('#ai-seg button').forEach(b=>b.addEventListener('click',()=>{AIS.f=b.dataset.f;$$('#ai-seg button').forEach(y=>y.classList.toggle('on',y===b));renderAI();}));
  /* 選項下拉：按賽事列出主客和、讓球、大小，自動填賠率同模型勝率 */
  const PK={rec:null,key:''};
  const pkMk=()=>{const [h,a]=String($('#b-match').value||'').split(' vs ').map(x=>(x||'').trim());if(!h||!a||!DATA||!DATA.markets)return null;
    for(const sp of ['football','nba'])for(const m of DATA.markets[sp]||[])if(m.home===h&&m.away===a)return m;return null;};
  const pkTxt=(m,z)=>{const H=m.home,A=m.away,ln=v=>(v>0?'+':'')+v;
    if(z.m==='勝負')return z.s==='和'?'和':z.s+' '+(z.s==='主勝'?H:A);
    if(z.m==='讓球')return '讓球 '+(z.s==='主'?H:A)+' '+ln(+z.line);
    return (z.s==='大'?'大 ':'細 ')+z.line;};
  const pkLbl=(m,z)=>{const zh=n=>(window.ZH&&window.ZH[n])||n,ln=v=>(v>0?'+':'')+v;
    if(z.m==='勝負')return '主客和：'+(z.s==='和'?'和':zh(z.s==='主勝'?m.home:m.away)+' 勝');
    if(z.m==='讓球')return '讓球：'+zh(z.s==='主'?m.home:m.away)+' '+ln(+z.line);
    return '大小：'+(z.s==='大'?'大 ':'細 ')+z.line;};
  const pkOdd=z=>z.ob||z.o,pkEv=z=>z.ob?(z.evb!=null?z.evb:z.ps*z.ob-1):(z.ev!=null?z.ev:z.ps*z.o-1);
  const same=(m,a,b)=>{const x=parsePick(a,m.home,m.away),y=parsePick(b,m.home,m.away);return x&&y&&x.m===y.m&&x.s===y.s&&(x.line==null||y.line==null||Math.abs(x.line-y.line)<1e-6);};
  function pkHint(){const sel=$('#b-pick-sel'),h=$('#b-pick-hint'),m=pkMk();if(!m||sel.hidden||sel.value==='own'){h.textContent='';return;}
    const z=m.mkts[+sel.value];if(!z)return;const be=z.ps?1/z.ps:null,ev=pkEv(z),isRec=PK.rec&&same(m,pkTxt(m,z),PK.rec);
    h.innerHTML=`模型 ${(z.ps*100).toFixed(1)}%，保本要 ${be?be.toFixed(2):'—'}，期望值 <b class="${ev>0?'pos':'neg'}">${ev>0?'+':''}${(ev*100).toFixed(1)}%</b>${isRec?'（推薦）':PK.rec?'　<span class="amber">唔係推薦嗰注</span>':''}。賠率以你實際買到為準，可以自己改。`;}
  function pkBuild(){const sel=$('#b-pick-sel'),inp=$('#b-pick'),m=pkMk(),k=m?m.home+'|'+m.away:'';
    if(!m){sel.hidden=true;inp.hidden=false;$('#b-pick-hint').textContent='';PK.key='';return;}
    if(PK.key!==k){PK.key=k;PK.rec=inp.value.trim()||null;}
    const cur=inp.value.trim();let pick=-1;
    sel.innerHTML=m.mkts.map((z,i)=>{if(pick<0&&cur&&same(m,pkTxt(m,z),cur))pick=i;return `<option value="${i}">${esc(pkLbl(m,z))} @ ${(+pkOdd(z)).toFixed(2)}${PK.rec&&same(m,pkTxt(m,z),PK.rec)?'（推薦）':''}</option>`;}).join('')+'<option value="own">自己輸入（例如角球、波膽）</option>';
    sel.hidden=false;
    if(pick<0&&!cur)pick=0;
    if(pick>=0){sel.value=String(pick);inp.hidden=true;}else{sel.value='own';inp.hidden=false;}
    pkHint();}
  $('#b-pick-sel').addEventListener('change',()=>{const sel=$('#b-pick-sel'),inp=$('#b-pick'),m=pkMk();
    if(sel.value==='own'){inp.hidden=false;inp.value='';inp.focus();pkHint();return;}
    const z=m&&m.mkts[+sel.value];if(!z)return;inp.hidden=true;inp.value=pkTxt(m,z);$('#b-odds').value=(+pkOdd(z)).toFixed(2);$('#b-prob').value=(z.ps*100).toFixed(1);pkHint();});
  $('#b-match').addEventListener('change',()=>{PK.key='';pkBuild();if(!$('#b-pick-sel').hidden&&$('#b-pick-sel').value!=='own')$('#b-pick-sel').dispatchEvent(new Event('change'));});
  window.PKBUILD=()=>{PK.key='';pkBuild();};
  $('#b-date').value=hkDate(new Date());
  $('#bet-form').addEventListener('submit',async e=>{
    e.preventDefault();
    const row={date:$('#b-date').value,sport:$('#b-sport').value,match:$('#b-match').value.trim(),pick:$('#b-pick').value.trim(),stake:parseFloat($('#b-stake').value),odds:parseFloat($('#b-odds').value),status:$('#b-status').value,prob:parseFloat($('#b-prob').value)>0?parseFloat($('#b-prob').value)/100:null};
    {const mp=modelProb(row.match,row.pick);if(mp!=null)row.prob=mp;}  // 自己打字都會對返模型勝率（大小、和、讓球各自唔同）
    try{await api('/api/bets',{method:'POST',body:JSON.stringify(row)});$('#b-match').value='';$('#b-pick').value='';$('#b-stake').value='';$('#b-odds').value='';$('#b-prob').value='';}catch(err){apiOk=false;}
    window.PKBUILD();renderLog();
  });
  $('#exp-csv').addEventListener('click',()=>{
    const h=['date','sport','match','pick','stake','odds','status','kind','legs','prob'];
    const csv='\ufeff'+h.join(',')+'\n'+BETS.map(b=>h.map(k=>csvEsc(b[k]??'')).join(',')).join('\n');
    const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));
    const a=document.createElement('a');a.href=url;a.download='bets.csv';document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),500);
  });
  $('#imp-csv').addEventListener('change',e=>{
    const f=e.target.files[0];if(!f)return;const rd=new FileReader();
    rd.onload=async()=>{const rows=parseCSV(String(rd.result).replace(/^\ufeff/,''));const h=rows.shift()||[];const ix=k=>h.indexOf(k);const out=[];
      rows.forEach(r=>{const stake=parseFloat(r[ix('stake')]),odds=parseFloat(r[ix('odds')]);if(!r[ix('date')]||isNaN(stake)||isNaN(odds))return;out.push({date:r[ix('date')],sport:r[ix('sport')]||'足球',match:r[ix('match')]||'',pick:r[ix('pick')]||'',stake,odds,status:r[ix('status')]||'待定',kind:(ix('kind')>=0&&r[ix('kind')])||'single',legs:(ix('legs')>=0&&r[ix('legs')])||'',prob:ix('prob')>=0&&parseFloat(r[ix('prob')])>0?parseFloat(r[ix('prob')]):null});});
      try{await api('/api/bets/bulk',{method:'POST',body:JSON.stringify(out)});}catch(err){apiOk=false;}
      renderLog();e.target.value='';};
    rd.readAsText(f);
  });
  setSport('football');
  wirePick();setTab('pick');
}
// ---------- 登入閘：要登入先睇到內容 ----------
async function gate(){const g=$('#gate');let me=null,err=false;
  try{me=await api('/api/me');}catch(e){err=true;}
  if(me&&me.user){g.hidden=true;document.body.classList.remove('gated');init();
    if(me.expires){const ms=me.expires*1000-Date.now();if(ms>0)setTimeout(()=>location.reload(),Math.min(ms+2000,2147483000));}return;}
  document.body.classList.add('gated');g.hidden=false;
  g.innerHTML=`<div class="gate-box"><div class="gate-brand"><svg viewBox="0 0 24 24" width="34" height="34" aria-hidden="true"><circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M5 15l4-4 3 3 6-7" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg><h1>賽事模型工作台</h1></div>
    <p class="small mut">請先登入。每部機只需要登入一次。</p>
    <div class="acct-f"><input type="text" id="g-n" placeholder="帳戶名" autocomplete="username" autocapitalize="off" autocorrect="off" spellcheck="false"><input type="password" id="g-p" placeholder="密碼" autocomplete="current-password"></div>
    <button type="button" class="primary gate-in" id="g-in">登入</button>
    <p class="small" id="g-msg">${err?'<span class="neg">連線失敗，請檢查網絡再試。</span>':''}</p>
    <p class="small mut">未有帳戶？請向網站主人索取。</p></div>`;
  const go=async(path)=>{const n=$('#g-n').value.trim(),pw=$('#g-p').value;if(!n||!pw){$('#g-msg').textContent='請輸入帳戶名同密碼。';return;}
    $('#g-msg').textContent='處理緊…';try{const r=await api(path,{method:'POST',body:JSON.stringify({name:n,pw})});if(!r.ok){$('#g-msg').innerHTML=`<span class="neg">${esc(r.err||'失敗，請再試。')}</span>`;return;}gate();}
    catch(e){$('#g-msg').innerHTML='<span class="neg">連線失敗，請再試。</span>';}};
  $('#g-in').onclick=()=>go('/api/login');$('#g-p').onkeydown=e=>{if(e.key==='Enter')go('/api/login');};}
gate();
/* mobile: floating parlay button + tap-to-read tooltips */
(function(){
  const fab=$('#pl-fab');if(fab)fab.addEventListener('click',()=>{setTab('log');renderDraft();const p=$('#parlay');if(p)p.scrollIntoView({behavior:'smooth',block:'start'});});
  $$('#tabs button').forEach(b=>b.addEventListener('click',()=>setTimeout(updFab,0)));
  const tip=$('#tip');let tt=null;
  const touch=matchMedia('(hover:none)').matches;
  const mark=()=>{if(touch)$$('[title]').forEach(e=>{if(!e.closest('button,a,select,input'))e.classList.add('has-tip');});};
  mark();new MutationObserver(()=>{clearTimeout(mark._t);mark._t=setTimeout(mark,200);}).observe(document.body,{childList:true,subtree:true});
  document.addEventListener('click',e=>{if(!touch||!tip)return;const t=e.target.closest('[title]');if(!t||t.closest('button,a,select,input')){tip.hidden=true;return;}
    tip.textContent=t.getAttribute('title');tip.hidden=false;clearTimeout(tt);tt=setTimeout(()=>tip.hidden=true,5000);});
})();
})();

