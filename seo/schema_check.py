"""Kiểm tra schema JSON-LD theo từng loại (trường bắt buộc / nên có của Google + quy tắc thương hiệu trong cau-hinh.yaml).

Schema Rank Math dạng @graph: các nút tham chiếu nhau bằng {"@id": "..."} → chỉ kiểm tra nút ĐẦY ĐỦ,
nút chỉ có @id là tham chiếu và phải trỏ tới một nút có trong trang.
"""
import html
import re
from datetime import datetime

LOI, CANH_BAO, THONG_TIN = "loi", "canh_bao", "thong_tin"

# loại → (bắt buộc, nên có). Một phần tử dạng tuple = "cần ít nhất một trong các trường".
RULES = {
    "Organization": (["name", "url"], ["logo", "sameAs", "contactPoint"]),
    "WebSite": (["name", "url"], []),
    "WebPage": (["name", "url"], ["inLanguage", "dateModified"]),
    "BreadcrumbList": (["itemListElement"], []),
    "BlogPosting": (["headline"], ["author", "datePublished", "dateModified", "image", "publisher"]),
    "Article": (["headline"], ["author", "datePublished", "dateModified", "image", "publisher"]),
    "NewsArticle": (["headline"], ["author", "datePublished", "dateModified", "image", "publisher"]),
    "SoftwareApplication": (["name", "offers"], ["applicationCategory", "operatingSystem"]),
    "Product": (["name", ("offers", "review", "aggregateRating")], ["image", "description"]),
    "Offer": ([("price", "priceSpecification"), "priceCurrency"], []),
    "AggregateOffer": (["lowPrice", "priceCurrency"], ["highPrice", "offerCount"]),
    "FAQPage": (["mainEntity"], []),
    "Question": (["name", "acceptedAnswer"], []),
    "Answer": (["text"], []),
    "Person": (["name"], []),
    "ImageObject": ([("url", "contentUrl")], []),
    "ContactPoint": (["contactType", ("telephone", "email")], []),
    "VideoObject": (["name", "thumbnailUrl", "uploadDate"], ["description", ("contentUrl", "embedUrl")]),
    "AggregateRating": (["ratingValue", ("ratingCount", "reviewCount")], []),
    "Review": (["author", "reviewRating"], []),
    "HowTo": (["name", "step"], []),
    "SearchAction": (["target"], []),
}
DATE_FIELDS = ("datePublished", "dateModified", "uploadDate", "dateCreated")
URL_FIELDS = ("url", "logo", "contentUrl", "thumbnailUrl", "embedUrl", "sameAs", "item")
ENTITY_RX = re.compile(r"&(amp|lt|gt|quot|#\d+|#x[0-9a-f]+|nbsp|ndash|mdash|hellip);", re.I)


# Vai trò thuộc tính con khi Organization được nhúng trực tiếp trong Article / BlogPosting / Product:
# Theo Google Rich Results, publisher chỉ bắt buộc `name` (+ nên có `logo`), author/brand chỉ bắt buộc `name` (+ nên có `url`),
# không đòi hỏi `url`, `sameAs`, `contactPoint` như thực thể Organization chính của toàn website.
NESTED_ORG_ROLES_LOGO = {"publisher", "sourceOrganization"}
NESTED_ORG_ROLES_URL = {"author", "creator", "provider", "brand", "organizer", "seller", "manufacturer", "funder"}


def _types(node):
    t = node.get("@type")
    return [t] if isinstance(t, str) else [x for x in (t or []) if isinstance(x, str)]


def _nodes_with_role(data, role=None):
    if isinstance(data, dict):
        yield data, role
        for k, v in data.items():
            child_role = None if k == "@graph" else k
            yield from _nodes_with_role(v, child_role)
    elif isinstance(data, list):
        for v in data:
            yield from _nodes_with_role(v, role)


def _nodes(data):
    for n, _ in _nodes_with_role(data):
        yield n


def _is_ref(node):
    return set(node) == {"@id"}


def _has(node, field, index):
    """Có trường không – nếu trường là tham chiếu @id thì cũng tính là có."""
    if isinstance(field, tuple):
        return any(_has(node, f, index) for f in field)
    v = node.get(field)
    if v in (None, "", [], {}):
        return False
    return True


def _label(node):
    t = "/".join(_types(node)) or "?"
    name = node.get("name") or node.get("headline") or ""
    return f"{t} \"{str(name)[:60]}\"" if name else t


def _strings(data, path=""):
    if isinstance(data, dict):
        for k, v in data.items():
            yield from _strings(v, f"{path}.{k}" if path else k)
    elif isinstance(data, list):
        for i, v in enumerate(data):
            yield from _strings(v, f"{path}[{i}]")
    elif isinstance(data, str):
        yield path, data


def _iso_ok(s):
    try:
        datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        return True
    except ValueError:
        return False


