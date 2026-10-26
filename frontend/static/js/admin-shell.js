(() => {
  const shell = document.querySelector('[data-admin-shell]');
  if (!shell) return;
  const open = () => { shell.classList.add('sidebar-open'); document.body.classList.add('admin-nav-locked'); };
  const close = () => { shell.classList.remove('sidebar-open'); document.body.classList.remove('admin-nav-locked'); };
  document.querySelectorAll('[data-sidebar-open]').forEach(el => el.addEventListener('click', open));
  document.querySelectorAll('[data-sidebar-close]').forEach(el => el.addEventListener('click', close));
  document.querySelectorAll('.admin-menu-link').forEach(el => el.addEventListener('click', () => { if (window.innerWidth <= 980) close(); }));
  document.addEventListener('keydown', e => { if (e.key === 'Escape') close(); });
})();
