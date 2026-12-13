// The "Contact me" pop-up (on every page, from the footer and the About page).
// Messages are sent through Web3Forms (https://web3forms.com), which emails them
// on, so the email address itself never appears on the site. The form's access
// key is in index.html (it isn't a secret: it can only send messages to you).
(() => {
  const dialog = document.querySelector('.contact');
  if (!dialog) return;
  const form = dialog.querySelector('form');
  const status = dialog.querySelector('.contact__status');
  const send = dialog.querySelector('.contact__send');

  function open(e) {
    if (e) e.preventDefault();
    if (dialog.open) return;
    if (form.hidden) { form.hidden = false; form.reset(); }   // after a message was sent
    status.textContent = '';
    status.className = 'contact__status';
    dialog.showModal();
    form.querySelector('input[name="name"]').focus();
  }

  document.addEventListener('click', e => {
    if (e.target.closest('a[href="#contact"]')) open(e);
  });
  if (location.hash === '#contact') open();

  dialog.querySelector('.contact__close').addEventListener('click', () => dialog.close());
  dialog.addEventListener('click', e => { if (e.target === dialog) dialog.close(); });   // click outside to close
  dialog.addEventListener('close', () => {
    if (location.hash === '#contact') history.replaceState(null, '', location.pathname + location.search);
  });

  form.addEventListener('submit', async e => {
    e.preventDefault();
    const say = (text, kind) => { status.textContent = text; status.className = `contact__status is-${kind}`; };
    if (!form.access_key.value) { say('Sorry, messages can’t be sent just yet.', 'error'); return; }
    send.disabled = true;
    say('Sending…', 'busy');
    try {
      const res = await fetch('https://api.web3forms.com/submit', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify(Object.fromEntries(new FormData(form))),
      });
      const out = await res.json().catch(() => ({}));
      if (!res.ok || !out.success) throw new Error(out.message || res.status);
      form.hidden = true;
      say('Thanks! Your message is on its way.', 'done');
    } catch (err) {
      say('Sorry, that didn’t send. Please try again in a little while.', 'error');
    } finally {
      send.disabled = false;
    }
  });
})();
