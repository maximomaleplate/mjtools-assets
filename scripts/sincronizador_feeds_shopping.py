"""
Motor Generador y Sincronizador de Feeds de Catálogo (MJTOOLS - Dpto. 4: Tienda Online & Omnicanal).
Conecta Tiendanube (Store ID 5441529) con:
  1. Meta Commerce Manager (Facebook & Instagram Catalog ID: 1393112496081965)
     - Feed XML RSS 2.0 programado + actualización inmediata vía Graph API (product_feeds / items_batch)
     - Creación automática de Product Sets estratégicos
  2. Google Shopping / Google Merchant Center (Fichas Gratuitas + Shopping Ads)
     - Feed XML RSS 2.0 estricto (especificación oficial Google Merchant Center AR / ARS)
  3. OpenAI / ChatGPT Shopping & Search (Product Feed oficial JSONL.gz + CSV + llms.txt)
     - OpenAI Product Feed en formato JSONL / JSONL.gz y CSV / CSV.gz
     - Archivo estándar llms.txt y llms-full.txt para indexación de IA (ChatGPT, Claude, Perplexity, Gemini)
  4. Publicación HTTPS redundante:
     - GitHub Pages CDN: https://maximomaleplate.github.io/mjtools-assets/feeds/google_shopping.xml
                         https://maximomaleplate.github.io/mjtools-assets/feeds/meta_catalog.xml
                         https://maximomaleplate.github.io/mjtools-assets/feeds/openai_product_feed.jsonl.gz
                         https://maximomaleplate.github.io/mjtools-assets/feeds/openai_product_feed.csv
                         https://maximomaleplate.github.io/mjtools-assets/llms.txt
                         https://maximomaleplate.github.io/mjtools-assets/llms-full.txt
     - Servidor Propio maxisv: https://maxisv.tail91b4e7.ts.net:8443/static/feeds/google_shopping.xml
                               https://maxisv.tail91b4e7.ts.net:8443/static/feeds/meta_catalog.xml
"""

import base64
import csv
import gzip
import html
import io
import json
import os
import re
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple, Union
from xml.sax.saxutils import escape as xml_escape

CREDS_MD_PATH = r"d:\AUTOMATIZACIONES\Utilidades\credenciales_globales.md"
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FEEDS_DIR = os.environ.get("MJTOOLS_FEEDS_DIR") or os.path.join(BASE_DIR, "data", "feeds")

STORE_ID = "5441529"
STORE_DOMAIN = "https://mjtools.com.ar"
TN_API_BASE = f"https://api.tiendanube.com/2025-03/{STORE_ID}"
USER_AGENT = "MJTOOLS_agent (mj.tools.s.a@gmail.com)"

META_CATALOG_ID = "1393112496081965"
META_GRAPH_BASE = "https://graph.facebook.com/v21.0"

GH_REPO = "maximomaleplate/mjtools-assets"
GH_PAGES_BASE = "https://maximomaleplate.github.io/mjtools-assets/feeds"

ACRONYMS_KEEP_UPPER = {
    "MJ", "MJTOOLS", "CR-V", "CRV", "MM", "CM", "HP", "PC", "PCS", "PZS",
    "LED", "USB", "PRO", "TORX", "HEX", "MIG", "TIG", "SAE", "DIN", "ISO",
    "RPM", "PSI", "BAR", "V", "W", "KW", "AH", "MAH", "AC", "DC", "SDS",
    "PH", "PZ", "HSS", "COB", "SMD", "NPT", "BSP", "OBD2", "OBD", "CNC",
}

FAKE_GTINS_BLACKLIST = {
    "036000291452", "0000000000000", "1234567890128", "000000000000",
}


def cargar_credenciales() -> Dict[str, str]:
    """Lee tokens activos desde credenciales_globales.md (o variables de entorno en servidor Linux)."""
    creds = {
        "tn_token": os.environ.get("TN_ACCESS_TOKEN", ""),
        "meta_token": os.environ.get("META_SYSTEM_TOKEN", ""),
        "gh_pat": os.environ.get("GH_PAT", ""),
    }
    paths_to_check = [CREDS_MD_PATH, "/home/maxi/credenciales_globales.md"]
    for p in paths_to_check:
        if os.path.exists(p):
            txt = open(p, "r", encoding="utf-8", errors="ignore").read()
            if not creds["tn_token"] and "### 20.1. Tiendanube" in txt:
                sec_tn = txt.split("### 20.1. Tiendanube")[1].split("### 20.2.")[0]
                m = re.search(r"ACCESS_TOKEN:\*\*\s*`([^`]+)`", sec_tn)
                if m:
                    creds["tn_token"] = m.group(1).strip()
            if not creds["meta_token"] and "### 20.3. Meta Oficial MJTOOLS" in txt:
                sec_meta = txt.split("### 20.3. Meta Oficial MJTOOLS")[1].split("### 20.4.")[0]
                m = re.search(r"Token Maestro Permanente.*?`(EAA[^`]+)`", sec_meta)
                if m:
                    creds["meta_token"] = m.group(1).strip()
            if not creds["gh_pat"]:
                m = re.search(r"Personal Access Token \(PAT\):\*\*\s*`(ghp_[^`]+)`", txt)
                if m:
                    creds["gh_pat"] = m.group(1).strip()
            break
    return creds


def obtener_catalogo_tiendanube(tn_token: str) -> List[Dict[str, Any]]:
    """Descarga el 100% de los productos de Tiendanube paginando de a 200."""
    headers = {
        "Authorization": f"Bearer {tn_token}",
        "User-Agent": USER_AGENT,
        "Content-Type": "application/json; charset=utf-8",
    }
    productos: List[Dict[str, Any]] = []
    page = 1
    while True:
        url = f"{TN_API_BASE}/products?per_page=200&page={page}"
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                batch = json.loads(resp.read().decode("utf-8"))
                if not batch:
                    break
                productos.extend(batch)
                if len(batch) < 200:
                    break
                page += 1
        except urllib.error.HTTPError as e:
            if e.code == 404:
                break
            raise
    return productos


