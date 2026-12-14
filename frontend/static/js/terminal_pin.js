const pinInput = document.getElementById('pin');
const form = document.getElementById('pin-form');
let enviado = false;
function comprobar() { if (!enviado && /^[0-9]{6}$/.test(pinInput.value)) form.requestSubmit(); }
form.addEventListener('submit', e => { if (enviado) { e.preventDefault(); return; } enviado = true; form.querySelectorAll('button').forEach(b => b.disabled = true); });
pinInput.addEventListener('input', comprobar);
document.querySelectorAll('[data-pin]').forEach(b => b.addEventListener('click', () => { const n = b.dataset.pin; pinInput.value = n === 'C' ? '' : n === '⌫' ? pinInput.value.slice(0,-1) : (pinInput.value+n).slice(0,6); comprobar(); }));
setTimeout(() => document.querySelectorAll('.pin_ok,.pin_error').forEach(e => e.remove()), 6000);
pinInput.focus();
