import streamlit as st
import pandas as pd
import sqlite3
import re
from datetime import datetime

conn = sqlite3.connect('restoran.db', check_same_thread=False)
c = conn.cursor()

c.execute('''CREATE TABLE IF NOT EXISTS menu (urun TEXT, fiyat REAL)''')
c.execute('''CREATE TABLE IF NOT EXISTS satislar (tarih TEXT, masa INTEGER, urun TEXT, adet INTEGER, tutar REAL)''')
c.execute('''CREATE TABLE IF NOT EXISTS stok (tarih TEXT, saat TEXT, islem TEXT, malzeme TEXT, miktar REAL, birim_fiyat REAL, toplam_tutar REAL)''')
conn.commit()

c.execute("SELECT COUNT(*) FROM menu")
if c.fetchone()[0] == 0:
    baslangic_menu = pd.DataFrame({
        "urun": ["tavuk pilav", "karışık tost", "Kaşarlı Tost", "çorba"],
        "fiyat": [100.0, 100.0, 80.0, 60.0]
    })
    baslangic_menu.to_sql('menu', conn, if_exists='append', index=False)

menu_df = pd.read_sql("SELECT urun AS Ürün, fiyat AS Fiyat FROM menu", conn)

st.sidebar.title("📌 Navigasyon")
sayfa = st.sidebar.radio("Gitmek istediğiniz sayfa:", ["Sipariş Ekranı", "Menü Yönetimi", "Stok Yönetimi", "Satış Analizi"])

if 'siparisler' in st.session_state:
    pass
else:
    st.session_state['siparisler'] = []

if 'siparis_sayaci' in st.session_state:
    pass
else:
    st.session_state['siparis_sayaci'] = 1

if sayfa == "Sipariş Ekranı":
    st.markdown("<h2 style='text-align: center; color: #FF4B4B;'>🍔 Restoran Kasa Sistemi</h2>", unsafe_allow_html=True)
    st.markdown("")

    st.markdown("### 📝 Yeni Sipariş Oluştur")
    if len(menu_df) > 0:
        col1, col2 = st.columns(2)
        secilen_urun = col1.selectbox("🍽️ Ürün Seç", menu_df["Ürün"])
        adet = col2.number_input("🔢 Adet", min_value=1, value=1)
        
        col3, col4 = st.columns(2)
        masa_no = col3.number_input("🪑 Masa Numarası", min_value=1, value=1)
        siparis_notu = col4.text_area("✍️ Sipariş Notu")

        urun_fiyati = menu_df.loc[menu_df["Ürün"] == secilen_urun, "Fiyat"].values[0]
        toplam_fiyat = urun_fiyati * adet

        st.info(f"💰 Bu Siparişin Tutarı: {toplam_fiyat:.2f} TL")

        if st.button("✅ Siparişi Masaya Ekle", use_container_width=True):
            siparis_saati = datetime.now().strftime("%H:%M:%S")
            yeni_siparis = {
                "ID": st.session_state['siparis_sayaci'],
                "Saat": siparis_saati,
                "Masa": masa_no,
                "Ürün": secilen_urun,
                "Adet": adet,
                "Not": siparis_notu,
                "Tutar": toplam_fiyat
            }
            st.session_state['siparisler'].append(yeni_siparis)
            st.session_state['siparis_sayaci'] = st.session_state['siparis_sayaci'] + 1
            st.success("Sipariş başarıyla eklendi!")
        else:
            pass
    else:
        st.warning("Menüde hiç ürün yok, lütfen önce ürün ekleyin.")

    st.markdown("### 📋 Aktif Masalar ve Siparişler")

    if len(st.session_state['siparisler']) > 0:
        siparis_df = pd.DataFrame(st.session_state['siparisler'])
        st.dataframe(siparis_df, use_container_width=True)
        
        st.markdown("#### 🧾 Masa Toplam Borçları")
        masa_hesaplari = siparis_df.groupby("Masa")["Tutar"].sum().reset_index()
        st.dataframe(masa_hesaplari, use_container_width=True)
        
        st.markdown("#### ❌ Sipariş İptal Et")
        iptal_edilecek_id = st.selectbox("İptal Edilecek Sipariş ID", siparis_df["ID"])
        if st.button("🗑️ Seçili Siparişi Sil"):
            yeni_liste = []
            for siparis in st.session_state['siparisler']:
                if siparis["ID"] == iptal_edilecek_id:
                    pass
                else:
                    yeni_liste.append(siparis)
            st.session_state['siparisler'] = yeni_liste
            st.success("Sipariş silindi!")
            st.rerun()
        else:
            pass
    else:
        st.info("Şu an bekleyen aktif sipariş bulunmuyor.")

    st.markdown("### 💳 Hesap Kapatma")
    kapatilacak_masa = st.number_input("Kapatılacak Masa Numarası", min_value=1, value=1, key="kapat_masa")

    if st.button("💸 Masanın Hesabını Kapat", use_container_width=True):
        if len(st.session_state['siparisler']) > 0:
            kapatilan_siparisler = []
            kalan_siparisler = []
            
            for siparis in st.session_state['siparisler']:
                if siparis["Masa"] == kapatilacak_masa:
                    kapatilan_siparisler.append(siparis)
                else:
                    kalan_siparisler.append(siparis)
            
            if len(kapatilan_siparisler) > 0:
                kapatilan_df = pd.DataFrame(kapatilan_siparisler)
                
                db_satislar = pd.DataFrame({
                    "tarih": datetime.now().strftime("%Y-%m-%d"),
                    "masa": kapatilan_df["Masa"],
                    "urun": kapatilan_df["Ürün"],
                    "adet": kapatilan_df["Adet"],
                    "tutar": kapatilan_df["Tutar"]
                })
                db_satislar.to_sql('satislar', conn, if_exists='append', index=False)
                
                stok_hareketleri = []
                anlik_tarih = datetime.now().strftime("%Y-%m-%d")
                anlik_saat = datetime.now().strftime("%H:%M:%S")

                for index, row in kapatilan_df.iterrows():
                    urun_adi_kucuk = str(row["Ürün"]).lower()
                    adet_miktari = row["Adet"]

                    # Daima baş harfi büyük olan temiz kelimeler kullanıyoruz
                    if "karışık" in urun_adi_kucuk and "tost" in urun_adi_kucuk:
                        stok_hareketleri.append({"tarih": anlik_tarih, "saat": anlik_saat, "islem": "Çıkış (Otomatik Satış)", "malzeme": "Peynir", "miktar": 0.05 * adet_miktari, "birim_fiyat": 0.0, "toplam_tutar": 0.0})
                        stok_hareketleri.append({"tarih": anlik_tarih, "saat": anlik_saat, "islem": "Çıkış (Otomatik Satış)", "malzeme": "Sucuk", "miktar": 0.05 * adet_miktari, "birim_fiyat": 0.0, "toplam_tutar": 0.0})
                    elif "kaşarlı" in urun_adi_kucuk and "tost" in urun_adi_kucuk:
                        stok_hareketleri.append({"tarih": anlik_tarih, "saat": anlik_saat, "islem": "Çıkış (Otomatik Satış)", "malzeme": "Peynir", "miktar": 0.05 * adet_miktari, "birim_fiyat": 0.0, "toplam_tutar": 0.0})

                if len(stok_hareketleri) > 0:
                    otomatik_stok_df = pd.DataFrame(stok_hareketleri)
                    otomatik_stok_df.to_sql('stok', conn, if_exists='append', index=False)
                    
            st.session_state['siparisler'] = kalan_siparisler
            st.success("Masa hesabı başarıyla kapatıldı!")
            st.rerun()
        else:
            st.warning("Kapatılacak aktif sipariş yok.")
    else:
        pass

