(function() {
  if (window.__mjPopupLoaded) return;
  window.__mjPopupLoaded = true;
  if (location.pathname.indexOf('/checkout/v3/success') !== -1) return;

  var WEBHOOK_URL = 'https://maxisv.tail91b4e7.ts.net/webhook/mjtools-popup-lead';
  var WA_NUMBER = '5491171540502';
  var WELCOME_KEY = 'mj_welcome_10_done_v1';
  var EXIT_KEY = 'mj_exit_5_done_v1';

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

  function hasOtherModalOpen() {
    if (document.getElementById('mj-lead-overlay')) return true;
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

  function openLeadModal(cfg) {
    if (hasOtherModalOpen()) return;

    var overlay = document.createElement('div');
    overlay.id = 'mj-lead-overlay';
    overlay.style.cssText = 'position:fixed;inset:0;background:rgba(0,0,0,0.72);z-index:999999;display:flex;align-items:center;justify-content:center;padding:16px;font-family:Arial,Helvetica,sans-serif;';

    overlay.innerHTML = ''
      + '<div style="position:relative;width:100%;max-width:420px;background:#141414;color:#fff;border:2px solid #FFEE00;border-radius:14px;padding:24px 20px;box-shadow:0 20px 50px rgba(0,0,0,0.5);">'
      + '  <button id="mj-lead-close" aria-label="Cerrar" style="position:absolute;top:10px;right:12px;background:transparent;border:none;color:#aaa;font-size:22px;cursor:pointer;line-height:1;">&times;</button>'
      + '  <div style="display:inline-block;background:#FFEE00;color:#141414;font-size:11px;font-weight:900;padding:4px 10px;border-radius:4px;letter-spacing:0.6px;text-transform:uppercase;margin-bottom:10px;">' + cfg.badge + '</div>'
      + '  <h2 style="margin:0 0 8px;font-size:22px;line-height:1.2;font-weight:900;color:#fff;">' + cfg.titleHtml + '</h2>'
      + '  <p style="margin:0 0 16px;font-size:13px;line-height:1.45;color:#d4d4d4;">' + cfg.descHtml + '</p>'
      + '  <form id="mj-lead-form" style="display:flex;flex-direction:column;gap:10px;">'
      + '    <input id="mj-lead-phone" type="tel" placeholder="WhatsApp (ej: 11 2345-6789)" style="width:100%;box-sizing:border-box;padding:11px 12px;border-radius:8px;border:1px solid #3a3a3a;background:#1f1f1f;color:#fff;font-size:14px;">'
      + '    <input id="mj-lead-email" type="email" placeholder="Email (ej: tunombre@gmail.com)" style="width:100%;box-sizing:border-box;padding:11px 12px;border-radius:8px;border:1px solid #3a3a3a;background:#1f1f1f;color:#fff;font-size:14px;">'
      + '    <div id="mj-lead-err" style="display:none;color:#ff6b6b;font-size:12px;font-weight:700;"></div>'
      + '    <button id="mj-lead-submit" type="submit" style="width:100%;padding:13px;border-radius:8px;border:none;background:#FFEE00;color:#141414;font-size:15px;font-weight:900;cursor:pointer;">' + cfg.btnText + '</button>'
      + '  </form>'
      + '  <div id="mj-lead-success" style="display:none;text-align:center;padding-top:6px;">'
      + '    <div style="font-size:13px;color:#d4d4d4;margin-bottom:8px;">¡Listo! Copiá tu cupón y usalo en tu compra o carrito (también te lo enviamos):</div>'
      + '    <div id="mj-lead-code" style="background:#FFEE00;color:#141414;font-size:22px;font-weight:900;letter-spacing:2px;padding:10px;border-radius:8px;margin-bottom:12px;"></div>'
      + '    <button id="mj-lead-copy" type="button" style="width:100%;padding:11px;border-radius:8px;border:none;background:#fff;color:#141414;font-size:14px;font-weight:800;cursor:pointer;">Copiar cupón y seguir comprando</button>'
      + '  </div>'
      + '</div>';

    document.body.appendChild(overlay);

    document.getElementById('mj-lead-close').onclick = function() { overlay.remove(); };
    overlay.addEventListener('click', function(ev) { if (ev.target === overlay) overlay.remove(); });

    document.getElementById('mj-lead-form').onsubmit = function(ev) {
      ev.preventDefault();
      var phone = document.getElementById('mj-lead-phone').value.trim();
      var email = document.getElementById('mj-lead-email').value.trim();
      var errEl = document.getElementById('mj-lead-err');
      var btn = document.getElementById('mj-lead-submit');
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
        body: JSON.stringify({ email: email, phone: phone, sku: getSku(), page_url: location.href, discount_pct: cfg.pct })
      })
      .then(function(r) { return r.json(); })
      .then(function(res) {
        var code = (res && res.coupon) ? res.coupon : (cfg.pct === 10 ? 'MJTOOLS10' : 'MJTOOLS5');
        document.getElementById('mj-lead-form').style.display = 'none';
        document.getElementById('mj-lead-code').textContent = code;
        document.getElementById('mj-lead-success').style.display = 'block';
        document.getElementById('mj-lead-copy').onclick = function() {
          if (navigator.clipboard) navigator.clipboard.writeText(code);
          overlay.remove();
        };
      })
      .catch(function() {
        document.getElementById('mj-lead-form').style.display = 'none';
        document.getElementById('mj-lead-code').textContent = (cfg.pct === 10 ? 'MJTOOLS10' : 'MJTOOLS5');
        document.getElementById('mj-lead-success').style.display = 'block';
        document.getElementById('mj-lead-copy').onclick = function() { overlay.remove(); };
      });
    };
  }

  // 2. Popup de Bienvenida 10% OFF primera compra (si no hay modal nativo activo, tras 5s, 1 vez c/7 dias)
  var welcomeDone = Number(localStorage.getItem(WELCOME_KEY) || 0);
  var sevenDays = 7 * 24 * 60 * 60 * 1000;
  if (!document.getElementById('promotional-modal') && (Date.now() - welcomeDone) > sevenDays) {
    setTimeout(function() {
      if (hasOtherModalOpen() || sessionStorage.getItem(EXIT_KEY)) return;
      localStorage.setItem(WELCOME_KEY, String(Date.now()));
      openLeadModal({
        pct: 10,
        badge: 'BIENVENIDO A MJ TOOLS',
        titleHtml: '🎁 ¡Llevate <span style="color:#FFEE00;">10% OFF</span> en tu primera compra!',
        descHtml: 'Dejanos tu <strong>WhatsApp o Email</strong> (o ambos) y recibí tu código de descuento al instante para usar en tu compra.',
        btnText: 'Quiero mi 10% OFF →'
      });
    }, 5000);
  }

  // 3. Popup de Salida 5% OFF (al intentar cerrar/volver atras o tras 2 minutos en la web)
  if (!sessionStorage.getItem(EXIT_KEY)) {
    var exitShown = false;
    var startTs = Date.now();

    function triggerExit() {
      if (exitShown || sessionStorage.getItem(EXIT_KEY) || hasOtherModalOpen()) return;
      exitShown = true;
      sessionStorage.setItem(EXIT_KEY, '1');
      openLeadModal({
        pct: 5,
        badge: 'CUPÓN EXCLUSIVO · DESAPARECE SI CERRÁS',
        titleHtml: '¡Esperá! Llevate un <span style="color:#FFEE00;">5% OFF</span> ahora',
        descHtml: 'Este beneficio desaparece si cerrás la página. Dejanos tu <strong>WhatsApp o Email</strong> (o ambos) y recibí tu código al instante para usar en tu carrito o compra.',
        btnText: 'Quiero mi 5% OFF ahora →'
      });
    }

    // Desktop exit intent real (cursor sale hacia arriba de la ventana)
    document.addEventListener('mouseout', function(e) {
      if (!e.relatedTarget && !e.toElement && e.clientY <= 5 && (Date.now() - startTs) > 10000) {
        triggerExit();
      }
    });

    // Mobile Back-Button / Swipe-Back Guard (Instagram/Facebook in-app browser y Chrome mobile)
    var pushedState = false;
    function armBackGuard() {
      if (pushedState || sessionStorage.getItem(EXIT_KEY)) return;
      pushedState = true;
      try {
        history.pushState({ mjExitGuard: 1 }, '', location.href);
      } catch (e) {}
    }
    window.addEventListener('touchstart', armBackGuard, { once: true, passive: true });
    window.addEventListener('scroll', armBackGuard, { once: true, passive: true });

    window.addEventListener('popstate', function() {
      if (!exitShown && !sessionStorage.getItem(EXIT_KEY) && (Date.now() - startTs) > 4000) {
        triggerExit();
      }
    });

    // Mobile scroll-up rapido tras haber bajado >= 350px
    var maxScrollY = 0;
    var lastScrollY = window.scrollY || 0;
    var lastScrollTs = Date.now();
    window.addEventListener('scroll', function() {
      var y = window.scrollY || 0;
      if (y > maxScrollY) maxScrollY = y;
      var now = Date.now();
      var dy = lastScrollY - y;
      var dt = now - lastScrollTs;
      if (maxScrollY > 350 && (now - startTs) > 15000 && dy > 180 && dt < 350) {
        triggerExit();
      }
      lastScrollY = y;
      lastScrollTs = now;
    }, { passive: true });

    // Fallback despues de 2 minutos (120 segundos) en la tienda
    setTimeout(function() {
      triggerExit();
    }, 120000);
  }
})();