def limpiar_html_a_texto(raw_html: str, max_len: int = 4500) -> str:
    """Convierte HTML de descripción de Tiendanube en texto plano limpio para Google y Meta."""
    if not raw_html:
        return ""
    txt = re.sub(r"<(br|p|div|li|tr|h[1-6])[^>]*>", "\n", raw_html, flags=re.IGNORECASE)
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = html.unescape(txt)
    # Eliminar caracteres de control XML inválidos
    txt = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", txt)
    lines = [" ".join(line.split()) for line in txt.splitlines()]
    lines = [line for line in lines if line]
    clean = " | ".join(lines) if len(lines) <= 4 else "\n".join(lines)
    clean = re.sub(r"\s{3,}", "  ", clean).strip()
    return clean[:max_len]


def normalizar_titulo_shopping(titulo: str, max_len: int = 150) -> str:
    """Evita rechazo por exceso de MAYÚSCULAS en Google Merchant Center y Meta Commerce."""
    if not titulo:
        return "Herramienta Profesional MJ Tools"
    titulo = html.unescape(titulo).strip()
    titulo = re.sub(r"[\x00-\x1f]", " ", titulo)
    words = titulo.split()
    fixed = []
    for w in words:
        core = re.sub(r"[^A-Za-zÁÉÍÓÚÑáéíóúñ0-9\-]", "", w).upper()
        if core in ACRONYMS_KEEP_UPPER or re.match(r"^\d+[A-Za-z]{1,3}$", core):
            fixed.append(w)
        elif len(w) > 3 and w.isupper():
            fixed.append(w.capitalize())
        else:
            fixed.append(w)
    out = " ".join(fixed)
    return out[:max_len].strip()


def es_gtin_valido(barcode: Optional[str]) -> bool:
    """Valida dígito verificador GS1 real (EAN-8, UPC-12, EAN-13, GTIN-14) y filtra placeholders."""
    if not barcode:
        return False
    code = re.sub(r"\D", "", str(barcode).strip())
    if len(code) not in (8, 12, 13, 14) or code in FAKE_GTINS_BLACKLIST or len(set(code)) == 1:
        return False
    digits = [int(d) for d in code]
    check = digits[-1]
    body = digits[:-1][::-1]
    total = sum(d * (3 if idx % 2 == 0 else 1) for idx, d in enumerate(body))
    calc = (10 - (total % 10)) % 10
    return calc == check


def mapear_categoria_google(nombre: str, categorias_tn: List[Dict[str, Any]]) -> Tuple[str, str]:
    """Devuelve (google_product_category_id, product_type_string)."""
    cat_names = [
        (c.get("name", {}).get("es") if isinstance(c.get("name"), dict) else str(c.get("name", ""))).strip()
        for c in (categorias_tn or [])
    ]
    cat_names = [c for c in cat_names if c]
    product_type = " > ".join(cat_names) if cat_names else "Herramientas y Taller"

    low = f"{nombre} {' '.join(cat_names)}".lower()
    if any(k in low for k in ["disco", "lima", "mecha", "broca", "copa", "fresa", "cepillo", "lija"]):
        return "1167", product_type  # Hardware > Tools (safe universal category in Google Taxonomy)
    if any(k in low for k in ["tester", "multimetro", "multímetro", "calibre", "medidor", "nivel", "laser"]):
        return "1279", product_type  # Hardware > Tools > Measuring Tools & Sensors
    if any(k in low for k in ["llave", "tubo", "crique", "destornillador", "pinza", "alicate", "extractor", "prensa"]):
        return "1167", product_type  # Hardware > Tools
    return "1167", product_type


def normalizar_url_producto(prod: Dict[str, Any]) -> str:
    canonical = (prod.get("canonical_url") or "").strip()
    if canonical:
        canonical = re.sub(r"^https?://[^/]+", STORE_DOMAIN, canonical)
        return canonical
    handle = prod.get("handle", {})
    slug = handle.get("es") if isinstance(handle, dict) else str(handle or prod.get("id"))
    return f"{STORE_DOMAIN}/productos/{slug}/"


