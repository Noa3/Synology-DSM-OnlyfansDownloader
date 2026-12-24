/* Integration with the DSM desktop window. Outside DSM everything here is inert.
 * The window and this page share one origin, so DSM's own helpers are readable. */
(() => {
  'use strict';
  const onRoute = location.pathname.startsWith('/webman/3rdparty/');
  const embedded = window.parent !== window && onRoute;
  if (embedded) document.documentElement.dataset.dsm = '1';

  function desktopValue(key) {
    if (!embedded) return '';
    try { return String(window.parent._S(key) || ''); } catch (_) { return ''; }
  }

  /* One-time ticket for a signed-in DSM administrator; '' if unavailable.
   * lastTicketError keeps the reason so a refused setup can say which step
   * failed (no-token / network / the code session.cgi returned). */
  let lastTicketError = '';
  async function ticket() {
    lastTicketError = '';
    const token = desktopValue('SynoToken');
    if (!token) { lastTicketError = 'no-token'; return ''; }
    try {
      const response = await fetch('../session.cgi', {
        method: 'POST', credentials: 'same-origin', cache: 'no-store',
        headers: { 'X-SYNO-TOKEN': token },
      });
      const data = await response.json().catch(() => ({}));
      if (data && data.ticket) return data.ticket;
      lastTicketError = (data && data.error) || `http-${response.status}`;
      return '';
    } catch (_) { lastTicketError = 'network'; return ''; }
  }

  window.ofdlDsm = {
    embedded,
    /* Served by DSM's own web server. The one-time ticket below only exists
     * while the page sits inside the desktop window's frame, so a page on this
     * route that is not embedded cannot finish first-run setup. */
    route: onRoute,
    ticket,
    ticketError: () => lastTicketError,
    language: () => desktopValue('lang'),
    /* All pages are one level deep, so this works at "/" and behind DSM's path. */
    url: (path) => `./${String(path).replace(/^\/+/, '')}`,
  };
})();
