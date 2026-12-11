/* 走地（NBA 即時）— 直接讀取 ESPN 即時比分，每 30 秒更新 */
(function(){
'use strict';
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const ESPN='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/';
const DBASE='https://raw.githubusercontent.com/kongchunhoi0802-jpg/sports-model-workbench/main/data/';
const zh=n=>(window.ZH&&ZH[n])||n;
const pc=x=>(x*100).toFixed(1)+'%';
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const MEM={};const store={get:k=>k in MEM?MEM[k]:null,set:(k,v)=>{MEM[k]=v;}};
const L={M:null,D:null,sb:null,sel:null,sum:null,timer:null,last:0,dayOff:0,chart:null,err:''};

function ncdf(x){const t=1/(1+0.2316419*Math.abs(x));const d=0.3989423*Math.exp(-x*x/2);const p=d*t*(0.3193815+t*(-0.3565638+t*(1.781478+t*(-1.821256+t*1.330274))));return x>0?1-p:p;}
function clockMin(s){s=String(s||'0');if(s.includes(':')){const[a,b]=s.split(':');return(+a)+(+b)/60;}return(+s||0)/60;}
function elapsed(per,clock){const c=clockMin(clock);return per<=4?(per-1)*12+12-c:48+(per-5)*5+5-c;}
function remain(per,clock){const c=clockMin(clock);return per<=4?(4-per)*12+c:c;}
/* 主隊勝率：z=c×(分差 + a×賽前預期分差×剩餘比例)/(σ×剩餘比例^g)，參數由 1,500+ 場歷史比賽校準 */
function winP(m,mu,remMin){
  const M=L.M||{a:1.63,sig:19.7};
  if(remMin<=0.001)return m>0?1:m<0?0:0.5;
  const r=remMin/48,g=M.g||0.5,c=M.c||1;return ncdf(c*(m+M.a*mu*r)/(M.sig*Math.pow(r,g)));
}
async function getJSON(u){const r=await fetch(u,{cache:'no-store'});if(!r.ok)throw new Error(r.status);return r.json();}
async function loadModel(){
  if(L.M)return;
  try{L.M=await getJSON(DBASE+'live_model.json?t='+Math.floor(Date.now()/600000));}catch(e){try{L.M=await getJSON('live_model.json');}catch(e2){L.M=null;}}
  try{L.D=await getJSON(DBASE+'data.json?t='+Math.floor(Date.now()/600000));}catch(e){try{L.D=await getJSON('data.json');}catch(e2){L.D=null;}}
}
function ymd(off){const d=new Date(Date.now()-5*3600e3+off*86400e3);return d.toISOString().slice(0,10).replace(/-/g,'');}

/* 賽前讓分（主隊盤口，負數 = 主隊讓分）：先用賽前保存的，再用本站數據，最後用 ESPN */
function preSpread(ev,sum){
  const key='lv_sp_'+ev.id;const saved=store.get(key);
  const comp=ev.competitions[0];const st=comp.status.type.state;
  const H=comp.competitors.find(c=>c.homeAway==='home').team.displayName,A=comp.competitors.find(c=>c.homeAway==='away').team.displayName;
  let sp=null,src='';
  if(saved!==null){sp=+saved;src='開賽前保存';}
  if(sp===null&&L.D&&L.D.markets){
    const m=(L.D.markets.nba||[]).find(x=>x.home===H&&x.away===A&&Math.abs(new Date(x.utc)-new Date(ev.date))<6*3600e3);
    const r=m&&m.mkts.find(k=>k.m==='讓球'&&k.s==='主'&&k.line!=null);
    if(r){sp=r.line;src='本站賽前盤口';}
    if(sp===null&&L.D.track){const k='nba|';const p=(L.D.track.picks||[]).find(p=>p[0].startsWith(k)&&p[0].includes('|'+H+'|'+A)&&p[2]==='讓球'&&p[3]==='主'&&p[4]!=null);if(p){sp=p[4];src='實盤追蹤記錄';}}
  }
  if(sp===null){const pcs=(sum&&sum.pickcenter)||[];const x=pcs.find(p=>p.spread!=null);if(x){sp=+x.spread;src='ESPN';}}
  if(sp===null){const o=(comp.odds||[])[0];if(o&&o.spread!=null){sp=+o.spread;src='ESPN';}}
  if(sp!==null&&st==='pre')store.set(key,String(sp));
  return{sp,src};
}

function gameState(ev){
  const comp=ev.competitions[0];const h=comp.competitors.find(c=>c.homeAway==='home'),a=comp.competitors.find(c=>c.homeAway==='away');
  const s=comp.status;const per=s.period||0;const clk=s.displayClock;const st=s.type.state;
  const hs=+h.score||0,as=+a.score||0;
  const pn=per<=4?'第'+per+'節':'加時'+(per-4);const nm=s.type.name||'';
  const detail=st==='post'?'完場':nm==='STATUS_HALFTIME'?'半場':nm==='STATUS_END_PERIOD'?pn+'完':st==='in'?pn+' '+clk:(s.type.shortDetail||'');
  return{comp,h,a,hs,as,m:hs-as,per,clk,st,rem:st==='post'?0:st==='pre'?48:remain(per,clk),el:st==='pre'?0:elapsed(per,clk),detail};
}

async function refresh(force){
  if(!force&&Date.now()-L.last<25000)return;
  L.last=Date.now();
  try{L.sb=await getJSON(ESPN+'scoreboard?dates='+ymd(L.dayOff)+'&t='+Date.now());L.err='';}catch(e){L.err='未能讀取 ESPN 即時比分，稍後會自動重試。';}
  const evs=(L.sb&&L.sb.events)||[];
  if(!evs.length&&!L.err&&L.dayOff===0&&!L.auto){L.auto=1;L.dayOff=1;$$('#lv-day button').forEach(y=>y.classList.toggle('on',y.dataset.off==='1'));L.note='今日冇 NBA 比賽，已幫你跳到下一日。';return refresh(true);}
  if(!L.sel||!evs.find(e=>e.id===L.sel)){const live=evs.find(e=>e.competitions[0].status.type.state==='in');L.sel=(live||evs[0]||{}).id||null;}
  const liveIds=evs.filter(e=>e.competitions[0].status.type.state==='in').map(e=>e.id);
  const want=[...new Set(liveIds.concat(L.sel?[L.sel]:[]))];L.sums=L.sums||{};
  await Promise.all(want.map(async id=>{try{L.sums[id]=await getJSON(ESPN+'summary?event='+id+'&t='+Date.now());}catch(e){}}));
  L.sum=L.sel?(L.sums[L.sel]||null):null;
  render();
}

// ---------- 臨場因素：手風運氣、犯規麻煩、籃板失誤、近期走勢 ----------
function ts2(sum,tid){const o=teamStats(sum,tid);const[t3m,t3a]=mk(o['threePointFieldGoalsMade-threePointFieldGoalsAttempted']);const[ftm,fta]=mk(o['freeThrowsMade-freeThrowsAttempted']);const[fgm,fga]=mk(o['fieldGoalsMade-fieldGoalsAttempted']);
  return{t3m,t3a,ftm,fta,fgm,fga,reb:+o.totalRebounds||0,oreb:+o.offensiveRebounds||0,to:+(o.totalTurnovers||o.turnovers)||0};}
function factors(g,mu,sum){
  const out={mu,why:[],adj:0};if(!sum||!sum.boxscore||g.el<6)return out;
  const hid=g.h.team.id,aid=g.a.team.id,HN=zh(g.h.team.displayName),AN=zh(g.a.team.displayName);
  const H=ts2(sum,hid),A=ts2(sum,aid);
  // 1) 手風運氣：三分同罰球用聯盟平均（36%、78%）重算
  const lk=t=>3*(t.t3m-0.36*t.t3a)+(t.ftm-0.78*t.fta);const lH=lk(H),lA=lk(A);
  const adjM=g.m-(lH-lA);
  const hot=(t,l,n,sg)=>{if(t.t3a>=8&&Math.abs(l)>=3)out.why.push({w:Math.abs(l),d:(l>0?-1:1)*sg,t:`${n} 三分 ${t.t3m}/${t.t3a}（${Math.round(t.t3m/t.t3a*100)}%），${l>0?'高過':'低過'}正常 36%，大約${l>0?'多':'少'}咗 ${Math.abs(l).toFixed(0)} 分係手風，${l>0?'之後好大機會回落':'之後有機會回升'}`});};
  hot(H,lH,HN,1);hot(A,lA,AN,-1);
  // 2) 今晚表現（扣走手風）輕微修正實力，最多佔 15%
  const form=adjM*48/g.el;const w=0.15*Math.min(1,g.el/48);let m2=mu+w*(form-mu);
  if(Math.abs(adjM)>=4)out.why.push({w:5,d:adjM>0?1:-1,t:`扣走手風之後，${adjM>0?HN:AN} 今晚仍然淨勝大約 ${Math.abs(adjM).toFixed(0)} 分，係真實力唔係靠運氣`});
  const posH=(H.oreb-A.oreb)-(H.to-A.to);
  if(Math.abs(posH)>=4)out.why.push({w:Math.abs(posH)/2,d:posH>0?1:-1,t:`${posH>0?HN:AN} 搶多 ${Math.abs(H.oreb-A.oreb)} 個進攻籃板、失誤${(posH>0?H.to-A.to:A.to-H.to)<=0?'少':'多'} ${Math.abs(H.to-A.to)} 個，多咗出手機會，表現唔係靠運氣`});
  // 3) 主力犯規麻煩 / 被逐
  const lim=g.per<=1?2:g.per===2?3:g.per===3?4:5;
  const pen=(tid,n,sgn)=>{const ps=players(sum,tid).filter(p=>p.start);let d=0;ps.forEach(p=>{if(p.ej){d+=2.5;out.why.push({w:4,d:-sgn,t:`${n} 正選 ${p.n} 已被逐離場`});}else if(p.pf>=lim&&g.rem>=6){d+=1;out.why.push({w:3,d:-sgn,t:`${n} 正選 ${p.n} 已經 ${p.pf} 次犯規，之後要坐板凳或者唔敢防守`});}});d=Math.min(d,4);m2+=sgn*-d;};
  pen(hid,HN,1);pen(aid,AN,-1);
  // 4) 近 5 分鐘走勢（只作參考，唔計入勝率）
  const pi=playsInfo(sum,hid,aid,g);if(Math.abs(pi.run5)>=8)out.why.push({w:1,d:0,t:`近 5 分鐘 ${pi.run5>0?HN:AN} 打出 +${Math.abs(pi.run5)} 走勢（走勢多數係短暫，模型唔會因此加分）`});
  out.adj=Math.max(-6,Math.min(6,m2-mu));out.mu=mu+out.adj;out.why.sort((a,b)=>b.w-a.w);return out;
}
function cbk(g){const T=(L.M&&L.M.comeback)||[];const d=Math.abs(g.m);if(d<5||!T.length)return '';
  const ts=[12,24,36,42];let t=ts.filter(x=>x<=g.el+0.01).pop();if(!t)t=12;
  const r=T.find(x=>x.t===t&&d>=x.lo&&d<=x.hi);if(!r)return '';const nm={12:'第1節完',24:'半場',36:'第3節完',42:'第4節剩 6 分鐘'}[t];
  return `<div class="small"><b>俾人追返嘅機會：</b>歷史上${nm}領先 ${r.lo}–${r.hi>50?'20+':r.hi} 分，有 <b class="neg">${Math.round(r.act*100)}%</b> 場數最後俾人追返反勝（${r.n} 場）。</div>`;}
function logHTML(){const G=L.D&&L.D.live_log;if(!G)return '';const f=G.first||{};
  const head=f.n?`已完場 ${f.n} 場：中 ${Math.round(f.hit*100)}%（模型預計 ${Math.round(f.exp*100)}%）`:'未有完場記錄，由今日開始累積';
  const rows=(G.games||[]).slice(0,12).map(x=>{const[id,d,a,h,fin,recs,dgs]=x;const isD=!recs.length;const r=recs[0]||(dgs||[])[0];if(!r)return '';const side=r[3]==='h'?h:a;const won=fin?((r[3]==='h')===(fin[1]>fin[0])):null;
    return `<div class="lv-lg"><div><b>${esc(zh(a))} ${fin?fin[0]+' : '+fin[1]:''} ${esc(zh(h))}</b><span class="small mut"> ${esc(d.slice(5))}</span></div><div class="small">${esc(r[0])}（${r[1]}:${r[2]}）${isD?'冷門細注':'建議'} ${esc(zh(side))} ${pc(r[4])}　${won===null?'<span class="mut">進行中</span>':won?'<b class="pos">中</b>':'<b class="neg">唔中</b>'}</div></div>`;}).join('');
  const dg=G.dog||{};const dh=dg.n?`<p class="small">走地冷門細注：已完場 ${dg.n} 場，中 ${Math.round(dg.hit*100)}%（模型預計 ${Math.round(dg.exp*100)}%）。</p>`:'<p class="small mut">走地冷門細注：未有完場記錄。</p>';
  return `<details class="fold"><summary>走地建議記錄（${head}）</summary><p class="small mut">網站每 15 分鐘自動記低進行中比賽嘅建議，完場後對結果。每場只計第一個建議。要累積 50 場以上先睇得出準唔準。</p>${dh}${rows||'<p class="small mut">暫時冇記錄。</p>'}</details>`;}
// ---------- 走地總覽：一眼睇晒邊場值得睇、要幾高賠率先落 ----------
// 賽前弱隊落後時嘅歷史反勝率（由 comeback 表減去賽前熱門嘅場次）
const CBN={12:'第1節完',24:'半場',36:'第3節完',42:'第4節剩 6 分鐘'};
function dogRows(){const T=(L.M&&L.M.comeback)||[];return T.map(r=>{const nf=r.nf||0,fw=r.actf==null?nf*r.act:nf*r.actf,n=r.n-nf;return n>=20?{t:r.t,lo:r.lo,hi:r.hi,n,p:Math.max(0,(r.n*r.act-fw)/n)}:null;}).filter(Boolean);}
function dogHist(el,d){const ts=[12,24,36,42];let t=ts.filter(x=>x<=el+0.01).pop()||12;return dogRows().find(x=>x.t===t&&d>=x.lo&&d<=x.hi)||null;}
function dogTable(){const D=dogRows().filter(x=>x.t<=36);if(!D.length)return '';
  return `<details class="lv-dt"><summary class="small">弱隊落後反勝率（歷史）</summary><table class="small"><thead><tr><th>時間</th><th>落後</th><th>反勝</th><th>要幾多賠率</th></tr></thead><tbody>${D.map(x=>`<tr><td>${CBN[x.t]}</td><td>${x.lo}–${x.hi>50?'20+':x.hi} 分</td><td>${Math.round(x.p*100)}%</td><td>${x.p>0.01?(1.04/x.p).toFixed(1)+'+':'唔好追'}</td></tr>`).join('')}</tbody></table><p class="small mut">只計賽前弱隊（盤口睇淡嗰隊），約 1,500 場歷史比賽，場數少嘅格會唔準。反勝嗰場會記得好清楚，冇反到嘅八成好易唔記得，所以要睇數字。</p></details>`;}
function renderSum(evs){const el=$('#lv-sum');if(!el)return;
  const live=evs.filter(ev=>ev.competitions[0].status.type.state==='in');
  if(!live.length){const nx=evs.filter(ev=>ev.competitions[0].status.type.state==='pre').map(ev=>new Date(ev.date)).sort((a,b)=>a-b)[0];
    el.innerHTML=`<div class="lv-verdict pre"><h3>走地總覽</h3><p class="small">而家冇進行中嘅比賽。${nx?'下一場香港時間 '+nx.toLocaleTimeString('zh-HK',{timeZone:'Asia/Hong_Kong',hour:'2-digit',minute:'2-digit',hour12:false})+' 開波。':''}</p>${logHTML()}</div>`;return;}
  const R=live.map(ev=>{const g=gameState(ev);const sum=(L.sums||{})[ev.id]||null;const{sp}=preSpread(ev,sum);const mu0=sp==null?0:-sp;
    const F=factors(g,mu0,sum);const p=winP(g.m,mu0,g.rem);
    const hf=p>=0.5,pf=hf?p:1-p,team=zh((hf?g.h:g.a).team.displayName);
    let k,lab,rank;
    if(pf>=0.9||(g.rem<3&&Math.abs(g.m)>=8)){k='done';lab='大局已定，唔使睇';rank=4;}
    else if(g.rem<6){k='end';lab='尾段，風險高';rank=3;}
    else if(pf>=0.7&&pf<=0.85){k='hot';lab='可以考慮';rank=1;}
    else if(pf<0.7){k='mid';lab='未夠把握，唔好落';rank=2;}
    else{k='mid';lab='領先太多，賠率太低';rank=2.5;}
    const sd=hf?1:-1;const tdog=g.m!==0&&(g.m<0?mu0<0:mu0>0);return{ev,g,p,pf,team,k,lab,rank,mu0,tdog,need:1.04/pf,why:F.why.filter(y=>y.d*sd>0),risk:F.why.filter(y=>y.d*sd<0),has:!!sum};}).sort((a,b)=>a.rank-b.rank||(a.k==='hot'?(b.g.rem>=12)-(a.g.rem>=12)||b.pf-a.pf:a.pf-b.pf));
  const best=R.find(x=>x.k==='hot');
  const nm=x=>`${esc(zh(x.g.a.team.displayName))} ${x.g.as} : ${x.g.hs} ${esc(zh(x.g.h.team.displayName))}`;
  const whyList=x=>{const w=x.why.slice(0,3).map(y=>`<li>${esc(y.t)}</li>`);return w.length?w.join(''):'<li>臨場數據冇明顯異常</li>';};
  const top=best?`<div class="lv-best"><div class="small mut">而家最值得考慮</div>
     <div class="lv-best1"><b>${nm(best)}</b><span class="small mut">${esc(best.g.detail)}</span></div>
     <div class="lv-best2">落：<b>${esc(best.team)} 獨贏</b></div>
     <div class="lv-best2">條件：馬會賠率 <b class="pos">${best.need.toFixed(2)} 或以上</b>先落，低過就唔好落</div>
     <div class="small"><b>點解揀呢場：</b>模型勝率 ${pc(best.pf)}，喺穩陣範圍（70%–85%）入面最有把握${best.g.rem>=12?'，仲有充足時間':''}。即係大約每 10 次輸 ${Math.round((1-best.pf)*10)} 次。</div>${cbk(best.g)}
     ${best.why.length||best.risk.length?`<div class="small mut"><b>臨場情況（參考）：</b><ul class="lv-why">${best.why.concat(best.risk).slice(0,3).map(y=>`<li>${esc(y.t)}</li>`).join('')}</ul>呢啲用 1,500 場歷史比賽測試過，證實唔到會改變結果，所以冇計入勝率。</div>`:''}</div>`
    :`<div class="lv-best none"><div class="small mut">而家最值得考慮</div><div class="lv-best2"><b>暫時冇一場啱落，建議睇住先。</b></div><div class="small mut">穩陣模式：要有一隊勝率去到 70%–85% 先會出建議。低過未夠把握，高過賠率太低。</div></div>`;
  const DG=R.filter(x=>x.g.el>=10&&x.g.el<=24.01&&x.g.rem>=6&&x.g.m!==0&&(1-x.pf)>=0.2&&(1-x.pf)<=0.45).map(x=>{const pd=1-x.pf,tr=x.g.m<0?x.g.h:x.g.a;return Object.assign({},x,{pd,dn:zh(tr.team.displayName),dneed:1.04/pd,hh:x.tdog?dogHist(x.g.el,Math.abs(x.g.m)):null});});
  // 唔好追：賽前弱隊半場前落後 15 分以上，或者第 3 節之後落後 10 分以上
  const NO=R.filter(x=>x.tdog&&x.k!=='done'&&((x.g.el<=24.01&&Math.abs(x.g.m)>=15)||(x.g.el>=36&&Math.abs(x.g.m)>=10))).map(x=>{const tr=x.g.m<0?x.g.h:x.g.a;return{x,dn:zh(tr.team.displayName),hh:dogHist(x.g.el,Math.abs(x.g.m))};});
  const noH=NO.length?`<div class="lv-no small"><b class="neg">唔好追</b>${NO.map(o=>`<div>${esc(o.dn)} 落後 ${Math.abs(o.x.g.m)} 分（${esc(o.x.g.detail)}）：${o.hh?`歷史上同類情況只有 ${Math.round(o.hh.p*100)}% 反勝`:'歷史上好少反勝'}，賠率再高都唔抵。</div>`).join('')}</div>`:'';
  const dogH=DG.length?`<div class="lv-dog"><div class="small"><b>走地冷門細注</b>（只宜細注）</div>${DG.map(x=>`<div class="lv-dg" data-id="${x.ev.id}"><b>${nm(x)}</b> <span class="small mut">${esc(x.g.detail)}</span><div>${esc(x.dn)} 落後 ${Math.abs(x.g.m)} 分，模型勝率 ${pc(x.pd)}：馬會賠率 <b class="pos">${x.dneed.toFixed(2)} 或以上</b>先落</div>${x.hh?`<div class="small mut">歷史：賽前弱隊喺${CBN[x.hh.t]}落後 ${x.hh.lo}–${x.hh.hi>50?'20+':x.hh.hi} 分，約 ${Math.round(x.hh.p*100)}% 最後反勝（${x.hh.n} 場）。</div>`:''}</div>`).join('')}<p class="small mut">只喺第 1 節完至半場出現：歷史上呢段時間落後隊反勝比模型估高少少（約 3–4%），但未證實。大約每 10 次中 2–4 次，連輸好正常，每注只可以落好細，建議唔好超過本金 0.5%。</p>${noH}${dogTable()}</div>`:`<div class="lv-dog"><div class="small"><b>走地冷門細注</b></div><p class="small mut">而家冇合適場次（要第 1 節完至半場、落後隊模型勝率 20%–45%）。</p>${noH}${dogTable()}</div>`;
  const rows=R.filter(x=>x!==best).map(x=>`<button type="button" class="lv-sr ${x.k}" data-id="${x.ev.id}"><div class="lv-sr1"><b>${nm(x)}</b><span class="small mut">${esc(x.g.detail)}</span></div>
    <div class="lv-sr2"><span class="lv-k">${x.lab}</span></div>
    <div class="lv-sr3">${x.k==='done'?`<span class="mut">${esc(x.team)} 勝率 ${pc(x.pf)}，賠率太低唔值得落</span>`:(x.k==='hot'?`睇好 <b>${esc(x.team)}</b>（${pc(x.pf)}）：賠率 <b class="pos">${x.need.toFixed(2)}+</b> 先落`:`<span class="mut">${esc(x.team)} 勝率 ${pc(x.pf)}，${x.k==='end'?'尾段變數大':x.pf<0.7?'未夠 70%':'賠率太低'}，唔好落</span>`)}</div>
    </button>`).join('');
  el.innerHTML=`<div class="lv-verdict"><h3>走地總覽（${live.length} 場進行中）</h3>${top}${dogH}${rows?'<div class="small mut" style="margin:10px 0 4px">其他場</div>'+rows:''}<p class="small mut">模型只計比分、剩餘時間同賽前盤口，用 1,500 場歷史比賽校準：佢話 70% 嘅時候實際大約贏 69%。即係有把握都會輸，唔好一場落大注。睇唔到：中途傷退、馬會即時賠率，所以一定要自己對賠率。撳一場睇詳情。</p>${logHTML()}</div>`;
  if(best){const bb=el.querySelector('.lv-best');bb.dataset.id=best.ev.id;bb.style.cursor='pointer';}
  $$('#lv-sum .lv-sr, #lv-sum .lv-dg, #lv-sum .lv-best[data-id]').forEach(b=>b.addEventListener('click',()=>{L.sel=b.dataset.id;L.sum=null;L.last=0;refresh(true);const d=$('#lv-detail');if(d)d.scrollIntoView({behavior:'smooth'});}));}
function render(){
  const box=$('#lv-list');if(!box)return;
  const evs=(L.sb&&L.sb.events)||[];
  $('#lv-err').textContent=L.err||L.note||'';$('#lv-err').className=L.err?'bad small':'hint small';
  $('#lv-stamp').textContent='最後更新 '+new Date(L.last).toLocaleTimeString('zh-HK',{timeZone:'Asia/Hong_Kong',hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false})+'（比賽進行中每 30 秒自動更新）';
  if(!evs.length){box.innerHTML='<p class="hint">這一日沒有 NBA 比賽。</p>';$('#lv-detail').innerHTML='';return;}
  box.innerHTML=evs.map(ev=>{
    const g=gameState(ev);const{sp}=preSpread(ev,ev.id===L.sel?L.sum:null);
    const mu=sp==null?0:-sp;const p=g.st==='pre'?winP(0,mu,48):winP(g.m,mu,g.rem);
    const t=new Date(ev.date).toLocaleTimeString('zh-HK',{timeZone:'Asia/Hong_Kong',hour:'2-digit',minute:'2-digit',hour12:false});
    const trail=g.m<0?'h':g.m>0?'a':null;const favH=mu>0;
    const tag=g.st==='in'&&Math.abs(g.m)>=10&&trail&&((trail==='h')===favH)&&Math.abs(mu)>=3?'<span class="lv-tag">賽前熱門落後 '+Math.abs(g.m)+' 分</span>':'';
    const stTxt=g.st==='pre'?'香港時間 '+t:esc(g.detail);
    return `<button class="lv-g${ev.id===L.sel?' on':''}${g.st==='in'?' live':''}" data-id="${ev.id}">
      <div class="lv-st">${g.st==='in'?'<i class="dot"></i>':''}${stTxt}${tag}</div>
      <div class="lv-row"><span>${esc(zh(g.a.team.displayName))}</span><b>${g.st==='pre'?'':g.as}</b><em>${pc(1-p)}</em></div>
      <div class="lv-row"><span>${esc(zh(g.h.team.displayName))}（主）</span><b>${g.st==='pre'?'':g.hs}</b><em>${pc(p)}</em></div>
    </button>`;}).join('');
  $$('#lv-list .lv-g').forEach(b=>b.addEventListener('click',()=>{L.sel=b.dataset.id;L.sum=null;L.last=0;refresh(true);}));
  renderDetail();
  try{renderSum(evs);}catch(e){}
}

function teamStats(sum,tid){
  const t=((sum&&sum.boxscore&&sum.boxscore.teams)||[]).find(x=>x.team.id===tid);const o={};
  (t&&t.statistics||[]).forEach(s=>{o[s.name]=s.displayValue;});return o;
}
function mk(s){const[a,b]=String(s||'0-0').split('-').map(Number);return[a||0,b||0];}
function playsInfo(sum,hid,aid,g){
  const pl=(sum&&sum.plays)||[];const out={run5:0,series:[],last:[]};
  if(!pl.length)return out;
  const curEl=g.el;let m5=0;
  pl.forEach(p=>{const per=(p.period||{}).number||1;const el=elapsed(per,(p.clock||{}).displayValue);
    const m=(p.homeScore||0)-(p.awayScore||0);if(el<=curEl-5)m5=m;out.series.push([el,m,per,(p.clock||{}).displayValue]);});
  out.run5=g.m-m5;
  out.last=pl.filter(p=>p.scoringPlay).slice(-6).reverse().map(p=>({t:'第'+((p.period||{}).number)+'節 '+((p.clock||{}).displayValue||''),x:p.text,s:p.awayScore+'-'+p.homeScore}));
  return out;
}
function players(sum,tid){
  const b=((sum&&sum.boxscore&&sum.boxscore.players)||[]).find(x=>x.team.id===tid);if(!b)return[];
  const st=b.statistics[0];const k=st.keys||[];const ix=n=>k.indexOf(n);
  return st.athletes.filter(a=>!a.didNotPlay).map(a=>{const v=a.stats||[];return{n:a.athlete.shortName||a.athlete.displayName,start:a.starter,ej:a.ejected,on:a.active,
    min:+v[ix('minutes')]||0,pts:+v[ix('points')]||0,fg:v[ix('fieldGoalsMade-fieldGoalsAttempted')]||'',tp:v[ix('threePointFieldGoalsMade-threePointFieldGoalsAttempted')]||'',pf:+v[ix('fouls')]||0,pm:v[ix('plusMinus')]||''};}).sort((x,y)=>y.min-x.min);
}
function injuries(sum,tid){const t=((sum&&sum.injuries)||[]).find(x=>x.team&&x.team.id===tid);return((t&&t.injuries)||[]).map(i=>({n:(i.athlete||{}).displayName,st:i.status||(i.type||{}).description||''}));}

function cbRef(el,def){
  const M=L.M;if(!M||!M.comeback||def<5)return null;
  const T=[12,24,36,42].reduce((a,b)=>Math.abs(b-el)<Math.abs(a-el)?b:a,12);
  return M.comeback.find(r=>r.t===T&&def>=r.lo&&def<=r.hi)||null;
}

function renderDetail(){
  const el=$('#lv-detail');const ev=((L.sb&&L.sb.events)||[]).find(e=>e.id===L.sel);
  if(!ev){el.innerHTML='';return;}
  const g=gameState(ev);const sum=L.sum;const hid=g.h.team.id,aid=g.a.team.id;
  const H=zh(g.h.team.displayName),A=zh(g.a.team.displayName);
  const{sp,src}=preSpread(ev,sum);const mu=sp==null?0:-sp;
  const p=g.st==='pre'?winP(0,mu,48):winP(g.m,mu,g.rem);
  const wpArr=(sum&&sum.winprobability)||[];const espn=wpArr.length?wpArr[wpArr.length-1].homeWinPercentage:null;
  const ls=(c)=>(c.linescores||[]).map(x=>x.value!=null?x.value:x.displayValue);
  const lsA=ls(g.a),lsH=ls(g.h);const nq=Math.max(lsA.length,lsH.length,4);
  const qh=Array.from({length:nq},(_,i)=>`<th>${i<4?'第'+(i+1)+'節':'加時'+(i-3)}</th>`).join('');
  const qr=(arr)=>Array.from({length:nq},(_,i)=>`<td>${arr[i]!=null?arr[i]:''}</td>`).join('');
  const trailSide=g.m<0?'h':g.m>0?'a':null;
  const def=Math.abs(g.m);const ref=g.st==='in'?cbRef(g.el,def):null;
  const trailFav=trailSide&&((trailSide==='h')===(mu>0))&&Math.abs(mu)>=4;
  // 數據
  const sh=teamStats(sum,hid),sa=teamStats(sum,aid);const T=(L.M&&L.M.teams)||{};const lg=(L.M&&L.M.lg)||{p3:0.36,p2:0.53};
  const luck=(s,tid)=>{const[fgm,fga]=mk(s['fieldGoalsMade-fieldGoalsAttempted']);const[tpm,tpa]=mk(s['threePointFieldGoalsMade-threePointFieldGoalsAttempted']);const p3=(T[tid]||lg).p3,p2=(T[tid]||lg).p2;
    return{tp:3*(tpm-tpa*p3),two:2*((fgm-tpm)-(fga-tpa)*p2),p3,tpm,tpa,fgm,fga};};
  const lh=luck(sh,hid),la=luck(sa,aid);
  const pi=playsInfo(sum,hid,aid,g);
  const rowS=(lab,a,h,note)=>`<tr><td>${lab}</td><td>${a}</td><td>${h}</td><td class="mut small">${note||''}</td></tr>`;
  const sgn=x=>(x>0?'+':'')+x.toFixed(1);
  const pA=players(sum,aid),pH=players(sum,hid);
  const lim=g.el<12?2:g.el<24?3:g.el<36?4:5;
  const plT=(arr,team)=>arr.length?`<table class="lv-pl"><thead><tr><th>${esc(team)}</th><th>時間</th><th>分</th><th>投籃</th><th>三分</th><th>犯規</th><th>+/-</th></tr></thead><tbody>${arr.slice(0,9).map(x=>`<tr class="${x.start?'st':''}"><td>${esc(x.n)}${x.start?' <span class="mut small">正選</span>':''}${x.ej?' <span class="bad small">被逐</span>':''}</td><td>${x.min}</td><td>${x.pts}</td><td>${esc(x.fg)}</td><td>${esc(x.tp)}</td><td class="${x.pf>=lim&&g.st==='in'?'bad':''}">${x.pf}</td><td>${esc(x.pm)}</td></tr>`).join('')}</tbody></table>`:'<p class="hint small">開賽後顯示。</p>';
  const injT=(arr,team)=>arr.length?`<p class="small"><b>${esc(team)}</b>：${arr.map(i=>esc(i.n)+'（'+esc(i.st)+'）').join('、')}</p>`:'';
  const trouble=(arr)=>arr.filter(x=>x.pf>=lim&&x.min>=10).map(x=>x.n+' '+x.pf+' 犯');
  const tA=trouble(pA),tH=trouble(pH);
  const fac=(L.M&&L.M.factors)||[];
  const notes=[];
  if(g.st==='in'&&sum&&sum.boxscore){
    const lead=g.m>0?'h':g.m<0?'a':null;
    if(lead){const Ld=lead==='h'?lh:la,Tr=lead==='h'?la:lh;const LN=lead==='h'?H:A,TN=lead==='h'?A:H;
      if(Ld.tp-Tr.tp>=6)notes.push(`${esc(LN)}三分比自己本季命中率多入約 ${(Ld.tp-Tr.tp).toFixed(0)} 分（相對${esc(TN)}），分差有部分來自手風。`);
      if(Tr.tp-Ld.tp>=6)notes.push(`落後的${esc(TN)}三分手風反而較好（多入約 ${(Tr.tp-Ld.tp).toFixed(0)} 分），分差主要不是手風造成。`);}
    if(Math.abs(pi.run5)>=8)notes.push(`近 5 分鐘${pi.run5>0?esc(H):esc(A)}打出 ${Math.abs(pi.run5)} 分淨勝。`);
    if(tA.length)notes.push(`${esc(A)}犯規麻煩：${esc(tA.join('、'))}。`);
    if(tH.length)notes.push(`${esc(H)}犯規麻煩：${esc(tH.join('、'))}。`);
  }
  const fairA=1/(1-p),fairH=1/p;
  const need=pp=>pp<0.04||pp>0.97?null:1.04/pp;
  const nA=need(1-p),nH=need(p);
  const vrow=(name,pp,n)=>`<div class="lv-need"><span>${esc(name)}<small>模型勝率 ${pc(pp)}</small></span>${n?`<b>賠率 ${n.toFixed(2)} 或以上先落</b>`:'<b class="mut">唔好落（勝負已經好明顯）</b>'}</div>`;
  const fH=p>=0.5,fp=fH?p:1-p,fN=fH?H:A,dN=fH?A:H,fn=fH?nH:nA;
  const verdict=g.st==='in'?`<div class="lv-verdict"><h3>落邊隊</h3>${fp>0.85?`<div class="lv-need"><span>${esc(fN)}<small>模型勝率 ${pc(fp)}</small></span><b class="mut">唔好落（賠率太低）</b></div>`:fp<0.7?`<div class="lv-need"><span>${esc(fN)}<small>模型勝率 ${pc(fp)}</small></span><b class="mut">未夠把握（要 70% 以上），唔好落</b></div>`:`<div class="lv-need"><span>只考慮 <b>${esc(fN)}</b> 獨贏<small>模型勝率 ${pc(fp)}</small></span><b>馬會賠率 ${fn.toFixed(2)} 或以上先落</b></div>`}<p class="small mut">${esc(dN)} 勝率 ${pc(1-fp)}，低過 50%，唔考慮。每場最多只會建議一隊；穩陣模式：勝率要喺 70%–85% 先會建議。數字每 30 秒跟比分更新。</p></div>`
    :g.st==='pre'?`<div class="lv-verdict pre"><h3>未開賽</h3><p class="small">走地要開波後先用。想賽前落注，去「今日精選」或「賽程」睇建議。</p></div>`
    :`<div class="lv-verdict pre"><h3>已完場</h3><p class="small">揀另一場進行中嘅比賽。</p></div>`;
  el.innerHTML=`
  <div class="chart-box lv-head">
    <div class="lv-score"><div><span>${esc(A)}</span><b>${g.st==='pre'?'-':g.as}</b></div><div class="lv-mid">${g.st==='in'?'<i class="dot"></i>':''}${esc(g.st==='pre'?'未開賽':g.detail)}</div><div><b>${g.st==='pre'?'-':g.hs}</b><span>${esc(H)}（主）</span></div></div>
    <div class="table-wrap"><table class="lv-q"><thead><tr><th></th>${qh}<th>總分</th></tr></thead><tbody><tr><td>${esc(A)}</td>${qr(lsA)}<td><b>${g.st==='pre'?'-':g.as}</b></td></tr><tr><td>${esc(H)}</td>${qr(lsH)}<td><b>${g.st==='pre'?'-':g.hs}</b></td></tr></tbody></table></div>
  </div>
  ${verdict}
  <div class="chart-box"><h3>輸入你見到嘅走地賠率</h3>
    <div class="lv-ev">
      <label>${esc(A)} 賠率<input type="number" step="any" min="1.01" id="lv-oa" inputmode="decimal"></label>
      <label>${esc(H)} 賠率<input type="number" step="any" min="1.01" id="lv-oh" inputmode="decimal"></label>
    </div>
    <div id="lv-evout" class="lv-evout"></div>
  </div>
  <details class="fold lv-more"${L.fold?' open':''}><summary>更多比賽數據（勝率、手風、球員、走勢）</summary>
  <div class="cards lv-cards">
    <div class="card"><div class="k">本站即時勝率</div><div class="v">${esc(A)} ${pc(1-p)}</div><div class="s">${esc(H)} ${pc(p)}</div></div>
    <div class="card"><div class="k">公平賠率（未計抽水）</div><div class="v">${fairA<100?fairA.toFixed(2):'100+'} / ${fairH<100?fairH.toFixed(2):'100+'}</div><div class="s">客 / 主</div></div>
    <div class="card"><div class="k">ESPN 即時勝率</div><div class="v">${espn==null?'-':esc(A)+' '+pc(1-espn)}</div><div class="s">${espn==null?'開賽後顯示':esc(H)+' '+pc(espn)}</div></div>
    <div class="card"><div class="k">賽前讓分（主隊）</div><div class="v">${sp==null?'-':(sp>0?'+':'')+sp}</div><div class="s">${sp==null?'找不到盤口，當作 0':'來源：'+esc(src)}</div></div>
  </div>
  ${ref?`<div class="chart-box"><h3>歷史反超參考</h3><p class="small">近兩季，第 ${ref.t} 分鐘左右落後 ${ref.lo}${ref.hi<99?'–'+ref.hi:'+'} 分的球隊，最後反勝 <b>${pc(ref.act)}</b>（${ref.n} 次）；模型估算平均 ${pc(ref.mod)}。${ref.actf!=null?`如果落後一方是賽前讓 4 分以上的熱門，反勝率是 <b>${pc(ref.actf)}</b>（${ref.nf} 次）。`:''}${trailFav?'<br>這場落後一方正是賽前熱門，模型已按賽前讓分計入。':''}</p></div>`:''}
  <div class="chart-box"><h3>比賽數據</h3>
    <div class="table-wrap"><table class="lv-st"><thead><tr><th></th><th>${esc(A)}</th><th>${esc(H)}</th><th>說明</th></tr></thead><tbody>
      ${rowS('投籃',esc(sa['fieldGoalsMade-fieldGoalsAttempted']||'-')+' '+(sa.fieldGoalPct?sa.fieldGoalPct+'%':''),esc(sh['fieldGoalsMade-fieldGoalsAttempted']||'-')+' '+(sh.fieldGoalPct?sh.fieldGoalPct+'%':''))}
      ${rowS('三分',esc(sa['threePointFieldGoalsMade-threePointFieldGoalsAttempted']||'-')+' '+(sa.threePointFieldGoalPct?sa.threePointFieldGoalPct+'%':''),esc(sh['threePointFieldGoalsMade-threePointFieldGoalsAttempted']||'-')+' '+(sh.threePointFieldGoalPct?sh.threePointFieldGoalPct+'%':''),'本季：客 '+pc((T[aid]||lg).p3)+'，主 '+pc((T[hid]||lg).p3))}
      ${rowS('三分手風',sgn(la.tp)+' 分',sgn(lh.tp)+' 分','比自己本季命中率多入（+）或少入（−）的分數')}
      ${rowS('兩分手風',sgn(la.two)+' 分',sgn(lh.two)+' 分','')}
      ${rowS('罰球',esc(sa['freeThrowsMade-freeThrowsAttempted']||'-'),esc(sh['freeThrowsMade-freeThrowsAttempted']||'-'))}
      ${rowS('前場籃板',esc(sa.offensiveRebounds||'-'),esc(sh.offensiveRebounds||'-'))}
      ${rowS('失誤',esc(sa.totalTurnovers||sa.turnovers||'-'),esc(sh.totalTurnovers||sh.turnovers||'-'))}
      ${rowS('犯規',esc(sa.fouls||'-'),esc(sh.fouls||'-'))}
      ${rowS('近 5 分鐘走勢',pi.run5<0?'+'+(-pi.run5):pi.run5===0?'0':String(-pi.run5),pi.run5>0?'+'+pi.run5:String(pi.run5),'這段時間的淨得分')}
    </tbody></table></div>
    ${notes.length?'<ul class="lv-notes">'+notes.map(n=>'<li>'+n+'</li>').join('')+'</ul>':''}
    <p class="hint small">這些因素已用近兩季約 1,300 場比賽回測：加入勝率模型後都未能穩定改善預測，所以只作參考，未計入上面的勝率。詳情見頁底。</p>
  </div>
  <div class="chart-box"><h3>勝率走勢（${esc(H)} 勝率）</h3><div style="position:relative;height:220px"><canvas id="lv-chart"></canvas></div></div>
  <div class="chart-box"><h3>球員狀態</h3><p class="hint small">犯規達 ${lim} 次以紅色標示（按目前節數的犯規麻煩門檻）。</p>
    <div class="lv-pls"><div class="table-wrap">${plT(pA,A)}</div><div class="table-wrap">${plT(pH,H)}</div></div>
    ${injT(injuries(sum,aid),A)}${injT(injuries(sum,hid),H)}
  </div>
  ${pi.last.length?`<div class="chart-box"><h3>最近得分</h3><ul class="lv-plays">${pi.last.map(x=>`<li><span class="mut">${esc(x.t)}</span> ${esc(x.x)} <b>${esc(x.s)}</b></li>`).join('')}</ul></div>`:''}
  </details>`;
  const fd=el.querySelector('.lv-more');if(fd)fd.addEventListener('toggle',()=>{L.fold=fd.open;});
  const evCalc=()=>{const oa=+$('#lv-oa').value,oh=+$('#lv-oh').value;const out=[];
    const one=(name,pp,o,pick)=>{if(!(o>1))return;const ev=pp*o-1;const v=ev>=0.04?['pos','可以落']:ev>0?['mut','優勢太細，唔落都得']:['neg','唔好落'];out.push(`<div class="lv-evrow"><span>${esc(name)} @ ${o}</span><b class="${v[0]}">${v[1]}</b><span class="small mut">期望值 ${(ev*100).toFixed(1)}%</span><button type="button" class="lv-log" data-pick="${esc(pick)}" data-o="${o}">記錄這注</button></div>`);};
    one(A,1-p,oa,A+' 獨贏（走地）');one(H,p,oh,H+' 獨贏（走地）');
    if(oa>1&&oh>1){const vig=1/oa+1/oh-1;out.push(`<p class="small mut">這個走地盤的抽水約 ${(vig*100).toFixed(1)}%。</p>`);}
    $('#lv-evout').innerHTML=out.join('')||'<p class="hint small">輸入賠率後顯示。</p>';
    $$('#lv-evout .lv-log').forEach(b=>b.addEventListener('click',()=>logBet(b.dataset.pick,b.dataset.o,A,H)));
    store.set('lv_o_'+ev.id,JSON.stringify([$('#lv-oa').value,$('#lv-oh').value]));};
  try{const sv=JSON.parse(store.get('lv_o_'+ev.id)||'null');if(sv){$('#lv-oa').value=sv[0];$('#lv-oh').value=sv[1];}}catch(e){}
  $('#lv-oa').addEventListener('input',evCalc);$('#lv-oh').addEventListener('input',evCalc);evCalc();
  drawChart(pi.series,mu,wpArr,sum);
}

function drawChart(series,mu,wpArr,sum){
  const cv=$('#lv-chart');if(!cv||!window.Chart)return;
  if(L.chart){L.chart.destroy();L.chart=null;}
  if(!series.length){cv.parentElement.innerHTML='<p class="hint small">開賽後顯示。</p>';return;}
  const ours=[],esp=[];const pl=(sum&&sum.plays)||[];const wmap={};wpArr.forEach(w=>{wmap[w.playId]=w.homeWinPercentage;});
  series.forEach((s,i)=>{const[el,m,per,clk]=s;const rem=per<=4?Math.max(48-el,0):remain(per,clk);ours.push({x:el,y:winP(m,mu,rem)*100});const id=pl[i]&&pl[i].id;if(id in wmap)esp.push({x:el,y:wmap[id]*100});});
  const thin=a=>a.filter((_,i)=>i%2===0||i===a.length-1);
  L.chart=new Chart(cv,{type:'line',data:{datasets:[{label:'本站',data:thin(ours),borderColor:'#3ecf8e',borderWidth:2,pointRadius:0,tension:0.1},{label:'ESPN',data:thin(esp),borderColor:'#5aa9ff',borderWidth:1.5,pointRadius:0,borderDash:[4,3],tension:0.1}]},
    options:{animation:false,maintainAspectRatio:false,parsing:false,scales:{x:{type:'linear',min:0,max:Math.max(48,series[series.length-1][0]),ticks:{stepSize:12,color:'#8d9aa8',callback:v=>v<48?'第'+(v/12+1)+'節':v===48?'完':''},grid:{color:'#232d38'}},y:{min:0,max:100,ticks:{color:'#8d9aa8',callback:v=>v+'%'},grid:{color:'#232d38'}}},plugins:{legend:{labels:{color:'#e6ebf0'}},tooltip:{callbacks:{label:c=>c.dataset.label+' '+c.parsed.y.toFixed(1)+'%'}}}}});
}

function logBet(pick,o,A,H){
  const btn=document.querySelector('#tabs button[data-tab="log"]');if(btn)btn.click();
  const d=new Date();const iso=new Date(d.getTime()+8*3600e3).toISOString().slice(0,10);
  const set=(id,v)=>{const e=document.getElementById(id);if(e)e.value=v;};
  set('b-date',iso);set('b-sport','NBA');set('b-match',A+' vs '+H);set('b-pick',pick);set('b-odds',o);
  const s=document.getElementById('b-stake');if(s)s.focus();
}

function renderBT(){
  const M=L.M;const el=$('#lv-bt');if(!el)return;
  if(!M){el.innerHTML='<p class="hint">回測數據未能載入。</p>';return;}
  const fac=(M.factors||[]).map(f=>`<tr><td>${esc(f.name)}</td><td class="${f.imp>0?'pos':'neg'}">${f.imp>0?'+':''}${f.imp.toFixed(2)}</td><td class="${f.cv>0?'pos':'neg'}">${f.cv>0?'+':''}${f.cv.toFixed(2)}</td><td>${f.lo.toFixed(2)} 至 ${f.hi.toFixed(2)}</td><td>${f.use?'<span class="ok">採用</span>':'<span class="mut">不採用</span>'}</td></tr>`).join('');
  const cb=(M.comeback||[]).filter(r=>r.lo>=10).map(r=>`<tr><td>${r.t===12?'首節完':r.t===24?'半場':r.t===36?'第三節完':'餘 6 分鐘'}</td><td>${r.lo}${r.hi<99?'–'+r.hi:'+'}</td><td>${pc(r.act)}</td><td>${pc(r.mod)}</td><td>${r.n}</td><td>${r.actf==null?'-':pc(r.actf)+'（'+r.nf+'）'}</td></tr>`).join('');
  const cal=(M.calib||[]).map(c=>`<tr><td>${Math.round(c.lo*100)}–${Math.round(c.lo*100+10)}%</td><td>${pc(c.p)}</td><td>${pc(c.y)}</td><td>${c.n}</td></tr>`).join('');
  el.innerHTML=`
  <p class="small">用上季 ${M.n_train} 場擬合、本季 ${M.n_test} 場測試（每場取第 6、12…45 分鐘的快照）。對數損失越低越準：本站模型 <b>${M.ll_base}</b>，ESPN 即時勝率 <b>${M.ll_espn}</b>，只用賽前讓分 ${M.ll_spread_only}。</p>
  <h4>反超比例（近兩季）</h4>
  <div class="table-wrap"><table><thead><tr><th>時間</th><th>落後分數</th><th>實際反勝</th><th>模型估算</th><th>次數</th><th>落後方是賽前熱門</th></tr></thead><tbody>${cb}</tbody></table></div>
  <h4>因素測試（加入後對數損失改善，單位：千分之一）</h4>
  <div class="table-wrap"><table><thead><tr><th>因素</th><th>本季測試</th><th>交叉驗證</th><th>90% 區間</th><th>結果</th></tr></thead><tbody>${fac}</tbody></table></div>
  <p class="hint small">正數代表加入後更準。只有本季測試和交叉驗證都為正、而且區間不包括 0 才會採用。三分手風在半場時有輕微幫助，但到第四節反而變差，整體不穩定。</p>
  <h4>校準（本季測試）</h4>
  <div class="table-wrap"><table><thead><tr><th>模型主隊勝率</th><th>平均估算</th><th>實際</th><th>次數</th></tr></thead><tbody>${cal}</tbody></table></div>`;
}

async function open(){
  await loadModel();renderBT();refresh(true);
  if(!L.timer)L.timer=setInterval(()=>{if(document.hidden)return;if(!$('#tab-live').classList.contains('on'))return;
    const evs=(L.sb&&L.sb.events)||[];const anyLive=evs.some(e=>e.competitions[0].status.type.state==='in');
    if(anyLive||Date.now()-L.last>300000)refresh(false);},30000);
}
document.addEventListener('DOMContentLoaded',()=>{
  const b=document.querySelector('#tabs button[data-tab="live"]');if(b)b.addEventListener('click',open);
  $$('#lv-day button').forEach(x=>x.addEventListener('click',()=>{L.dayOff=+x.dataset.off;L.note='';L.auto=1;$$('#lv-day button').forEach(y=>y.classList.toggle('on',y===x));L.sel=null;L.sum=null;refresh(true);}));
  const r=$('#lv-refresh');if(r)r.addEventListener('click',()=>refresh(true));
  if(location.hash==='#live'&&b)b.click();
});
window.__LIVE__=L;
})();
