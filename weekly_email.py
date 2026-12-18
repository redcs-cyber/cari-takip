"""Haftalık gecikenler özeti e-postası. Kullanım: python weekly_email.py"""
import json
import smtplib
from datetime import date
from email.mime.text import MIMEText
from pathlib import Path

import database as db


def _tl(x):
    return f"{(x or 0):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def ozet_metni():
    cariler = db.tum_cariler()
    geciken, yaklasan = [], []
    for c in cariler:
        if c["yon"] != "Alacak" or c["guncel_bakiye"] <= 0:
            continue
        renk, aciklama = db.durum(c)
        if renk == "kirmizi":
            geciken.append((c, aciklama))
        elif renk == "sari":
            yaklasan.append((c, aciklama))
    geciken.sort(key=lambda x: -x[0]["guncel_bakiye"])
    satir = "==================================================\n"
    metin = f"CARİ TAKİP HAFTALIK ÖZET — {date.today().isoformat()}\n{satir}\n"
    metin += f"GEÇİKEN ÖDEMELER: {len(geciken)} cari\n\n"
    for c, a in geciken:
        metin += f"  {c['kod']}  {c['unvan'] or ''}\n    Bakiye: {_tl(c['guncel_bakiye'])} TL | {a} | Son ödeme: {c['son_odeme'] or '—'}\n"
    metin += f"\nÖDEME GÜNÜ YAKLAŞANLAR: {len(yaklasan)} cari\n\n"
    for c, a in yaklasan:
        metin += f"  {c['kod']}  {c['unvan'] or ''} — {_tl(c['guncel_bakiye'])} TL ({c['periyot']})\n"
    if not geciken:
        metin += "  Geçiken ödeme yok 👍\n"
    return metin


def gonder():
    ayar = json.loads((Path(__file__).parent / "email.json").read_text(encoding="utf-8"))
    metin = ozet_metni()
    msg = MIMEText(metin, "plain", "utf-8")
    msg["Subject"] = f"Cari Takip Haftalık Özet — {date.today().isoformat()}"
    msg["From"] = ayar["kullanici"]
    msg["To"] = ayar["alici"]
    with smtplib.SMTP(ayar["smtp_host"], ayar["smtp_port"]) as s:
        s.starttls()
        s.login(ayar["kullanici"], ayar["sifre"])
        s.send_message(msg)
    return metin


if __name__ == "__main__":
    db.init_db()
    print(ozet_metni())
    if (Path(__file__).parent / "email.json").exists():
        gonder()
        print("\nE-posta gönderildi.")
    else:
        print("\nemail.json olmadığı için e-posta gönderilmedi (yalnızca özet yazdırıldı).")
