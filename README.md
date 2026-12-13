# 🎓 YTÜ Asistanı

Yönetmelik, akademik takvim, staj esasları gibi okul belgelerini okuyup öğrencilerin
sorularını **kaynağıyla birlikte** cevaplayan bir chatbot. Maliyeti 0 TL.

## Nasıl çalışıyor?

```
 docs/ içindeki PDF, Word, Excel
        │  1. Metni çıkar, ~1000 karakterlik parçalara böl
        ▼
 Embedding modeli (yerel, ücretsiz)  ──►  index/  (parçalar + vektörler)
                                             │
 Öğrencinin sorusu ─┬─► vektör arama (anlam) ─┐
                    └─► BM25 (anahtar kelime) ─┴─► 2. İkisini birleştir, en iyi 6 parça
                                             │
     Soru yemekle ilgiliyse ──► sks.yildiz.edu.tr'den güncel menü (canlı)
                                             │
                                             ▼
                          3. Gemini: "Bugün 14 Aralık Pazartesi. Sadece bu parçalara
                                      dayanarak cevapla, kaynağını [1] diye göster"
                                             │
                                             ▼
                          Cevap + Kaynaklar (dosya adı, sayfa no)
```

Bu yönteme **RAG** (Retrieval-Augmented Generation) denir. Model belgeleri ezberlemiyor,
her soruda ilgili sayfaları bulup onlara bakarak cevap veriyor. Bu yüzden belge eklemek
için modeli yeniden eğitmek gerekmez, PDF'i `docs/` klasörüne atmak yeterlidir.

| Parça | Ne kullanılıyor | Ücret |
|---|---|---|
| Arayüz | Streamlit | Ücretsiz |
| Embedding | `multilingual-e5-small`, sıkıştırılmış ONNX sürümü (Türkçe destekli, PyTorch gerekmez) | Ücretsiz, kota yok |
| Vektör arama | numpy (ayrı bir veritabanı gerekmez) | Ücretsiz |
| Anahtar kelime arama | BM25, kendi yazdığımız ~80 satır (ek paket yok) | Ücretsiz |
| Yemek menüsü | YTÜ SKS sitesinin menü servisi, 3 saatte bir yenilenir | Ücretsiz |
| Cevap üretme | Google Gemini API (`gemini-3.5-flash`, yedek: `flash-lite`) | Ücretsiz katman |
| Yayınlama | Streamlit Community Cloud | Ücretsiz |

## Proje yapısı

```
streamlit_app.py    Streamlit arayüzü (Streamlit Cloud bunu çalıştırır)
build_index.py      İndeksi oluşturur ve arama kalitesini test eder
index/              Hazır arama indeksi (sunucu belgeleri yeniden okumasın diye repoda)
asistan/
  config.py         Tüm ayarlar (ortam değişkeniyle değiştirilebilir)
  loader.py         PDF/Word/Excel/TXT/MD okuma ve parçalara bölme
  index.py          Embedding, kaydetme/yükleme, vektör + hibrit arama
  bm25.py           Anahtar kelime araması (BM25) ve sonuçları birleştirme (RRF)
  canli.py          Canlı kaynaklar: SKS yemek menüsü
  rag.py            Prompt, Gemini çağrısı, kaynak gösterme, hata mesajları
docs/               ← Belgeleri buraya koyun
tests/              Testler (internet ve API anahtarı gerektirmez)
```

## 1. Gemini API anahtarı al (ücretsiz)

1. https://aistudio.google.com/apikey adresine Google hesabınla gir.
2. **Create API key** butonuna bas ve anahtarı kopyala.
3. Kredi kartı **istemez**. Ücretsiz katmanda limit dolarsa uygulama "yarın tekrar dene"
   der, fatura çıkmaz. Güncel limitleri AI Studio'daki rate limit sayfasından görebilirsin.

> Anahtarı kimseyle paylaşma, GitHub'a veya koda yazma. Bilgisayarda `.env` dosyasına,
> Streamlit Cloud'da "Secrets" bölümüne ekle.

## 2. Belgeleri topla

Desteklenen formatlar: **PDF, Word (.docx), Excel (.xlsx), TXT, MD**. YTÜ belgelerinin
çoğu Word ve Excel olduğu için bunlar da destekleniyor.

