"""Cari Takip — yerel Streamlit uygulaması. Çalıştır: streamlit run app.py"""
import io
from datetime import date

import pandas as pd
import streamlit as st

import database as db
from cari_parser import parse_cari_pdf

st.set_page_config(page_title="Cari Takip", page_icon="📊", layout="wide")
db.init_db()

RENK = {"yesil": "🟢", "sari": "🟡", "kirmizi": "🔴", "gri": "⚪"}

sayfa = st.sidebar.radio(
    "Menü", ["📌 Panel", "📄 PDF İçe Aktar", "💵 Hızlı Ödeme", "🔍 Cari Detay", "✉️ Haftalık E-posta"],
)


def tl(x):
    return f"{(x or 0):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def durumlu_liste(filtre=None):
    cariler = db.tum_cariler()
    rows = []
    for c in cariler:
        if c["yon"] != "Alacak" and c["guncel_bakiye"] <= 0:
            continue
        renk, aciklama = db.durum(c)
        bek = db.beklenen_tarih(c)
        rows.append({
            "Durum": RENK[renk],
            "Kod": c["kod"],
            "Firma": c["unvan"],
            "Bakiye TL": c["guncel_bakiye"],
            "Periyot": c["periyot"],
            "Ort. Aralık (gün)": c["ort_aralik"],
            "Son Ödeme": c["son_odeme"],
            "Beklenen": bek.isoformat() if bek else "",
            "Durum Açıklama": aciklama,
        })
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    if filtre == "kirmizi":
        return df[df["Durum"] == RENK["kirmizi"]].sort_values("Bakiye TL", ascending=False)
    if filtre == "sari":
        return df[df["Durum"] == RENK["sari"]].sort_values("Bakiye TL", ascending=False)
    if filtre == "bugun":
        return df[pd.to_datetime(df["Beklenen"], errors="coerce").dt.date == date.today()]
    return df.sort_values("Bakiye TL", ascending=False)


if sayfa == "📌 Panel":
    st.title("📊 Cari Takip Paneli")
    if not db.tum_cariler():
        st.info("Henüz veri yok. Sol menüden **PDF İçe Aktar** ile cari raporunuzu yükleyin.")
        st.stop()
    k1, k2, k3, k4 = st.columns(4)
    tum = db.tum_cariler()
    toplam = sum(c["guncel_bakiye"] for c in tum if c["yon"] == "Alacak")
    k1.metric("Toplam Alacak", f"{tl(toplam)} TL")
    k1.metric(" ", f"{sum(1 for c in tum if c['yon']=='Alacak' and c['guncel_bakiye']>0)} cari")
    k2.metric("🔴 Geciken", f"{len(durumlu_liste('kirmizi'))} cari")
    k3.metric("🟡 Yaklaşıyor", f"{len(durumlu_liste('sari'))} cari")
    k4.metric("📅 Bugün Beklenen", f"{len(durumlu_liste('bugun'))} cari")

    st.subheader("🔴 Geciken Ödemeler — acil takip")
    df = durumlu_liste("kirmizi")
    if df.empty:
        st.success("Geciken ödeme yok 👍")
    else:
        st.dataframe(df, use_container_width=True, hide_index=True)
        with st.expander("✉️ Gecikenler için WhatsApp mesaj taslakları"):
            for _, r in df.iterrows():
                cari = next(c for c in tum if c["kod"] == r["Kod"])
                st.text_area(r["Kod"] + " — " + (r["Firma"] or ""), db.whatsapp_taslagi(cari), height=150, key="wa" + r["Kod"])

    st.subheader("🟡 Ödeme Günü Yaklaşanlar")
    df = durumlu_liste("sari")
    st.dataframe(df, use_container_width=True, hide_index=True) if not df.empty else st.info("Yok")

    st.subheader("📅 Bugün Beklenen Ödemeler")
    df = durumlu_liste("bugun")
    st.dataframe(df, use_container_width=True, hide_index=True) if not df.empty else st.info("Bugün beklenen ödeme yok")

    st.subheader("Tüm Cariler")
    st.dataframe(durumlu_liste(), use_container_width=True, hide_index=True)

