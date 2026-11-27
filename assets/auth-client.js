'use strict';
window.atlasAuthReady=fetch('/api/auth/session',{cache:'no-store',credentials:'same-origin'}).then(async r=>{if(!r.ok)throw Error('Unable to check your session.');return r.json();}).then(s=>s.user||null).catch(()=>null);
window.atlasSignIn=(view='stocks')=>location.assign('/login?next='+encodeURIComponent(['stocks','analyze','news'].includes(view)?view:'stocks'));
async function setupAuthControls(){
  const user=await window.atlasAuthReady;
  document.querySelectorAll('[data-auth-link]').forEach(a=>{a.textContent=user?'Open Atlas':'Log in';a.href=user?'#stocks':'/login';});
  document.querySelectorAll('[data-signup-link]')
    .forEach(a => a.hidden = Boolean(user));
  document.querySelectorAll('[data-sign-out]').forEach(b=>{b.hidden=!user;b.addEventListener('click',async()=>{b.disabled=true;try{const r=await fetch('/api/auth/logout',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});if(!r.ok)throw Error('Sign-out failed.');location.replace('/');}catch(e){b.disabled=false;alert(e.message);}});});
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',setupAuthControls,{once:true});else setupAuthControls();
window.addEventListener('pageshow',event=>{if(event.persisted)location.reload();});
