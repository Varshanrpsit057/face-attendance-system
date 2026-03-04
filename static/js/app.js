/* FaceCampusGo — Shared JS */

// ── Theme ─────────────────────────────────────────────────────────────────
(function(){ document.documentElement.dataset.theme = localStorage.getItem('fcg_theme')||'dark'; })();
function toggleTheme(){
  const h=document.documentElement;
  h.dataset.theme = h.dataset.theme==='dark'?'light':'dark';
  localStorage.setItem('fcg_theme',h.dataset.theme);
}

// ── Sidebar ───────────────────────────────────────────────────────────────
let _sb=false;
function toggleSidebar(){
  const sb=document.getElementById('sidebar');
  const mw=document.getElementById('mainWrap');
  if(window.innerWidth<=900){ sb.classList.toggle('mob'); }
  else { _sb=!_sb; sb.classList.toggle('off',_sb); mw.classList.toggle('exp',_sb); }
}

// ── Clock ─────────────────────────────────────────────────────────────────
(function tick(){
  const c=document.getElementById('clock');
  const d=document.getElementById('topDate');
  const n=new Date();
  if(c) c.textContent=n.toLocaleTimeString([],{hour:'2-digit',minute:'2-digit',second:'2-digit'});
  if(d) d.textContent=n.toLocaleDateString([],{weekday:'short',month:'short',day:'numeric',year:'numeric'});
  setTimeout(tick,1000);
})();

// ── Connection badge ──────────────────────────────────────────────────────
function connBadge(ok){
  const dot=document.getElementById('connDot');
  const txt=document.getElementById('connTxt');
  if(dot) dot.className='status-dot'+(ok?' ok':'');
  if(txt) txt.textContent=ok?'Connected':'Disconnected';
}

// ── Toast ─────────────────────────────────────────────────────────────────
function toast(msg, type='info', dur=4000){
  const box=document.getElementById('toastBox'); if(!box) return;
  const CC={success:var_('--green'),error:var_('--red'),warn:var_('--yellow'),info:var_('--accent')};
  const II={success:'fa-check-circle',error:'fa-circle-xmark',warn:'fa-triangle-exclamation',info:'fa-circle-info'};
  const col=CC[type]||CC.info;
  const el=document.createElement('div');
  el.className='toast-item'; el.style.borderColor=col;
  el.innerHTML=`<i class="fas ${II[type]||II.info}" style="color:${col};flex-shrink:0"></i>
    <span style="flex:1">${msg}</span>
    <button onclick="this.parentElement.remove()" style="background:none;border:none;color:var(--muted);cursor:pointer">✕</button>`;
  box.appendChild(el);
  setTimeout(()=>{ el.style.animation='fadeOut .3s forwards'; setTimeout(()=>el.remove(),300); },dur);
}
function var_(name){ return getComputedStyle(document.documentElement).getPropertyValue(name).trim(); }

// ── WhatsApp modal ────────────────────────────────────────────────────────
function openWa(phone, msg, link){
  document.getElementById('waTo').textContent='To: '+phone;
  document.getElementById('waPreview').textContent=msg;
  document.getElementById('waOpenLink').href=link;
  document.getElementById('waModal').style.display='flex';
}
function closeWa(){ document.getElementById('waModal').style.display='none'; }

// ── Keyboard shortcuts ────────────────────────────────────────────────────
document.addEventListener('keydown', e=>{
  if(e.key==='Escape'){
    closeWa();
    ['studentModal','editModal','autoSendModal'].forEach(id=>{
      const m=document.getElementById(id); if(m) m.style.display='none';
    });
  }
});
document.addEventListener('click', e=>{
  if(e.target.id==='waModal') closeWa();
  if(e.target.id==='studentModal') document.getElementById('studentModal').style.display='none';
});
