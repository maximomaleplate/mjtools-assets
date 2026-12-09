(function() {
  if (window.__mjPopupLoaded) return;
  window.__mjPopupLoaded = true;
  if (location.pathname.indexOf('/checkout/v3/success') !== -1) return;

  var WEBHOOK_URL = 'https://maxisv.tail91b4e7.ts.net/webhook/mjtools-popup-lead';
  var WA_NUMBER = '5491171540502';
  var STORAGE_KEY = 'mj_exit_popup_done_v2';

  // 1. Boton sutil de duda por WhatsApp en PDP
  function injectPdpWhatsappHelper() {
    if (location.pathname.indexOf('/productos/') === -1) return;
    if (document.getElementById('mj-pdp-wa-help')) return;
    var btnBuy = document.querySelector('input.js-addtocart, button.js-addtocart, [data-store="product-buy-button"]');
    if (!btnBuy || !btnBuy.parentElement) return;
    var prodTitle = (document.querySelector('h1') && document.querySelector('h1').innerText) ? document.querySelector('h1').innerText.trim() : document.title;
    var waUrl = 'https://wa.me/' + WA_NUMBER + '?text=' + encodeURIComponent('Hola MJ TOOLS! Tengo una consulta sobre: ' + prodTitle + ' (' + location.href + ')');
    var wrap = document.createElement('div');
    wrap.id = 'mj-pdp-wa-help';
    wrap.style.cssText = 'margin-top:10px;text-align:center;';
    wrap.innerHTML = '<a href="' + waUrl + '" target="_blank" rel="noopener" style="display:inline-flex;align-items:center;justify-content:center;gap:6px;width:100%;padding:10px 14px;border-radius:8px;background:#141414;color:#FFEE00;border:1px solid #2e2e2e;font-size:13px;font-weight:700;text-decoration:none;">💬 ¿Dudas con envío o cuotas? Consultá por WhatsApp</a>';
    btnBuy.parentElement.insertAdjacentElement('afterend', wrap);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', injectPdpWhatsappHelper);
  } else {
    injectPdpWhatsappHelper();
  }

  // 2. Exit-intent popup 5% OFF (solo al intentar cerrar/salir, sin pisar el popup de bienvenida 10% OFF)
  if (sessionStorage.getItem(STORAGE_KEY)) return;

  var shown = false;
  var startTs = Date.now();

  function hasOtherModalOpen() {
    var modals = document.querySelectorAll('.modal.show, .modal-show, .modal-visible, [id*="promotional"].show, [id*="newsletter"].show');
    for (var i = 0; i < modals.length; i++) {
      if (modals[i].offsetParent !== null) return true;
    }
    return false;
  }

  function getSku() {
    var el = document.querySelector('[data-product-sku], .js-product-sku, input[name="sku"]');
    if (el) return (el.getAttribute('data-product-sku') || el.value || el.innerText || '').trim();
    return '';
  }

  function showPopup() {
    if (shown || sessionStorage.getItem(STORAGE_KEY) || hasOtherModalOpen()) return;
    shown = true;
    sessionStorage.setItem(STORAGE_KEY, '1');

    var overlay = document.createElement('div');
    overlay.id = 'mj-exit-overlay';
    overlay.style.cssText = 'position:fixed;inset:0;background:rgba(0,0,0,0.72);z-index:999999;display:flex;align-items:center;justify-content:center;padding:16px;font-family:Arial,Helvetica,sans-serif;';

    overlay.innerHTML = ''
      + '<div style="position:relative;width:100%;max-width:420px;background:#141414;color:#fff;border:2px solid #FFEE00;border-radius:14px;padding:24px 20px;box-shadow:0 20px 50px rgba(0,0,0,0.5);">'
      + '  <button id="mj-exit-close" aria-label="Cerrar" style="position:absolute;top:10px;right:12px;background:transparent;border:none;color:#aaa;font-size:22px;cursor:pointer;line-height:1;">&times;</button>'
      + '  <div style="display:inline-block;background:#FFEE00;color:#141414;font-size:11px;font-weight:900;padding:4px 10px;border-radius:4px;letter-spacing:0.6px;text-transform:uppercase;margin-bottom:10px;">Cupón exclusivo · Desaparece si cerrás</div>'
      + '  <h2 style="margin:0 0 8px;font-size:22px;line-height:1.2;font-weight:900;color:#fff;">¡Esperá! Llevate un <span style="color:#FFEE00;">5% OFF</span> ahora</h2>'
      + '  <p style="margin:0 0 16px;font-size:13px;line-height:1.45;color:#d4d4d4;">Este beneficio desaparece si cerrás la página. Dejanos tu <strong>WhatsApp o Email</strong> (o ambos) y recibí tu código al instante para usar en el checkout.</p>'
      + '  <form id="mj-exit-form" style="display:flex;flex-direction:column;gap:10px;">'
      + '    <input id="mj-exit-phone" type="tel" placeholder="WhatsApp (ej: 11 2345-6789)" style="width:100%;box-sizing:border-box;padding:11px 12px;border-radius:8px;border:1px solid #3a3a3a;background:#1f1f1f;color:#fff;font-size:14px;">'
      + '    <input id="mj-exit-email" type="email" placeholder="Email (ej: tunombre@gmail.com)" style="width:100%;box-sizing:border-box;padding:11px 12px;border-radius:8px;border:1px solid #3a3a3a;background:#1f1f1f;color:#fff;font-size:14px;">'
      + '    <div id="mj-exit-err" style="display:none;color:#ff6b6b;font-size:12px;font-weight:700;"></div>'
      + '    <button id="mj-exit-submit" type="submit" style="width:100%;padding:13px;border-radius:8px;border:none;background:#FFEE00;color:#141414;font-size:15px;font-weight:900;cursor:pointer;">Quiero mi 5% OFF ahora →</button>'
      + '  </form>'
      + '  <div id="mj-exit-success" style="display:none;text-align:center;padding-top:6px;">'
      + '    <div style="font-size:13px;color:#d4d4d4;margin-bottom:8px;">¡Listo! Copiá tu cupón y usalo en el checkout (también te lo enviamos):</div>'
      + '    <div id="mj-exit-code" style="background:#FFEE00;color:#141414;font-size:22px;font-weight:900;letter-spacing:2px;padding:10px;border-radius:8px;margin-bottom:12px;"></div>'
      + '    <button id="mj-exit-copy" type="button" style="width:100%;padding:11px;border-radius:8px;border:none;background:#fff;color:#141414;font-size:14px;font-weight:800;cursor:pointer;">Copiar cupón y seguir comprando</button>'
      + '  </div>'
      + '</div>';

    document.body.appendChild(overlay);

    document.getElementById('mj-exit-close').onclick = function() { overlay.remove(); };
    overlay.addEventListener('click', function(ev) { if (ev.target === overlay) overlay.remove(); });

    document.getElementById('mj-exit-form').onsubmit = function(ev) {
      ev.preventDefault();
      var phone = document.getElementById('mj-exit-phone').value.trim();
      var email = document.getElementById('mj-exit-email').value.trim();
      var errEl = document.getElementById('mj-exit-err');
      var btn = document.getElementById('mj-exit-submit');
      errEl.style.display = 'none';

      var digits = phone.replace(/\D/g, '');
      var validEmail = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
      if (digits.length < 8 && !validEmail) {
        errEl.textContent = 'Ingresá al menos un WhatsApp o Email válido.';
        errEl.style.display = 'block';
        return;
      }

      btn.disabled = true;
      btn.textContent = 'Generando tu cupón...';

      fetch(WEBHOOK_URL, {
        method: 'POST',
        body: JSON.stringify({ email: email, phone: phone, sku: getSku(), page_url: location.href })
      })
      .then(function(r) { return r.json(); })
      .then(function(res) {
        var code = (res && res.coupon) ? res.coupon : 'MJTOOLS5';
        document.getElementById('mj-exit-form').style.display = 'none';
        document.getElementById('mj-exit-code').textContent = code;
        document.getElementById('mj-exit-success').style.display = 'block';
        document.getElementById('mj-exit-copy').onclick = function() {
          if (navigator.clipboard) navigator.clipboard.writeText(code);
          overlay.remove();
        };
      })
      .catch(function() {
        document.getElementById('mj-exit-form').style.display = 'none';
        document.getElementById('mj-exit-code').textContent = 'MJTOOLS5';
        document.getElementById('mj-exit-success').style.display = 'block';
        document.getElementById('mj-exit-copy').onclick = function() { overlay.remove(); };
      });
    };
  }

  // Solo Desktop exit intent real (cursor sale hacia arriba de la ventana tras >= 8s)
  document.addEventListener('mouseout', function(e) {
    if (!e.relatedTarget && !e.toElement && e.clientY <= 5 && (Date.now() - startTs) > 8000) {
      showPopup();
    }
  });

  // Mobile exit intent: scroll rapido hacia arriba despues de haber bajado >= 350px y pasado >= 12s
  var maxScrollY = 0;
  var lastScrollY = window.scrollY || 0;
  var lastScrollTs = Date.now();
  window.addEventListener('scroll', function() {
    var y = window.scrollY || 0;
    if (y > maxScrollY) maxScrollY = y;
    var now = Date.now();
    var dy = lastScrollY - y;
    var dt = now - lastScrollTs;
    if (maxScrollY > 350 && (now - startTs) > 12000 && dy > 160 && dt < 350) {
      showPopup();
    }
    lastScrollY = y;
    lastScrollTs = now;
  }, { passive: true });
})();