elif sayfa == "📄 PDF İçe Aktar":
    st.title("📄 Cari Raporu İçe Aktar")
    st.write("Cari programınızdan aldığınız **Ayrıntılı Cari Hareket Raporu** PDF'ini yükleyin.")
    dosya = st.file_uploader("PDF seçin", type=["pdf"])
    if dosya and st.button("İçe Aktar"):
        with st.spinner("PDF okunuyor... (büyük raporlarda 1-2 dk sürebilir)"):
            gecici = "yuklenen_rapor.pdf"
            with open(gecici, "wb") as f:
                f.write(dosya.getvalue())
            try:
                cariler = parse_cari_pdf(gecici)
            except Exception as e:
                st.error(f"PDF okunamadı: {e}")
                st.stop()
        if not cariler:
            st.error("Cari bulunamadı. PDF metin tabanlı olmalı (taranmış resim değil).")
        else:
            db.import_pdf(cariler)
            st.success(f"{len(cariler)} cari içe aktarıldı!")
            st.dataframe(pd.DataFrame([
                {"Kod": c["kod"], "Firma": c["unvan"], "Bakiye": c["bakiye"],
                 "Periyot": c["periyot"], "Ödeme Sayısı": len(c["odemeler"])}
                for c in sorted(cariler, key=lambda x: -x["bakiye"])
            ]), use_container_width=True, hide_index=True)

elif sayfa == "💵 Hızlı Ödeme":
    st.title("💵 Hızlı Ödeme Girişi")
    tum = db.tum_cariler()
    if not tum:
        st.info("Önce PDF İçe Aktar ile carileri yükleyin.")
        st.stop()
    secim = st.selectbox(
        "Cari",
        sorted(tum, key=lambda c: (c["unvan"] or c["kod"])),
        format_func=lambda c: f"{c['kod']} — {c['unvan'] or ''} (bakiye {tl(c['guncel_bakiye'])} TL)",
    )
    st.write(f"**Mevcut bakiye:** {tl(secim['guncel_bakiye'])} TL · **Periyot:** {secim['periyot']} · "
             f"**Son ödeme:** {secim['son_odeme'] or '—'}")
    t1, t2 = st.columns(2)
    tarih = t1.date_input("Ödeme tarihi", date.today())
    tutar = t2.number_input("Tutar (TL)", min_value=0.0, step=100.0)
    if st.button("Ödemeyi Kaydet") and tutar > 0:
        db.manuel_odeme_ekle(secim["kod"], tarih, tutar)
        st.success(f"{secim['unvan'] or secim['kod']} için {tl(tutar)} TL ödeme kaydedildi.")
        st.rerun()

elif sayfa == "🔍 Cari Detay":
    st.title("🔍 Cari Detay")
    tum = db.tum_cariler()
    if not tum:
        st.info("Önce PDF İçe Aktar ile carileri yükleyin.")
        st.stop()
    secim = st.selectbox(
        "Cari",
        sorted(tum, key=lambda c: (c["unvan"] or c["kod"])),
        format_func=lambda c: f"{c['kod']} — {c['unvan'] or ''}",
    )
    renk, aciklama = db.durum(secim)
    bek = db.beklenen_tarih(secim)
    k1, k2, k3 = st.columns(3)
    k1.metric("Bakiye", f"{tl(secim['guncel_bakiye'])} TL")
    k2.metric("Periyot", secim["periyot"] or "—")
    k3.metric("Beklenen Ödeme", bek.isoformat() if bek else "—")
    st.write(f"{RENK[renk]} {aciklama}")
    st.subheader("WhatsApp Mesaj Taslağı")
    st.text_area("", db.whatsapp_taslagi(secim), height=160)
    st.subheader("Ödeme Geçmişi")
    odemeler = db.cari_odemeler(secim["kod"])
    if odemeler:
        st.dataframe(pd.DataFrame(odemeler)[["tarih", "tutar", "kaynak"]], hide_index=True)
    else:
        st.info("Ödeme kaydı yok.")

elif sayfa == "✉️ Haftalık E-posta":
    st.title("✉️ Haftalık E-posta Özeti")
    st.write("Ayarları yaptıktan sonra özeti anında gönderebilir veya README'deki yönergeyle her hafta otomatik gönderebilirsiniz.")
    st.code("python weekly_email.py", language="bash")
    st.markdown(
        "Ayarlar: `email.json` dosyasına SMTP bilgilerinizi girin:\n\n"
        "```json\n"
        '{\n  "smtp_host": "smtp.gmail.com",\n  "smtp_port": 587,\n'
        '  "kullanici": "siz@gmail.com",\n  "sifre": "UYGULAMA-SIFRESI",\n'
        '  "alici": "siz@gmail.com"\n}\n```'
    )
    st.warning("Gmail kullanıyorsanız 'Uygulama Şifresi' oluşturun (normal şifreniz çalışmaz).")
    if st.button("Şimdi Özet E-postası Gönder"):
        from weekly_email import gonder

        try:
            gonder()
            st.success("E-posta gönderildi!")
        except FileNotFoundError:
            st.error("`email.json` bulunamadı. Yukarıdaki ayarları oluşturun.")
        except Exception as e:
            st.error(f"Gönderilemedi: {e}")
