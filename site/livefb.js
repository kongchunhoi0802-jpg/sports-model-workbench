/* 足球走地：ESPN 免費即時比分＋紅牌，配合賽前預期入球（模型）同今季約 2000 場擬合嘅入球時間模型，計即時勝負、大細、下一隊入球 */
(function(){
'use strict';
const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)];
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const pc=x=>x>0.995?'>99%':x<0.005?'<1%':(x*100).toFixed(0)+'%';
const Z=n=>(typeof zh==='function'?zh(n):n);
const F={ev:{},sel:null,timer:null,last:0,err:''};
const BUF=1.05;  // 模型有誤差：要高過公平價 5% 先建議
const B=[0,15,30,45,60,75,90];
function M(){const D=window.APPDATA;return (D&&D.fb_live)||null;}
function W(t,w){let o=0;for(let i=0;i<6;i++){const a=B[i],b=B[i+1];o+=w[i]*Math.min(1,Math.max(0,(b-Math.max(t,a))/(b-a)));}
  o+=t<90?w[6]:w[6]*Math.max(.1,(97-t)/7);return o;}
function mu(lam,t,own,opp,d,P){const k=P.k;const st=d<=-2?k[0]:d===-1?k[1]:d===1?k[2]:d>=2?k[3]:0;return lam*W(t,P.w)*Math.exp(k[4]*own+k[5]*opp+st+k[6]);}
function pois(l,n){const o=[];let p=Math.exp(-l);for(let i=0;i<=n;i++){o.push(p);p*=l/(i+1);}return o;}
// 餘下入球分佈 → 最終比分
function grid(mh,ma){const a=pois(mh,10),b=pois(ma,10);return {a,b};}
function probs(st){const {a,b}=grid(st.mh,st.ma);let H=0,D=0,A=0;const tot={};
  for(let i=0;i<a.length;i++)for(let j=0;j<b.length;j++){const p=a[i]*b[j],fh=st.gh+i,fa=st.ga+j;if(fh>fa)H+=p;else if(fh===fa)D+=p;else A+=p;tot[fh+fa]=(tot[fh+fa]||0)+p;}
  return {H,D,A,tot};}
// 大細：支援 .5、整數、四分一盤（拆兩半）；返回公平賠率
function ouFair(tot,line,over){const parts=Math.round(line*4)%2?[line-.25,line+.25]:[line];let win=0,lose=0;
  parts.forEach(h=>{for(const [g,p] of Object.entries(tot)){const d=over?(+g-h):(h-+g);if(d>1e-9)win+=p/parts.length;else if(d<-1e-9)lose+=p/parts.length;}});
  return win>0?{o:1+lose/win,w:win,l:lose}:null;}
function state(ev,lm){const c=ev.competitions[0],s=c.status,tp=s.type;const T={};c.competitors.forEach(x=>T[x.homeAway]=x);
  let t=(s.clock||0)/60;if(tp.name==='STATUS_HALFTIME')t=45;if(s.period===1)t=Math.min(t,45);
  const red={h:0,a:0};(c.details||[]).forEach(d=>{if(d.redCard){const sd=d.team&&d.team.id===T.home.team.id?'h':'a';red[sd]++;}});
  const gh=+T.home.score||0,ga=+T.away.score||0;const P=M().model;
  const st={t,gh,ga,red,state:tp.state,clock:s.displayClock,detail:tp.shortDetail||tp.detail,ht:tp.name==='STATUS_HALFTIME',done:tp.completed};
  st.mh=tp.completed?0:mu(lm[0],tp.state==='pre'?0:t,red.h,red.a,gh-ga,P);st.ma=tp.completed?0:mu(lm[1],tp.state==='pre'?0:t,red.a,red.h,ga-gh,P);return st;}
