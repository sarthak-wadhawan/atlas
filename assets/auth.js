'use strict';
(() => {
  const $=id=>document.getElementById(id), params=new URLSearchParams(location.search);
  const mode=['signup','forgot','reset'].includes(params.get('mode'))?params.get('mode'):'login';
  const next=['stocks','analyze','news'].includes(params.get('next'))?params.get('next'):'stocks';
  const link=m=>'/login?'+new URLSearchParams({mode:m,next});
  const title={login:'Sign in to Atlas',signup:'Create your Atlas account',forgot:'Reset your password',reset:'Choose a new password'};
  const description={login:'Access your research, watchlists and tools.',signup:'Start your research with Atlas.',forgot:'We’ll email you a link to reset your password.',reset:'Enter a new password for your account.'};
  const label={login:'Sign in',signup:'Create account',forgot:'Send reset link',reset:'Update password'};
  $('auth-title').textContent=title[mode];document.title=title[mode]+' · Atlas';$('auth-description').textContent=description[mode];$('submit').textContent=label[mode];
  $('forgot-link').hidden=mode!=='login';$('forgot-link').href=link('forgot');$('oauth-options').hidden=mode==='forgot'||mode==='reset';
  $('demo').hidden=!['login','signup'].includes(mode);
  $('email-field').hidden=mode==='reset';$('email').required=mode!=='reset';$('email').disabled=mode==='reset';
  $('password-field').hidden=mode==='forgot';$('password').required=mode!=='forgot';$('password').disabled=mode==='forgot';
  $('password').autocomplete=mode==='signup'||mode==='reset'?'new-password':'current-password';if(mode==='signup'||mode==='reset')$('password').minLength=8;
  if(mode==='login')$('auth-footer').querySelector('a').href=link('signup');
  else { $('auth-footer').textContent=mode==='signup'?'Already have an account? ':'';const a=document.createElement('a');a.href=link('login');a.textContent=mode==='signup'?'Sign in':'Back to sign in';$('auth-footer').append(a); }
  function message(text){$('auth-message').hidden=!text;$('auth-message').textContent=text;}
  if(params.get('error'))message('Sign-in could not be completed. Please try again in this browser.');
  if(params.get('updated'))message('Password updated. Sign in with your new password.');
  let busy=false;
  async function submit(action,body){if(busy)return;busy=true;$('submit').disabled=$('google').disabled=$('demo').disabled=true;message('');
    try{const response=await fetch('/api/auth/'+action,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),credentials:'same-origin'});const data=await response.json();if(!response.ok)throw Error(data.error||'Authentication failed.');if(data.redirect){location.assign(data.redirect);return;}message(data.message||'Check your email.');}
    catch(e){message(e.message||'Unable to connect. Try again.');}finally{busy=false;$('submit').disabled=$('google').disabled=$('demo').disabled=false;}}
  $('auth-form').addEventListener('submit',e=>{e.preventDefault();submit(mode==='forgot'?'recover':mode,{email:$('email').value.trim(),password:$('password').value,next});});
  $('google').addEventListener('click',()=>submit('google',{next}));
  $('demo').addEventListener('click',()=>submit('demo',{next}));
  if(mode==='reset')fetch('/api/auth/session',{cache:'no-store'}).then(r=>r.json()).then(s=>{if(!s.recovery){$('submit').disabled=true;message('Request a new reset link to continue.');}}).catch(()=>message('Unable to verify reset link.'));
})();
