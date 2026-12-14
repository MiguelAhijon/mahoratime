(() => {
  "use strict";

  const shell = document.querySelector('[data-admin-shell]');
  if (!shell) return;

  const open = () => {
    shell.classList.add('sidebar-open');
    document.body.classList.add('admin-nav-locked');
  };

  const close = () => {
    shell.classList.remove('sidebar-open');
    document.body.classList.remove('admin-nav-locked');
  };

  document.querySelectorAll('[data-sidebar-open]').forEach((el) => el.addEventListener('click', open));
  document.querySelectorAll('[data-sidebar-close]').forEach((el) => el.addEventListener('click', close));
  document.querySelectorAll('.admin-menu-link').forEach((el) => {
    el.addEventListener('click', () => {
      if (window.innerWidth <= 980) close();
    });
  });

  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') close();
  });

  /*
   * Convierte las tablas administrativas normales en tarjetas legibles en móvil.
   * No modifica datos ni formularios: solo añade etiquetas derivadas de los TH.
   * Las tablas técnicas del explorador de datos conservan scroll horizontal.
   */
  const prepareResponsiveTables = () => {
    document.querySelectorAll('.admin-content table').forEach((table) => {
      if (table.classList.contains('datos-table') || table.dataset.mobileTable === 'scroll') return;
      if (table.classList.contains('mt-mobile-table')) return;

      const headerCells = Array.from(table.querySelectorAll('thead th'));
      if (!headerCells.length) {
        const firstRow = table.querySelector('tr');
        if (firstRow) headerCells.push(...Array.from(firstRow.querySelectorAll('th')));
      }
      if (!headerCells.length) return;

      const labels = headerCells.map((th) => (th.textContent || '').replace(/\s+/g, ' ').trim());
      table.classList.add('mt-mobile-table');

      const wrapper = table.closest('.admin-table-wrapper');
      if (wrapper) wrapper.classList.add('mt-mobile-cards');
      else if (table.parentElement) table.parentElement.classList.add('mt-mobile-table-wrap');

      table.querySelectorAll('tbody tr').forEach((row) => {
        Array.from(row.children).forEach((cell, index) => {
          if (cell.tagName !== 'TD') return;
          const colspan = Number(cell.getAttribute('colspan') || 1);
          if (colspan > 1) {
            cell.dataset.mtColspan = 'true';
            return;
          }
          cell.dataset.mtLabel = labels[index] || '';
        });
      });
    });
  };

  prepareResponsiveTables();
})();
