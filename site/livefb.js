/* 足球走地：ESPN 免費即時比分＋紅牌，配合賽前預期入球（模型）同今季約 2000 場擬合嘅入球時間模型，計即時勝負、大細、下一隊入球 */
(function(){
'use strict';
const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)];
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const pc=x=>x>0.995?'>99%':x<0.005?'<1%':(x*100).toFixed(0)+'%';
const Z=n=>(typeof zh==='function'?zh(n):n);
const F={ev:{},sel:null,timer:null,last:0,err:'',mine:true};
const nz=x=>String(x||'').toLowerCase().replace(/[^a-z0-9\u4e00-\u9fff]/g,'');
function same(a,n){const A=nz(a);return !!A&&(A===nz(n)||A===nz(Z(n))||(A.length>=4&&(nz(n).includes(A)||A.includes(nz(n)))));}
function myBets(m){return (window.APPBETS||[]).filter(b=>b.sport==='足球'&&b.status==='待定'&&b.match).filter(b=>{const [h,a]=String(b.match).split(/\s+vs\.?\s+/i);return a&&same(h,m.home)&&same(a,m.away);});}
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
// 你嘅注：即時贏／輸機會（支援主客和、大細、讓球，四分一盤拆半）
function betNow(st,pk,m){const {a,b}=grid(st.mh,st.ma);const t=String(pk||'').trim().replace(/([+-]?)\s*(\d+(?:\.\d+)?)\s*\/\s*(\d+(?:\.\d+)?)/g,(_,sg,a,b)=>{const v=(+a+ +b)/2;return (sg==='-'?'-':sg)+v;}).replace(/^勝負\s*/,'').replace(/^大小\s*/,'').trim();let f=null;
  const side=n=>same(n,m.home)?'h':same(n,m.away)?'a':null;
  let r;
  if(/^(主勝|和|客勝)$/.test(t))f=(h,x)=>t==='和'?(h===x?1:-1):(t==='主勝'?(h>x?1:-1):(x>h?1:-1));
  else if((r=t.match(/^(.+?)\s*勝$/))&&side(r[1])){const sd=side(r[1]);f=(h,x)=>sd==='h'?(h>x?1:-1):(x>h?1:-1);}
  else if(r=t.match(/^(大|細|小)\s*([0-9.]+)$/)){const L=+r[2],ov=r[1]==='大';f=(h,x,hl)=>{const d=ov?(h+x-hl):(hl-h-x);return d>1e-9?1:d<-1e-9?-1:0;};f.line=L;}
  else if((r=t.match(/^讓球\s+(.+?)\s*([+-][0-9.]+)$/))&&side(r[1])){const sd=side(r[1]),L=+r[2];f=(h,x,hl)=>{const d=(sd==='h'?h-x:x-h)+hl;return d>1e-9?1:d<-1e-9?-1:0;};f.line=L;}
  if(!f)return null;const L=f.line==null?0:f.line;const parts=f.line!=null&&Math.round(Math.abs(L)*4)%2?[L-.25,L+.25]:[L];let w=0,l=0;
  for(let i=0;i<a.length;i++)for(let j=0;j<b.length;j++){const p=a[i]*b[j];parts.forEach(hl=>{const o=f(st.gh+i,st.ga+j,hl);if(o>0)w+=p/parts.length;else if(o<0)l+=p/parts.length;});}
  return {w,l};}
function state(ev,lm){const c=ev.competitions[0],s=c.status,tp=s.type;const T={};c.competitors.forEach(x=>T[x.homeAway]=x);
  let t=(s.clock||0)/60;if(tp.name==='STATUS_HALFTIME')t=45;if(s.period===1)t=Math.min(t,45);
  const red={h:0,a:0};(c.details||[]).forEach(d=>{if(d.redCard){const sd=d.team&&d.team.id===T.home.team.id?'h':'a';red[sd]++;}});
  const gh=+T.home.score||0,ga=+T.away.score||0;const P=M().model;
  const st={t,gh,ga,red,state:tp.state,clock:s.displayClock,detail:tp.shortDetail||tp.detail,ht:tp.name==='STATUS_HALFTIME',done:tp.completed};
  st.mh=tp.completed?0:mu(lm[0],tp.state==='pre'?0:t,red.h,red.a,gh-ga,P);st.ma=tp.completed?0:mu(lm[1],tp.state==='pre'?0:t,red.a,red.h,ga-gh,P);return st;}
let FB2=null;
async function refresh(){let X=M();
  if(!window.APPBETS&&window.APPLOADBETS){try{await window.APPLOADBETS();}catch(e){}}
  if(!X){try{if(!FB2){const r=await fetch('data.json?fb='+Math.floor(Date.now()/600000),{cache:'no-store'});const j=await r.json();FB2=j.fb_live||null;}}catch(e){}
    if(FB2&&window.APPDATA){window.APPDATA.fb_live=FB2;X=FB2;}}
  if(!X){F.err='走地數據未載入，稍後再試。';render();return;}
  const sl=[...new Set(X.m.map(m=>m.sl))];F.err='';
  await Promise.all(sl.map(async s=>{try{const r=await fetch(`https://site.api.espn.com/apis/site/v2/sports/soccer/${s}/scoreboard`,{cache:'no-store'});if(!r.ok)throw 0;const j=await r.json();(j.events||[]).forEach(e=>{F.ev[e.id]=e;});}catch(e){F.err='部分聯賽比分攞唔到，稍後自動再試。';}}));
  F.last=Date.now();render();}
function rows(){const X=M();if(!X)return [];return X.m.map(m=>{const ev=F.ev[m.id];if(!ev)return null;const st=state(ev,m.lam);return {m,ev,st,mb:myBets(m)};}).filter(x=>x&&!x.st.done&&(!F.mine||x.mb.length))
  .sort((a,b)=>(a.st.state==='in'?0:1)-(b.st.state==='in'?0:1)||a.m.utc.localeCompare(b.m.utc));}