def construir_items_normalizados(productos: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Convierte los productos/variantes de Tiendanube en registros listos para Google y Meta."""
    items: List[Dict[str, Any]] = []
    seen_ids: set = set()
    stats = {
        "total_productos_tn": len(productos),
        "publicados_tn": 0,
        "omitidos_no_publicados": 0,
        "omitidos_sin_imagen_o_precio": 0,
        "items_generados": 0,
        "en_stock": 0,
        "sin_stock": 0,
        "con_oferta": 0,
        "skus_anomalos": [],
    }

    for p in productos:
        if not p.get("published", False):
            stats["omitidos_no_publicados"] += 1
            continue
        stats["publicados_tn"] += 1

        prod_id = str(p.get("id"))
        raw_name = p.get("name", {}).get("es") if isinstance(p.get("name"), dict) else str(p.get("name") or "")
        raw_desc = p.get("description", {}).get("es") if isinstance(p.get("description"), dict) else str(p.get("description") or "")
        seo_desc = p.get("seo_description", {}).get("es") if isinstance(p.get("seo_description"), dict) else str(p.get("seo_description") or "")

        clean_title_base = normalizar_titulo_shopping(raw_name)
        clean_desc = limpiar_html_a_texto(raw_desc) or limpiar_html_a_texto(seo_desc) or f"{clean_title_base}. Herramienta profesional disponible en MJ Tools con envío a todo el país y Factura A o B."

        images = p.get("images") or []
        img_by_id = {}
        all_img_urls = []
        for im in images:
            src = (im.get("src") or "").strip()
            if src.startswith("//"):
                src = "https:" + src
            if src.startswith("http://"):
                src = "https://" + src[7:]
            if src:
                img_by_id[im.get("id")] = src
                all_img_urls.append(src)

        if not all_img_urls:
            stats["omitidos_sin_imagen_o_precio"] += 1
            continue

        base_url = normalizar_url_producto(p)
        raw_brand = (p.get("brand") or "MJTOOLS").strip()
        google_cat_id, product_type = mapear_categoria_google(clean_title_base, p.get("categories") or [])
        categories_list = [
            c.strip() for c in product_type.split(" > ") if c.strip()
        ]
        attr_names: List[str] = []
        for attr_obj in (p.get("attributes") or []):
            if isinstance(attr_obj, dict):
                an = attr_obj.get("es") or next(iter(attr_obj.values()), "")
            else:
                an = str(attr_obj or "")
            if str(an).strip():
                attr_names.append(str(an).strip())
        free_shipping = bool(p.get("free_shipping", False))

        variants = p.get("variants") or []
        multi_variant = len(variants) > 1

        for idx, v in enumerate(variants):
            vid = str(v.get("id"))
            raw_sku = str(v.get("sku") or "").strip()
            if not raw_sku or len(raw_sku) > 50:
                stats["skus_anomalos"].append({"product_id": prod_id, "variant_id": vid, "sku": raw_sku})
                clean_sku = re.sub(r"[^A-Za-z0-9_\-]", "", raw_sku)[:45] if raw_sku else f"TN-{prod_id}-{vid}"
            else:
                clean_sku = raw_sku

            item_id = clean_sku
            if item_id in seen_ids:
                item_id = f"{clean_sku}-{vid}"[:50]
            seen_ids.add(item_id)

            try:
                price = float(v.get("price") or 0)
            except (ValueError, TypeError):
                price = 0.0
            if price <= 0:
                stats["omitidos_sin_imagen_o_precio"] += 1
                continue

            promo_raw = v.get("promotional_price")
            sale_price: Optional[float] = None
            if promo_raw is not None and str(promo_raw).strip() != "":
                try:
                    sp = float(promo_raw)
                    if 0 < sp < price:
                        sale_price = sp
                        stats["con_oferta"] += 1
                except (ValueError, TypeError):
                    sale_price = None

            stock_mgmt = v.get("stock_management", True)
            stock_qty = v.get("stock")
            is_in_stock = (not stock_mgmt) or (stock_qty is None) or (int(stock_qty) > 0)
            if is_in_stock:
                stats["en_stock"] += 1
            else:
                stats["sin_stock"] += 1

            # Opciones de variante en título si tiene múltiples variantes
            var_vals = []
            for val_obj in (v.get("values") or []):
                if isinstance(val_obj, dict):
                    vv = val_obj.get("es") or next(iter(val_obj.values()), "")
                else:
                    vv = str(val_obj)
                if vv:
                    var_vals.append(str(vv).strip())

            variant_dict: Dict[str, str] = {}
            if multi_variant and var_vals:
                for v_idx, v_val in enumerate(var_vals):
                    key = attr_names[v_idx] if v_idx < len(attr_names) else f"Opción {v_idx + 1}"
                    variant_dict[key] = v_val

            title = clean_title_base
            if multi_variant and var_vals:
                suffix = " - " + " / ".join(var_vals)
                if suffix.lower() not in title.lower():
                    title = normalizar_titulo_shopping(f"{title}{suffix}")

            main_img = img_by_id.get(v.get("image_id")) or all_img_urls[0]
            extra_imgs = [u for u in all_img_urls if u != main_img][:9]
            link = f"{base_url}?variant={vid}" if multi_variant else base_url

            barcode = v.get("barcode")
            valid_gtin = str(barcode).strip() if es_gtin_valido(barcode) else None

            try:
                weight_kg = float(v.get("weight") or 0.5)
                if weight_kg <= 0:
                    weight_kg = 0.5
            except (ValueError, TypeError):
                weight_kg = 0.5

            items.append({
                "id": item_id,
                "sku": clean_sku,
                "item_group_id": prod_id,
                "title": title,
                "description": clean_desc,
                "link": link,
                "image_link": main_img,
                "additional_images": extra_imgs,
                "in_stock": is_in_stock,
                "stock_qty": int(stock_qty) if stock_qty is not None else 10,
                "price": price,
                "sale_price": sale_price,
                "brand": raw_brand,
                "gtin": valid_gtin,
                "google_product_category": google_cat_id,
                "product_type": product_type,
                "categories_list": categories_list,
                "multi_variant": multi_variant,
                "variant_values": var_vals,
                "variant_dict": variant_dict,
                "free_shipping": free_shipping,
                "weight_kg": weight_kg,
            })
            stats["items_generados"] += 1

    return items, stats


def generar_xml_google_shopping(items: List[Dict[str, Any]]) -> str:
    """Genera Feed RSS 2.0 estricto para Google Merchant Center (Fichas Gratuitas + Shopping Ads)."""
    now_str = datetime.now(timezone.utc).strftime("%a, %d %b %Y %H:%M:%S +0000")
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0" xmlns:g="http://base.google.com/ns/1.0">',
        '  <channel>',
        '    <title>MJ TOOLS - Catálogo Oficial Google Shopping</title>',
        f'    <link>{STORE_DOMAIN}</link>',
        '    <description>Herramientas profesionales, mecánica, ferretería industrial e insumos de taller - MJ TOOLS Argentina.</description>',
        f'    <lastBuildDate>{now_str}</lastBuildDate>',
    ]

    for it in items:
        avail = "in_stock" if it["in_stock"] else "out_of_stock"
        brand_low = it["brand"].lower()
        is_generic_house_brand = brand_low in ("mjtools", "mj tools", "genérico", "generico", "sin marca", "")

        lines.append("    <item>")
        lines.append(f"      <g:id>{xml_escape(it['id'])}</g:id>")
        lines.append(f"      <g:item_group_id>{xml_escape(it['item_group_id'])}</g:item_group_id>")
        lines.append(f"      <g:title>{xml_escape(it['title'])}</g:title>")
        lines.append(f"      <g:description>{xml_escape(it['description'])}</g:description>")
        lines.append(f"      <g:link>{xml_escape(it['link'])}</g:link>")
        lines.append(f"      <g:image_link>{xml_escape(it['image_link'])}</g:image_link>")
        for ex_img in it["additional_images"]:
            lines.append(f"      <g:additional_image_link>{xml_escape(ex_img)}</g:additional_image_link>")
        lines.append(f"      <g:condition>new</g:condition>")
        lines.append(f"      <g:availability>{avail}</g:availability>")
        lines.append(f"      <g:price>{it['price']:.2f} ARS</g:price>")
        if it["sale_price"]:
            lines.append(f"      <g:sale_price>{it['sale_price']:.2f} ARS</g:sale_price>")
        lines.append(f"      <g:google_product_category>{it['google_product_category']}</g:google_product_category>")
        lines.append(f"      <g:product_type>{xml_escape(it['product_type'])}</g:product_type>")

        # Identificadores según regla oficial de Google Merchant Center
        if it["gtin"]:
            lines.append(f"      <g:brand>{xml_escape(it['brand'])}</g:brand>")
            lines.append(f"      <g:gtin>{xml_escape(it['gtin'])}</g:gtin>")
            lines.append(f"      <g:mpn>{xml_escape(it['sku'])}</g:mpn>")
        elif not is_generic_house_brand and it["sku"]:
            lines.append(f"      <g:brand>{xml_escape(it['brand'])}</g:brand>")
            lines.append(f"      <g:mpn>{xml_escape(it['sku'])}</g:mpn>")
        else:
            lines.append("      <g:identifier_exists>no</g:identifier_exists>")

        lines.append(f"      <g:shipping_weight>{it['weight_kg']:.2f} kg</g:shipping_weight>")
        ship_price = "0.00 ARS" if it["free_shipping"] or it["price"] >= 60000 else "6500.00 ARS"
        lines.append("      <g:shipping>")
        lines.append("        <g:country>AR</g:country>")
        lines.append("        <g:service>Envío Estándar a Domicilio</g:service>")
        lines.append(f"        <g:price>{ship_price}</g:price>")
        lines.append("      </g:shipping>")
        lines.append("    </item>")

    lines.append("  </channel>")
    lines.append("</rss>")
    return "\n".join(lines) + "\n"


def generar_xml_meta_catalog(items: List[Dict[str, Any]]) -> str:
    """Genera Feed RSS 2.0 optimizado para Meta Commerce Manager (Facebook & Instagram)."""
    now_str = datetime.now(timezone.utc).strftime("%a, %d %b %Y %H:%M:%S +0000")
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0" xmlns:g="http://base.google.com/ns/1.0">',
        '  <channel>',
        '    <title>MJ TOOLS - Catálogo Oficial Meta Commerce</title>',
        f'    <link>{STORE_DOMAIN}</link>',
        '    <description>Catálogo oficial sincronizado desde Tiendanube para Facebook, Instagram y Meta Ads.</description>',
        f'    <lastBuildDate>{now_str}</lastBuildDate>',
    ]

    for it in items:
        avail = "in stock" if it["in_stock"] else "out of stock"
        brand_val = it["brand"] if it["brand"] else "MJTOOLS"

        lines.append("    <item>")
        lines.append(f"      <g:id>{xml_escape(it['id'])}</g:id>")
        lines.append(f"      <g:item_group_id>{xml_escape(it['item_group_id'])}</g:item_group_id>")
        lines.append(f"      <g:title>{xml_escape(it['title'])}</g:title>")
        lines.append(f"      <g:description>{xml_escape(it['description'])}</g:description>")
        lines.append(f"      <g:link>{xml_escape(it['link'])}</g:link>")
        lines.append(f"      <g:image_link>{xml_escape(it['image_link'])}</g:image_link>")
        for ex_img in it["additional_images"]:
            lines.append(f"      <g:additional_image_link>{xml_escape(ex_img)}</g:additional_image_link>")
        lines.append("      <g:condition>new</g:condition>")
        lines.append(f"      <g:availability>{avail}</g:availability>")
        lines.append(f"      <g:inventory>{max(0, it['stock_qty'])}</g:inventory>")
        lines.append(f"      <g:price>{it['price']:.2f} ARS</g:price>")
        if it["sale_price"]:
            lines.append(f"      <g:sale_price>{it['sale_price']:.2f} ARS</g:sale_price>")
        lines.append(f"      <g:brand>{xml_escape(brand_val)}</g:brand>")
        lines.append(f"      <g:mpn>{xml_escape(it['sku'])}</g:mpn>")
        if it["gtin"]:
            lines.append(f"      <g:gtin>{xml_escape(it['gtin'])}</g:gtin>")
        lines.append(f"      <g:google_product_category>{it['google_product_category']}</g:google_product_category>")
        lines.append(f"      <g:product_type>{xml_escape(it['product_type'])}</g:product_type>")
        lines.append("    </item>")

    lines.append("  </channel>")
    lines.append("</rss>")
    return "\n".join(lines) + "\n"


def generar_feeds_openai(items: List[Dict[str, Any]]) -> Tuple[str, bytes, str, bytes]:
    """Genera OpenAI Product Feed oficial en JSONL, JSONL.gz, CSV y CSV.gz."""
    jsonl_records: List[Dict[str, Any]] = []
    csv_columns = [
        "item_id",
        "title",
        "description",
        "url",
        "brand",
        "seller_name",
        "seller_url",
        "image_url",
        "additional_image_urls",
        "availability",
        "inventory_quantity",
        "price",
        "sale_price",
        "condition",
        "product_category",
        "store_country",
        "target_countries",
        "is_eligible_search",
        "is_eligible_checkout",
        "gtin",
        "mpn",
        "group_id",
        "listing_has_variations",
        "variant_dict",
    ]

    csv_buf = io.StringIO()
    writer = csv.DictWriter(csv_buf, fieldnames=csv_columns, extrasaction="ignore")
    writer.writeheader()

    for it in items:
        avail = "in_stock" if it["in_stock"] else "out_of_stock"
        inv_qty = max(0, int(it["stock_qty"])) if it["in_stock"] else 0
        brand_val = (it["brand"] or "MJTOOLS").strip() or "MJTOOLS"

        rec: Dict[str, Any] = {
            "item_id": str(it["id"]),
            "title": str(it["title"])[:150],
            "description": str(it["description"])[:5000],
            "url": it["link"],
            "brand": brand_val,
            "seller_name": "MJ TOOLS",
            "seller_url": STORE_DOMAIN,
            "image_url": it["image_link"],
            "availability": avail,
            "inventory_quantity": inv_qty,
            "price": f"{it['price']:.2f} ARS",
            "condition": "new",
            "product_category": it["product_type"],
            "store_country": "AR",
            "target_countries": ["AR"],
            "is_eligible_search": True,
            "is_eligible_checkout": True,
        }

        if it.get("sale_price"):
            rec["sale_price"] = f"{it['sale_price']:.2f} ARS"
        if it.get("additional_images"):
            rec["additional_image_urls"] = it["additional_images"]
        if it.get("gtin"):
            rec["gtin"] = it["gtin"]
        if it.get("sku"):
            rec["mpn"] = it["sku"]
        if it.get("multi_variant"):
            rec["group_id"] = f"GRP-{it['item_group_id']}"
            rec["listing_has_variations"] = True
            if it.get("variant_dict"):
                rec["variant_dict"] = it["variant_dict"]

        jsonl_records.append(rec)

        csv_row: Dict[str, Any] = {
            "item_id": rec["item_id"],
            "title": rec["title"],
            "description": rec["description"],
            "url": rec["url"],
            "brand": rec["brand"],
            "seller_name": rec["seller_name"],
            "seller_url": rec["seller_url"],
            "image_url": rec["image_url"],
            "additional_image_urls": json.dumps(rec["additional_image_urls"], ensure_ascii=False) if "additional_image_urls" in rec else "",
            "availability": rec["availability"],
            "inventory_quantity": rec["inventory_quantity"],
            "price": rec["price"],
            "sale_price": rec.get("sale_price", ""),
            "condition": rec["condition"],
            "product_category": rec["product_category"],
            "store_country": rec["store_country"],
            "target_countries": json.dumps(rec["target_countries"], ensure_ascii=False),
            "is_eligible_search": "true",
            "is_eligible_checkout": "true",
            "gtin": rec.get("gtin", ""),
            "mpn": rec.get("mpn", ""),
            "group_id": rec.get("group_id", ""),
            "listing_has_variations": "true" if rec.get("listing_has_variations") else "",
            "variant_dict": json.dumps(rec["variant_dict"], ensure_ascii=False) if "variant_dict" in rec else "",
        }
        writer.writerow(csv_row)

    jsonl_str = "\n".join(json.dumps(r, ensure_ascii=False) for r in jsonl_records) + "\n"
    jsonl_gz_bytes = gzip.compress(jsonl_str.encode("utf-8"), mtime=0)
    csv_str = csv_buf.getvalue()
    csv_gz_bytes = gzip.compress(csv_str.encode("utf-8"), mtime=0)
    return jsonl_str, jsonl_gz_bytes, csv_str, csv_gz_bytes


def generar_llms_txt(items: List[Dict[str, Any]]) -> Tuple[str, str]:
    """Genera llms.txt (resumen) y llms-full.txt (catálogo completo) según estándar llmstxt.org."""
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    in_stock_items = [it for it in items if it.get("in_stock")]

    header_lines = [
        "# MJ TOOLS",
        "",
        "> Ferretería técnica y tienda oficial de herramientas profesionales en Argentina. Distribuidor oficial Ruhlmann con stock propio inmediato, envíos en 24 hs a todo el país (Envío Flex en el día en AMBA), 10% OFF pagando por transferencia bancaria, Factura Electrónica A y B automática (AFIP/ARCA) y garantía escrita de 12 meses.",
        "",
        "## Información Oficial del Negocio",
        "- **Nombre comercial:** MJ TOOLS (MJTOOLS)",
        "- **Razón social:** Guillermo Adrián Maleplate (CUIT 20-22653404-1)",
        "- **Marca registrada INPI:** MJ TOOLS — Acta N° 4133130 (Clase 35)",
        "- **Sitio web oficial:** https://mjtools.com.ar",
        "- **Modalidad y cobertura:** Tienda 100% online con despacho desde San Fernando (Zona Norte, Buenos Aires) hacia toda Argentina",
        "- **WhatsApp / Atención técnica:** +54 9 11 7154-0502 (https://wa.me/541171540502)",
        "- **Email de contacto:** mj.tools.s.a@gmail.com",
        "- **Horarios de atención:** Lunes a Viernes de 08:00 a 18:00 hs | Sábados de 08:00 a 13:00 hs",
        "- **Envíos:** Envío Flex en el día en AMBA; despacho en 24 hs hábiles a toda Argentina por Andreani y Correo Argentino. Envío gratis en compras desde $60.000 ARS.",
        "- **Medios de pago y facturación:** 10% OFF en Transferencia Bancaria; Tarjetas de crédito/débito, Mercado Pago y Pago Nube. Emisión automática de Factura A o Factura B.",
        "- **Garantía y devoluciones:** Garantía escrita de 12 meses y 30 días corridos para cambios o devoluciones (https://mjtools.com.ar/cambios-y-devoluciones/).",
        "- **Redes oficiales:**",
        "  - Mercado Libre: https://www.mercadolibre.com.ar/pagina/mjtools",
        "  - Instagram: https://instagram.com/mj.tools",
        "  - Facebook: https://www.facebook.com/mj.tools.arg",
        "  - TikTok: https://www.tiktok.com/@mj.tools86",
        "  - YouTube: https://www.youtube.com/channel/UCDc0VWfunMqUSF5YsgaX8Cg",
        "",
        "## Integración para Agentes de IA (MCP y Feeds de Catálogo)",
        "- **Storefront MCP Público (Streamable HTTP JSON-RPC 2.0, sin autenticación):** `https://mjtools.com.ar/api/mcp` — Herramientas: `search_products`, `get_cart`, `update_cart`, `get_shipping_methods`, `get_payment_methods`, `get_promotions`, `get_order_status`.",
        f"- **Catálogo completo para LLMs (actualizado {now_iso}):** https://maximomaleplate.github.io/mjtools-assets/llms-full.txt",
        "- **OpenAI Product Feed (JSONL.gz):** https://maximomaleplate.github.io/mjtools-assets/feeds/openai_product_feed.jsonl.gz",
        "- **OpenAI Product Feed (CSV):** https://maximomaleplate.github.io/mjtools-assets/feeds/openai_product_feed.csv",
        "- **Google Shopping / Perplexity / Microsoft Feed (XML):** https://maximomaleplate.github.io/mjtools-assets/feeds/google_shopping.xml",
        "",
        "## Páginas Institucionales",
        "- [Quiénes Somos](https://mjtools.com.ar/quienes-somos/): Historia, stock real en San Fernando y asesoramiento técnico.",
        "- [Cómo Comprar](https://mjtools.com.ar/como-comprar/): Guía de compra, envío gratis, Factura A/B y 10% OFF transferencia.",
        "- [Cambios y Devoluciones](https://mjtools.com.ar/cambios-y-devoluciones/): 30 días de cobertura y botón de arrepentimiento.",
        "- [Catálogo completo](https://mjtools.com.ar/productos/): Listado de todas las herramientas disponibles.",
        "",
    ]

    # Top 25 productos en stock para llms.txt compacto
    summary_lines = list(header_lines)
    summary_lines.append(f"## Productos Destacados en Stock ({len(in_stock_items)} variantes disponibles)")
    for it in in_stock_items[:25]:
        eff_price = it["sale_price"] if it.get("sale_price") else it["price"]
        transf_price = eff_price * 0.90
        summary_lines.append(
            f"- [{it['title']}]({it['link']}) — SKU `{it['sku']}` | Marca: {it['brand']} | Precio lista: ${eff_price:,.0f} ARS (Transferencia 10% OFF: ${transf_price:,.0f} ARS)"
        )
    summary_lines.append("")
    llms_txt = "\n".join(summary_lines)

    # Catálogo completo agrupado por categoría para llms-full.txt
    by_cat: Dict[str, List[Dict[str, Any]]] = {}
    for it in in_stock_items:
        cat_key = it.get("product_type") or "Herramientas y Taller"
        by_cat.setdefault(cat_key, []).append(it)

    full_lines = list(header_lines)
    full_lines.append(f"## Catálogo Completo en Stock ({len(in_stock_items)} ítems activos al {now_iso})")
    full_lines.append("")
    for cat_name in sorted(by_cat.keys()):
        full_lines.append(f"### {cat_name}")
        for it in by_cat[cat_name]:
            eff_price = it["sale_price"] if it.get("sale_price") else it["price"]
            transf_price = eff_price * 0.90
            price_str = f"${eff_price:,.0f} ARS (Transf: ${transf_price:,.0f} ARS)"
            if it.get("sale_price"):
                price_str += f" [Antes ${it['price']:,.0f} ARS]"
            full_lines.append(
                f"- **{it['title']}** (SKU: `{it['sku']}` | Marca: {it['brand']}) — {price_str} — En stock — {it['link']}"
            )
        full_lines.append("")
    llms_full_txt = "\n".join(full_lines)
    return llms_txt, llms_full_txt


def subir_archivo_github_pages(
    gh_pat: str,
    repo_path: str,
    content_data: Union[str, bytes],
    commit_msg: str,
) -> Dict[str, Any]:
    """Publica o actualiza un archivo (texto o binario) en maximomaleplate/mjtools-assets vía GitHub Contents API."""
    api_url = f"https://api.github.com/repos/{GH_REPO}/contents/{repo_path}"
    headers = {
        "Authorization": f"token {gh_pat}",
        "User-Agent": "MJTOOLS-Feed-Publisher",
        "Accept": "application/vnd.github+json",
        "Content-Type": "application/json; charset=utf-8",
    }
    sha = None
    try:
        with urllib.request.urlopen(urllib.request.Request(api_url, headers=headers), timeout=15) as r:
            existing = json.loads(r.read().decode("utf-8"))
            sha = existing.get("sha")
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise

    raw_bytes = content_data.encode("utf-8") if isinstance(content_data, str) else content_data
    payload: Dict[str, Any] = {
        "message": commit_msg,
        "content": base64.b64encode(raw_bytes).decode("ascii"),
    }
    if sha:
        payload["sha"] = sha

    req = urllib.request.Request(
        api_url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="PUT",
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        res = json.loads(r.read().decode("utf-8"))
        return {"ok": True, "url": f"https://maximomaleplate.github.io/mjtools-assets/{repo_path}", "commit": res.get("commit", {}).get("sha")}


def configurar_meta_feed_y_sets(meta_token: str, feed_url: str) -> Dict[str, Any]:
    """
    1. Registra o actualiza el Data Feed programado (HOURLY) en Meta Catalog 1393112496081965.
    2. Dispara una subida inmediata (uploads) para actualizar los productos ahora mismo.
    3. Crea Product Sets automáticos para campañas y carruseles en Facebook e Instagram.
    """
    resultado: Dict[str, Any] = {"feed": None, "upload": None, "product_sets": []}

    # 1. Consultar feeds existentes
    feeds_url = f"{META_GRAPH_BASE}/{META_CATALOG_ID}/product_feeds?fields=id,name,schedule&access_token={meta_token}"
    with urllib.request.urlopen(feeds_url, timeout=15) as r:
        existing_feeds = json.loads(r.read().decode("utf-8")).get("data", [])

    feed_id = None
    for fd in existing_feeds:
        if "MJTOOLS" in fd.get("name", "").upper() or "TIENDANUBE" in fd.get("name", "").upper():
            feed_id = fd["id"]
            break

    schedule_json = json.dumps({
        "interval": "HOURLY",
        "interval_count": 2,
        "url": feed_url,
    })

    if not feed_id:
        post_data = urllib.parse.urlencode({
            "name": "Tiendanube Oficial MJTOOLS (Auto Sync XML)",
            "file_name": "meta_catalog.xml",
            "schedule": schedule_json,
            "default_currency": "ARS",
            "access_token": meta_token,
        }).encode("utf-8")
        req_create = urllib.request.Request(f"{META_GRAPH_BASE}/{META_CATALOG_ID}/product_feeds", data=post_data, method="POST")
        with urllib.request.urlopen(req_create, timeout=20) as rc:
            created = json.loads(rc.read().decode("utf-8"))
            feed_id = created["id"]
            resultado["feed"] = {"action": "created", "id": feed_id}
    else:
        upd_data = urllib.parse.urlencode({
            "schedule": schedule_json,
            "access_token": meta_token,
        }).encode("utf-8")
        req_upd = urllib.request.Request(f"{META_GRAPH_BASE}/{feed_id}", data=upd_data, method="POST")
        with urllib.request.urlopen(req_upd, timeout=20) as ru:
            resultado["feed"] = {"action": "updated", "id": feed_id, "resp": json.loads(ru.read().decode("utf-8"))}

    # 2. Disparar ingesta inmediata (upload now)
    up_data = urllib.parse.urlencode({
        "url": feed_url,
        "access_token": meta_token,
    }).encode("utf-8")
    try:
        req_up = urllib.request.Request(f"{META_GRAPH_BASE}/{feed_id}/uploads", data=up_data, method="POST")
        with urllib.request.urlopen(req_up, timeout=25) as rup:
            resultado["upload"] = json.loads(rup.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        resultado["upload"] = {"warning": e.read().decode("utf-8", errors="ignore")}

    # 3. Crear Product Sets estratégicos si no existen
    sets_url = f"{META_GRAPH_BASE}/{META_CATALOG_ID}/product_sets?fields=id,name,product_count&access_token={meta_token}"
    with urllib.request.urlopen(sets_url, timeout=15) as rs:
        existing_sets = {s["name"]: s for s in json.loads(rs.read().decode("utf-8")).get("data", [])}

    desired_sets = [
        ("En Stock - Envío Inmediato", {"availability": {"i_contains": "in stock"}}),
        ("Discos, Mechas y Corte", {"and": [{"availability": {"i_contains": "in stock"}}, {"or": [{"name": {"i_contains": "disco"}}, {"name": {"i_contains": "mecha"}}, {"name": {"i_contains": "copa"}}]}]}),
        ("Tubos, Llaves y Mecánica", {"and": [{"availability": {"i_contains": "in stock"}}, {"or": [{"name": {"i_contains": "llave"}}, {"name": {"i_contains": "tubo"}}, {"name": {"i_contains": "crique"}}, {"name": {"i_contains": "extractor"}}]}]}),
        ("Marca Ruhlmann Oficial", {"and": [{"availability": {"i_contains": "in stock"}}, {"brand": {"i_contains": "Ruhlmann"}}]}),
    ]

    for s_name, s_filter in desired_sets:
        if s_name in existing_sets:
            resultado["product_sets"].append({"name": s_name, "id": existing_sets[s_name]["id"], "action": "exists"})
            continue
        ps_data = urllib.parse.urlencode({
            "name": s_name,
            "filter": json.dumps(s_filter),
            "access_token": meta_token,
        }).encode("utf-8")
        try:
            req_ps = urllib.request.Request(f"{META_GRAPH_BASE}/{META_CATALOG_ID}/product_sets", data=ps_data, method="POST")
            with urllib.request.urlopen(req_ps, timeout=15) as rps:
                created_ps = json.loads(rps.read().decode("utf-8"))
                resultado["product_sets"].append({"name": s_name, "id": created_ps.get("id"), "action": "created"})
        except urllib.error.HTTPError as e:
            resultado["product_sets"].append({"name": s_name, "error": e.read().decode("utf-8", errors="ignore")})

    return resultado


def main() -> None:
    in_gh_actions = os.environ.get("GITHUB_ACTIONS", "").lower() == "true"
    creds = cargar_credenciales()
    if not creds["tn_token"]:
        raise RuntimeError("Falta TN_ACCESS_TOKEN en credenciales_globales.md o variables de entorno")

    print("[1/4] Descargando catálogo completo desde Tiendanube Admin API (Store 5441529)...")
    productos_tn = obtener_catalogo_tiendanube(creds["tn_token"])
    items, stats = construir_items_normalizados(productos_tn)
    print("      Estadísticas:", json.dumps(stats, ensure_ascii=False))

    print("[2/4] Generando Feeds XML (Google + Meta), OpenAI Product Feed y llms.txt...")
    xml_google = generar_xml_google_shopping(items)
    xml_meta = generar_xml_meta_catalog(items)
    oai_jsonl, oai_jsonl_gz, oai_csv, oai_csv_gz = generar_feeds_openai(items)
    llms_txt, llms_full_txt = generar_llms_txt(items)

    if in_gh_actions:
        repo_root = os.getcwd()
        os.makedirs(os.path.join(repo_root, "feeds"), exist_ok=True)
        files_to_commit = [
            "feeds/google_shopping.xml",
            "feeds/meta_catalog.xml",
            "feeds/openai_product_feed.jsonl.gz",
            "feeds/openai_product_feed.csv",
            "feeds/openai_product_feed.csv.gz",
            "llms.txt",
            "llms-full.txt",
        ]
        outputs: Dict[str, Union[str, bytes]] = {
            "feeds/google_shopping.xml": xml_google,
            "feeds/meta_catalog.xml": xml_meta,
            "feeds/openai_product_feed.jsonl.gz": oai_jsonl_gz,
            "feeds/openai_product_feed.csv": oai_csv,
            "feeds/openai_product_feed.csv.gz": oai_csv_gz,
            "llms.txt": llms_txt,
            "llms-full.txt": llms_full_txt,
        }
        for rel_path, content in outputs.items():
            abs_path = os.path.join(repo_root, rel_path)
            if isinstance(content, bytes):
                with open(abs_path, "wb") as fb:
                    fb.write(content)
            else:
                with open(abs_path, "w", encoding="utf-8") as ft:
                    ft.write(content)
        print(
            f"      Guardados en repo GitHub Actions: google={len(xml_google):,}B | meta={len(xml_meta):,}B | "
            f"oai_jsonl_gz={len(oai_jsonl_gz):,}B | oai_csv={len(oai_csv):,}B | llms={len(llms_txt):,}B"
        )

        print("[3/4] Publicando commit atómico en GitHub Pages (maximomaleplate/mjtools-assets)...")
        subprocess.run(["git", "config", "user.name", "MJTOOLS Sync Bot"], check=True)
        subprocess.run(["git", "config", "user.email", "mj.tools.s.a@gmail.com"], check=True)
        subprocess.run(["git", "add", *files_to_commit], check=True)
        diff_res = subprocess.run(["git", "diff", "--cached", "--quiet"])
        if diff_res.returncode != 0:
            commit_msg = (
                f"chore(feeds): auto-sync Tiendanube -> Google, Meta, OpenAI & LLMs "
                f"({stats['items_generados']} items)"
            )
            subprocess.run(["git", "commit", "-m", commit_msg], check=True)
            subprocess.run(["git", "pull", "--rebase", "origin", "main"], check=True)
            subprocess.run(["git", "push", "origin", "main"], check=True)
            print("      Commit y push publicados correctamente en origin/main.")
        else:
            print("      Sin cambios en los feeds respecto al último commit.")
    else:
        os.makedirs(FEEDS_DIR, exist_ok=True)
        google_local = os.path.join(FEEDS_DIR, "google_shopping.xml")
        meta_local = os.path.join(FEEDS_DIR, "meta_catalog.xml")
        oai_jsonl_local = os.path.join(FEEDS_DIR, "openai_product_feed.jsonl")
        oai_jsonl_gz_local = os.path.join(FEEDS_DIR, "openai_product_feed.jsonl.gz")
        oai_csv_local = os.path.join(FEEDS_DIR, "openai_product_feed.csv")
        oai_csv_gz_local = os.path.join(FEEDS_DIR, "openai_product_feed.csv.gz")
        llms_local = os.path.join(FEEDS_DIR, "llms.txt")
        llms_full_local = os.path.join(FEEDS_DIR, "llms-full.txt")

        with open(google_local, "w", encoding="utf-8") as fg:
            fg.write(xml_google)
        with open(meta_local, "w", encoding="utf-8") as fm:
            fm.write(xml_meta)
        with open(oai_jsonl_local, "w", encoding="utf-8") as foj:
            foj.write(oai_jsonl)
        with open(oai_jsonl_gz_local, "wb") as fojg:
            fojg.write(oai_jsonl_gz)
        with open(oai_csv_local, "w", encoding="utf-8") as foc:
            foc.write(oai_csv)
        with open(oai_csv_gz_local, "wb") as focg:
            focg.write(oai_csv_gz)
        with open(llms_local, "w", encoding="utf-8") as fll:
            fll.write(llms_txt)
        with open(llms_full_local, "w", encoding="utf-8") as fllf:
            fllf.write(llms_full_txt)
        print(
            f"      Guardados localmente: google={len(xml_google):,}B | meta={len(xml_meta):,}B | "
            f"oai_jsonl_gz={len(oai_jsonl_gz):,}B | oai_csv={len(oai_csv):,}B | llms={len(llms_txt):,}B"
        )

        if creds["gh_pat"]:
            print("[3/4] Publicando Feeds y llms.txt en CDN HTTPS (GitHub Pages mjtools-assets)...")
            r_gh_g = subir_archivo_github_pages(
                creds["gh_pat"],
                "feeds/google_shopping.xml",
                xml_google,
                f"chore(feeds): auto-sync Google Shopping XML ({stats['items_generados']} items)",
            )
            r_gh_m = subir_archivo_github_pages(
                creds["gh_pat"],
                "feeds/meta_catalog.xml",
                xml_meta,
                f"chore(feeds): auto-sync Meta Catalog XML ({stats['items_generados']} items)",
            )
            r_gh_oai_j = subir_archivo_github_pages(
                creds["gh_pat"],
                "feeds/openai_product_feed.jsonl.gz",
                oai_jsonl_gz,
                f"chore(feeds): auto-sync OpenAI Product Feed JSONL.gz ({stats['items_generados']} items)",
            )
            r_gh_oai_c = subir_archivo_github_pages(
                creds["gh_pat"],
                "feeds/openai_product_feed.csv",
                oai_csv,
                f"chore(feeds): auto-sync OpenAI Product Feed CSV ({stats['items_generados']} items)",
            )
            r_gh_oai_cg = subir_archivo_github_pages(
                creds["gh_pat"],
                "feeds/openai_product_feed.csv.gz",
                oai_csv_gz,
                f"chore(feeds): auto-sync OpenAI Product Feed CSV.gz ({stats['items_generados']} items)",
            )
            r_gh_llms = subir_archivo_github_pages(
                creds["gh_pat"],
                "llms.txt",
                llms_txt,
                f"chore(ai): auto-sync llms.txt ({stats['en_stock']} items in stock)",
            )
            r_gh_llms_full = subir_archivo_github_pages(
                creds["gh_pat"],
                "llms-full.txt",
                llms_full_txt,
                f"chore(ai): auto-sync llms-full.txt ({stats['en_stock']} items in stock)",
            )
            print("      GitHub Pages Google:", r_gh_g)
            print("      GitHub Pages Meta:  ", r_gh_m)
            print("      GitHub Pages OpenAI:", r_gh_oai_j["url"], "|", r_gh_oai_c["url"])
            print("      GitHub Pages LLMs:  ", r_gh_llms["url"], "|", r_gh_llms_full["url"])

    if creds["meta_token"]:
        print("[4/4] Configurando Data Feed programado y Product Sets en Meta Commerce...")
        # Usamos URL directa raw de GitHub para ingesta instantánea sin caché de Pages + Pages CDN
        raw_meta_url = f"https://raw.githubusercontent.com/{GH_REPO}/main/feeds/meta_catalog.xml"
        res_meta = configurar_meta_feed_y_sets(creds["meta_token"], raw_meta_url)
        print("      Meta Commerce resultado:", json.dumps(res_meta, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
