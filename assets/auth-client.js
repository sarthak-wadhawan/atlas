'use strict';
window.atlasAuthReady=fetch('/api/auth/session',{cache:'no-store',credentials:'same-origin'}).then(async r=>{if(!r.ok)throw Error('Unable to check your session.');return r.json();}).then(s=>s.user||null).catch(()=>null);
const protectedViews=['stocks','analyze','news'];
window.atlasSignIn=(view='stocks')=>{
  const target='/login?next='+encodeURIComponent(protectedViews.includes(view)?view:'stocks');
  // A hash route has already created a history entry. Replace that entry,
  // rather than pushing login after it and making Back trigger login again.
  if(protectedViews.includes(location.hash.slice(1)))location.replace(target);
  else location.assign(target);
};
async function setupAuthControls(){
  const user=await window.atlasAuthReady;
  document.querySelectorAll('[data-auth-link]').forEach(a=>{a.textContent=user?'Open Atlas':'Log in';a.href=user?'#stocks':'/login';});
  document.querySelectorAll('[data-signup-link]').forEach(a=>a.hidden=Boolean(user));
  document.querySelectorAll('[data-sign-out]').forEach(b=>{b.hidden=!user;if(user?.demo)b.textContent='Exit demo';b.addEventListener('click',async()=>{b.disabled=true;try{const r=await fetch('/api/auth/logout',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});if(!r.ok)throw Error('Sign-out failed.');location.replace('/');}catch(e){b.disabled=false;alert(e.message);}});});
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',setupAuthControls,{once:true});else setupAuthControls();
window.addEventListener('pageshow',event=>{if(event.persisted)location.reload();});