function render(){const box=$('#fb-list');if(!box)return;const R=rows();
  $('#fb-err').textContent=F.err;$('#fb-stamp').textContent=F.last?'最後更新 '+new Date(F.last).toLocaleTimeString('zh-HK',{timeZone:'Asia/Hong_Kong',hour:'2-digit',minute:'2-digit',hour12:false})+'（有比賽進行中每 30 秒更新）':'';
  const tg=$('#fb-mine');if(tg)tg.textContent=F.mine?'睇全部比賽':'只睇我有落注';
  if(!R.length){box.innerHTML=F.mine?'<p class="hint">你而家冇未結算嘅注喺未來 30 小時嘅足球比賽。撳上面「睇全部比賽」可以睇晒所有場次。</p>':'<p class="hint">未來 30 小時冇模型有預測嘅足球比賽，或者全部已完場。</p>';$('#fb-detail').innerHTML='';return;}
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
  ${(x.mb||[]).length?`<div class="lv-how"><b>你嘅注</b>${x.mb.map(b=>{const r=betNow(st,b.pick,m);const ret=b.odds&&b.stake?`（${esc(b.odds)} × $${esc(b.stake)}）`:'';return `<div>${esc(b.pick)}${ret}：${r?`而家贏面 <b class="${r.w>=.5?'pos':'neg'}">${pc(r.w)}</b>${r.w+r.l<.995?`、走盤 ${pc(1-r.w-r.l)}`:''}`:'計唔到'}</div>`;}).join('')}</div>`:''}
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
  const mn=$('#fb-mine');if(mn)mn.addEventListener('click',()=>{F.mine=!F.mine;F.sel=null;render();});
});
// ---- 馬會走地賠率（後台每 40 秒自動讀，冇開網頁都照記錄）----
const HK={d:null,t:0,timer:null};
const hm=ts=>ts?new Date(ts*1000).toLocaleTimeString('zh-HK',{timeZone:'Asia/Hong_Kong',hour:'2-digit',minute:'2-digit',hour12:false}):'—';
const sg=x=>(x>=0?'+':'')+(x*100).toFixed(1)+'%';
function tipLine(x){return `<div class="hk-tip"><b>${esc(Z(x.match.split(' vs ')[0]))} vs ${esc(Z(x.match.split(' vs ')[1]||''))}</b>　${esc(x.clock||'')} ${x.sc[0]}:${x.sc[1]}<br>${esc(x.mkt)}：<b>${esc(x.side)}${x.line?' '+esc(x.line):''}</b> @ <b>${x.odds.toFixed(2)}</b>　模型 ${pc(x.p)}　公平價 ${x.fair.toFixed(2)}　期望值 <b class="pos">${sg(x.ev)}</b></div>`;}
function hkStat(d){if(!d)return '<p class="small mut">馬會走地數據載入中…</p>';
  if(d.ok===false)return `<p class="bad small"><b>${esc(d.err||'馬會數據停咗')}</b>（最後成功：${hm(d.last_ok)}）。期間唔會有走地提示，亦唔會記錄。</p>`;
  return `<p class="small mut">馬會數據正常，最後讀取 ${hm(d.upd)}，馬會開咗 ${d.hk_n} 場。${d.err?'<span class="bad">'+esc(d.err)+'</span>':''}</p>`;}
function hkRec(d){const r=d.rec,c=d.cal;return `<details class="fold small"><summary>走地紙上測試：${r.n} 注（已結算 ${r.settled}，${r.settled?`中 ${r.win}，回報 ${sg(r.roi)}`:'未有結果'}）</summary>
  <p>每次出提示，後台會鎖死當時嘅時間、比分、馬會賠率同模型概率，賽後自動對數。要大約 100 注先有說服力，之前唔好落重注。</p>
  ${r.last.length?`<div class="table-wrap"><table class="lv-q"><thead><tr><th>時間</th><th>場次</th><th>揀</th><th>賠率</th><th>期望值</th><th>結果</th></tr></thead><tbody>${r.last.map(x=>`<tr><td>${hm(x.ts)}<br><span class="mut">${Math.round(x.minute)}' ${x.sc[0]}:${x.sc[1]}</span></td><td>${esc(Z(x.match.split(' vs ')[0]))} vs ${esc(Z(x.match.split(' vs ')[1]||''))}</td><td>${esc(x.side)}${x.line!=null&&x.mkt==='入球大細'?' '+x.line:''}</td><td class="mono">${x.odds.toFixed(2)}</td><td>${sg(x.ev)}</td><td>${x.res?`<b class="${x.pnl>0?'pos':x.pnl<0?'neg':'mut'}">${esc(x.res)}</b>${x.fin?' '+x.fin[0]+':'+x.fin[1]:''}`:'未完'}</td></tr>`).join('')}</tbody></table></div>`:''}
  <p><b>準確度測試（唔使賠率）</b>：第 60／70／80 分鐘自動記低模型估「仲會唔會再入球」，賽後對答案。${c.n?`已有 ${c.n} 個樣本，對數損失 ${c.ll}（越低越準）。`:'未有樣本。'}</p>
  ${c.by.length?`<table class="lv-q"><thead><tr><th>分鐘</th><th>次數</th><th>模型估再入球</th><th>實際</th></tr></thead><tbody>${c.by.map(b=>`<tr><td>${b[0]}'</td><td>${b[1]}</td><td>${pc(b[2])}</td><td>${pc(b[3])}</td></tr>`).join('')}</tbody></table>`:''}</details>`;}
