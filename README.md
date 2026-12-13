---
title: YTÜ Asistanı
emoji: 🎓
colorFrom: blue
colorTo: indigo
sdk: gradio
sdk_version: 6.33.0
app_file: app.py
pinned: false
---

# 🎓 YTÜ Asistanı

Yönetmelik, akademik takvim, staj esasları gibi okul belgelerini okuyup öğrencilerin
sorularını **kaynağıyla birlikte** cevaplayan bir chatbot. Maliyeti 0 TL.

## Nasıl çalışıyor?

```
 docs/ içindeki PDF'ler
        │  1. Metni çıkar, ~1000 karakterlik parçalara böl
        ▼
 Embedding modeli (yerel, ücretsiz)  ──►  index/  (parçalar + vektörler)
                                             │
 Öğrencinin sorusu ──► vektöre çevir ──► 2. En yakın 6 parçayı bul
                                             │
                                             ▼
                          3. Gemini: "Sadece bu parçalara dayanarak cevapla,
                                      her bilginin kaynağını [1] diye göster"
                                             │
                                             ▼
                          Cevap + Kaynaklar (dosya adı, sayfa no)
```

Bu yönteme **RAG** (Retrieval-Augmented Generation) denir. Model belgeleri ezberlemiyor,
her soruda ilgili sayfaları bulup onlara bakarak cevap veriyor. Bu yüzden belge eklemek
için modeli yeniden eğitmek gerekmez, PDF'i `docs/` klasörüne atmak yeterlidir.

| Parça | Ne kullanılıyor | Ücret |
|---|---|---|
| Arayüz | Gradio | Ücretsiz |
| Embedding | `intfloat/multilingual-e5-small` (Türkçe destekli, bilgisayarda çalışır) | Ücretsiz, kota yok |
| Vektör arama | numpy (ayrı bir veritabanı gerekmez) | Ücretsiz |
| Cevap üretme | Google Gemini API (`gemini-3.5-flash`, yedek: `flash-lite`) | Ücretsiz katman |
| Yayınlama | Hugging Face Spaces (CPU basic) | Ücretsiz |

## Proje yapısı

```
app.py              Gradio arayüzü (Hugging Face bunu çalıştırır)
build_index.py      İndeksi oluşturur ve arama kalitesini test eder
asistan/
  config.py         Tüm ayarlar (ortam değişkeniyle değiştirilebilir)
  loader.py         PDF/Word/Excel/TXT/MD okuma ve parçalara bölme
  index.py          Embedding, kaydetme/yükleme, arama
  rag.py            Prompt, Gemini çağrısı, kaynak gösterme, hata mesajları
docs/               ← Belgeleri buraya koyun
tests/              Testler (internet ve API anahtarı gerektirmez)
```

## 1. Gemini API anahtarı al (ücretsiz)

1. https://aistudio.google.com/apikey adresine Google hesabınla gir.
2. **Create API key** butonuna bas ve anahtarı kopyala.
3. Kredi kartı **istemez**. Ücretsiz katmanda limit dolarsa uygulama "yarın tekrar dene"
   der, fatura çıkmaz. Güncel limitleri AI Studio'daki rate limit sayfasından görebilirsin.

> Anahtarı kimseyle paylaşma, GitHub'a veya koda yazma. Sadece ortam değişkeni ya da
> Hugging Face "Secret" olarak ekle.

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
python app.py
```

Tarayıcıda http://localhost:7860 adresini aç.

İlk çalıştırmada embedding modeli (~470 MB) bir kez indirilir. Sonraki açılışlarda
belgeler değişmediyse indeks diskten yüklenir, değiştiyse kendiliğinden yeniden oluşturulur.

## 4. Herkese açık yayınla (Hugging Face Spaces, ücretsiz)

1. https://huggingface.co adresinde hesap aç (kulüp adına bir organizasyon da açabilirsiniz).
2. **New Space**: SDK olarak **Gradio** seç, donanım olarak **CPU basic (free)** seç.
3. Space'in **Files** sekmesinden **Add file → Upload files** ile şunları yükle:
   `app.py`, `requirements.txt`, `README.md`, `asistan/` klasörü ve `docs/` klasörü.
   (Web arayüzünden yüklemek PDF gibi büyük dosyaları kendisi halleder.)
4. **Settings → Variables and secrets → New secret** yolunu izle:
   ad `GEMINI_API_KEY`, değer olarak anahtarını gir.
5. Space kendiliğinden kurulup açılır. Link `https://huggingface.co/spaces/<kullanici>/<space-adi>` olur.

Belge eklemek için `docs/` klasörüne yeni PDF yüklemen yeterli, Space yeniden başlar ve
indeksi günceller.

## Ayarlar

Hepsi ortam değişkeniyle (Hugging Face'te "Variables") değiştirilebilir:

| Değişken | Varsayılan | Açıklama |
|---|---|---|
| `GEMINI_API_KEY` | — | **Zorunlu.** Gemini API anahtarı |
| `GEMINI_MODEL` | `gemini-3.5-flash,gemini-3.5-flash-lite` | Gemini modelleri, öncelik sırasıyla. İlki kaldırılmışsa ya da kotası dolduysa sıradakine geçer |
| `EMBED_MODEL` | `intfloat/multilingual-e5-small` | Daha iyi arama için `intfloat/multilingual-e5-base` (daha yavaş) |
| `TOP_K` | `6` | Her soruda modele gönderilen parça sayısı |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `1000` / `200` | Parça boyutu ve örtüşme (karakter) |
| `DOCS_DIR` / `INDEX_DIR` | `docs` / `index` | Klasör yolları |

## Testler

```bash
python -m pytest
```

Testler gerçek model indirmez ve Gemini'ye istek atmaz, saniyeler içinde biter.

## Geliştirme fikirleri (ekip için görev listesi)

- [ ] **Değerlendirme seti:** 30-50 gerçek öğrenci sorusu ve doğru cevapları. Her
      değişiklikten sonra kaç tanesini doğru bildiğini ölçün. AR-GE sunumunda en çok
      işe yarayacak şey budur.
- [ ] Gelen 👍/👎 geri bildirimlerini (`.gradio/flagged/`) inceleyip yanlış cevapları düzeltin.
- [ ] Taranmış PDF'ler için OCR desteği (ör. `pytesseract`).
- [ ] Yemekhane menüsü gibi sık değişen bilgileri siteden otomatik çekme.
- [ ] Telegram veya Discord botu olarak da yayınlama.
- [ ] Hibrit arama: vektör aramanın yanına anahtar kelime araması (BM25) ekleyerek madde
      numarası ve ders kodu gibi tam eşleşmeleri iyileştirme.