let FB2=null;
async function refresh(){let X=M();
  if(!X){try{if(!FB2){const r=await fetch('data.json?fb='+Math.floor(Date.now()/600000),{cache:'no-store'});const j=await r.json();FB2=j.fb_live||null;}}catch(e){}
    if(FB2&&window.APPDATA){window.APPDATA.fb_live=FB2;X=FB2;}}
  if(!X){F.err='走地數據未載入，稍後再試。';render();return;}
  const sl=[...new Set(X.m.map(m=>m.sl))];F.err='';
  await Promise.all(sl.map(async s=>{try{const r=await fetch(`https://site.api.espn.com/apis/site/v2/sports/soccer/${s}/scoreboard`,{cache:'no-store'});if(!r.ok)throw 0;const j=await r.json();(j.events||[]).forEach(e=>{F.ev[e.id]=e;});}catch(e){F.err='部分聯賽比分攞唔到，稍後自動再試。';}}));
  F.last=Date.now();render();}
function rows(){const X=M();if(!X)return [];return X.m.map(m=>{const ev=F.ev[m.id];if(!ev)return null;const st=state(ev,m.lam);return {m,ev,st};}).filter(x=>x&&!x.st.done)
  .sort((a,b)=>(a.st.state==='in'?0:1)-(b.st.state==='in'?0:1)||a.m.utc.localeCompare(b.m.utc));}
function render(){const box=$('#fb-list');if(!box)return;const R=rows();
  $('#fb-err').textContent=F.err;$('#fb-stamp').textContent=F.last?'最後更新 '+new Date(F.last).toLocaleTimeString('zh-HK',{timeZone:'Asia/Hong_Kong',hour:'2-digit',minute:'2-digit',hour12:false})+'（有比賽進行中每 30 秒更新）':'';
  if(!R.length){box.innerHTML='<p class="hint">未來 30 小時冇模型有預測嘅足球比賽，或者全部已完場。</p>';$('#fb-detail').innerHTML='';return;}
  if(!F.sel||!R.some(x=>x.m.id===F.sel))F.sel=(R.find(x=>x.st.state==='in')||R[0]).m.id;
  box.innerHTML=R.map(({m,st})=>{const p=probs(st);const t=new Date(m.utc).toLocaleTimeString('zh-HK',{timeZone:'Asia/Hong_Kong',hour:'2-digit',minute:'2-digit',hour12:false});
    const live=st.state==='in';const rc=s=>st.red[s]?` <span class="lv-tag">紅牌 ${st.red[s]}</span>`:'';
    return `<button class="lv-g${m.id===F.sel?' on':''}${live?' live':''}" data-id="${m.id}"><div class="lv-st">${live?'<i class="dot"></i>'+esc(st.ht?'半場':st.clock):'香港時間 '+t}　${esc(m.lg||'')}</div>
      <div class="lv-row"><span>${esc(Z(m.home))}（主）${rc('h')}</span><b>${live?st.gh:''}</b><em>${pc(p.H)}</em></div>
      <div class="lv-row"><span>${esc(Z(m.away))}${rc('a')}</span><b>${live?st.ga:''}</b><em>${pc(p.A)}</em></div></button>`;}).join('');
  $$('#fb-list .lv-g').forEach(b=>b.addEventListener('click',()=>{F.sel=b.dataset.id;render();}));
  detail(R.find(x=>x.m.id===F.sel));}
function rowHTML(lab,p,fair,pick,m){const need=fair*BUF;if(p<0.01||p>0.99)return `<tr class="mut"><td>${lab}</td><td>${p<0.01?'&lt;1%':'&gt;99%'}</td><td colspan="3" class="small">差唔多已成定局，唔建議落</td></tr>`;return `<tr><td>${lab}</td><td>${pc(p)}</td><td class="mono">${fair.toFixed(2)}</td><td class="mono amber"><b>${need.toFixed(2)}</b></td>
  <td><input type="number" step="0.01" min="1.01" inputmode="decimal" class="fb-o" data-f="${fair}" data-pk="${esc(pick||'')}" placeholder="賠率"><span class="fb-evo small"></span></td></tr>`;}