const OUD=new Set();
function ouRes(sd,L,g){const one=l=>{const d=sd==='大'?g-l:l-g;return d>0?1:d<0?-1:0;};const q=Math.abs(L*4%2-1)<1e-6;const v=q?one(L-.25)+one(L+.25):2*one(L);return v;}
const OUT={'2':'贏','1':'贏半','0':'走盤','-1':'輸半','-2':'輸'};
function mine(T){const B=(window.APPBETS||[]).filter(b=>b.status==='待定'&&b.kind!=='parlay'&&T.bs&&T.bs[b.match]);if(!B.length)return '';
  return `<div class="tt-mine"><b>我買咗嘅場</b>${B.map(b=>{const z=T.bs[b.match],g=z[0]+z[1],m=/^(大|細|小)\s*([\d.]+)$/.exec((b.pick||'').trim());let t='';
    if(m){const sd=m[1]==='小'?'細':m[1],L=+m[2],v=ouRes(sd,L,g);
      if(z[2]==='完場'){t=`<b class="${v>0?'pos':v<0?'neg':''}">${OUT[v]}</b>`;if(b.id&&!OUD.has(b.id)&&window.APPAPI){OUD.add(b.id);window.APPAPI('/api/bets/'+b.id,{method:'PATCH',body:JSON.stringify({status:OUT[v]})}).then(()=>window.APPRELOAD&&window.APPRELOAD()).catch(()=>OUD.delete(b.id));}}
      else{let k=0;if(sd==='大'){while(k<6&&ouRes(sd,L,g+k)<1)k++;t=k===0?'<b class="pos">而家計贏緊</b>':`再入 ${k} 球就贏`;}else{while(k<6&&ouRes(sd,L,g+k)>-1)k++;t=v>0?`<b class="pos">而家計贏緊</b>，再入 ${k} 球就輸`:`再入 ${k} 球就輸`;}}}
    return `<div class="hk-tip">${esc(b.match)}　<b>${z[0]}:${z[1]}</b> <span class="mut">${esc(z[2])}</span><br>${esc(b.pick)} @ ${esc(b.odds)} × $${esc(b.stake)}　${t}</div>`;}).join('')}</div>`;}
// ---- 我會跟／唔跟（紙上，12/22 起由零開始；同真注分開）----
const LF={an:0,pk:0,sd:'',m75:0,lg:''},LT0=1797900000;
const pre=d=>window.FW?window.FW.pre(d):null;
const ltLeg=b=>{try{return JSON.parse(b.legs||'{}');}catch(e){return {};}},ltKey=b=>ltLeg(b).k;
function ltSum(){const P=window.APPPICKS||[],X=HK.d&&HK.d._db&&HK.d._db.tt_tips;if(!X)return '';const c={};X.cols.forEach((n,i)=>c[n]=i);const by={},all=[0,0,0];
  X.rows.forEach(r=>{by[r[c.tid]+'|'+(r[c.side]||'大')+'|'+(r[c.src]||'模型')+'|'+Math.round(r[c.ts])]=r;if(r[c.ts]>=LT0&&r[c.cnt]&&r[c.res]&&String(r[c.tags]||'').includes('雙重確認')){all[0]++;if(r[c.pnl]>0)all[1]++;all[2]+=r[c.pnl];}});
  const y=[0,0,0,0],n=[0,0,0,0];P.forEach(b=>{const l=ltLeg(b),z=l.f?y:n,r=by[l.k+'|'+Math.round(l.ts)];z[3]++;if(!r||!r[c.res])return;const q=r[c.pnl];z[0]++;if(q>0)z[1]++;z[2]+=q>0?q*(b.odds-1)/(r[c.odds]-1):q;});
  if(!P.length&&!all[0])return '';const t=(k,z)=>`<tr><td>${k}</td><td>${z[0]}</td><td>${z[0]?Math.round(z[1]/z[0]*100)+'%':'—'}</td><td>${z[0]?`<b class="${z[2]>0?'pos':'neg'}">${sg(z[2]/z[0])}</b>`:'—'}</td></tr>`;
  return `<details class="fold small"><summary>我嘅眼光：跟 ${y[3]}、唔跟 ${n[3]}</summary><table class="lv-q"><thead><tr><th></th><th>有結果</th><th>命中</th><th>回報</th></tr></thead><tbody>${t('你揀跟',y)}${t('你唔跟',n)}${t('全部雙重確認',all)}</tbody></table><p class="mut">「跟」要明顯好過「唔跟」先代表揀得有用，大約 100 注先睇得準。</p></details>`;}
document.addEventListener('click',async e=>{const c=e.target.closest?e.target:null;if(!c)return;let b;
  if(b=c.closest('.lt-f')){const k=b.dataset.f,v=k==='sd'?b.dataset.v:1;LF[k]=LF[k]===v?(k==='sd'?'':0):v;hkRender();return;}
  if(b=c.closest('.fw-t')){window.APPLIVE.open(b.dataset.key);return;}
  if(b=c.closest('.lt-b button')){const w=b.parentNode,z=w.dataset;w.querySelectorAll('button').forEach(q=>q.disabled=true);
    try{await window.APPAPI('/api/bets',{method:'POST',body:JSON.stringify({date:window.APPDATE(),sport:'足球',match:z.m,pick:z.p,stake:0,odds:+z.o,status:'待定',kind:'lt',prob:null,legs:JSON.stringify({k:z.key,ts:+z.ts,f:+b.dataset.y,min:+z.n,sc:z.s,at:Math.round(Date.now()/1000)})})});await window.APPLOADBETS();hkRender();}
    catch(err){w.querySelector('span').textContent='記錄唔到，請再試';w.querySelectorAll('button').forEach(q=>q.disabled=false);}return;}
  if(b=c.closest('.lt-u')){b.disabled=true;try{await window.APPAPI('/api/bets/'+b.dataset.id,{method:'DELETE'});await window.APPLOADBETS();hkRender();}catch(err){b.disabled=false;}}});
