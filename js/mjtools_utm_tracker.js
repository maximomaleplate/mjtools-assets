(function() {
  var STORAGE_KEY = "mjtools_attr_v1";
  var KEYS = ["utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term", "fbclid", "gclid", "ttclid"];

  function getCookie(name) {
    var m = document.cookie.match(new RegExp("(?:^|; )" + name + "=([^;]*)"));
    return m ? decodeURIComponent(m[1]) : "";
  }
  function setCookie(name, val, days) {
    var d = new Date(Date.now() + days * 864e5).toUTCString();
    document.cookie = name + "=" + encodeURIComponent(val) + "; expires=" + d + "; path=/; SameSite=Lax";
  }
  function readSaved() {
    try {
      var raw = localStorage.getItem(STORAGE_KEY) || getCookie(STORAGE_KEY);
      return raw ? JSON.parse(raw) : {};
    } catch (e) { return {}; }
  }
  function saveAttr(obj) {
    try {
      var s = JSON.stringify(obj);
      localStorage.setItem(STORAGE_KEY, s);
      setCookie(STORAGE_KEY, s, 30);
    } catch (e) {}
  }

  var params = new URLSearchParams(window.location.search || "");
  var incoming = {};
  var hasIncoming = false;
  for (var i = 0; i < KEYS.length; i++) {
    var k = KEYS[i];
    var v = params.get(k);
    if (v) { incoming[k] = v; hasIncoming = true; }
  }

  var attr = readSaved();
  if (hasIncoming || !attr.ts) {
    attr = Object.assign({}, attr, incoming, {
      landing_url: hasIncoming || !attr.landing_url ? window.location.href : attr.landing_url,
      referrer: attr.referrer || document.referrer || "",
      ts: Date.now()
    });
    saveAttr(attr);
  }

  function pushTags() {
    if (typeof window.clarity === "function") {
      KEYS.forEach(function(k) {
        if (attr[k]) window.clarity("set", k, String(attr[k]));
      });
      if (attr.referrer) window.clarity("set", "initial_referrer", String(attr.referrer));
    }
    if (typeof window.gtag === "function" && (attr.utm_source || attr.fbclid)) {
      window.gtag("set", "user_properties", {
        mj_utm_source: attr.utm_source || "",
        mj_utm_campaign: attr.utm_campaign || "",
        mj_utm_content: attr.utm_content || ""
      });
    }
  }
  pushTags();
  setTimeout(pushTags, 2000);

  document.addEventListener("click", function(e) {
    var a = e.target && e.target.closest ? e.target.closest("a[href]") : null;
    if (!a || !attr.utm_source) return;
    try {
      var u = new URL(a.href, window.location.origin);
      if (u.origin === window.location.origin && /checkout|cart/i.test(u.pathname) && !u.searchParams.get("utm_source")) {
        ["utm_source", "utm_medium", "utm_campaign", "utm_content", "fbclid"].forEach(function(k) {
          if (attr[k]) u.searchParams.set(k, attr[k]);
        });
        a.href = u.toString();
      }
    } catch (err) {}
  }, true);
})();