function detail(x){const el=$('#fb-detail');if(!el)return;if(!x){el.innerHTML='';return;}const {m,st}=x;const p=probs(st);const live=st.state==='in';
  const H=Z(m.home),A=Z(m.away),g=st.gh+st.ga;
  const ou=[];for(let L=g+.5;L<=g+3.5;L+=1){const o=ouFair(p.tot,L,true),u=ouFair(p.tot,L,false);if(o&&u)ou.push([L,o,u]);}
  const nx=st.mh+st.ma,pn=1-Math.exp(-nx),nh=nx?pn*st.mh/nx:0,na=nx?pn*st.ma/nx:0;
  el.innerHTML=`<div class="lv-head"><div class="lv-score"><div><span>${esc(H)}</span><b>${live?st.gh:'-'}</b></div><div class="lv-mid">${live?(st.ht?'半場':esc(st.clock)):'未開波'}</div><div><b>${live?st.ga:'-'}</b><span>${esc(A)}</span></div></div></div>
  ${st.red.h||st.red.a?`<p class="small amber">紅牌：${esc(H)} ${st.red.h} 張、${esc(A)} ${st.red.a} 張（已計入：少人嗰隊入球率大約減半，對手大約多五成）</p>`:''}
  <p class="small mut">餘下時間預期入球：${esc(H)} ${st.mh.toFixed(2)}、${esc(A)} ${st.ma.toFixed(2)}（賽前模型：${m.lam[0].toFixed(2)} 對 ${m.lam[1].toFixed(2)}）</p>
  <p class="small">「要幾高先落」＝公平賠率再加 5% 緩衝（模型有誤差）。喺最右「馬會賠率」欄輸入馬會走地賠率，就會計期望值。</p>
  <h4>主客和（全場結果）</h4><div class="table-wrap"><table class="lv-q"><thead><tr><th></th><th>勝率</th><th>公平價</th><th>要幾高先落</th><th>馬會賠率</th></tr></thead><tbody>
  ${rowHTML(esc(H)+' 勝',p.H,1/p.H,'主勝',m)}${rowHTML('和',p.D,1/p.D,'和',m)}${rowHTML(esc(A)+' 勝',p.A,1/p.A,'客勝',m)}</tbody></table></div>
  <h4>入球大細（全場總入球，已入 ${g} 球）</h4><div class="table-wrap"><table class="lv-q"><thead><tr><th></th><th>勝率</th><th>公平價</th><th>要幾高先落</th><th>馬會賠率</th></tr></thead><tbody>
  ${ou.map(([L,o,u])=>rowHTML('大 '+L,o.w,o.o,'大'+L,m)+rowHTML('細 '+L,u.w,u.o,'小'+L,m)).join('')}
  <tr><td colspan="5" class="small">其他盤口（例如 2.75）：<input type="number" step="0.25" id="fb-line" placeholder="球數" style="width:80px"> <span id="fb-line-o" class="mono"></span></td></tr></tbody></table></div>
  <h4>下一隊入球</h4><div class="table-wrap"><table class="lv-q"><thead><tr><th></th><th>勝率</th><th>公平價</th><th>要幾高先落</th><th>馬會賠率</th></tr></thead><tbody>
  ${rowHTML(esc(H),nh,1/nh,'',m)}${rowHTML('冇入球',1-pn,1/(1-pn),'',m)}${rowHTML(esc(A),na,1/na,'',m)}</tbody></table></div>
  <details class="fold small"><summary>呢個模型準唔準</summary>${calHTML()}</details>`;
  $$('#fb-detail .fb-o').forEach(i=>i.addEventListener('input',()=>{const o=+i.value,f=+i.dataset.f,s=i.nextElementSibling;if(!(o>1)){s.innerHTML='';return;}const ev=o/f-1;
    s.innerHTML=` <b class="${ev>=BUF-1?'pos':ev>0?'amber':'neg'}">${ev>=0?'+':''}${(ev*100).toFixed(1)}%</b> ${ev>=BUF-1?'可以落':ev>0?'太薄':'唔好落'}${i.dataset.pk&&ev>0?` <button type="button" class="more fb-log">記錄</button>`:''}`;
    const b=s.querySelector('.fb-log');if(b)b.onclick=()=>logBet(m,i.dataset.pk,o,f);}));
  const li=$('#fb-line');if(li)li.addEventListener('input',()=>{const L=+li.value,s=$('#fb-line-o');if(!(L>0)){s.textContent='';return;}const o=ouFair(p.tot,L,true),u=ouFair(p.tot,L,false);
    s.textContent=o&&u?`大 公平價 ${o.o.toFixed(2)}（要 ${(o.o*BUF).toFixed(2)}）；細 公平價 ${u.o.toFixed(2)}（要 ${(u.o*BUF).toFixed(2)}）`:'';});}
