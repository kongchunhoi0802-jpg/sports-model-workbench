(function(){
'use strict';
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const MN={'Features-LR':'特徵邏輯迴歸','Elo-LR':'Elo','XGBoost':'XGBoost','Poisson':'Poisson','Elo (raw)':'原始 Elo','Market':'莊家賠率','Avg':'模型平均','Blend':'融合（盤口+模型）','Goals-LR':'入球迴歸','Ridge':'嶺迴歸','Margin-Ridge':'分差迴歸'};
const MODELS={football:['Features-LR','Elo-LR','XGBoost','Poisson','Avg'],nba:['Features-LR','Elo-LR','XGBoost','Elo (raw)','Avg']};
const WD=['日','一','二','三','四','五','六'];
let DATA=null;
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
function setTab(t){
  S.tab=t;
  $$('#tabs button').forEach(b=>b.classList.toggle('on',b.dataset.tab===t));
  $$('.panel').forEach(p=>p.classList.toggle('on',p.id==='tab-'+t));
  if(t==='review')renderReview();
  if(t==='backtest')renderBacktest();
  if(t==='log')renderLog();
  if(t==='rec')renderRec();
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
function renderFixtures(){
  const sp=S.sport,list=DATA[sp].fixtures.filter(f=>sp==='nba'||S.lg==='全部'||f.lg===S.lg);
  $('#fx-hint').textContent=sp==='football'
    ?'五大聯賽未來 14 天，時間為香港時間。賽程沒有賠率：點開一場，輸入賠率就能算出淨優勢。'
    :'NBA 未來 9 天，時間為香港時間。點開一場可看各模型預測並核對賠率。';
  if(!list.length){$('#fx-list').innerHTML='<div class="empty">沒有符合的賽事</div>';return;}
  const items=list.map(f=>({f,d:hk(f.utc),p:probs(f,S.model,sp)}));
  if(S.sort==='conf')items.sort((a,b)=>Math.max(...b.p)-Math.max(...a.p));
  else items.sort((a,b)=>a.d-b.d);
  let html='',lastDay='';
  items.forEach(({f,d,p},i)=>{
    const day=hkDay(d);
    if(S.sort==='time'&&day!==lastDay){html+=`<div class="day">${day}</div>`;lastDay=day;}
    const id=sp+'|'+f.utc+'|'+f.home+'|'+f.away;
    const sub=sp==='football'?f.lg:'';
    html+=`<div class="match${openSet.has(id)?' open':''}" data-id="${id}" data-i="${i}">
      <div class="m-head" tabindex="0" role="button" aria-expanded="${openSet.has(id)}">
        <div class="m-time">${hkTime(d)}${S.sort==='conf'?`<small>${hkDay(d)}</small>`:''}${sub?`<small>${sub}</small>`:''}</div>
        <div class="m-teams"><span>${zh(f.home)} <em>主</em></span><span class="vs">對 ${zh(f.away)} <em>客</em>　${f.home===zh(f.home)?'':f.home+' / '+f.away}</span></div>
        ${barHTML(p,sp)}
        <div class="chev">›</div>
      </div>
      <div class="m-body">${bodyHTML(f,sp)}</div></div>`;
  });
  $('#fx-list').innerHTML=(sp==='football'?`<div class="legend"><span><i style="background:var(--home)"></i>主勝</span><span><i style="background:var(--draw)"></i>和</span><span><i style="background:var(--away)"></i>客勝</span></div>`:`<div class="legend"><span><i style="background:var(--home)"></i>主隊勝</span><span><i style="background:var(--away)"></i>客隊勝</span></div>`)+html;
  $$('#fx-list .match').forEach(el=>{
    const items2=items;const it=items2[+el.dataset.i];
    const head=el.querySelector('.m-head');
    const toggle=()=>{const o=el.classList.toggle('open');head.setAttribute('aria-expanded',o);o?openSet.add(el.dataset.id):openSet.delete(el.dataset.id);};
    head.addEventListener('click',toggle);
    head.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();toggle();}});
    wireCalc(el,it.f,sp,el.dataset.id);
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
      BASKET.push({date:hkDate(hk(f.utc)),sport:sp==='nba'?'NBA':'足球',match:f.home+' vs '+f.away,pick:names[i],odds:o,status:'待定'});
      btn2.textContent='已加入（'+BASKET.length+'）';setTimeout(()=>btn2.textContent='加入串關',1400);});
    upd();
    btn.addEventListener('click',()=>{
      const o=parseFloat(inp.value);const names=sp==='football'?['主勝','和','客勝']:['主隊勝','客隊勝'];
      $('#b-date').value=hkDate(hk(f.utc));$('#b-sport').value=sp==='nba'?'NBA':'足球';
      $('#b-match').value=f.home+' vs '+f.away;$('#b-pick').value=names[i];$('#b-odds').value=o;$('#b-stake').value='';
      setTab('log');$('#b-stake').focus();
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
  const sp=S.sport,rows=reviewRows(),sd=DATA[sp].season_to_date;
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
    ?`五大聯賽 2021-22 至 2026-27 本季至今共 ${d.n_test.toLocaleString()} 場，按賽季滾動：測試某季只用之前賽季訓練。結論：所有自製模型都輸給莊家賠率。`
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
const API=(()=>{const raw=window.__API_BASE__||'';if(raw.startsWith('__PORT_'))return ['localhost','127.0.0.1'].includes(location.hostname)?'http://localhost:8000':'';return raw;})();
let BETS=[],apiOk=true;
async function api(path,opt){const r=await fetch(API+path,Object.assign({headers:{'Content-Type':'application/json'}},opt||{}));if(!r.ok)throw new Error(r.status);return r.json();}
async function loadBets(){try{BETS=await api('/api/bets');apiOk=true;}catch(e){apiOk=false;}}
const effOdds=b=>b.kind==='parlay'?b.legsArr.filter(l=>l.status!=='走盤').reduce((a,l)=>a*l.odds,1):b.odds;
const pnl=b=>b.status==='贏'?b.stake*(effOdds(b)-1):b.status==='輸'?-b.stake:0;
const parlayStatus=legs=>legs.some(l=>l.status==='輸')?'輸':legs.some(l=>l.status==='待定')?'待定':legs.every(l=>l.status==='走盤')?'走盤':'贏';
function prep(b){if(b.kind==='parlay'){try{b.legsArr=JSON.parse(b.legs||'[]');}catch(e){b.legsArr=[];}}return b;}
function renderDraft(){
  const el=$('#pl-legs');
  if(!BASKET.length)el.innerHTML='<div class="empty small">還沒有腿。可在賽程預測點開一場輸入賠率後按「加入串關」，或用下面的欄位手動新增。</div>';
  else el.innerHTML=BASKET.map((l,i)=>`<div class="leg"><span>${l.sport}</span><span class="lm">${esc(l.match)}</span><span>${esc(l.pick)}</span><span class="mono">@${l.odds}</span><button class="del" data-i="${i}" aria-label="移除">×</button></div>`).join('');
  $$('#pl-legs .del').forEach(x=>x.addEventListener('click',()=>{BASKET.splice(+x.dataset.i,1);renderDraft();}));
  const o=BASKET.reduce((a,l)=>a*l.odds,1),st=parseFloat($('#pl-stake').value)||0;
  $('#pl-odds').textContent=BASKET.length?o.toFixed(2):'-';
  $('#pl-ret').textContent=BASKET.length&&st?('HK$ '+(st*o).toFixed(0)+'（盈 '+(st*(o-1)).toFixed(0)+'）'):'-';
  $('#pl-create').disabled=BASKET.length<2;
}
async function renderLog(reload=true){
  if(reload)await loadBets();
  renderDraft();
  const bets=BETS.map(prep).slice().sort((a,b)=>b.date.localeCompare(a.date)||b.id-a.id);
  $('#store-note').textContent=apiOk?'記錄存在伺服器資料庫，仍建議定期匯出 CSV 備份。':'無法連線到記錄資料庫，目前的新增不會被保存，請稍後重試。';
  const settled=bets.filter(b=>b.status==='贏'||b.status==='輸'),staked=settled.reduce((a,b)=>a+b.stake,0),profit=bets.reduce((a,b)=>a+pnl(b),0);
  const wins=settled.filter(b=>b.status==='贏').length,pend=bets.filter(b=>b.status==='待定');
  const par=settled.filter(b=>b.kind==='parlay'),parW=par.filter(b=>b.status==='贏').length;
  $('#log-cards').innerHTML=`
   <div class="card"><div class="k">總盈虧</div><div class="v ${profit>=0?'pos':'neg'}">${profit>=0?'+':''}${profit.toFixed(0)}</div><div class="s">HK$</div></div>
   <div class="card"><div class="k">回報率</div><div class="v ${profit>=0?'pos':'neg'}">${staked?(profit/staked*100).toFixed(1)+'%':'-'}</div><div class="s">已結算注額 ${staked.toFixed(0)}</div></div>
   <div class="card"><div class="k">命中率</div><div class="v">${settled.length?fmtP(wins/settled.length):'-'}</div><div class="s">${wins} / ${settled.length}</div></div>
   <div class="card"><div class="k">串關命中</div><div class="v">${par.length?fmtP(parW/par.length):'-'}</div><div class="s">${parW} / ${par.length}</div></div>
   <div class="card"><div class="k">待定</div><div class="v">${pend.length}</div><div class="s">注額 ${pend.reduce((a,b)=>a+b.stake,0).toFixed(0)}</div></div>`;
  const chron=bets.filter(b=>b.status!=='待定').slice().sort((a,b)=>a.date.localeCompare(b.date)||a.id-b.id);let cum=0;
  drawChart('log',$('#log-chart'),{type:'line',data:{labels:chron.map(b=>b.date.slice(5)),datasets:[{label:'累計盈虧',data:chron.map(b=>+(cum+=pnl(b)).toFixed(2)),borderColor:'#3ecf8e',backgroundColor:'#3ecf8e22',fill:true,stepped:true,pointRadius:2}]},options:chartOpts({})});
  if(!bets.length){$('#log-table').innerHTML='<tr><td><div class="empty">還沒有記錄。可在賽程預測點開一場，輸入賠率後按「記錄此注」或「加入串關」，也可以直接用上面的表單新增。</div></td></tr>';return;}
  const opts=(cur)=>['待定','贏','輸','走盤'].map(s=>`<option${s===cur?' selected':''}>${s}</option>`).join('');
  let t='<tr><th>日期</th><th>類型</th><th>賽事 / 串關腿</th><th>選項</th><th class="n">注碼</th><th class="n">賠率</th><th>結果</th><th class="n">盈虧</th><th></th></tr>';
  bets.forEach(b=>{const p=pnl(b),isP=b.kind==='parlay';
    const mcell=isP?b.legsArr.map((l,i)=>`<div class="lg">${esc(l.match)}</div>`).join(''):esc(b.match);
    const pcell=isP?b.legsArr.map((l,i)=>`<div class="lg">${esc(l.pick)} <span class="mono">@${l.odds}</span> <select class="legst" data-id="${b.id}" data-i="${i}">${opts(l.status)}</select></div>`).join(''):esc(b.pick);
    t+=`<tr><td>${b.date}</td><td>${isP?'串關 '+b.legsArr.length+' 關':b.sport}</td><td>${mcell}</td><td>${pcell}</td><td class="n">${b.stake}</td><td class="n">${effOdds(b).toFixed(2)}</td>
   <td>${isP?`<b class="${b.status==='贏'?'ok':b.status==='輸'?'bad':'mut'}">${b.status}</b>`:`<select data-id="${b.id}" class="st">${opts(b.status)}</select>`}</td>
   <td class="n ${p>0?'pos':p<0?'neg':'mut'}">${b.status==='待定'?'-':(p>0?'+':'')+p.toFixed(1)}</td><td><button class="del" data-id="${b.id}" aria-label="刪除">×</button></td></tr>`;});
  $('#log-table').innerHTML=t;
  $$('#log-table .st').forEach(s=>s.addEventListener('change',async()=>{try{await api('/api/bets/'+s.dataset.id,{method:'PATCH',body:JSON.stringify({status:s.value})});}catch(e){}renderLog();}));
  $$('#log-table .legst').forEach(s=>s.addEventListener('change',async()=>{const b=BETS.find(x=>x.id==s.dataset.id);const legs=b.legsArr;legs[+s.dataset.i].status=s.value;
    try{await api('/api/bets/'+b.id,{method:'PATCH',body:JSON.stringify({status:parlayStatus(legs),legs:JSON.stringify(legs)})});}catch(e){}renderLog();}));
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
  $('#rec-sum').innerHTML=recSummary(sp);
  const now=Date.now();
  let items=L.filter(m=>hk(m.utc).getTime()>now-3*3600e3).map(m=>{m.sport=sp;tagsFor(m,m.mkts);return m;}).sort((a,b)=>a.utc.localeCompare(b.utc));
  const wantM=RS.mkt;
  if(RS.view==='rank'){
    const all=[];items.forEach(m=>m.mkts.forEach(r=>{if(r.ev!=null&&(wantM==='全部'||r.m===wantM))all.push({m,r});}));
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
    if(dd!==day){day=dd;h+=`<h3 class="dayh">${dd}</h3>`;}
    const groups=['勝負','讓球','大小'].filter(g=>wantM==='全部'||wantM===g).map(g=>{
      const rs=m.mkts.filter(r=>r.m===g);if(!rs.length)return '';
      const head=g==='勝負'?(sp==='nba'?'獨贏':'勝負 (1X2)'):g==='讓球'?(sp==='nba'?'讓分':'讓球'):(sp==='nba'?'總分大小':'大小球');
      return `<div class="mg"><h4>${head}</h4>${rs.map(r=>recRow(m,r,false)).join('')}</div>`;
    }).join('');
    const hasOdds=m.mkts.some(r=>r.o);
    let info='';
    if(sp==='nba'){info=`<div class="pinfo">模型預測：${esc(zh(m.home))} ${m.pred.margin>0?'贏':'輸'} ${Math.abs(m.pred.margin).toFixed(1)} 分，總分約 ${m.pred.total.toFixed(1)}。${m.src?'盤口來源 '+esc(m.src)+'。':'<span class="mut">賠率未開出，ESPN 通常在開賽前一天內才有 NBA 盤口。</span>'}</div>`;
      const ij=t=>{const L=(m.inj[t]||[]).filter(x=>['Out','Doubtful','Questionable'].includes(x.st));return L.length?`<div><b>${esc(zh(t==='home'?m.home:m.away))}</b>：`+L.slice(0,6).map(x=>`${esc(x.n)}（${x.st==='Out'?'缺陣':x.st==='Doubtful'?'成疑':'存疑'}）`).join('、')+'</div>':'';};
      const a=ij('home')+ij('away');if(a)info+=`<details class="inj"><summary>傷兵名單（模型未計入，賠率已反映）</summary>${a}</details>`;
    }else{info=`<div class="pinfo">模型預期入球：${esc(zh(m.home))} ${m.xg[0]}　${esc(zh(m.away))} ${m.xg[1]}。${m.src?'賠率來源 '+esc(m.src)+'。':'<span class="mut">暫無賠率。</span>'}</div>`;}
    const det=`<details class="mdl"><summary>各模型勝率</summary>${modelTable(m)}</details>`;
    h+=`<article class="rc"><header><span class="rt-time">${hkTime(d)}</span><span class="lgchip">${sp==='nba'?'NBA':m.lg}</span><b>${esc(zh(m.home))} <em>vs</em> ${esc(zh(m.away))}</b></header>${info}${aiBlock(m)}<div class="mgs">${groups}</div>${det}</article>`;
  });
  el.innerHTML=h;wireRec(el,items);
}

/* ---------- Stage 4: AI view + parlays ---------- */
function aiP(m,l){const a=m.ai;if(!a)return null;
  if(l.m==='勝負'){if(m.sport==='nba'&&a.ml)return l.s==='主勝'?a.ml[0]:a.ml[1];if(a.p3)return l.s==='主勝'?a.p3[0]:l.s==='客勝'?a.p3[2]:a.p3[1];}
  if(l.m==='大小'&&a.ou)return l.s==='大'?a.ou.over:1-a.ou.over;return null;}
function aiRow(m,l){const rs=m.mkts.filter(r=>r.m===l.m&&r.s===l.s&&(l.m!=='大小'||!m.ai.ou||r.line===m.ai.ou.line));return rs[0];}
function aiBlock(m){const a=m.ai;if(!a)return '';
  const chips=a.lean.length?a.lean.map(l=>{const r=aiRow(m,l),p=aiP(m,l);const ev=r&&r.o&&p!=null?p*r.o-1:null;
    return `<span class="aichip"><b>${esc(l.m)}：${esc(recLabel(m,r||{m:l.m,s:l.s,line:a.ou&&a.ou.line}))}</b>　信心 ${esc(l.conf)}${p!=null?'　AI 參考勝率 '+fmtP(p):''}${ev!=null?'　以此計期望值 <span class="'+(ev>0?'pos':'neg')+'">'+(ev>0?'+':'')+(ev*100).toFixed(1)+'%</span>':''}</span>`;}).join(''):'<span class="aichip">這場沒有明確傾向</span>';
  return `<div class="aiv"><div class="aih"><b>AI 分析</b><span class="mut">（${esc(a.asof||DATA.markets.ai_asof||'')}${a.by?'，'+esc(a.by):''}）</span></div><p>${esc(a.summary)}</p><div class="aic">${chips}</div><p class="small mut">風險：${esc(a.risk)}</p><p class="small mut">資料來源：${a.src.map(s=>`<a href="${esc(s.u)}" target="_blank" rel="noopener">${esc(s.t)}</a>`).join('、')}</p></div>`;}
function allRecItems(){const now=Date.now(),out=[];['football','nba'].forEach(sp=>(DATA.markets[sp]||[]).forEach(m=>{if(hk(m.utc).getTime()>now-3*3600e3){m.sport=sp;out.push(m);}}));return out;}
function parlayCard(title,note,legs,tag){
  const O=legs.reduce((a,l)=>a*l.r.o,1),P=legs.reduce((a,l)=>a*l.r.ps,1),EV=P*O-1;
  const id='pc'+Math.random().toString(36).slice(2,8);
  return `<div class="pcard" id="${id}"><div class="pch"><b>${esc(title)}</b>${tag?`<span class="tg a">${esc(tag)}</span>`:''}</div><p class="small mut">${esc(note)}</p>`+
   legs.map(l=>`<div class="leg"><span class="lm">${hkDay(hk(l.m.utc))} ${esc(zh(l.m.home))} vs ${esc(zh(l.m.away))}</span><span>${esc(recLabel(l.m,l.r))}</span><span class="mono">@${l.r.o.toFixed(2)}</span><span class="mono amber">${fmtP(l.r.ps)}</span></div>`).join('')+
   `<div class="psum"><span>合併賠率 <b class="mono">${O.toFixed(2)}</b></span><span>模型合併勝率 <b class="mono amber">${fmtP(P)}</b></span><span>期望值 <b class="mono ${EV>0?'pos':'neg'}">${EV>0?'+':''}${(EV*100).toFixed(1)}%</b></span><button type="button" class="addpar">全部加入串關</button></div></div>`;}
function renderParlays(){
  const el=$('#rec-parl');if(!el||!DATA.markets)return;
  const items=allRecItems().filter(m=>hk(m.utc).getTime()<Date.now()+72*3600e3),byKey={};items.forEach(m=>byKey[m.home+'|'+m.away]=m);
  const cards=[];
  (DATA.markets.ai_parlays||[]).forEach(p=>{
    const legs=p.legs.map(([h,a,mk,s])=>{const m=byKey[h+'|'+a];if(!m)return null;const r=m.mkts.find(x=>x.m===mk&&x.s===s);return r&&r.o?{m,r}:null;});
    if(legs.every(Boolean))cards.push({html:parlayCard(p.name,p.note,legs,'AI 精選'),legs});});
  // model pool: best-probability option per match
  const pool=[];items.forEach(m=>{const rs=m.mkts.filter(r=>r.o&&r.o>=1.25&&r.pb==='Blend');if(!rs.length)return;const r=rs.reduce((a,b)=>b.ps>a.ps?b:a);pool.push({m,r});});
  pool.sort((a,b)=>b.r.ps-a.r.ps);
  const tiers=[['穩健 2 串','模型勝率最高的兩項，每場只取一項。',pool.slice(0,2)],['平衡 3 串','勝率最高的三項。',pool.slice(0,3)],['高賠 3 串','只在賠率 1.8 或以上的選項中，選勝率最高的三場。',(()=>{const q=[];items.forEach(m=>{const rs=m.mkts.filter(r=>r.o&&r.o>=1.8&&r.pb==='Blend');if(rs.length)q.push({m,r:rs.reduce((a,b)=>b.ps>a.ps?b:a)});});return q.sort((a,b)=>b.r.ps-a.r.ps).slice(0,3);})()]];
  tiers.forEach(([t,n,l])=>{if(l.length>=(t.startsWith('穩')?2:3))cards.push({html:parlayCard(t,n,l,'模型組合'),legs:l});});
  el.innerHTML=`<div class="chart-box"><h3>串關建議</h3><p class="hint">串關把每一關的莊家水錢相乘，所以組合的期望值通常比單關更差，下面的數字也顯示這一點。AI 精選是我根據傷兵和賽前資料的主觀選擇，無法回測；模型組合只用融合模型的勝率，兩者都沒有證明能長期贏錢。只有未來 72 小時內、已開賠率、而且有融合模型的選項才會進入組合。</p>${DATA.markets.ai_enabled===false?'<p class="hint small">自動 AI 分析未啟用：在 GitHub 儲存庫加入 API key 後，每日會自動分析未來 36 小時內已開賠率的場次。目前顯示的是之前人手整理的分析。</p>':''}${cards.length?cards.map(c=>c.html).join(''):'<div class="empty small">目前沒有足夠已開賠率的場次組成串關。</div>'}</div>`;
  el.querySelectorAll('.pcard').forEach((pc,i)=>{pc.querySelector('.addpar').addEventListener('click',e=>{cards[i].legs.forEach(({m,r})=>BASKET.push({date:hkDate(hk(m.utc)),sport:m.sport==='nba'?'NBA':'足球',match:m.home+' vs '+m.away,pick:r.m+' '+recLabel(m,r).replace(zh(m.home),m.home).replace(zh(m.away),m.away),odds:r.o,status:'待定'}));e.target.textContent='已加入，請到投注記錄頁確認';});});
}
function modelTable(m){
  const ks=[...new Set(m.mkts.flatMap(r=>Object.keys(r.p)))];
  return `<div class="table-wrap"><table class="mini"><thead><tr><th>選項</th>${ks.map(k=>`<th>${MN[k]||k}</th>`).join('')}</tr></thead><tbody>`+m.mkts.map(r=>`<tr><td>${esc(r.m)} ${esc(recLabel(m,r))}</td>${ks.map(k=>`<td class="mono">${r.p[k]!=null?fmtP(r.p[k]):'—'}</td>`).join('')}</tr>`).join('')+'</tbody></table></div>';
}
function recRow(m,r,showMatch){
  const val=r.ev!=null&&r.ev>=0.03&&r.ag>=Math.ceil(r.n/2);
  const evc=r.ev==null?'':r.ev>0?'pos':'neg';
  const key=(m.sport==='nba'?'N':'F')+m.utc+m.home+m.away+r.m+r.s;
  return `<div class="rr${r.top?' top':''}${val?' val':''}" data-k="${esc(key)}">
    ${showMatch?`<div class="rmatch">${hkDay(hk(m.utc))} ${hkTime(hk(m.utc))}　${esc(zh(m.home))} vs ${esc(zh(m.away))}　<span class="mut">${esc(r.m)}</span></div>`:''}
    <div class="rl"><b>${esc(recLabel(m,r))}</b>${r.top?'<span class="tg a">勝率最高</span>':''}${val?'<span class="tg v">模型認為值博</span>':''}</div>
    <div class="rn"><span class="k">賠率</span><span class="mono">${r.o?r.o.toFixed(2):'—'}</span></div>
    <div class="rn"><span class="k">莊家隱含</span><span class="mono">${r.pm!=null?fmtP(r.pm):'—'}</span></div>
    <div class="rn"><span class="k">${MN[r.pb]||r.pb}勝率</span><span class="mono amber">${fmtP(r.ps)}</span></div>
    <div class="rn"><span class="k">期望值</span><span class="mono ${evc}">${r.ev!=null?(r.ev>0?'+':'')+(r.ev*100).toFixed(1)+'%':'—'}</span></div>
    <div class="rn"><span class="k" title="單一模型各自算出的勝率，扣除賠率後期望值為正的數目。回測中這些單一模型長期虧損，所以只作參考">單模型看好</span><span class="mono">${r.ag!=null?r.ag+'/'+r.n:'—'}</span></div>
    <div class="ra">${r.o?'<button type="button" class="addrec">加入串關</button><button type="button" class="logrec">記錄此注</button>':''}</div>
  </div>`;
}
function wireRec(el,items){
  const find=k=>{for(const m of items)for(const r of m.mkts){const key=(m.sport==='nba'?'N':'F')+m.utc+m.home+m.away+r.m+r.s;if(key===k)return {m,r};}};
  el.querySelectorAll('.rr').forEach(row=>{
    const a=row.querySelector('.addrec'),b=row.querySelector('.logrec');if(!a)return;
    const get=()=>{const {m,r}=find(row.dataset.k);return {m,r,match:m.home+' vs '+m.away,pick:r.m+' '+recLabel(m,r).replace(zh(m.home),m.home).replace(zh(m.away),m.away)};};
    a.addEventListener('click',()=>{const g=get();BASKET.push({date:hkDate(hk(g.m.utc)),sport:g.m.sport==='nba'?'NBA':'足球',match:g.match,pick:g.pick,odds:g.r.o,status:'待定'});a.textContent='已加入（'+BASKET.length+'）';setTimeout(()=>a.textContent='加入串關',1400);});
    b.addEventListener('click',()=>{const g=get();$('#b-date').value=hkDate(hk(g.m.utc));$('#b-sport').value=g.m.sport==='nba'?'NBA':'足球';$('#b-match').value=g.match;$('#b-pick').value=g.pick;$('#b-odds').value=g.r.o;$('#b-stake').value='';setTab('log');$('#b-stake').focus();});
  });
}

/* ---------- Init ---------- */
async function init(){
  const LIVE='https://raw.githubusercontent.com/kongchunhoi0802-jpg/sports-model-workbench/main/data/data.json';
  let live=false;
  try{const r=await fetch(LIVE+'?t='+Math.floor(Date.now()/600000),{cache:'no-store'});if(!r.ok)throw 0;DATA=await r.json();live=true;}
  catch(e){try{const r=await fetch('data.json');DATA=await r.json();}catch(e2){$('main').innerHTML='<div class="empty">數據載入失敗。</div>';return;}}
  $('#stamp').textContent=(live?'自動更新於 ':'數據快照 ')+(DATA.generated_at?hkDate(hk(DATA.generated_at))+' '+hkTime(hk(DATA.generated_at)):DATA.generated);
  $$('#tabs button').forEach(b=>b.addEventListener('click',()=>setTab(b.dataset.tab)));
  $$('#rec-seg button').forEach(b=>b.addEventListener('click',()=>{RS.sport=b.dataset.sport;$$('#rec-seg button').forEach(x=>x.classList.toggle('on',x===b));renderRec();}));
  $('#rec-mkt').addEventListener('change',e=>{RS.mkt=e.target.value;renderRec();});
  $('#rec-view').addEventListener('change',e=>{RS.view=e.target.value;renderRec();});
  ['#sport-seg','#sport-seg2','#sport-seg3'].forEach(id=>$$(id+' button').forEach(b=>b.addEventListener('click',()=>setSport(b.dataset.sport))));
  const onModel=e=>{S.model=e.target.value;$('#model-sel').value=S.model;$('#model-sel2').value=S.model;renderFixtures();if(S.tab==='review')renderReview();};
  $('#model-sel').addEventListener('change',onModel);$('#model-sel2').addEventListener('change',onModel);
  $('#lg-sel').addEventListener('change',e=>{S.lg=e.target.value;renderFixtures()});
  $('#sort-sel').addEventListener('change',e=>{S.sort=e.target.value;renderFixtures()});
  $('#b-date').value=hkDate(new Date());
  $('#bet-form').addEventListener('submit',async e=>{
    e.preventDefault();
    const row={date:$('#b-date').value,sport:$('#b-sport').value,match:$('#b-match').value.trim(),pick:$('#b-pick').value.trim(),stake:parseFloat($('#b-stake').value),odds:parseFloat($('#b-odds').value),status:$('#b-status').value};
    try{await api('/api/bets',{method:'POST',body:JSON.stringify(row)});$('#b-match').value='';$('#b-pick').value='';$('#b-stake').value='';$('#b-odds').value='';}catch(err){apiOk=false;}
    renderLog();
  });
  $('#leg-form').addEventListener('submit',e=>{e.preventDefault();BASKET.push({date:$('#pl-date').value,sport:$('#l-sport').value,match:$('#l-match').value.trim(),pick:$('#l-pick').value.trim(),odds:parseFloat($('#l-odds').value),status:'待定'});$('#l-match').value='';$('#l-pick').value='';$('#l-odds').value='';renderDraft();});
  $('#pl-stake').addEventListener('input',renderDraft);
  $('#pl-date').value=hkDate(new Date());
  $('#pl-create').addEventListener('click',async()=>{
    const st=parseFloat($('#pl-stake').value);if(!(st>0)||BASKET.length<2){$('#pl-stake').focus();return;}
    const sports=[...new Set(BASKET.map(l=>l.sport))];const odds=BASKET.reduce((a,l)=>a*l.odds,1);
    const row={date:$('#pl-date').value,sport:sports.length>1?'混合':sports[0],match:BASKET.length+' 串 1',pick:BASKET.map(l=>l.pick).join(' / '),stake:st,odds:+odds.toFixed(4),status:'待定',kind:'parlay',legs:JSON.stringify(BASKET)};
    try{await api('/api/bets',{method:'POST',body:JSON.stringify(row)});BASKET.length=0;$('#pl-stake').value='';}catch(err){apiOk=false;}
    renderLog();});
  $('#exp-csv').addEventListener('click',()=>{
    const h=['date','sport','match','pick','stake','odds','status','kind','legs'];
    const csv='\ufeff'+h.join(',')+'\n'+BETS.map(b=>h.map(k=>csvEsc(b[k])).join(',')).join('\n');
    const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));
    const a=document.createElement('a');a.href=url;a.download='bets.csv';document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),500);
  });
  $('#imp-csv').addEventListener('change',e=>{
    const f=e.target.files[0];if(!f)return;const rd=new FileReader();
    rd.onload=async()=>{const rows=parseCSV(String(rd.result).replace(/^\ufeff/,''));const h=rows.shift()||[];const ix=k=>h.indexOf(k);const out=[];
      rows.forEach(r=>{const stake=parseFloat(r[ix('stake')]),odds=parseFloat(r[ix('odds')]);if(!r[ix('date')]||isNaN(stake)||isNaN(odds))return;out.push({date:r[ix('date')],sport:r[ix('sport')]||'足球',match:r[ix('match')]||'',pick:r[ix('pick')]||'',stake,odds,status:r[ix('status')]||'待定',kind:(ix('kind')>=0&&r[ix('kind')])||'single',legs:(ix('legs')>=0&&r[ix('legs')])||''});});
      try{await api('/api/bets/bulk',{method:'POST',body:JSON.stringify(out)});}catch(err){apiOk=false;}
      renderLog();e.target.value='';};
    rd.readAsText(f);
  });
  setSport('football');
}
init();
})();