elif sayfa == "Menü Yönetimi":
    st.markdown("<h2 style='color: #008B8B;'>⚙️ Menü Yönetimi Ekranı</h2>", unsafe_allow_html=True)
    st.dataframe(menu_df, use_container_width=True)

    st.markdown("#### ➕ Yeni Ürün Ekle")
    col_urun, col_fiyat = st.columns(2)
    yeni_urun_adi = col_urun.text_input("Yeni Ürün Adı")
    yeni_urun_fiyati = col_fiyat.number_input("Yeni Ürün Fiyatı", min_value=1)

    if st.button("Menüye Ekle", use_container_width=True):
        c.execute("INSERT INTO menu (urun, fiyat) VALUES (?, ?)", (yeni_urun_adi, yeni_urun_fiyati))
        conn.commit()
        st.success("Ürün başarıyla menüye eklendi!")
        st.rerun()
    else:
        pass

    st.markdown("#### 🗑️ Ürün Sil")
    silinecek_urun = st.selectbox("Silinecek Ürünü Seç", menu_df["Ürün"], key="sil_sec")
    if st.button("Menüden Sil", use_container_width=True):
        c.execute("DELETE FROM menu WHERE urun=?", (silinecek_urun,))
        conn.commit()
        st.success("Ürün menüden kaldırıldı!")
        st.rerun()
    else:
        pass

    st.markdown("#### 🔄 Fiyat Güncelle")
    guncellenecek_urun = st.selectbox("Fiyatı Güncellenecek Ürünü Seç", menu_df["Ürün"], key="guncelle_sec")
    yeni_fiyat = st.number_input("Yeni Fiyatı Gir", min_value=1, key="yeni_fiyat_gir")
    if st.button("Fiyatı Güncelle", use_container_width=True):
        c.execute("UPDATE menu SET fiyat=? WHERE urun=?", (yeni_fiyat, guncellenecek_urun))
        conn.commit()
        st.success("Ürünün fiyatı güncellendi!")
        st.rerun()
    else:
        pass

