"""Cari PDF (Ayrıntılı Cari Hareket Raporu) okuyucu ve periyot hesaplayıcı."""
import re
from datetime import date
from statistics import median

try:
    import pdfplumber
except ImportError as e:
    raise SystemExit("pdfplumber eksik: pip install -r requirements.txt") from e

Tarih = date
_TAKIP = ("FATURA", "EVRAK")


def _num(s):
    if not s:
        return None
    s = s.strip().replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def _pdate(s):
    try:
        d, m, y = s.split(".")
        return date(int(y), int(m), int(d))
    except (ValueError, AttributeError):
        return None


def _extract_text(pdf_path):
    parts = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            parts.append(page.extract_text() or "")
    return "\n".join(parts)


def _totals(seg):
    """'Toplam Borç Toplam Alacak Toplam Bakiye' başlığından sonraki sayı satırı."""
    for m in re.finditer(r"Toplam Bor[cç]\s+Toplam Alacak\s+Toplam Bakiye", seg):
        nxt = seg[m.end(): m.end() + 300].lstrip()
        satir = re.match(r"([\d.,]+)\s+([\d.,]+)\s+([\d.,]+)\s*TL?\s*(Alacak|Borc|Borç)?", nxt)
        if satir:
            return _num(satir.group(1)), _num(satir.group(2)), _num(satir.group(3)), satir.group(4) or "Alacak"
    return None


def classify(intervals, n_pay):
    if n_pay < 3 or not intervals:
        return "Yetersiz veri", None
    med = median(intervals)
    if med <= 4:
        return "Günlük / çok sık", round(med, 1)
    if 5 <= med <= 9:
        return "Haftalık", round(med, 1)
    if 10 <= med <= 18:
        return "15 Günlük", round(med, 1)
    if 20 <= med <= 40:
        return "Aylık", round(med, 1)
    return "Seyrek (>1 ay)", round(med, 1)


def _satir_isle(line, odemeler, alimlar):
    m = re.match(r"(\d{1,2}\.\d{1,2}\.\d{4})\s+(.*)", line)
    if not m:
        return
    d = _pdate(m.group(1))
    kalan = m.group(2)
    kpb = kalan.find("KPB")
    if d is None or kpb < 0:
        return
    on = kalan[:kpb].strip()
    tur = re.match(r"([^\d]+)", on)
    tur = tur.group(1).strip() if tur else ""
    sayilar = [_num(x) for x in re.findall(r"[\d.]+,\d{2}", on)]
    sayilar = [x for x in sayilar if x is not None]
    if not sayilar:
        return
    ust = tur.upper()
    if any(k in ust for k in _TAKIP):
        alimlar.append(sayilar[0])
    else:
        odemeler.append((d, sayilar[0]))


def parse_cari_pdf(pdf_path):
    """PDF'i okur; cari listesi döner.

    Her cari: kod, unvan, bakiye, yon, son_odeme, periyot, ort_aralik,
    odemeler: [(tarih, tutar), ...]
    """
    txt = _extract_text(pdf_path)
    starts = [
        (m.start(), m.group(1))
        for m in re.finditer(r"Cari Kodu\s+((?:CR|ERG)[\d\-]{2,7}|\d{1,2})\b", txt)
    ]
    cariler = {}
    for i, (s, code) in enumerate(starts):
        e = starts[i + 1][0] if i + 1 < len(starts) else len(txt)
        seg = txt[s:e]
        unv = re.search(r"Ticari Unvan[ıi]?\s+(.+)", seg)
        unvan = re.sub(r"\s+", " ", unv.group(1)).strip() if unv else ""
        odemeler, alimlar = [], []
        for line in seg.splitlines():
            _satir_isle(line, odemeler, alimlar)
        t = _totals(seg)
        odemeler.sort(key=lambda x: x[0])
        iv = [(odemeler[i + 1][0] - odemeler[i][0]).days for i in range(len(odemeler) - 1)]
        iv = [x for x in iv if x > 0]
        periyot, ort = classify(iv, len(odemeler))
        if t:
            _, _, bakiye, yon = t
        else:
            alacak = sum(alimlar)
            odanan = sum(a for _, a in odemeler)
            bakiye = alacak - odanan
            yon = "Alacak" if bakiye >= 0 else "Borc"
            bakiye = abs(bakiye)
        son = odemeler[-1][0] if odemeler else None
        eski = cariler.get(code)
        if eski is None or len(odemeler) > len(eski["odemeler"]):
            cariler[code] = {
                "kod": code,
                "unvan": unvan or (eski["unvan"] if eski else ""),
                "bakiye": bakiye,
                "yon": yon,
                "son_odeme": son,
                "periyot": periyot,
                "ort_aralik": ort,
                "odemeler": odemeler,
            }
    return list(cariler.values())
