/* 走地跟進：賽前精選開波後，每場一張卡（可以落／等／唔好落）；另外幫走地提示搵返賽前分析 */
(function(){
'use strict';
const $$=s=>[...document.querySelectorAll(s)];
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const PMIN=.55,HOT=1.2,BUF=1.05,FB_MAX=30,NBA_MAX=12,NBA_GAP=10,OLD=180e3;   // 緩衝 5%；足球只跟到 30 分鐘；NBA 只跟第一節；賠率 3 分鐘後要再入
const G={o:{},ev:{},nba:{},M:null,last:0,err:'',busy:0};
const D=()=>window.APPDATA||{},A=()=>window.APPLIVE,FL=()=>window.__FBLIVE__;
const ko=v=>+new Date(v.utc);
function list(){const n=Date.now();return (D().pk_live||[]).filter(v=>n>=ko(v)-20*60e3&&n<ko(v)+(v.sp==='nba'?165:125)*60e3);}
function lv(v){if(v.id)return v;const f=((D().fb_live||{}).m||[]).find(z=>z.k===v.k);return f?Object.assign({},v,{sl:f.sl,id:f.id,lam:f.lam}):v;}
const ncdf=x=>{const t=1/(1+.2316419*Math.abs(x)),d=.3989423*Math.exp(-x*x/2),p=d*t*(.3193815+t*(-.3565638+t*(1.781478+t*(-1.821256+t*1.330274))));return x>0?1-p:p;};
const inv=p=>{let a=-5,b=5;for(let i=0;i<50;i++){const m=(a+b)/2;if(ncdf(m)<p)a=m;else b=m;}return a;};
async function J(u){const r=await fetch(u,{cache:'no-store'});if(!r.ok)throw 0;return r.json();}
async function load(){if(G.busy||document.hidden)return;const L=list().map(lv);if(!L.length){draw();return;}G.busy=1;let bad=0;
  const sl=[...new Set(L.filter(v=>v.sp==='football'&&v.sl).map(v=>v.sl))],nd=[...new Set(L.filter(v=>v.sp==='nba').map(v=>new Date(ko(v)-5*3600e3).toISOString().slice(0,10).replace(/-/g,'')))];
  await Promise.all(sl.map(s=>J(`https://site.api.espn.com/apis/site/v2/sports/soccer/${s}/scoreboard`).then(j=>(j.events||[]).forEach(e=>{G.ev[e.id]={e,t:Date.now()};})).catch(()=>{bad=1;}))
    .concat(nd.map(d=>J(`https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=${d}`).then(j=>(j.events||[]).forEach(e=>{const c=e.competitions[0].competitors,n=s=>c.find(x=>x.homeAway===s).team.displayName;G.nba[n('home')+'|'+n('away')]={e,t:Date.now()};})).catch(()=>{bad=1;}))));
  if(nd.length&&!G.M)try{G.M=await J('https://raw.githubusercontent.com/kongchunhoi0802-jpg/sports-model-workbench/main/data/live_model.json');}catch(e){}
  G.err=bad?'部分即時比分攞唔到，會自動再試。':'';G.last=Date.now();G.busy=0;draw();}
// 而家馬會走地賠率（只有主客和同大細）
function hkOdds(v){const d=FL()&&FL().HK.d;if(!d||d.ok===false||!d.upd||Date.now()/1000-d.upd>180)return null;const r=(d.matches||[]).find(m=>m.k===v.k);if(!r)return null;
  if(v.m==='大小'){const l=(r.lines||[]).find(z=>Math.abs((z.L??+z.line)-v.line)<1e-6);return l?+(v.s==='大'?l.oO:l.oU)||null:null;}
  if(v.m==='勝負'&&r.had)return +r.had.o[{主勝:'H',和:'D',客勝:'A'}[v.s]]||null;return null;}
function pickTxt(v){return v.m==='勝負'?v.s:v.m==='讓球'?`讓球 ${v.s==='主'?v.home:v.away} ${v.line>=0?'+':''}${v.line}`:`${v.s} ${v.line}`;}
// 即時形勢：回傳 {score,clock,live,pre,done,need,bad}
function scene(v0){const v=lv(v0);
  if(v.sp==='football'){const g=v.id&&G.ev[v.id],F=FL();if(!g||!F||!v.lam||Date.now()-g.t>OLD)return null;let st;try{st=F.state(g.e,v.lam);}catch(e){return null;}
    const o={score:st.gh+':'+st.ga,clock:st.done?'完場':st.ht?'半場':st.clock,live:st.state==='in',pre:st.state==='pre',done:st.done};
    if(st.done)return o;const pt=pickTxt(v),r=F.betNow(st,pt,v),z={...st,t:0,gh:0,ga:0},P=D().fb_live.model;z.mh=F.mu(v.lam[0],0,0,0,0,P);z.ma=F.mu(v.lam[1],0,0,0,0,P);const r0=F.betNow(z,pt,v);
    if(r&&r.w>0&&r0&&r0.w>0){const q0=r0.w/(r0.w+r0.l),q=r.w/(r.w+r.l)*Math.min(1,(v.ps||q0)/q0);if(q>.01){o.q=q;o.need=Math.ceil(BUF/q*100)/100;}}
    if(o.live){if(st.red.h+st.red.a)o.bad='有紅牌，形勢變咗';else if(st.gh+st.ga)o.bad='已經入波，唔再係賽前嗰個形勢';else if(st.t>FB_MAX||st.ht)o.bad=`過咗 ${FB_MAX} 分鐘，唔再跟`;}
    else if(!o.pre)o.bad='比賽暫停或者改期';return o;}
  const g=G.nba[v.home+'|'+v.away];if(!g||Date.now()-g.t>OLD)return null;const c=g.e.competitions[0],s=c.status,sd=x=>+c.competitors.find(z=>z.homeAway===x).score||0,h=sd('home'),a=sd('away'),st=s.type.state,per=s.period||0;
  const ck=String(s.displayClock||'0'),cm=ck.includes(':')?(+ck.split(':')[0])+(+ck.split(':')[1])/60:(+ck||0)/60,el=st==='pre'?0:per<=4?(per-1)*12+12-cm:48;
  const o={score:h+':'+a,clock:st==='post'?'完場':s.type.name==='STATUS_HALFTIME'?'半場':per<=4?`第 ${per} 節 ${ck}`:'加時',live:st==='in',pre:st==='pre',done:st==='post'};if(o.done)return o;
  if(v.ps&&el<48){const r=1-el/48,z0=inv(v.ps);let z=null;if(v.m==='勝負'&&G.M){const M=G.M,k=M.g||.5;z=(M.c||1)*(v.s==='主勝'?h-a:a-h)/(M.sig*Math.pow(r,k))+z0*Math.pow(r,1-k);}
    else if(v.m==='大小'){const S=19,sg=v.s==='大'?1:-1,E=v.line+sg*S*z0;z=sg*(h+a+E*r-v.line)/(S*Math.sqrt(r));o.rough=1;}
    if(z!=null){const q=ncdf(z);if(q>.01){o.q=q;o.need=Math.ceil(BUF/q*100)/100;}}}
  if(o.live){const gap=v.s==='主勝'?a-h:v.s==='客勝'?h-a:0;if(el>NBA_MAX)o.bad='過咗第一節，唔再跟';else if(v.m==='勝負'&&gap>=NBA_GAP)o.bad=`揀嗰隊落後 ${gap} 分，形勢變咗`;}
  else if(!o.pre)o.bad='比賽暫停或者改期';return o;}
function verdict(v,s){if(!s)return ['wait','等','未有即時比分'];if(s.done)return ['no','唔好落','已經完場'];if(s.bad)return ['no','唔好落',s.bad];if(s.pre)return ['wait','等','未開波'];if(!s.need)return ['wait','等','計唔到最低賠率'];if(s.q<PMIN)return ['no','唔好落',`勝率得 ${Math.floor(s.q*100)}%，未夠 ${Math.round(PMIN*100)}%`];
  const u=G.o[v.k];let o=null;if(u&&u.v>1){if(Date.now()-u.t>OLD)return ['wait','等','你入嘅賠率過咗 3 分鐘，請再入'];if(u.sc!==s.score&&v.sp==='football')return ['wait','等','比分變咗，請再入賠率'];o=u.v;}else o=hkOdds(v);
  if(!o)return ['wait','等',`入返永樂而家賠率，要 ${s.need.toFixed(2)} 或以上`];if(o>s.need*HOT)return ['no','唔好落',`賠率 ${o.toFixed(2)} 高得異常，可能有我哋未知嘅消息`];return o>=s.need-1e-9?['go','可以落',`勝率同賠率都夠，形勢未變`]:['no','唔好落',`賠率 ${o.toFixed(2)} 唔夠，要 ${s.need.toFixed(2)}`];}
const pill=x=>`<b class="fw-p ${x[0]}">${x[1]}</b><span>${esc(x[2])}</span>`;
function card(v,s,x){const z=A().zh,h=hkOdds(v),u=G.o[v.k],n=Date.now()<ko(v);
  return `<article class="fw-c ${x[0]}" data-k="${esc(v.k)}"><header><b>${esc(z(v.home))} vs ${esc(z(v.away))}</b><span class="fw-s">${s&&!s.pre?`<b>${esc(s.score)}</b> ${esc(s.clock)}`:n||(s&&s.pre)?new Date(ko(v)).toLocaleTimeString('zh-HK',{timeZone:'Asia/Hong_Kong',hour:'2-digit',minute:'2-digit',hour12:false})+' 開波':'未有比分'}</span></header>
   <div class="fw-v">${pill(x)}</div>
   <div class="fw-g"><div><small>原本揀${v.one?'（今日一場）':''}</small><b>${esc(A().lab(v))}</b><small>賽前 ${v.o.toFixed(2)}</small></div><div><small>${n||(s&&s.pre)?'賽前勝率':'即時勝率'}</small><b class="fw-q${s&&s.q&&s.q>=PMIN?' ok':''}">${s&&s.q&&!s.bad?Math.floor(s.q*100)+'%':'—'}</b><small>要 ${Math.round(PMIN*100)}% 起</small></div><div><small>最低賠率</small><b class="mono">${s&&s.need&&!s.bad?s.need.toFixed(2):'—'}</b><small>${h?'馬會而家 '+h.toFixed(2):s&&s.rough?'粗略估計':'&nbsp;'}</small></div></div>
   ${s&&s.live&&!s.bad&&s.q>=PMIN?`<label class="fw-i">永樂而家賠率 <input type="number" step="0.01" min="1.01" inputmode="decimal" class="fw-o" value="${u&&u.v?u.v:''}" placeholder="例如 1.95"></label>`:''}
   ${A().snap(v.k)?'<button type="button" class="fw-d">睇完整賽前分析 ›</button>':''}</article>`;}
function draw(){const B=$$('.fw-box');if(!B.length||!A())return;const ae=document.activeElement;if(ae&&ae.classList&&ae.classList.contains('fw-o'))return;
  const L=list();if(!L.length){B.forEach(b=>b.innerHTML='');return;}
  const O={go:0,wait:1,no:2},R=L.map(v=>{const s=scene(v);return {v,s,x:verdict(v,s)};}).filter(r=>!(r.s&&r.s.done)).sort((a,b)=>O[a.x[0]]-O[b.x[0]]||(b.v.one?1:0)-(a.v.one?1:0)||ko(a.v)-ko(b.v));
  const ok=R.filter(r=>r.x[0]!=='no'),no=R.filter(r=>r.x[0]==='no'),h=r=>card(r.v,r.s,r.x);
  B.forEach(b=>{const op=(b.querySelector('details')||{}).open;b.innerHTML=R.length?`<section class="fw"><h2>走地跟進</h2>${ok.map(h).join('')||'<p class="small mut">而家冇一場適合跟。</p>'}${no.length?`<details class="fold"${op?' open':''}><summary>唔好落（${no.length} 場）</summary>${no.map(h).join('')}</details>`:''}<p class="small mut">${G.err?esc(G.err)+' ':''}勝率 55%、賠率、形勢三關全過先叫「可以落」。足球勝率估算暫時未證實準，只宜參考。</p></section>`:'';});}
document.addEventListener('input',e=>{const i=e.target;if(!i.classList||!i.classList.contains('fw-o'))return;const c=i.closest('.fw-c'),v=list().find(z=>z.k===c.dataset.k);if(!v)return;const s=scene(v);G.o[v.k]={v:+i.value||0,t:Date.now(),sc:s&&s.score};const x=verdict(v,s);c.className='fw-c '+x[0];c.querySelector('.fw-v').innerHTML=pill(x);});
document.addEventListener('focusout',e=>{if(e.target.classList&&e.target.classList.contains('fw-o'))setTimeout(draw,150);});
document.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('.fw-d');if(!b)return;const k=b.closest('[data-k]').dataset.k,v=(D().pk_live||[]).find(z=>z.k===k);A().open(k,v);});
const vis=()=>['tab-pick','tab-live'].some(i=>{const p=document.getElementById(i);return p&&p.classList.contains('on');});
setInterval(()=>{if(vis())load();},30000);document.addEventListener('visibilitychange',()=>{if(!document.hidden&&Date.now()-G.last>20000)load();});
// ---- 走地提示（球探中文名）對返賽前分析 ----
const LGA={希臘超:'希超'},PC={};
const sim=(a,b)=>{a=String(a||'');b=String(b||'');if(!a||!b)return 0;const S=[...b];let n=0;for(const c of a){const i=S.indexOf(c);if(i>=0){n++;S.splice(i,1);}}return n/Math.max(a.length,b.length);};
function pre(d){if(!A())return null;const c=PC[d.match];if(c!==undefined&&c)return c;const [h,a]=d.match.split(' vs '),t=(d.ts-(d.minute+(d.minute>45?17:2))*60)*1000,lg=LGA[d.lg]||d.lg,P={};
  Object.entries(D().pk_full||{}).forEach(([k,m])=>{if(k.startsWith('football|'))P[k]=m;});((D().markets||{}).football||[]).forEach(m=>{P[`football|${m.utc}|${m.home}|${m.away}`]=m;});
  const C=Object.entries(P).filter(([k,m])=>m.lg===lg&&Math.abs(+new Date(m.utc)-t)<25*60e3).map(([k,m])=>{const x=sim(h,A().zh(m.home)),y=sim(a,A().zh(m.away));return {k,q:Math.max(x,y)+Math.min(x,y)/2,top:Math.max(x,y)};}).sort((x,y)=>y.q-x.q);
  if(!C.length||C[0].top<.5||(C[1]&&C[0].q-C[1].q<.3))return null;const m=A().snap(C[0].k);if(!m)return null;return PC[d.match]={k:C[0].k,m,pick:(D().pk_live||[]).some(v=>v.k===C[0].k)};}
window.FW={draw,load,pre,scene,verdict,G};
const boot=setInterval(()=>{if(A()&&window.APPDATA){clearInterval(boot);draw();load();}},400);
})();