def validate(schema_blocks, rec, cfg, site_lang=None):
    """Trả về danh sách (muc_do, ma, mo_ta, chi_tiet)."""
    out = []
    if not schema_blocks:
        return out
    from .phan_loai import che_do_ngon_ngu
    pl = (rec.get("path") or "/").lower()
    if pl == "/en" or pl.startswith(("/en/", "/en-us/", "/en-au/", "/en-gb/", "/en-ca/", "/en-nz/")):
        expected_en = True
    elif pl == "/vi" or pl.startswith(("/vi/", "/vi-vn/")):
        expected_en = False
    else:
        eff_mode = site_lang or che_do_ngon_ngu(cfg)
        hlang = str(rec.get("html_lang") or "").strip().lower()
        if eff_mode == "en":
            expected_en = not hlang.startswith("vi")
        elif eff_mode in ("vi_en", "vi"):
            expected_en = False
        else:
            expected_en = hlang.startswith("en")
    all_nodes_roles = [(n, role) for b in schema_blocks for n, role in _nodes_with_role(b)]
    all_nodes = [n for n, _ in all_nodes_roles]
    defined = {n["@id"]: n for n in all_nodes if "@id" in n and not _is_ref(n)}
    index = defined

    # Tham chiếu @id phải có nút thật
    missing = sorted({n["@id"] for n in all_nodes if _is_ref(n) and n["@id"] not in defined})
    if missing:
        out.append((CANH_BAO, "schema-id-treo", f"{len(missing)} tham chiếu @id không có nút tương ứng trong trang",
                    "\n".join(missing)))

    seen = set()
    for node, role in all_nodes_roles:
        if _is_ref(node) or not _types(node):
            continue
        key = id(node)
        if key in seen:
            continue
        seen.add(key)
        for t in _types(node):
            if t not in RULES:
                continue
            if t == "Organization" and role in NESTED_ORG_ROLES_LOGO:
                req, rec_fields = ["name"], ["logo"]
            elif t == "Organization" and role in NESTED_ORG_ROLES_URL:
                req, rec_fields = ["name"], ["url"]
            else:
                req, rec_fields = RULES[t]
            lack = [f if isinstance(f, str) else " hoặc ".join(f) for f in req if not _has(node, f, index)]
            if lack:
                out.append((LOI, "schema-thieu-bat-buoc", f"{_label(node)} thiếu trường bắt buộc: {', '.join(lack)}", ""))
            soft = [f if isinstance(f, str) else " hoặc ".join(f) for f in rec_fields if not _has(node, f, index)]
            if soft:
                out.append((THONG_TIN, "schema-thieu-nen-co", f"{_label(node)} nên có thêm: {', '.join(soft)}", ""))

        # Breadcrumb: từng mục cần position + name (trên mục hoặc trong item), item (trừ mục cuối)
        if "BreadcrumbList" in _types(node):
            items = node.get("itemListElement") or []
            items = items if isinstance(items, list) else [items]
            for i, li in enumerate(items):
                if not isinstance(li, dict):
                    continue
                item = li.get("item")
                name = li.get("name") or (item.get("name") if isinstance(item, dict) else None)
                prob = []
                if li.get("position") in (None, ""):
                    prob.append("position")
                if not name:
                    prob.append("name")
                if not item and i < len(items) - 1:
                    prob.append("item")
                if prob:
                    out.append((LOI, "schema-breadcrumb", f"Breadcrumb mục {i + 1} thiếu: {', '.join(prob)}", ""))

        # Ngày phải đúng định dạng ISO 8601
        for f in DATE_FIELDS:
            if f in node and not _iso_ok(node[f]):
                out.append((LOI, "schema-ngay-sai", f"{_label(node)}: {f} không đúng định dạng ngày ISO", str(node[f])))

        # URL phải tuyệt đối
        for f in URL_FIELDS:
            vals = node.get(f)
            for v in (vals if isinstance(vals, list) else [vals]):
                if isinstance(v, str) and v and not v.startswith(("http://", "https://")):
                    out.append((CANH_BAO, "schema-url-tuong-doi", f"{_label(node)}: {f} không phải URL đầy đủ", v))

        # Ngôn ngữ schema khớp ngôn ngữ trang
        lang = node.get("inLanguage")
        if isinstance(lang, str):
            if expected_en != lang.lower().startswith("en"):
                out.append((CANH_BAO, "schema-ngon-ngu", f"{_label(node)}: inLanguage=\"{lang}\" khác ngôn ngữ trang", ""))

    # Tên thương hiệu (chỉ kiểm tra trên thực thể chính cấp website hoặc publisher, bỏ qua brand/author/seller bên thứ ba)
    expected = (cfg.get("schema") or {}).get("ten_mong_doi") or {}
    for node, role in all_nodes_roles:
        if role in NESTED_ORG_ROLES_URL:
            continue
        for t in _types(node):
            want = expected.get(t)
            if want and node.get("name") and html.unescape(str(node["name"])).strip() != want:
                out.append((CANH_BAO, "schema-ten-thuong-hieu", f"{t} có name khác tên chuẩn \"{want}\"",
                            str(node["name"])))

    # Ký tự HTML bị mã hoá trong chữ (ví dụ "&amp;" thay vì "&")
    bad = []
    for path, s in (p for b in schema_blocks for p in _strings(b)):
        if ENTITY_RX.search(s) and not s.startswith(("http://", "https://")):
            bad.append(f"{path}: {s[:120]}")
    if bad:
        out.append((CANH_BAO, "schema-ky-tu-html", f"{len(bad)} chuỗi trong schema còn ký tự HTML mã hoá (như &amp;)",
                    "\n".join(dict.fromkeys(bad))))

    # Gom trùng (cùng mã + mô tả)
    uniq = {}
    for item in out:
        uniq.setdefault((item[1], item[2]), item)
    return list(uniq.values())
