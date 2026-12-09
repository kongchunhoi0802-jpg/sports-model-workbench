/* 觸控裝置：以自製選單取代原生下拉選單（部分 App 內置瀏覽器無法彈出原生選單） */
(function(){
  if(!matchMedia('(pointer:coarse)').matches&&!/[?&]cs=1/.test(location.search))return;
  const L=[];let sheet,cur=null;
  function mkSheet(){sheet=document.createElement('div');sheet.id='cs-sheet';sheet.hidden=true;
    sheet.innerHTML='<div class="cs-panel" role="listbox"><div class="cs-title"></div><div class="cs-list"></div><button type="button" class="cs-cancel">取消</button></div>';
    document.body.appendChild(sheet);
    sheet.addEventListener('click',e=>{if(e.target===sheet||e.target.classList.contains('cs-cancel'))close();});}
  function close(){sheet.hidden=true;document.body.classList.remove('noscroll');cur=null;}
  function label(sel){const l=sel.closest('label');if(!l)return '';return [...l.childNodes].filter(n=>n.nodeType===3).map(n=>n.textContent.trim()).join(' ');}
  function open(sel){if(sel.disabled)return;cur=sel;if(!sheet)mkSheet();
    sheet.querySelector('.cs-title').textContent=label(sel)||'請選擇';
    const list=sheet.querySelector('.cs-list');list.innerHTML='';
    [...sel.children].forEach(ch=>{
      const add=(o)=>{const b=document.createElement('button');b.type='button';b.className='cs-opt'+(o.selected?' on':'');b.textContent=o.text;b.disabled=o.disabled;
        b.addEventListener('click',()=>{sel.value=o.value;sel.dispatchEvent(new Event('input',{bubbles:true}));sel.dispatchEvent(new Event('change',{bubbles:true}));close();sync();});list.appendChild(b);};
      if(ch.tagName==='OPTGROUP'){const h=document.createElement('div');h.className='cs-grp';h.textContent=ch.label;list.appendChild(h);[...ch.children].forEach(add);}else add(ch);});
    sheet.hidden=false;document.body.classList.add('noscroll');const on=list.querySelector('.on');if(on)on.scrollIntoView({block:'center'});}
  function enhance(sel){if(sel.dataset.cs)return;sel.dataset.cs='1';
    const b=document.createElement('button');b.type='button';b.className='cs-btn'+(sel.closest('td')?' sm':'');
    sel.after(b);sel.classList.add('cs-hide');sel.tabIndex=-1;
    b.addEventListener('click',e=>{e.preventDefault();e.stopPropagation();open(sel);});
    L.push([sel,b]);upd(sel,b);}
  function upd(sel,b){const o=sel.options[sel.selectedIndex];const t=o?o.text:'—';if(b.textContent!==t)b.textContent=t;b.disabled=sel.disabled;}
  function sync(){for(let i=L.length-1;i>=0;i--){const [s,b]=L[i];if(!s.isConnected){b.remove();L.splice(i,1);continue;}upd(s,b);}}
  function scan(){document.querySelectorAll('select:not([data-cs])').forEach(enhance);}
  scan();new MutationObserver(()=>{clearTimeout(scan._t);scan._t=setTimeout(()=>{scan();sync();},60);}).observe(document.body,{childList:true,subtree:true});
  setInterval(sync,400);document.addEventListener('click',()=>setTimeout(sync,0),true);
})();