document.addEventListener('change',e=>{if(e.target.classList&&e.target.classList.contains('lt-lg')){LF.lg=e.target.value;hkRender();}});
function ttHTML(T){if(!T)return '';const now=T.ok!==false?(T.now||[]):[],r=T.rec||{n:0},c=T.cal||{n:0,by:[]},bs=T.by_src||{},L=T.last||[];
  const st=T.ok===false?`<p class="bad small"><b>${esc(T.err||'球探數據停咗')}</b>（最後成功：${hm(T.last_ok)}）。期間唔會有提示，亦唔會記錄。</p>`:`<p class="small mut">球探數據正常，最後讀取 ${hm(T.upd)}，今日 ${T.n} 場、進行緊 ${T.live} 場、讀到 ${T.books||0} 間莊家。${T.err?'<span class="bad">'+esc(T.err)+'</span>':''}</p>`;
  const cnr=x=>(x.cn?`　角球 ${x.cn[0]}:${x.cn[1]}`:(x.ch!=null?`　角球 ${x.ch}:${x.ca}`:''))+(x.sot?`　射正 ${x.sot}　危險進攻 ${x.da}${x.sf&&Math.abs(x.sf-1)>.005?`（入球 ×${x.sf.toFixed(2)}）`:''}`:'');
  const why=x=>x.src==='跟市場'?`${x.nm} 間莊家 1 分鐘內一齊郁 ${pc(x.mv)}，${esc(x.book)} 未跟；公平價 ${x.fair.toFixed(2)}`:x.src==='差價'?`${x.nb} 間莊家公平價 ${x.fair.toFixed(2)}（${pc(x.p)}）`:`模型 ${pc(x.p)}　皇冠 ${pc(x.mk)}`;
  const duo=x=>x.me!=null&&x.ae!=null?`<br><span class="${x.me>=.03&&x.ae>=.03?'pos':'mut'}">模型期望值 ${sg(x.me)}　市場期望值 ${sg(x.ae)}</span>`:'';
  const grp=L=>{const m={};L.forEach(x=>{(m[x.tid||x.match]=m[x.tid||x.match]||[]).push(x);});return Object.values(m);};
  const ok2=x=>x.me!=null&&x.ae!=null&&x.me>=.03&&x.ae>=.03;
  const card=G=>{const x0=G[0],d=G.filter(ok2),best=(d.length?d:G).slice().sort((a,b)=>Math.min(b.me??b.ev,b.ae??b.ev)-Math.min(a.me??a.ev,a.ae??a.ev))[0];
    const vd=d.length?`<b class="pos">雙重確認</b>：${esc(best.book)} ${esc(best.side||'大')} ${best.line} @ ${best.odds.toFixed(2)}，模型同市場都覺得抵。市場公平價大約 ${(best.odds/(best.ae+1)).toFixed(2)}，馬會要開高過呢個價先有著數。`
      :`<b class="bad">兩個方法意見唔一致，唔建議買</b>${G.some(x=>x.ev>(T.delay_ev||.15))?'（模型期望值太高，多數係估錯或者賠率未更新）':''}。`;
    const opt=x=>`<div class="tt-opt"><span class="tt-src ${x.src==='差價'?'arb':x.src==='跟市場'?'mv':''}">${esc(x.src)}</span> ${esc(x.side||'大')} <b>${x.line}</b> @ <b>${x.odds.toFixed(2)}</b>（${esc(x.book||'皇冠')}）${duo(x)||`　期望值 ${sg(x.ev)}`}</div>`;
    return `<div class="hk-tip"><b>${esc(x0.match)}</b> <span class="mut small">${esc(x0.lg)}</span>　${x0.t}' ${x0.sc[0]}:${x0.sc[1]}${cnr(x0)}<br>${vd}${G.map(opt).join('')}</div>`;};
  const line=x=>`<div class="hk-tip"><span class="tt-src ${x.src==='差價'?'arb':x.src==='跟市場'?'mv':''}">${esc(x.src)}</span> <b>${esc(x.match)}</b> <span class="mut small">${esc(x.lg)}</span>　${x.t}' ${x.sc[0]}:${x.sc[1]}${cnr(x)}<br>${esc(x.side||'大')} <b>${x.line}</b> @ <b>${x.odds.toFixed(2)}</b>（${esc(x.book||'皇冠')}）　${why(x)}　期望值 <b class="pos">${sg(x.ev)}</b>${duo(x)}</div>`;
  const chips=x=>(x.tg||[]).map(t=>`<span class="tt-tag ${t==='疑似延遲'||t==='同場重複'?'off':t==='雙重確認'?'duo':''}">${esc(t)}</span>`).join(' ')+(x.ver&&x.ver!==T.ver?` <span class="tt-tag">${esc(x.ver)}</span>`:'');
  const clvTxt=x=>x.clv!=null?`<span class="${x.clv>0?'pos':x.clv<0?'neg':'mut'}">3 分鐘後 ${x.l3!==x.line?'盤口 '+x.l3:'@ '+(x.o3||0).toFixed(2)}（${sg(x.clv)}）</span>`:(x.g3!=null&&x.g3>=0?'<span class="mut">3 分鐘內入咗波，唔計</span>':'<span class="mut">未有 3 分鐘後賠率</span>');
  const rec=x=>`<div class="tt-row"><div><span class="tt-src ${x.src==='差價'?'arb':x.src==='跟市場'?'mv':''}">${esc(x.src||'模型')}</span> <b>${esc(x.match)}</b> <span class="mut">${esc(x.lg)}</span></div>
    <div>${hm(x.ts)}　${Math.round(x.minute)}' ${x.sc[0]}:${x.sc[1]}${cnr(x)}　${esc(x.side||'大')} ${x.line} @ <b class="mono">${x.odds.toFixed(2)}</b>（${esc(x.book||'皇冠')}）　期望值 ${sg(x.ev)}${duo(x)}</div>
    <div>${chips(x)}${x.cnt===0?' <span class="mut">唔計成績</span>':''}</div>
    <div>${clvTxt(x)}　${x.res?`<b class="${x.pnl>0?'pos':x.pnl<0?'neg':'mut'}">${esc(x.res)}</b>${x.fin?` <span class="mut">完場 ${x.fin[0]}:${x.fin[1]}</span>`:''}`:'<span class="mut">未完</span>'}</div></div>`;
  const one=o=>o&&o.n?`${o.clv_n?`<b class="${o.clv>0?'pos':o.clv<0?'neg':''}">市場跟咗 ${o.clv_up}/${o.clv_n} 次（${sg(o.clv)}）</b>；`:''}${o.n} 個，已結算 ${o.settled}${o.settled?`，中 ${o.win}，盈虧 ${o.pnl>0?'+':''}${o.pnl}，回報 ${sg(o.roi)}`:''}`:'未有記錄';
  const sum=(k,o)=>o&&o.n?`<li><b>${k}</b>：${one(o)}</li>`:'';
  const ssTxt=ss=>ss?Object.entries(ss).filter(([k,v])=>v.settled).map(([k,v])=>`${esc(k)} ${v.settled} 個 ${sg(v.roi)}`).join('，'):'';
  const bt=T.by_tag||{},sk=T.skip||{};
  const skTxt=((sk['同場重複']||{}).n||(sk['疑似延遲']||{}).n)?`<li><b>唔計成績</b>：同場重複 ${(sk['同場重複']||{}).n||0} 個${(sk['同場重複']||{}).settled?`（如果計：${sg(sk['同場重複'].roi)}）`:''}；疑似延遲（期望值超過 ${Math.round((T.delay_ev||.15)*100)}%）${(sk['疑似延遲']||{}).n||0} 個${(sk['疑似延遲']||{}).settled?`（如果計：${sg(sk['疑似延遲'].roi)}）`:''}</li>`:'';
  const btE=Object.entries(bt).filter(([k,v])=>v[0].settled||v[1].settled);const tagTb=btE.length?`<table class="lv-q"><thead><tr><th>標籤</th><th>有呢個標籤</th><th>冇呢個標籤</th></tr></thead><tbody>${btE.map(([k,v])=>`<tr><td>${esc(k)}</td><td>${v[0].settled?`${v[0].settled} 個，${sg(v[0].roi)}`:'—'}</td><td>${v[1].settled?`${v[1].settled} 個，${sg(v[1].roi)}`:'—'}</td></tr>`).join('')}</tbody></table>`:'';
  const tb=(h,rows)=>rows&&rows.length?`<table class="lv-q"><thead><tr>${h.map(x=>`<th>${x}</th>`).join('')}</tr></thead><tbody>${rows.join('')}</tbody></table>`:'';
  const nlg=(T.lg||[]).filter(x=>x[4]!=null).length;
  const DR=T.duo_rec||{settled:0},proven=DR.settled>=50&&DR.roi>0&&(DR.clv??0)>0;
  const RISK={'青年後備':'青年／後備賽數據唔穩定','賽前盤用其他莊家':'冇皇冠賽前盤，用其他莊家補','疑似延遲':'期望值太高，多數係賠率未更新','尾段':'第 75 分鐘後，時間少變化快','早段':'第 20 分鐘前，樣本少'};
  const nowD=now.filter(x=>ok2(x)&&x.ev<=(T.delay_ev||.15)),key=x=>x.tid+'|'+x.side+'|'+x.src,liveM={};nowD.forEach(x=>{liveM[key(x)]=x;});
  const items=(T.duo||[]).map(d=>({d,x:liveM[key(d)]}));const seen=new Set(items.map(i=>key(i.d)));
  const WIN=300,nowT=T.upd||Date.now()/1000,win=d=>{if(nowT-d.ts>WIN)return false;const z=T.bs&&T.bs[d.match];if(z&&(z[0]+z[1]!==d.sc[0]+d.sc[1]||z[2]==='完場'))return false;return true;};
  const advice=(d,x)=>{const tg=d.tg||[],rk=Object.keys(RISK).filter(k=>tg.includes(k)),o=x||d,fair=o.ae!=null?o.odds/(o.ae+1):null;
    if(d.res)return `<b class="${d.pnl>0?'pos':d.pnl<0?'neg':'mut'}">結果：${esc(d.res)}</b>${d.fin?`（完場 ${d.fin[0]}:${d.fin[1]}）`:''}`;
    if(!win(d))return `<b class="mut">已過咗買入時間</b>，等完場對數。`;
    const df=d.ae!=null?d.odds/(d.ae+1):null,fx=fair||df;
    const how=`有效至 ${hm(d.ts+WIN)}（入咗波就作廢）；馬會 ${esc(d.side)} ${d.line} 要 ${fx?fx.toFixed(2):'-'} 以上先抵`;
    return `<b class="mut">紙上測試，唔建議落真錢</b>（三重確認 ${(T.tri_rec||{settled:0}).settled}/100 注有結果）<br><span class="mut">有效至 ${hm(d.ts+WIN)}，入咗波就作廢</span>`;};
  const MB=new Set((window.APPBETS||[]).map(b=>b.match));
  const ok3=i=>(i.d.tg||[]).includes('三重確認')&&!(i.d.tg||[]).includes('已停用')&&win(i.d)&&!i.d.res&&!MB.has(i.d.match)&&!['同場重複',...Object.keys(RISK)].some(k=>(i.d.tg||[]).includes(k));
  const ok4=items.filter(ok3).sort((p,q)=>(q.d.ae||0)-(p.d.ae||0)),act=ok4.slice(0,3),old=items.filter(i=>!act.includes(i)&&!MB.has(i.d.match)&&!(i.d.src==='模型'&&!(i.d.tg||[]).includes('雙重確認')));
  const fit=i=>{const f=LF,p=f.an||f.pk?pre(i.d):null;return !(f.an&&!p)&&!(f.pk&&!(p&&p.pick))&&!(f.sd&&i.d.side!==f.sd)&&!(f.m75&&i.d.minute>=75)&&!(f.lg&&i.d.lg!==f.lg);};
  const lgs=[...new Set(act.concat(old).map(i=>i.d.lg))].sort(),fa=act.filter(fit),fo=old.filter(fit),on=LF.an||LF.pk||LF.sd||LF.m75||LF.lg;
  const ch=(k,v,t)=>`<button type="button" class="lt-f${LF[k]===v?' on':''}" data-f="${k}" data-v="${v}" aria-pressed="${LF[k]===v}">${t}</button>`;
  const bar=act.length+old.length||on?`<div class="lt-bar">${ch('an',1,'有賽前分析')}${ch('pk',1,'今日精選')}${ch('sd','大','大')}${ch('sd','細','細')}${ch('m75',1,'75 分鐘前')}<select class="lt-lg" aria-label="聯賽"><option value="">全部聯賽</option>${[...new Set(lgs.concat(LF.lg||[]))].map(l=>`<option${LF.lg===l?' selected':''}>${esc(l)}</option>`).join('')}</select></div>`:'';
  const body=(d,x)=>{const z=x||L.find(q=>q.match===d.match&&q.side===d.side&&q.src===d.src&&Math.abs(q.ts-d.ts)<2)||d,cn=z.cn||(z.ch!=null?[z.ch,z.ca]:null),bs=T.bs&&T.bs[d.match],P=pre(d),W=win(d)&&!d.res;
    const sc=x?`${x.t}' ${x.sc[0]}:${x.sc[1]}`:bs?`${esc(bs[2])} ${bs[0]}:${bs[1]}`:`${Math.round(d.minute)}' ${d.sc[0]}:${d.sc[1]}`;
    const ev=Math.min(d.me??d.ev,d.ae??d.ev),need=Math.min(d.odds,d.odds/(1+Math.max(ev,0))*1.02),g=d.sc[0]+d.sc[1];
    const good=[],risk=[];if(d.me!=null&&d.ae!=null&&ev>0)good.push(`模型同市場都計到有著數（${sg(d.me)}、${sg(d.ae)}）`);
    let info='<span class="mut">冇賽前分析（唔喺我哋分析範圍）</span>';
    if(P){const m=P.m,b=window.APPLIVE.best(m),a=m.ai||{},fl=(a.flags||[]).filter(f=>f.ok!==false).slice(0,2),tot=m.xg?m.xg[0]+m.xg[1]:null;
      if(tot!=null&&g<=1){const over=tot>d.line;(over===(d.side==='大')?good:risk).push(`賽前預期全場 ${tot.toFixed(1)} 球，同「${esc(d.side)} ${d.line}」${over===(d.side==='大')?'同':'唔同'}方向`);}
      const cut=t=>t.length>60?t.slice(0,60)+'…':t;
      info=`${b?`睇好 ${esc(window.APPLIVE.lab({home:m.home,away:m.away,sp:'football',m:b.m,s:b.s,line:b.line}))}（勝率 ${Math.round(b.ps*100)}%）`:'賽前冇推介'}${tot!=null?`；預期入球 ${m.xg[0].toFixed(1)} 對 ${m.xg[1].toFixed(1)}`:''}${fl.length?fl.map(f=>`<br>${esc(cut(f.fact||''))}`).join(''):a.summary?`<br>${esc(cut(a.summary))}`:'<br><span class="mut">冇 AI 傷兵消息</span>'}<br><button type="button" class="fw-t" data-key="${esc(P.k)}">睇完整賽前分析 ›</button>`;}
    let k=0;if(d.side==='大'){while(k<6&&ouRes('大',d.line,g+k)<1)k++;risk.push(`出提示嗰陣計，要再入 ${k} 球先贏`);}else{while(k<6&&ouRes('細',d.line,g+k)>-1)k++;risk.push(`出提示嗰陣計，再入 ${k} 球就輸`);}
    (d.tg||[]).filter(t=>RISK[t]).slice(0,1).forEach(t=>risk.unshift(RISK[t]));
    const pk=(window.APPPICKS||[]).find(b=>ltKey(b)===key(d)),f=pk&&ltLeg(pk).f;
    return `<dl class="lt-d"><dt>而家場面</dt><dd>${sc}${z.sot?`<br>射正 ${esc(z.sot)}　危險進攻 ${esc(z.da)}`:''}${cn?`　角球 ${cn[0]}:${cn[1]}`:''}${!x&&z.sot?'<span class="mut">（出提示時）</span>':''}</dd>
     <dt>賽前資料</dt><dd>${info}</dd><dt>賠率</dt><dd>出提示時 ${d.odds.toFixed(2)}（${esc(d.book)}）；最低可接受 <b>${need.toFixed(2)}</b></dd>
     ${good.length?`<dt>好處</dt><dd>${good.slice(0,2).join('<br>')}</dd>`:''}<dt>風險</dt><dd>${risk.slice(0,2).join('<br>')}</dd></dl>
     ${pk?`<p class="lt-y">你揀咗：<b>${f?'跟':'唔跟'}</b> @ ${(+pk.odds).toFixed(2)}${W?` <button type="button" class="lt-u" data-id="${esc(pk.id)}">取消</button>`:''}</p>`:W?`<div class="lt-b" data-key="${esc(key(d))}" data-m="${esc(d.match)}" data-p="${esc(d.side)} ${d.line}" data-o="${(x||d).odds}" data-n="${Math.round(d.minute)}" data-s="${d.sc.join(':')}" data-ts="${d.ts}"><button type="button" data-y="1">我會跟</button><button type="button" data-y="0">唔跟</button><span class="mut small">紙上記錄，唔計入真注</span></div>`:'<p class="small mut">已過咗揀嘅時間（出提示後 5 分鐘）</p>'}`;};
  const item=({d,x})=>`<details class="lt" data-k="${esc(key(d)+'|'+d.ts)}"><summary><b>${esc(d.match)}</b> <span class="mut small">${esc(d.lg)}　${hm(d.ts)}（${Math.round(d.minute)}' ${d.sc[0]}:${d.sc[1]}）</span><br>${esc(d.side)} <b>${d.line}</b> @ <b>${d.odds.toFixed(2)}</b>　<span class="small">${advice(d,x).split('<br>')[0]}</span></summary>${body(d,x)}
    <div class="tt-buy small">真係買咗：<input type="number" step="0.01" min="1.01" inputmode="decimal" class="tb-o" aria-label="賠率" placeholder="賠率" value="${(x||d).odds.toFixed(2)}"> <input type="number" min="1" inputmode="decimal" class="tb-s" aria-label="注碼" placeholder="注碼"> <button type="button" class="tb-go" data-m="${esc(d.match)}" data-p="${esc(d.side)} ${d.line}">記錄</button><span class="tb-msg mut"></span></div></details>`;
  return `<div class="lv-how hk-panel"><b>球探走地大細（測試）</b>
  ${mine(T)}${bar}${fa.length?fa.map(item).join(''):`<p class="mut small">${on&&act.length?'冇符合篩選嘅三重確認訊號。':'而家冇三重確認訊號。數量會好少；有就會推送（夜晚 11 點至朝早 8 點唔推）。'}</p>`}
  ${Object.entries(T.off||{}).map(([k,v])=>`<p class="bad small">「${esc(k)}」已自動停用（${esc(v)}）：唔推送、唔放主畫面，照紙上記錄，轉好會自動恢復。</p>`).join('')}${Object.entries(T.offg||{}).map(([k,v])=>`<p class="bad small">「${esc(k)}」已自動停用（${esc(v)}）：唔推送、唔放主畫面，照紙上記錄。</p>`).join('')}
  ${old.length?`<details class="fold small"><summary>其他提示（只記錄，唔推送）（${fo.length}${on?' / '+old.length:''}）</summary>${fo.map(item).join('')||'<p class="mut">冇符合篩選嘅提示。</p>'}</details>`:''}${ltSum()}${T.ok===false?st:''}

  <details class="fold small"><summary>紙上測試 ${esc(T.ver||'v2')}：${r.n} 個計成績（已結算 ${r.settled||0}${r.settled?`，中 ${r.win}，回報 ${sg(r.roi)}`:''}）</summary>
  <p class="mut">${esc(T.ver||'v8')} 由 12 月 18 日晚開始計（頭 30 分鐘唔出、模型佔 ${Math.round((T.wsh??.2)*100)}% 意見、其餘跟市場），同舊版本分開，唔會加埋。雙重確認（包括三重）已結算 ${(T.duo_rec||{}).settled||0}/300 注，夠 300 先判斷。</p>
  <ul class="tt-sum"><li><b>三重確認</b>：${one(T.tri_rec)}</li>${sum('雙重確認（冇市場郁動）',T.duo2_rec)}${sum('單方法',T.single)}${T.filt_rec?sum('篩選版（12/20 晚起新注；雙重確認、賠率 '+T.filt_odds[0]+'–'+T.filt_odds[1]+'、75 分鐘前、唔買半球盤）',T.filt_rec)+(T.filt_sm?sum('篩選版・只計細',T.filt_sm):''):''}${sum('模型',bs['模型'])}${sum('差價',bs['差價'])}${sum('跟市場',bs['跟市場'])}${T.by_side?sum('大',T.by_side['大'])+sum('細',T.by_side['細']):''}${T.by_ss?Object.entries(T.by_ss).filter(([k,v])=>v.n).map(([k,v])=>`<li class="mut">${esc(k)}：${one(v)}</li>`).join(''):''}
  ${skTxt}
  ${(T.prev||[]).filter(p=>p.rec&&p.rec.n).map(p=>{const x=ssTxt(p.ss);return `<li class="mut"><b>${esc(p.ver)}（${esc(p.note)}）</b>：${one(p.rec)}${x?`（${x}）`:''}</li>`;}).join('')}</ul>
  ${T.wl?`<p class="mut"><b>聯賽白名單</b>：${T.wl.map(esc).join('、')}。青年、後備、女子、友誼賽一律唔做。</p>`:''}
  ${T.grp?`<p><b>分組成績</b>：每組夠 ${T.grp_n} 注，連誤差計都仲係負先停。</p>${tb(['分組','注數','回報（誤差）'],T.grp.map(([k,o])=>`<tr><td>${esc(k)}${(T.offg||{})[k]?' <b class="bad">已停</b>':''}</td><td>${o.settled}/${T.grp_n}</td><td>${o.settled?`${sg(o.roi)}${o.ci!=null?` ±${Math.round(o.ci*100)}%`:''}`:'—'}</td></tr>`))}`:''}
  ${T.wver?`<p><b>模型比重版本</b>：每多 ${T.w_every} 注已結算模型提示先檢查，每次最多郁 ${Math.round(T.w_step*100)} 個百分點。</p>${tb(['版本','比重','開始記錄','成績'],T.wver.map(x=>`<tr><td>${esc(x.v)}</td><td>${Math.round(x.w*100)}%</td><td>${new Date(x.ts*1000).toLocaleDateString('zh-HK',{timeZone:'Asia/Hong_Kong',month:'numeric',day:'numeric'})}</td><td>${x.rec.settled?`${x.rec.settled} 注，${sg(x.rec.roi)}`:'未有'}</td></tr>`))}`:''}
  <p><b>假設驗證</b>：以下標籤照出提示，只係分開計，等樣本夠先決定要唔要剔走。</p>${tagTb||'<p class="mut">未有樣本。</p>'}
  <p class="mut">每場每種方法第一次出提示就鎖死當時賠率；同一場只計先出嗰個。3 分鐘後再睇同一間莊家，已經扣返時間影響（冇入波，「大」個價本身會升、「細」會跌）：比模型估嘅升得少＝市場跟咗我哋方向（正數）。完場自動對數，夠 150–200 個先睇得出準唔準。</p>
  ${L.map(rec).join('')}
  <p><b>準確度測試</b>：第 60／70 分鐘記低模型（未校正）估「仲會唔會再入球」，完場對答案。${c.n?`已有 ${c.n} 個樣本，對數損失 ${c.ll}（越低越準）。`:'未有樣本。'}</p>
  <p><b>整體校正</b>：而家剩餘入球乘 <b>×${(T.kg||1).toFixed(2)}</b>。起點係 ×${(T.kg0||.97).toFixed(2)}（${T.st_n||3180} 場歷史比賽顯示模型半場後只係估高少少），之後按走地樣本慢慢調整。</p>
  <p><b>射正同危險進攻</b>：用 ${T.st_n||3180} 場已完場比賽訓練。比賽前大細盤預期多射正、多危險進攻嘅場，剩餘入球會調高，少就調低，範圍 ×0.88–×1.15。效果唔大：射正每多一個標準差，大約多 3% 入球。而家讀緊 ${T.st_live||0} 場嘅即時統計。</p>
  ${tb(['分鐘','次數','模型估','實際'],c.by.map(b=>`<tr><td>${b[0]}'</td><td>${b[1]}</td><td>${pc(b[2])}</td><td>${pc(b[3])}</td></tr>`))}
  <p><b>角球</b>：每種角球情況夠 ${T.cb_min||50} 個樣本，先自動加入模型。</p>
  ${tb(['角球情況','次數','模型估','實際','調整'],(T.cb||[]).map(b=>`<tr><td>${esc(b[0])}</td><td>${b[1]}</td><td>${pc(b[2])}</td><td>${pc(b[3])}</td><td>${b[4]!=null?'×'+b[4].toFixed(2):'<span class="mut">未夠</span>'}</td></tr>`))||'<p class="mut">未有樣本。</p>'}
  <p><b>聯賽校正</b>：每個聯賽夠 ${T.lg_min||40} 個樣本，先用佢自己嘅數取代整體校正（範圍 ×0.80–×1.35）。而家已校正 ${nlg} 個聯賽。</p>
  ${tb(['聯賽','樣本','模型估','實際','調整'],(T.lg||[]).map(b=>`<tr><td>${esc(b[0])}</td><td>${b[1]}</td><td>${pc(b[2])}</td><td>${pc(b[3])}</td><td>${b[4]!=null?'×'+b[4].toFixed(2):'<span class="mut">未夠</span>'}</td></tr>`))}
  </details></div>`;}
function hkRender(){{const ae=document.activeElement,bx=document.getElementById('hk-box');if(ae&&bx&&bx.contains(ae)&&ae.tagName==='INPUT'){setTimeout(hkRender,5000);return;}}const d=HK.d;const box=$('#hk-box'),al=$('#hk-alert');const now=(d&&d.ok!==false&&d.now)||[];
  const dk=q=>q.dataset.k||q.querySelector('summary').textContent.split(/[（：]/)[0],op=box?new Set([...box.querySelectorAll('details[open]')].map(dk)):null;  // 重畫之後保持打開
  if(box)box.innerHTML=`<div class="lv-how hk-panel"><b>馬會走地（自動）</b>　${now.length?`而家有 <b class="pos">${now.length}</b> 個值得買：`:'而家冇值得買嘅走地盤口。'}
    ${now.map(tipLine).join('')}${hkStat(d)}<p class="small mut">條件：期望值 ${d?Math.round(d.ev_min*100):5}% 以上、模型勝率 8%–92%、馬會同 ESPN 比分一致。只計模型有預測嘅聯賽。馬會走地有延遲同暫停，落注前睇清楚賠率仲係咪一樣。</p>${d&&d.rec?hkRec(d):''}</div>${d?ttHTML(d.tt):''}`;
  if(op)box.querySelectorAll('details').forEach(q=>{if(op.has(dk(q)))q.open=true;});
  if(window.FW)window.FW.draw();
  if(al)al.innerHTML=now.length?`<div class="pk-verdict go hk-alert"><b>走地有 ${now.length} 個值得買（測試中）</b>${now.slice(0,3).map(tipLine).join('')}<button type="button" class="more" id="hk-go">去走地睇詳細</button></div>`:(d&&d.ok===false?`<p class="bad small">${esc(d.err||'馬會走地數據停咗')}，走地提示暫停。</p>`:'');
  const g=$('#hk-go');if(g)g.onclick=()=>{const b=document.querySelector('#tabs button[data-tab="live"]');if(b)b.click();};
  const x=F.sel&&rows().find(r=>r.m.id===F.sel);if(x)hkDetail(x);}
function hkDetail(x){const el=$('#fb-detail');if(!el||!HK.d)return;const r=(HK.d.matches||[]).find(m=>m.k===x.m.k);let h=el.querySelector('.hk-det');if(!h){h=document.createElement('div');h.className='hk-det';el.prepend(h);}
  if(!r){h.innerHTML='';return;}
  h.innerHTML=`<div class="lv-how"><b>馬會走地賠率（自動，${hm(HK.d.upd)}）</b>${r.note?`<p class="small amber">${esc(r.note)}</p>`:''}${r.lines.length?`<div class="table-wrap"><table class="lv-q"><thead><tr><th>盤</th><th>馬會</th><th>模型</th><th>公平價</th><th>期望值</th></tr></thead><tbody>${r.lines.map(l=>['大','細'].map(sd=>{const o=sd==='大'?l.oO:l.oU,p=sd==='大'?l.pO:l.pU,f=sd==='大'?l.fO:l.fU,ev=sd==='大'?l.evO:l.evU;return `<tr><td>${sd} ${esc(l.line)}</td><td class="mono">${o.toFixed(2)}</td><td>${pc(p)}</td><td class="mono">${f?f.toFixed(2):'—'}</td><td><b class="${ev>=HK.d.ev_min?'pos':ev>0?'amber':'neg'}">${sg(ev)}</b></td></tr>`;}).join('')).join('')}</tbody></table></div>`:(r.note?'':'<p class="small mut">未開波或者馬會未開走地大細。</p>')}
  ${r.had?`<p class="small">主客和：主 ${esc(r.had.o.H||'—')}（模型 ${pc(r.had.p[0])}）、和 ${esc(r.had.o.D||'—')}（${pc(r.had.p[1])}）、客 ${esc(r.had.o.A||'—')}（${pc(r.had.p[2])}）</p>`:''}</div>`;}
async function hkLoad(){if(document.hidden)return;try{let base='';try{base=API;}catch(e){}if(!base&&/github\.io$/.test(location.hostname))base='https://gcdlnuluzfrusxjdfybt.supabase.co/functions/v1/api';const r=await fetch(base+'/api/live_value',{cache:'no-store'});if(!r.ok)throw 0;HK.d=await r.json();HK.t=Date.now();}catch(e){if(!HK.d)HK.d={ok:false,err:'走地伺服器暫時連唔到',now:[],matches:[]};}hkRender();}
document.addEventListener('DOMContentLoaded',()=>{setTimeout(hkLoad,1500);HK.timer=setInterval(hkLoad,40000);document.addEventListener('visibilitychange',()=>{if(!document.hidden&&Date.now()-HK.t>30000)hkLoad();});});
const _render=render;render=function(){_render();if(HK.d)hkRender();};
window.__FBLIVE__={F,probs,ouFair,mu,W,betNow,myBets,HK,state,hkRender:()=>hkRender()};
})();

document.addEventListener('click',async e=>{const b=e.target.closest&&e.target.closest('.tb-go');if(!b)return;const w=b.parentNode,o=parseFloat(w.querySelector('.tb-o').value),st=parseFloat(w.querySelector('.tb-s').value),msg=w.querySelector('.tb-msg');
  if(!(o>1)||!(st>0)){msg.textContent=' 請填賠率同注碼';return;}
  b.disabled=true;msg.textContent=' 記錄緊…';
  try{const dt=window.APPDATE?window.APPDATE():new Date().toISOString().slice(0,10);
    await window.APPAPI('/api/bets',{method:'POST',body:JSON.stringify({date:dt,sport:'足球',match:b.dataset.m,pick:b.dataset.p,stake:st,odds:o,status:'待定',prob:null})});
    msg.textContent=' 已記錄，喺「我的記錄」睇得到';try{if(window.APPRELOAD)await window.APPRELOAD();}catch(_){}}
  catch(err){msg.textContent=' 記錄唔到，請再試或者去「我的記錄」手動加';b.disabled=false;}});
