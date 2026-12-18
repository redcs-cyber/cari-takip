"""SQLite veri katmanı."""
import sqlite3
from datetime import date, timedelta
from pathlib import Path

DB_PATH = Path(__file__).parent / "cariler.db"

PERIYOT_GUN = {
    "Haftalık": 7,
    "15 Günlük": 15,
    "Aylık": 30,
    "Günlük / çok sık": 1,
}


def conn():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    return c


def init_db():
    with conn() as c:
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS cariler (
                kod TEXT PRIMARY KEY,
                unvan TEXT,
                pdf_bakiye REAL,
                yon TEXT,
                son_odeme TEXT,
                periyot TEXT,
                ort_aralik REAL,
                guncelleme TEXT
            );
            CREATE TABLE IF NOT EXISTS odemeler (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cari_kod TEXT,
                tarih TEXT,
                tutar REAL,
                kaynak TEXT,
                FOREIGN KEY (cari_kod) REFERENCES cariler(kod)
            );
            """
        )


def import_pdf(cariler):
    """Parser çıktısını veritabanına yazar. Aynı cari tekrar gelirse günceller."""
    today = date.today().isoformat()
    with conn() as c:
        for cari in cariler:
            c.execute(
                "INSERT INTO cariler (kod, unvan, pdf_bakiye, yon, son_odeme, periyot, ort_aralik, guncelleme) "
                "VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(kod) DO UPDATE SET unvan=excluded.unvan, "
                "pdf_bakiye=excluded.pdf_bakiye, yon=excluded.yon, son_odeme=excluded.son_odeme, "
                "periyot=excluded.periyot, ort_aralik=excluded.ort_aralik, guncelleme=excluded.guncelleme",
                (
                    cari["kod"],
                    cari["unvan"],
                    cari["bakiye"],
                    cari["yon"],
                    cari["son_odeme"].isoformat() if cari["son_odeme"] else None,
                    cari["periyot"],
                    cari["ort_aralik"],
                    today,
                ),
            )
            c.execute("DELETE FROM odemeler WHERE cari_kod=? AND kaynak='pdf'", (cari["kod"],))
            c.executemany(
                "INSERT INTO odemeler (cari_kod, tarih, tutar, kaynak) VALUES (?,?,?, 'pdf')",
                [(cari["kod"], d.isoformat(), a) for d, a in cari["odemeler"]],
            )


def manuel_odeme_ekle(kod, tarih, tutar):
    with conn() as c:
        c.execute(
            "INSERT INTO odemeler (cari_kod, tarih, tutar, kaynak) VALUES (?,?,?, 'manuel')",
            (kod, tarih.isoformat(), float(tutar)),
        )
        row = c.execute("SELECT son_odeme FROM cariler WHERE kod=?", (kod,)).fetchone()
        eski = date.fromisoformat(row["son_odeme"]) if row and row["son_odeme"] else None
        yeni = max(eski, tarih) if eski else tarih
        c.execute("UPDATE cariler SET son_odeme=? WHERE kod=?", (yeni.isoformat(), kod))
        _periyot_guncelle(c, kod)


def _periyot_guncelle(c, kod):
    from cari_parser import classify

    rows = c.execute(
        "SELECT tarih FROM odemeler WHERE cari_kod=? ORDER BY tarih", (kod,)
    ).fetchall()
    dates = [date.fromisoformat(r["tarih"]) for r in rows]
    iv = [(dates[i + 1] - dates[i]).days for i in range(len(dates) - 1)]
    iv = [x for x in iv if x > 0]
    periyot, ort = classify(iv, len(dates))
    c.execute("UPDATE cariler SET periyot=?, ort_aralik=? WHERE kod=?", (periyot, ort, kod))


def tum_cariler():
    with conn() as c:
        rows = c.execute("SELECT * FROM cariler ORDER BY unvan").fetchall()
        manuel = {
            r["cari_kod"]: r["toplam"]
            for r in c.execute(
                "SELECT cari_kod, SUM(tutar) toplam FROM odemeler WHERE kaynak='manuel' GROUP BY cari_kod"
            ).fetchall()
        }
    out = []
    for r in rows:
        d = dict(r)
        d["manuel_toplam"] = manuel.get(d["kod"], 0.0)
        d["guncel_bakiye"] = max(0.0, (d["pdf_bakiye"] or 0) - d["manuel_toplam"])
        out.append(d)
    return out


def cari_odemeler(kod):
    with conn() as c:
        return [dict(r) for r in c.execute(
            "SELECT * FROM odemeler WHERE cari_kod=? ORDER BY tarih DESC", (kod,)
        ).fetchall()]


def beklenen_tarih(cari, bugun=None):
    """Periyoda göre sıradaki beklenen ödeme tarihi."""
    bugun = bugun or date.today()
    if not cari["son_odeme"]:
        return None
    son = date.fromisoformat(cari["son_odeme"])
    gun = PERIYOT_GUN.get(cari["periyot"])
    if not gun:
        return None
    beklenen = son + timedelta(days=gun)
    while beklenen <= son:
        beklenen += timedelta(days=gun)
    return beklenen


def durum(cari, bugun=None):
    """(renk, aciklama) — yesil: düzenli, sari: yaklaşıyor, kirmizi: geciken."""
    bugun = bugun or date.today()
    if not cari["son_odeme"]:
        return "gri", "Ödeme hareketi yok"
    son = date.fromisoformat(cari["son_odeme"])
    gecen = (bugun - son).days
    gun = PERIYOT_GUN.get(cari["periyot"])
    if not gun:
        if gecen > 40:
            return "kirmizi", f"{gecen} gündür ödeme yok"
        return "gri", cari["periyot"]
    if gecen > gun + 3:
        return "kirmizi", f"{gecen - gun} gün gecikmeli ({gecen} gündür ödeme yok)"
    if gecen > gun - 3:
        return "sari", "Ödeme günü yaklaşıyor"
    return "yesil", "Düzenli"


def whatsapp_taslagi(cari, firma_adi="ERGÜN OTO YEDEK PARÇA"):
    def tl(x):
        return f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

    return (
        f"Sayın {cari['unvan'] or cari['kod']},\n\n"
        f"{cari['son_odeme'] or '—'} tarihinden bu yana ödeme kaydımız güncellenmedi. "
        f"Hesabınızda {tl(cari['guncel_bakiye'])} TL bakiye görünmektedir.\n\n"
        f"Ödemenizin bilgilerine ulaşamadıysak özür dileriz; ödeme dekontunuzu paylaşmanızı rica ederiz.\n\n"
        f"Saygılarımızla,\n{firma_adi}"
    )
