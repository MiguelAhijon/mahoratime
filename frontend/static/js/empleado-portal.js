(() => {
  "use strict";
  const form = document.getElementById("empleadoFichajeForm");
  if (!form) return;
  const canvas = document.getElementById("epCanvasFirma");
  const ctx = canvas.getContext("2d");
  const feedback = document.getElementById("epFeedback");
  const modalidad = document.getElementById("epModalidad");
  const empleadoId = document.getElementById("epEmpleadoId").value;
  const slug = document.getElementById("epSlug").value;
  const csrf = form.querySelector('[name="csrf_token"]').value;
  let drawing = false, signed = false, busy = false;

  function point(ev) {
    const r = canvas.getBoundingClientRect();
    const t = ev.touches ? ev.touches[0] : ev;
    return {x:(t.clientX-r.left)*(canvas.width/r.width), y:(t.clientY-r.top)*(canvas.height/r.height)};
  }
  function start(ev){ ev.preventDefault(); drawing=true; signed=true; const p=point(ev); ctx.beginPath(); ctx.moveTo(p.x,p.y); }
  function move(ev){ if(!drawing)return; ev.preventDefault(); const p=point(ev); ctx.lineTo(p.x,p.y); ctx.lineWidth=3; ctx.lineCap="round"; ctx.stroke(); }
  function end(){ drawing=false; }
  canvas.addEventListener("mousedown",start); canvas.addEventListener("mousemove",move); canvas.addEventListener("mouseup",end); canvas.addEventListener("mouseleave",end);
  canvas.addEventListener("touchstart",start,{passive:false}); canvas.addEventListener("touchmove",move,{passive:false}); canvas.addEventListener("touchend",end);
  document.getElementById("epBorrarFirma").addEventListener("click",()=>{ctx.clearRect(0,0,canvas.width,canvas.height);signed=false;});

  function fichar(tipo, button) {
    if (busy) return;
    if (!signed) {
      feedback.textContent = "Firma antes de fichar.";
      canvas.scrollIntoView({behavior:"smooth", block:"center"});
      return;
    }
    busy = true;
    button.disabled = true;
    document.getElementById("epTipo").value = tipo;
    document.getElementById("epFirmaDatos").value = canvas.toDataURL("image/png");
    feedback.textContent = "Registrando fichaje…";
    form.requestSubmit();
  }
  document.querySelectorAll(".ep-btn[data-tipo]").forEach(btn =>
    btn.addEventListener("click", () => fichar(btn.dataset.tipo, btn)));
})();
