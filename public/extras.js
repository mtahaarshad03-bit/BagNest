// Seller code: "Forgot code?" aur "Change code" buttons
(() => {
  const box = document.createElement('dialog');
  box.style.maxWidth = '420px';
  box.style.width = '92%';
  document.body.appendChild(box);

  async function post(path, data) {
    const res = await fetch(API + path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(data)});
    const out = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(out.error || 'Server error ' + res.status);
    return out;
  }

  function show(title, fields, button, action) {
    box.innerHTML = `<form style="display:block;padding:26px;margin:0"><h3>${title}</h3>
      ${fields.map(([name, hint, type]) => `<input class="full" style="margin:8px 0" name="${name}" placeholder="${hint}" type="${type}" required autocomplete="off">`).join('')}
      <p class="meta" role="status"></p>
      <div style="display:flex;gap:12px;margin-top:14px;width:100%">
        <button class="btn ghost" type="button" data-close style="flex:1;margin:0;white-space:nowrap">Cancel</button>
        <button class="btn" type="submit" style="flex:1;margin:0;white-space:nowrap">${button}</button>
      </div></form>`;
    box.querySelector('[data-close]').onclick = () => box.close();
    box.querySelector('form').onsubmit = async e => {
      e.preventDefault();
      const msg = box.querySelector('[role=status]'), btn = e.target.querySelector('[type=submit]');
      btn.disabled = true; msg.textContent = 'Please wait...';
      try { await action(Object.fromEntries(new FormData(e.target)), msg); }
      catch (err) { msg.textContent = err.message; }
      btn.disabled = false;
    };
    if (!box.open) box.showModal();
  }

  function done(msg) {
    msg.textContent = '✓ Your seller code has been updated. Please unlock with your new code.';
    document.getElementById('lock').click();
    setTimeout(() => box.close(), 2000);
  }

  function link(text, after, onClick) {
    const b = document.createElement('button');
    b.type = 'button'; b.className = 'btn ghost'; b.textContent = text; b.style.marginTop = '10px';
    b.onclick = onClick;
    after.insertAdjacentElement('afterend', b);
  }

  link('Forgot code?', document.getElementById('gateForm'), () =>
    show('Reset seller code', [], 'Email me a code', async () => {
      await post('/code/forgot', {});
      show('Check your email', [['otp', '6-digit verification code', 'text'], ['new', 'New seller code (8+ characters)', 'password']],
        'Save new code', async (data, msg) => { await post('/code/reset', data); done(msg); });
    }));

  link('🔑 Change code', document.getElementById('lock'), () =>
    show('Change seller code', [['code', 'Current code', 'password'], ['new', 'New code (8+ characters)', 'password']],
      'Save', async (data, msg) => { await post('/code/change', data); done(msg); }));
})();

// WhatsApp button (neeche baayein, chatbot ke saamne)
(() => {
  const style = document.createElement('style');
  style.textContent = `
    .wa{position:fixed;left:22px;bottom:22px;z-index:40;display:flex;align-items:center;gap:10px;padding:8px 20px 8px 8px;
        border-radius:40px;background:linear-gradient(135deg,#25d366,#128c7e);color:#fff;text-decoration:none;
        font:600 14px Inter,sans-serif;box-shadow:0 10px 26px #0006;transition:transform .2s}
    .wa:hover{transform:translateY(-3px)}
    .wa i{display:grid;place-items:center;width:40px;height:40px;border-radius:50%;background:#fff;animation:waPulse 2s infinite}
    .wa small{display:block;font-weight:400;font-size:11px;opacity:.85}
    @keyframes waPulse{0%{box-shadow:0 0 0 0 #fff9}70%,100%{box-shadow:0 0 0 10px #fff0}}
    @media(max-width:600px){.wa{left:14px;bottom:14px;padding:6px}.wa span{display:none}}
    @media(prefers-reduced-motion:reduce){.wa i{animation:none}}
    @media print{.wa{display:none}}`;
  const a = document.createElement('a');
  a.className = 'wa';
  a.href = 'https://wa.me/15556013725?text=Hello';
  a.target = '_blank';
  a.rel = 'noopener';
  a.setAttribute('aria-label', 'Chat with us on WhatsApp');
  a.innerHTML = `<i><svg width="22" height="22" viewBox="0 0 24 24" fill="#128c7e" aria-hidden="true">
    <path d="M6.6 10.8a15 15 0 0 0 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.1.4 2.3.6 3.6.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1A17 17 0 0 1 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.3.2 2.5.6 3.6.1.3 0 .7-.2 1z"/></svg></i>
    <span>Chat on WhatsApp<small>Order &amp; support</small></span>`;
  document.head.appendChild(style);
  document.body.appendChild(a);
})();

// Seller Studio: sirf authorized log
document.getElementById('gateForm').insertAdjacentHTML('beforebegin',
  `<p style="display:inline-block;margin:6px 0 14px;padding:8px 16px;border:1px solid #d4a857;border-radius:30px;
    background:#d4a8571a;color:#e3b85c;font-size:12px;font-weight:600;letter-spacing:1px">
    🔒 AUTHORIZED PERSONNEL ONLY</p>`);

// Seller code dikhane / chhupane wala button (👁)
(() => {
  function addEye(input) {
    if (input.dataset.eye) return;
    input.dataset.eye = '1';
    const wrap = document.createElement('div');
    wrap.className = 'full';
    wrap.style.cssText = 'position:relative;width:100%;grid-column:1/-1';
    input.before(wrap);
    wrap.append(input);
    input.style.width = '100%';
    input.style.paddingRight = '76px';
    const b = document.createElement('button');
    b.type = 'button';
    b.style.cssText = 'position:absolute;right:8px;top:50%;transform:translateY(-50%);background:none;border:0;' +
      'color:#e3b85c;font:600 12px Inter,sans-serif;cursor:pointer;padding:6px';
    const paint = () => {
      const hidden = input.type === 'password';
      b.textContent = hidden ? '👁 Show' : '🙈 Hide';
      b.setAttribute('aria-label', hidden ? 'Show code' : 'Hide code');
    };
    b.onclick = () => { input.type = input.type === 'password' ? 'text' : 'password'; paint(); };
    paint();
    wrap.append(b);
  }
  const scan = () => document.querySelectorAll('#gateCode, dialog input[type=password]').forEach(addEye);
  scan();
  new MutationObserver(scan).observe(document.body, {childList: true, subtree: true});
  // lock karne par code phir se chhup jaye
  document.getElementById('lock').addEventListener('click', () => {
    const input = document.getElementById('gateCode');
    if (input.type === 'text') input.nextElementSibling.click();
  });
})();
