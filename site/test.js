// （測試）頁：將現有工作台嘅每一步畫成「智能體」流程圖。動畫係示意，數字全部係真數據。
(function(){
'use strict';
const SUPA='https://gcdlnuluzfrusxjdfybt.supabase.co/functions/v1/api';
const $=s=>document.querySelector(s);
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const hm=t=>{if(!t)return '—';const d=new Date(t);return d.toLocaleTimeString('zh-HK',{hour:'2-digit',minute:'2-digit',hour12:false,timeZone:'Asia/Hong_Kong'});};
const ago=t=>t?Math.round((Date.now()-new Date(t).getTime())/60000):1e9;
const pc=x=>x==null?'—':Math.round(x*100)+'%';
const T={d:null,lv:null,timer:null,i:0};

// 9 個角色，全部對應工作台已經有嘅部分（大部分係普通程式，唔使 AI 費用）
const N=[
 {k:'data',n:'數據',c:'#4cc9f0',ai:0},
 {k:'inj',n:'傷停',c:'#90e0ef',ai:0},
 {k:'odds',n:'盤口',c:'#f9c74f',ai:0},
 {k:'model',n:'模型',c:'#3ecf8e',ai:0},
 {k:'ai',n:'AI 查事實',c:'#f72585',ai:1},
 {k:'risk',n:'風險否決',c:'#ff6b6b',ai:0},
 {k:'rep',n:'報告',c:'#c77dff',ai:0},
 {k:'live',n:'走地',c:'#ff9f1c',ai:0},
 {k:'bt',n:'回測',c:'#a0c4ff',ai:0},
];

function calc(){
  const d=T.d,lv=T.lv||{},M=(d.markets.football||[]).concat(d.markets.nba||[]),now=Date.now(),H48=now+48*3600e3;
  const mk=[];M.forEach(m=>(m.mkts||[]).forEach(x=>mk.push([m,x])));
  const ev=mk.filter(([,x])=>x.ev!=null),pos=ev.filter(([,x])=>x.ev>0);
  const soon=pos.filter(([m])=>{const t=new Date(m.utc).getTime();return t>now&&t<H48;});
  const cand=soon.filter(([m,x])=>m.sport==='football'&&(x.ps||0)>=0.55&&x.o<=2.5);
  const drop=soon.length-cand.length;
  const inj=(d.markets.nba||[]).reduce((a,m)=>a+((m.inj&&m.inj.home||[]).length+(m.inj&&m.inj.away||[]).length),0);
  const ot=Object.values((d.markets.odds_api||{}).t||{});const oLast=ot.length?Math.max(...ot)*1000:null;
  const h=d.markets.health||{},rows=(d.track.aiscore||{}).rows||[];
  const on=rows.filter(r=>r.st!=='cut').map(r=>r.name),cut=rows.filter(r=>r.st==='cut').map(r=>r.name);
  const pv=(d.track.pkai||{}).veto||{},clv=((d.track.clv||{}).g||{})['精選']||{};
  const ar=(d.track.arena||[])[0];
  const liveT=lv.loop?lv.loop*1000:null,liveAge=ago(liveT);
  const S={
   data:{t:d.generated_at,st:ago(d.generated_at)<40?'ok':'warn',out:`足球 ${(d.markets.football||[]).length} 場、NBA ${(d.markets.nba||[]).length} 場`,to:'model'},
   inj:{t:d.generated_at,st:'ok',out:`NBA 傷停 ${inj} 人（${esc(d.markets.injuries_date||'—')}）`,to:'model'},
   odds:{t:oLast,st:ago(oLast)<360?'ok':'warn',out:`${mk.length} 個盤口，最多比較 ${Math.max(0,...M.map(m=>(m.books||[]).length||0))} 間莊家`,to:'model'},
   model:{t:d.generated_at,st:'ok',out:`12 個統計模型計咗 ${ev.length} 注，正期望值 ${pos.length} 注`,to:'risk'},
   ai:{t:h.ai_ok,st:h.enabled===false?'off':ago(h.ai_ok)<240?'ok':'warn',out:`用緊：${on.join('、')||'—'}；本月 ¥${(h.arena_mtd||0).toFixed(1)}／${h.arena_cap||100}`,to:'risk'},
   risk:{t:d.generated_at,st:'ok',out:`48 小時內正期望值 ${soon.length} 注，唔夠條件剔走 ${drop} 注`,to:'rep'},
   rep:{t:d.generated_at,st:'ok',out:`候選精選 ${cand.length} 注（足球、勝率 55%+、賠率 2.5 以下）`,to:'chief'},
   live:{t:liveT,st:!liveT?'warn':liveAge<25?'ok':'bad',out:liveT?`${lv.runner==='github'?'GitHub':'Perplexity'} 行緊，馬會 ${lv.hk_n||0} 場，值得買 ${(lv.now||[]).length} 注`:'未連到',to:'chief'},
   bt:{t:d.generated_at,st:'ok',out:`精選 CLV ${clv.n||0} 注平均 ${clv.avg!=null?(clv.avg*100).toFixed(2)+'%':'—'}；否決 ${pv.n||0} 注`,to:'chief'},
  };
  return {S,cut,ar};
}

function svg(S){
  const W=340,C=170,R=128;
  const P=N.map((x,i)=>{const a=-Math.PI/2+i*2*Math.PI/N.length;return {...x,x:C+R*Math.cos(a),y:C+R*Math.sin(a)};});
  const col=k=>({ok:null,warn:'#f9c74f',bad:'#ff4d4d',off:'#666'}[S[k].st]);
  let g=`<svg viewBox="0 0 ${W} ${W}" class="ts-svg" role="img" aria-label="智能體流程圖"><defs><radialGradient id="tsg"><stop offset="0" stop-color="#fff" stop-opacity=".9"/><stop offset="1" stop-color="#3ecf8e" stop-opacity="0"/></radialGradient></defs>`;
  // 背景神經線
  for(let i=0;i<46;i++){const a=i*2.39,r1=20+((i*37)%90),r2=20+((i*53)%95);g+=`<line x1="${C+r1*Math.cos(a)}" y1="${C+r1*Math.sin(a)}" x2="${C+r2*Math.cos(a+1.1)}" y2="${C+r2*Math.sin(a+1.1)}" class="ts-nn"/>`;}
  g+=`<circle cx="${C}" cy="${C}" r="${R+22}" class="ts-ring"/><circle cx="${C}" cy="${C}" r="${R-22}" class="ts-ring2"/>`;
  P.forEach(p=>{g+=`<line x1="${C}" y1="${C}" x2="${p.x}" y2="${p.y}" class="ts-edge" id="te-${p.k}" style="stroke:${p.c}"/>`;});
  g+=`<circle id="ts-dot" r="5" fill="#fff" cx="${C}" cy="${C}" opacity="0"/>`;
  g+=`<circle cx="${C}" cy="${C}" r="34" fill="url(#tsg)" class="ts-core"/><circle cx="${C}" cy="${C}" r="26" class="ts-chief"/><text x="${C}" y="${C+5}" class="ts-ct">總控</text>`;
  P.forEach(p=>{const c=col(p.k)||p.c;g+=`<g class="ts-node" id="tn-${p.k}" data-k="${p.k}"><circle cx="${p.x}" cy="${p.y}" r="21" style="stroke:${c};fill:color-mix(in srgb, ${c} 18%, #0b0e12)"/><text x="${p.x}" y="${p.y+4}" class="ts-nt">${esc(p.n.replace('AI 查事實','AI').replace('風險否決','否決'))}</text></g>`;});
  return g+'</svg>';
}

function render(){
  const box=$('#ts-body');if(!box||!T.d)return;
  const {S,cut,ar}=calc();
  const lab={ok:'<b class="pos">正常</b>',warn:'<b class="amber">舊咗</b>',bad:'<b class="neg">停咗</b>',off:'<b class="mut">停用</b>'};
  const prog=N.map(x=>`<li id="tl-${x.k}"><span class="ts-sw" style="background:${x.c}"></span><b>${esc(x.n)}</b> ${lab[S[x.k].st]} <span class="mut small">${hm(S[x.k].t)}${x.ai?' · 用 AI':' · 普通程式，唔使錢'}</span><br><span class="small">${S[x.k].out}</span></li>`).join('');
  const nm=k=>k==='chief'?'總控':N.find(x=>x.k===k).n;
  const feed=N.map(x=>({t:S[x.k].t,s:`<b style="color:${x.c}">${esc(x.n)}</b> → ${nm(S[x.k].to)}：${S[x.k].out}`})).filter(x=>x.t).sort((a,b)=>new Date(b.t)-new Date(a.t));
  const busy=N.filter(x=>S[x.k].st==='ok').length;
  box.innerHTML=`<div class="ts-wrap"><div class="ts-viz">${svg(S)}<p class="small mut ts-cap">發光嘅節點 = 而家播緊嘅步驟（示意動畫）。顏色變黃／紅 = 真係舊咗或者停咗。撳節點睇詳情。</p><div id="ts-pop" class="small"></div></div>
  <div class="ts-side"><h3 class="ts-h">任務進度 <span class="mut small">${busy}/${N.length} 正常</span></h3><ul class="ts-prog">${prog}</ul>
  <h3 class="ts-h">訊號流</h3><ul class="ts-feed small">${feed.map(f=>`<li><span class="mono mut">${hm(f.t)}</span> ${f.s}</li>`).join('')}</ul>
  ${cut.length?`<p class="small mut">停用咗嘅 AI（慳錢）：${cut.map(esc).join('、')}</p>`:''}
  ${ar?`<p class="small mut">AI 擂台最多樣本：${esc(ar.name)} ${ar.n} 場，log loss ${ar.ll}（市場 ${ar.llm}，越細越好）。</p>`:''}
  <p class="small mut">呢頁只係將現有功能畫出嚟，冇加新 AI，唔會多收費。準唔準睇「數據」頁嘅 log loss 同 CLV，唔好睇動畫。</p></div></div>`;
  box.querySelectorAll('.ts-node').forEach(n=>n.addEventListener('click',()=>{const k=n.dataset.k,x=N.find(z=>z.k===k);$('#ts-pop').innerHTML=`<b style="color:${x.c}">${esc(x.n)}</b>（${hm(S[k].t)}）：${S[k].out}`;}));
  anim();
}

function anim(){
  clearInterval(T.timer);T.i=0;
  const step=()=>{
    if(!$('#tab-test')||!$('#tab-test').classList.contains('on')){clearInterval(T.timer);return;}
    const x=N[T.i%N.length];
    document.querySelectorAll('.ts-node,.ts-edge,.ts-prog li').forEach(e=>e.classList.remove('lit'));
    ['tn-','te-','tl-'].forEach(p=>{const e=document.getElementById(p+x.k);if(e)e.classList.add('lit');});
    const e=document.getElementById('te-'+x.k),dot=document.getElementById('ts-dot');
    if(e&&dot&&dot.animate){dot.setAttribute('opacity','1');dot.style.fill=x.c;
      const out=T.i%2===0;const a=[+e.getAttribute('x2'),+e.getAttribute('y2')],b=[170,170];const [s,f]=out?[a,b]:[a,b];
      dot.animate([{transform:`translate(${s[0]-170}px,${s[1]-170}px)`},{transform:`translate(${f[0]-170}px,${f[1]-170}px)`}],{duration:900,easing:'ease-in-out'});}
    T.i++;
  };
  step();T.timer=setInterval(step,1100);
}

async function load(){
  const box=$('#ts-body');if(box&&!T.d)box.innerHTML='<p class="mut">載入緊……</p>';
  try{if(!T.d&&window.APPDATA)T.d=window.APPDATA;if(!T.d){const r=await fetch('https://raw.githubusercontent.com/kongchunhoi0802-jpg/sports-model-workbench/main/data/data.json?t='+Math.floor(Date.now()/600000),{cache:'no-store'});T.d=await r.json();}}catch(e){if(box)box.innerHTML='<p class="neg">數據載入失敗。</p>';return;}
  try{const base=/github\.io$/.test(location.hostname)?SUPA:'';const r=await fetch(base+'/api/live_value',{cache:'no-store'});if(r.ok)T.lv=await r.json();}catch(e){}
  render();
}
document.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('button[data-tab="test"]');if(b)setTimeout(load,50);});
})();