function calHTML(){const P=M().model;return `<p>用${esc(P.about)}。紅牌、比分（落後嗰隊會攻多啲）同每段時間入球多少都由數據擬合。</p>
  <table class="lv-q"><thead><tr><th>模型講</th><th>平均</th><th>實際</th><th>次數</th></tr></thead><tbody>${P.cal.map(c=>`<tr><td>${c[0]}</td><td>${pc(c[1])}</td><td>${pc(c[2])}</td><td>${c[3]}</td></tr>`).join('')}</tbody></table>
  <p>對比「只按剩餘時間縮細賽前預期入球」：第 60 分鐘對數損失 ${P.ll[3][1]} 對 ${P.ll[3][2]}，第 85 分鐘 ${P.ll[5][1]} 對 ${P.ll[5][2]}（越低越準）。</p>
  <p class="mut">限制：冇即時射門、控球等數據，只知比分、時間同紅牌；冇走地賠率對比，所以未證明打得贏馬會。馬會走地抽水通常比賽前高，大部分時間都唔會夠「要幾高先落」。</p>`;}
function logBet(m,pick,o){const btn=document.querySelector('#tabs button[data-tab="log"]');if(btn)btn.click();
  const set=(id,v)=>{const e=document.getElementById(id);if(e)e.value=v;};const iso=new Date(Date.now()+8*3600e3).toISOString().slice(0,10);
  set('b-date',iso);set('b-sport','足球');set('b-match',m.home+' vs '+m.away);set('b-pick',pick);set('b-odds',o);const s=document.getElementById('b-stake');if(s)s.focus();}
function open(){refresh();if(!F.timer)F.timer=setInterval(()=>{if(document.hidden)return;const p=$('#lv-fb');if(!p||p.hidden||!$('#tab-live').classList.contains('on'))return;
  const live=rows().some(x=>x.st.state==='in');if(live||Date.now()-F.last>300000)refresh();},30000);}
document.addEventListener('DOMContentLoaded',()=>{
  const seg=$$('#lv-sport button');const show=(s,init)=>{seg.forEach(b=>b.classList.toggle('on',b.dataset.s===s));$('#lv-fb').hidden=s!=='fb';$('#lv-nba').hidden=s!=='nba';if(s==='fb'&&!init)open();};
  seg.forEach(b=>b.addEventListener('click',()=>show(b.dataset.s)));
  const t=document.querySelector('#tabs button[data-tab="live"]');if(t)t.addEventListener('click',()=>{if(!$('#lv-fb').hidden)setTimeout(open,300);});
  const hr=+new Date().toLocaleString('en-US',{timeZone:'Asia/Hong_Kong',hour:'numeric',hour12:false});show(hr>=8&&hr<15?'nba':'fb',true);
  const r=$('#fb-refresh');if(r)r.addEventListener('click',refresh);
});
window.__FBLIVE__={F,probs,ouFair,mu,W};
})();