elif sayfa == "Stok Yönetimi":
    st.markdown("<h2 style='color: #8B4513;'>📦 Stok Yönetimi Ekranı</h2>", unsafe_allow_html=True)
    
    st.markdown("#### 📥 Yeni Stok Hareketi")
    col_islem, col_malzeme = st.columns(2)
    islem_turu = col_islem.selectbox("İşlem Türü", ["Giriş (Alım)", "Çıkış (Kullanım/Fire)", "Çıkış (Otomatik Satış)"])
    
    # Kullanıcı küçük harf ya da boşluklu yazsa bile baş harfi büyük (Title) hale getiriyoruz
    malzeme_adi = col_malzeme.text_input("Ürün / Malzeme Adı (Örn: Peynir, Sucuk)").strip().title()
    
    col_miktar, col_birim_fiyat = st.columns(2)
    miktar = col_miktar.number_input("Miktar (kg)", min_value=0.01, value=1.0, step=0.1)
    birim_fiyat = col_birim_fiyat.number_input("Birim Fiyat (TL)", min_value=0.0, value=0.0, step=0.5)
    
    hareket_tutari = miktar * birim_fiyat
    st.info(f"Hesaplanan Tutar: {hareket_tutari:.2f} TL")
    
    if st.button("Hareketi Kaydet", use_container_width=True):
        anlik_tarih = datetime.now().strftime("%Y-%m-%d")
        anlik_saat = datetime.now().strftime("%H:%M:%S")
        
        c.execute("INSERT INTO stok (tarih, saat, islem, malzeme, miktar, birim_fiyat, toplam_tutar) VALUES (?, ?, ?, ?, ?, ?, ?)", 
                  (anlik_tarih, anlik_saat, islem_turu, malzeme_adi, miktar, birim_fiyat, hareket_tutari))
        conn.commit()
        st.success("Stok hareketi başarıyla kaydedildi!")
        st.rerun()
    else:
        pass
        
    st.markdown("#### 📊 Mevcut Stok Durumu")
    stok_df = pd.read_sql("SELECT * FROM stok", conn)
    
    if len(stok_df) > 0:
        # GEÇMİŞ HATALARI VE KÜÇÜK HARFLERİ TEMİZLEYİP BİRLEŞTİREN FİLTRE
        stok_df["malzeme"] = stok_df["malzeme"].str.replace(r"\s*\(kg\)", "", case=False, regex=True)
        stok_df["malzeme"] = stok_df["malzeme"].str.strip().str.title()
        
        stok_durumu = []
        urunler = stok_df["malzeme"].unique()
        
        for u in urunler:
            urun_df = stok_df[stok_df["malzeme"] == u].copy()
            girisler = urun_df[urun_df["islem"].str.contains("Giriş", na=False)]["miktar"].sum()
            cikislar = urun_df[urun_df["islem"].str.contains("Çıkış", na=False)]["miktar"].sum()
            
            kalan = girisler - cikislar
            stok_durumu.append({"Ürün/Malzeme": u, "Kalan Miktar (kg)": f"{kalan:.2f}"})
            
        if len(stok_durumu) > 0:
            mevcut_stok_df = pd.DataFrame(stok_durumu)
            st.dataframe(mevcut_stok_df, use_container_width=True)
        else:
            pass
            
        st.markdown("#### 📝 Stok Hareketleri Geçmişi")
        st.dataframe(stok_df, use_container_width=True)
        
        giris_df = stok_df[stok_df["islem"].str.contains("Giriş", na=False)]
        toplam_gider = giris_df["toplam_tutar"].sum()
        st.warning(f"🔻 Toplam Stok Alım Gideri: {toplam_gider:.2f} TL")
    else:
        st.info("Henüz kaydedilmiş stok hareketi yok.")

elif sayfa == "Satış Analizi":
    st.markdown("<h2 style='color: #4B0082;'>📈 Satış Analizi Ekranı</h2>", unsafe_allow_html=True)
    
    df_satis = pd.read_sql("SELECT tarih AS Tarih, urun AS Ürün, adet AS Adet, tutar AS Tutar FROM satislar", conn)
    
    if len(df_satis) > 0:
        st.markdown("#### 📅 Günlük Satış Özeti")
        gunluk_ciro = df_satis.groupby("Tarih")["Tutar"].sum().reset_index()
        st.dataframe(gunluk_ciro, use_container_width=True)
        st.bar_chart(gunluk_ciro.set_index("Tarih"))
        
        st.markdown("#### 📆 Aylık Satış Analizi")
        df_satis["Ay"] = df_satis["Tarih"].str.slice(0, 7)
        aylik_ciro = df_satis.groupby("Ay")["Tutar"].sum().reset_index()
        st.dataframe(aylik_ciro, use_container_width=True)
        st.bar_chart(aylik_ciro.set_index("Ay"))
        
        st.markdown("#### 📊 Genel Ürün Satış İstatistikleri")
        urun_satis = df_satis.groupby("Ürün")["Adet"].sum().reset_index()
        st.bar_chart(urun_satis.set_index("Ürün"))
    else:
        st.info("Henüz analiz edilecek satış verisi bulunmuyor.")