Aşağıdaki belgelerle denendi ve çalışıyor (Aralık 2026). Linkler YTÜ Öğrenci İşleri'nin
[Mevzuat](https://ogi.yildiz.edu.tr/mevzuat) ve [Akademik Takvim](https://ogi.yildiz.edu.tr/akademik-takvim)
sayfalarından alındı. Belgeler güncellenince link değişebilir, o zaman bu sayfalardan yenisini bulun.

| Önerilen dosya adı | Belge | Link |
|---|---|---|
| `yonetmelik-onlisans-lisans.pdf` | YTÜ Önlisans ve Lisans Eğitim-Öğretim Yönetmeliği | [mevzuat.gov.tr](https://www.mevzuat.gov.tr/mevzuat?MevzuatNo=15812&MevzuatTur=8&MevzuatTertip=5) (sayfadaki PDF ikonu) |
| `akademik-takvim-2026-2027.xlsx` | 2026-2027 Akademik Takvim | [indir](https://ogi.yildiz.edu.tr/sites/ogi.yildiz.edu.tr/files/ytu-2026-2027-ytu-egitim-ogretim-yili-akademik-takvimi.xlsx) |
| `sinav-yonergesi.docx` | YÖ-075 Sınav Yönergesi | [indir](https://kalite.yildiz.edu.tr/media/files/Y%C3%96-075-YT%C3%9C%20S%C4%B1nav%20Y%C3%B6nergesi.docx) |
| `ders-kayit-esaslari.docx` | DD-125 Ders Kayıt Esasları | [indir](https://kalite.yildiz.edu.tr/media/files/DD-125-YT%C3%9C%20Ders%20Kay%C4%B1t%20Esaslar%C4%B1.docx) |
| `cift-anadal-yan-dal-yonergesi-2026.pdf` | Geçiş ile Çift Anadal ve Yan Dal Yönergesi (2026) | [indir](https://ogi.yildiz.edu.tr/sites/ogi.yildiz.edu.tr/files/ytu-lisans-duzeyindeki-programlar-icin-gecis-ile-cift-anadal-ve-yan-dal-yonergesi-2026.pdf) |
| `staj-yonergesi.docx` | YÖ-103 Staj Yönergesi (**.doc olarak iniyor, .docx'e çevirin**) | [indir](https://kalite.yildiz.edu.tr/media/files/Y%C3%96-103-YTU%CC%88%20Staj%20Yo%CC%88nergesi(1).doc) |
| `bitirme-calismasi-ilkeleri.docx` | DD-022 Lisans Bitirme Çalışması İlkeleri | [indir](https://kalite.yildiz.edu.tr/media/files/DD-022-YT%C3%9C%20Lisans%20%C3%96%C4%9Fretimi%20Bitirme%20%C3%87al%C4%B1%C5%9Fmas%C4%B1%20%C4%B0lkeleri.docx) |
| `sinav-sonuclarina-itiraz-esaslari.docx` | DD-042 Sınav Sonuçlarına İtiraz Esasları | [indir](https://kalite.yildiz.edu.tr/media/files/DD-042-S%C4%B1nav%20Sonu%C3%A7lar%C4%B1na%20Yap%C4%B1lacak%20%C4%B0tirazlar%20%C4%B0le%20%C4%B0lgili%20Esaslar.docx) |

Mevzuat sayfasında yaz okulu, mazeret sınavı, yatay geçiş gibi daha fazla belge var, onları da ekleyebilirsiniz.

İpuçları:
- **Eski Word (.doc) dosyaları okunamaz.** Word'de açıp "Farklı Kaydet → .docx" yapın.
  Mac'te terminalden de olur: `textutil -convert docx dosya.doc`. `build_index.py`
  okunamayan dosyaları listeler.
- Excel'deki **gizli sayfalar atlanır.** YTÜ takviminde eski yıllara ait gizli sayfalar var,
  bunlar cevaplara karışmasın diye böyle yapıldı.
- Dosya adları cevaplarda kaynak olarak görünür, bu yüzden anlaşılır isimler verin.
- **Taranmış (fotoğraf) PDF'lerden metin çıkmaz.** `build_index.py` bunları
  "⚠️ metin çıkmadı" diye uyarır.
- Alt klasörler de okunur (`docs/staj/...` gibi).

## 3. Bilgisayarında çalıştır

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

İndeksi oluştur ve aramanın doğru parçaları bulduğunu kontrol et (Gemini'ye sormaz, kota harcamaz):

```bash
python build_index.py --ara "ders bırakma son gün"
```

Anahtarı proje klasöründe `.env` adlı bir dosyaya yaz (bu dosya git'e gönderilmez):

```
GEMINI_API_KEY=buraya-anahtarin
```

Uygulamayı başlat:

```bash
streamlit run streamlit_app.py
```

Tarayıcıda http://localhost:8501 adresi kendiliğinden açılır.

İlk çalıştırmada embedding modeli (~120 MB) bir kez indirilir. Sonraki açılışlarda
belgeler değişmediyse indeks diskten yüklenir, değiştiyse kendiliğinden yeniden oluşturulur.

## 4. Herkese açık yayınla (Streamlit Community Cloud, ücretsiz)

> Neden Hugging Face değil: 2026 ortasından beri Hugging Face, Gradio uygulamalarını
> ücretsiz planda çalıştırmıyor (PRO abonelik istiyor).

Streamlit Cloud uygulamayı doğrudan GitHub reposundan çalıştırır. Repoya yeni kod
gönderdiğinizde site kendiliğinden güncellenir.

1. https://share.streamlit.io adresine **GitHub hesabınla** gir (repo hangi hesaptaysa onunla).
   İlk girişte Streamlit'in GitHub reposuna erişmesine izin ver; repo gizliyse bu şart.
2. **Create app → Deploy a public app from GitHub** (ya da "Yup, I have an app"):
   - Repository: `kullanici/ytu-asistan`
   - Branch: `main`
   - Main file path: `streamlit_app.py`
   - App URL: istediğin adı seç (ör. `ytu-asistan`)
3. **Advanced settings**:
   - Python version: **3.12**
   - Secrets kutusuna şunu yaz:
     ```
     GEMINI_API_KEY = "buraya-anahtarin"
     ```
4. **Deploy** de. İlk kurulum birkaç dakika sürer. Link `https://<ad>.streamlit.app` olur.

Bilmen gerekenler:
- Uygulama bir süre kullanılmazsa uykuya geçer. Sonraki ziyarette "uyandır" butonuyla
  1-2 dakikada açılır.
- Uygulamayı kimlerin görebileceğini sağ alttaki **Share** menüsünden ayarlarsın: sadece
  davet ettiklerin ya da herkese açık. Gizli repo olsa bile uygulama herkese açık yapılabilir,
  bu durumda kod görünmez, sadece sohbet ekranı görünür.
- Ücretsiz planda bellek sınırlı (yaklaşık 1 GB). Uygulama hazır indeksle yaklaşık 500 MB
  kullanıyor, bu yüzden `index/` klasörü repoda duruyor.

**Belge eklerken:** Yeni belgeyi `docs/` klasörüne koy, bilgisayarda
`python build_index.py` çalıştır, sonra `docs/` ve `index/` klasörlerini GitHub'a gönder.
İndeksi bilgisayarda hazırlamak, sunucunun bellek sınırına takılmasını önler.

## Ayarlar

Hepsi ortam değişkeniyle, `.env` dosyasıyla ya da Streamlit Cloud'da "Secrets" bölümünden değiştirilebilir:

| Değişken | Varsayılan | Açıklama |
|---|---|---|
| `GEMINI_API_KEY` | — | **Zorunlu.** Gemini API anahtarı |
| `GEMINI_MODEL` | `gemini-3.5-flash,gemini-3.5-flash-lite` | Gemini modelleri, öncelik sırasıyla. İlki kaldırılmışsa ya da kotası dolduysa sıradakine geçer |
| `EMBED_MODEL` | `Xenova/multilingual-e5-small` | Daha iyi arama için `Xenova/multilingual-e5-base` (daha yavaş, daha çok bellek) |
| `TOP_K` | `6` | Her soruda modele gönderilen parça sayısı |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `1000` / `200` | Parça boyutu ve örtüşme (karakter) |
| `DOCS_DIR` / `INDEX_DIR` | `docs` / `index` | Klasör yolları |
| `MENU_AKTIF` | `1` | `0` yaparsanız yemek menüsü hiç çekilmez |
| `MENU_GUN` | `7` | Bugünden itibaren kaç günlük menü gösterilsin |
| `MENU_YENILEME_DK` | `180` | Menü siteden kaç dakikada bir yeniden çekilsin |

## Arama nasıl seçiliyor? (ölçüm)

Gerçek YTÜ belgeleriyle 13 soruda, cevabı içeren parçanın kaçıncı sırada bulunduğu
ölçüldü (Aralık 2026). Modele ilk 6 parça gidiyor.

| Yöntem | İlk 6'da | İlk sırada | Zayıf olduğu yer |
|---|---|---|---|
| Sadece vektör arama | 12/13 | 9/13 | "Yönetmeliğin 30. maddesi" → 11. sırada |
| Hibrit (vektör + BM25) | **13/13** | 8/13 | — ("30. madde" 3., "Madde 24" 1. sırada) |

Madde numaraları için ayrıca "MADDE 30" ile "30. maddesi" aynı kabul ediliyor.
Yeni belge ya da yöntem eklediğinizde bu ölçümü tekrarlamanız iyi olur
(bkz. Geliştirme fikirleri → Değerlendirme seti).

## Testler

```bash
python -m pytest
```

Testler gerçek model indirmez ve Gemini'ye istek atmaz, saniyeler içinde biter.

## Geliştirme fikirleri (ekip için görev listesi)

- [ ] **Değerlendirme seti:** 30-50 gerçek öğrenci sorusu ve doğru cevapları. Her
      değişiklikten sonra kaç tanesini doğru bildiğini ölçün. AR-GE sunumunda en çok
      işe yarayacak şey budur.
- [ ] Cevaplara 👍/👎 butonu ekleyip (`st.feedback`) yanlış cevapları toplayın ve düzeltin.
- [ ] Taranmış PDF'ler için OCR desteği (ör. `pytesseract`).
- [x] Yemekhane menüsünü siteden otomatik çekme (`asistan/canli.py`).
- [x] Hibrit arama: vektör + BM25 (`asistan/bm25.py`).
- [ ] Başka canlı kaynaklar: duyurular, ring servisi saatleri, kütüphane çalışma saatleri.
      `canli.py`'deki `FoodMenu` örnek alınarak eklenebilir.
- [ ] Telegram veya Discord botu olarak da yayınlama.
