/* Login and first-run setup. Kept separate so the CSP can forbid inline JS. */
(() => {
  'use strict';
  const form = document.getElementById('auth-form');
  const password = document.getElementById('password');
  const confirm = document.getElementById('confirm');
  const errorBox = document.getElementById('auth-error');
  const submit = document.getElementById('auth-submit');
  const mode = document.body.dataset.mode || 'login';
  const t = (key) => (window.ofdlI18n ? window.ofdlI18n.t(key) : key);
  /* The port the package listens on directly, matching DEFAULT_PORT in
   * ofdl/dsm/__init__.py. Used only to point at the non-DSM way in. */
  const DEFAULT_PORT = 8765;

  function setError(text) {
    errorBox.textContent = text || '';
  }

  /* Behind DSM's web server the first password needs a one-time ticket from
   * session.cgi, and only the desktop window's frame can request one. There the
   * form looks usable and every save is refused, so explain the way out before
   * the password is typed rather than after it was rejected. */
  function showDsmWindowNotice(force) {
    const notice = document.getElementById('auth-dsm-notice');
    if (!notice || mode !== 'setup' || !window.ofdlDsm.route) return;
    if (!force && window.ofdlDsm.embedded) return;
    const direct = `http://${location.hostname || 'localhost'}:${DEFAULT_PORT}/`;
    const link = document.getElementById('auth-dsm-direct');
    if (link) { link.href = direct; link.textContent = direct; }
    notice.hidden = false;
  }

  async function request(url, payload) {
    const response = await fetch(window.ofdlDsm.url(url), {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    let data = {};
    try { data = await response.json(); } catch (_) { /* empty body */ }
    if (!response.ok) {
      const error = new Error(data.error || `HTTP ${response.status}`);
      error.status = response.status;
      error.data = data;
      throw error;
    }
    return data;
  }

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    setError('');
    const value = password.value;
    if (value.length < 10) {
      setError(t('Das Passwort muss mindestens 10 Zeichen lang sein.'));
      password.focus();
      return;
    }
    if (mode === 'setup' && value !== confirm.value) {
      setError(t('Die Passwörter stimmen nicht überein.'));
      confirm.focus();
      return;
    }
    submit.disabled = true;
    submit.textContent = mode === 'setup' ? t('Wird gespeichert …') : t('Wird angemeldet …');
    try {
      if (mode === 'setup') {
        await request('/api/setup', {
          password: value, confirm: confirm.value, ticket: await window.ofdlDsm.ticket(),
        });
      } else {
        await request('/api/login', { password: value });
      }
      window.location.replace('./');
    } catch (error) {
      if (error.status === 401 && error.data && error.data.setup_required) {
        window.location.replace('./setup');
        return;
      }
      if (error.status === 409 && mode === 'setup') {
        window.location.replace('./login');
        return;
      }
      // A refused ticket means the frame cannot supply one; say so again here
      // in case the page was opened outside the window after all.
      if (error.status === 403 && mode === 'setup') showDsmWindowNotice(true);
      setError(t(error.message) || t('Anmeldung fehlgeschlagen.'));
      password.select();
    } finally {
      submit.disabled = false;
      submit.textContent = mode === 'setup' ? t('Passwort speichern') : t('Anmelden');
    }
  });

  /* In the DSM window an administrator is already signed in to DSM. If that
   * does not work, the password form simply stays usable. */
  async function signInWithDsm() {
    const key = 'ofdl_dsm_login';
    try {
      // At most one attempt per 10 s, so a rejected session cannot loop.
      const wait = Number(sessionStorage.getItem(key) || 0) + 10000 - Date.now();
      if (wait > 0) await new Promise((resolve) => { setTimeout(resolve, Math.min(wait, 10000)); });
      sessionStorage.setItem(key, String(Date.now()));
    } catch (_) { return; }
    const ticket = await window.ofdlDsm.ticket();
    if (!ticket) return;
    try {
      await request('/api/dsm-login', { ticket });
      window.location.replace('./');
    } catch (_) { /* Keep the password form. */ }
  }

  password.focus();
  showDsmWindowNotice();
  if (window.ofdlDsm.embedded && mode === 'login') signInWithDsm();
})();
