(()=>{"use strict";
const identify=document.getElementById("identifyForm");if(!identify)return;
const email=document.getElementById("accountEmail"),csrf=document.getElementById("csrf"),error=document.getElementById("accountError"),admin=document.getElementById("adminForm"),employee=document.getElementById("employeeForm"),intro=document.getElementById("accountIntro"),passkey=document.getElementById("passkeyLogin"),selection=document.getElementById("companySelection"),list=document.getElementById("companyList");
let currentEmail="",chosen=null;
const showError=m=>{error.textContent=m;error.hidden=false};
const clearError=()=>{error.hidden=true;error.textContent=""};
const roles=[...document.querySelectorAll("[data-mode]")];
function selectMode(mode){clearError();chosen=null;identify.hidden=mode!=="empleado";admin.hidden=mode!=="admin";employee.hidden=true;selection.hidden=true;intro.textContent=mode==="admin"?"Accede al panel de gestión de tu empresa.":"Introduce tu correo personal para acceder con passkey.";roles.forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.mode===mode)));}
roles.forEach(b=>b.addEventListener("click",()=>selectMode(b.dataset.mode)));
document.querySelectorAll("[data-back]").forEach(b=>b.addEventListener("click",()=>{selectMode("empleado");passkey.disabled=false;email.focus()}));
async function post(url,body){const r=await fetch(url,{method:"POST",headers:{"Content-Type":"application/json","X-CSRFToken":csrf.value},credentials:"same-origin",body:JSON.stringify(body)});let d={};try{d=await r.json()}catch{}if(!r.ok||!d.ok)throw new Error(d.error||"No se pudo completar el acceso.");return d}
const b64ToBuf=v=>{const s=v.replace(/-/g,"+").replace(/_/g,"/"),pad=s+"===".slice((s.length+3)%4),bin=atob(pad),out=new Uint8Array(bin.length);for(let i=0;i<bin.length;i++)out[i]=bin.charCodeAt(i);return out.buffer};
const bufToB64=b=>{const bytes=new Uint8Array(b);let s="";bytes.forEach(x=>s+=String.fromCharCode(x));return btoa(s).replace(/\+/g,"-").replace(/\//g,"_").replace(/=+$/g,"")};
function normalize(pk){pk.challenge=b64ToBuf(pk.challenge);if(pk.allowCredentials)pk.allowCredentials=pk.allowCredentials.map(c=>({...c,id:b64ToBuf(c.id)}));return pk}
function cred(c){return{id:c.id,rawId:bufToB64(c.rawId),type:c.type,response:{authenticatorData:bufToB64(c.response.authenticatorData),clientDataJSON:bufToB64(c.response.clientDataJSON),signature:bufToB64(c.response.signature),userHandle:c.response.userHandle?bufToB64(c.response.userHandle):null}}}
function choose(company){chosen=company;selection.hidden=true;employee.hidden=false;document.getElementById("employeeName").textContent=company.nombre;document.getElementById("employeeCompany").textContent=company.empresa;intro.textContent="Verifica tu identidad para entrar en "+company.empresa+".";passkey.disabled=!company.passkeys;if(!company.passkeys)showError("No tienes una passkey activa para esta empresa. Pide a administración que configure tu acceso.")}
identify.addEventListener("submit",async e=>{e.preventDefault();clearError();currentEmail=email.value.trim().toLowerCase();const btn=identify.querySelector("button");btn.disabled=true;try{const d=await post("/cuenta/identificar",{identificador:currentEmail});if(!Array.isArray(d.empresas)||!d.empresas.length)throw new Error("No encontramos empresas disponibles.");identify.hidden=true;selection.hidden=false;document.getElementById("selectedEmail").textContent=currentEmail;list.replaceChildren();d.empresas.forEach(company=>{const b=document.createElement("button");b.type="button";b.className="account-company-option";const name=document.createElement("span");name.textContent=company.empresa;const arrow=document.createElement("span");arrow.textContent="→";b.append(name,arrow);b.addEventListener("click",()=>{clearError();choose(company)});list.appendChild(b)});intro.textContent="Selecciona la empresa a la que quieres acceder."}catch(err){showError(err.message)}finally{btn.disabled=false}});
passkey.addEventListener("click",async()=>{clearError();if(!chosen)return showError("Selecciona una empresa.");if(!window.PublicKeyCredential||!navigator.credentials)return showError("Este navegador no permite usar passkeys.");passkey.disabled=true;passkey.textContent="Verificando identidad…";try{const o=await post("/cuenta/empleado/opciones",{email:currentEmail,empresa_id:chosen.empresa_id});const c=await navigator.credentials.get({publicKey:normalize(o.publicKey)});if(!c)throw new Error("No se seleccionó ninguna passkey.");const d=await post("/cuenta/empleado/verificar",{token:o.token,credential:cred(c)});window.location.assign(d.redirect)}catch(err){showError(err.name==="NotAllowedError"?"No se completó la verificación. Puedes cancelarla, usar una passkey de otro dispositivo o probar desde Safari/Chrome.":err.message)}finally{passkey.disabled=!chosen.passkeys;passkey.innerHTML='Entrar con passkey <span>→</span>'}});
const qrLogin=document.getElementById("qrLogin"),qrPanel=document.getElementById("qrPanel"),qrImage=document.getElementById("qrImage"),qrCode=document.getElementById("qrCode"),qrStatus=document.getElementById("qrStatus"),qrCancel=document.getElementById("qrCancel");
let qrActivo=false;
function detenerQR(){qrActivo=false;qrPanel.hidden=true;qrLogin.disabled=false;}
qrCancel.addEventListener("click",detenerQR);
roles.forEach(b=>b.addEventListener("click",detenerQR));
document.querySelectorAll("[data-back]").forEach(b=>b.addEventListener("click",detenerQR));
qrLogin.addEventListener("click",async()=>{
 clearError();if(!chosen)return showError("Selecciona una empresa.");
 detenerQR();qrActivo=true;qrLogin.disabled=true;qrPanel.hidden=false;qrStatus.textContent="Preparando código QR…";
 try{
  const d=await post("/cuenta/qr/crear",{email:currentEmail,empresa_id:chosen.empresa_id});
  if(!qrActivo)return;
  qrImage.src=d.qr;qrCode.textContent=d.codigo;qrStatus.textContent="Esperando confirmación en el móvil (3 minutos)…";
  for(let n=0;n<60&&qrActivo;n++){
   await new Promise(resolve=>setTimeout(resolve,3000));if(!qrActivo)return;
   const r=await post("/cuenta/qr/estado",{});
   if(r.estado==="completado"){qrActivo=false;window.location.assign(r.redirect);return;}
   if(r.estado==="caducado"||r.estado==="cancelado"||r.estado==="consumido")throw new Error("El QR ha caducado. Genera uno nuevo.");
   if(r.estado==="aprobado")qrStatus.textContent="Identidad verificada. Iniciando sesión…";
  }
  if(qrActivo)throw new Error("Tiempo agotado. Genera un nuevo QR.");
 }catch(e){if(qrActivo)showError(e.message);}
 finally{detenerQR();}
});
selectMode(document.body.dataset.initialMode==="admin"?"admin":"empleado");
})();
