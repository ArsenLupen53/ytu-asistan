<div align="center">

# 🎓 YTÜ Asistanı

**Yıldız Teknik Üniversitesi öğrencileri için, resmi belgelere dayanarak cevap veren yapay zekâ asistanı.**

Yönetmelik, akademik takvim, staj ve sınav yönergeleri… Kırk sayfalık PDF'lerde aramak yerine sor,
cevabı **kaynağıyla birlikte** al.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-arayüz-FF4B4B?logo=streamlit&logoColor=white)
![Gemini](https://img.shields.io/badge/Google%20Gemini-ücretsiz%20katman-4285F4?logo=google&logoColor=white)
![Maliyet](https://img.shields.io/badge/maliyet-0%20TL-2ea44f)
![Lisans](https://img.shields.io/badge/lisans-MIT-blue)

[YTÜ MATE](https://ytumate.com) AR-GE ekibinin açık kaynak projesidir.

<img src="assets/ekran-goruntusu.jpg" alt="YTÜ Asistanı ekran görüntüsü: çift anadal not ortalaması sorusuna kaynaklı cevap" width="800">

</div>

---

## Neden?

Bir öğrencinin "Ders bırakmak için son gün ne zaman?" ya da "Stajı ikiye bölebilir miyim?"
sorusunun cevabı aslında yazılı. Ama o bilgi farklı sitelere dağılmış PDF, Word ve Excel
dosyalarının içinde, madde madde gömülü duruyor. Sonuç: aynı sorular her dönem WhatsApp
gruplarında tekrar tekrar soruluyor ve cevaplar çoğu zaman kulaktan dolma oluyor.

YTÜ Asistanı bu belgeleri okur, soruna en uygun maddeleri bulur ve **hangi belgenin hangi
sayfasından** aldığını göstererek cevap verir. Belgelerde olmayan bir şeyi uydurmaz,
"bilgi bulamadım" der.

## Özellikler

- 📚 **Resmi belgelerden cevap:** Yönetmelik, akademik takvim, sınav, staj, ders kaydı,
  çift anadal/yan dal, bitirme çalışması ve not itirazı belgeleri yüklü.
- 🔗 **Her cevapta kaynak:** Dosya adı ve sayfa numarasıyla. Şüphelenirsen kendin bakabilirsin.
- 🍽️ **Canlı yemekhane menüsü:** "Yarın yemekte ne var?" sorusunu SKS sitesinden güncel menüyle cevaplar.
- 📅 **Tarihi bilir:** "Bugün", "yarın", "bu hafta" gibi ifadeleri doğru yorumlar.
- 💬 **Sohbeti takip eder:** "Peki kaç parçaya bölünebilir?" gibi devam sorularını anlar.
- 🔎 **Hibrit arama:** Anlam araması ile anahtar kelime aramasını birleştirir. "30. madde" gibi
  sorgular da doğru bulunur.
- 💸 **Tamamen ücretsiz:** Kredi kartı gerektiren hiçbir servis kullanılmıyor.

**Örnek sorular:** *Ders bırakma için son gün ne zaman? · Zorunlu staj kaç iş günü? ·
Bütünleme sınavına kimler girebilir? · Azami öğrenim süresi kaç yıl? · Yarın yemekhanede ne var?*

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

Bu yönteme **RAG** (Retrieval-Augmented Generation) denir. Model belgeleri ezberlemiyor;
her soruda ilgili sayfaları bulup onlara bakarak cevap veriyor. Bu yüzden yeni belge eklemek
için modeli yeniden eğitmek gerekmez, dosyayı `docs/` klasörüne atmak yeterli.

| Parça | Ne kullanılıyor | Ücret |
|---|---|---|
| Arayüz | Streamlit | Ücretsiz |
| Embedding | `multilingual-e5-small`, sıkıştırılmış ONNX sürümü (Türkçe destekli, PyTorch gerekmez) | Ücretsiz, kota yok |
| Vektör arama | numpy (ayrı veritabanı gerekmez) | Ücretsiz |
| Anahtar kelime arama | BM25, ~80 satırlık kendi uygulamamız | Ücretsiz |
| Yemek menüsü | YTÜ SKS sitesinin menü servisi, 3 saatte bir yenilenir | Ücretsiz |
| Cevap üretme | Google Gemini API (`gemini-3.5-flash`, yedek: `flash-lite`) | Ücretsiz katman |
| Yayınlama | Streamlit Community Cloud | Ücretsiz |

### Arama kalitesi (ölçüm)

Gerçek YTÜ belgeleriyle 13 soruda, cevabı içeren parçanın kaçıncı sırada bulunduğu
ölçüldü (Aralık 2026). Modele ilk 6 parça gidiyor.

| Yöntem | İlk 6'da | İlk sırada | Zayıf olduğu yer |
|---|---|---|---|
| Sadece vektör arama | 12/13 | 9/13 | "Yönetmeliğin 30. maddesi" → 11. sırada |
| **Hibrit (vektör + BM25)** | **13/13** | 9/13 | — ("30. madde" 3., "Madde 24" 1. sırada) |

Türkçeye özel birkaç ayar var: aramadan önce Türkçe küçük harfe çevirme (`İ→i`, `I→ı`),
BM25'te basit kök bulma ve "MADDE 30" ile "30. maddesi"nin aynı kabul edilmesi.

Bellek: Uygulama hazır indeksle yaklaşık **480 MB** kullanıyor (PyTorch'lu sürüm 1,1 GB idi),
bu sayede ücretsiz sunucuya sığıyor.

## Hızlı başlangıç

Gereken tek şey ücretsiz bir Gemini API anahtarı.

**1. Anahtarı al.** https://aistudio.google.com/apikey adresine Google hesabınla gir ve
**Create API key** de. Kredi kartı istemez; ücretsiz limit dolarsa uygulama "sonra tekrar dene"
der, fatura çıkmaz.

**2. Kur ve çalıştır.**

```bash
git clone https://github.com/ArsenLupen53/ytu-asistan.git
cd ytu-asistan
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Proje klasöründe `.env` adlı bir dosya oluşturup anahtarını yaz (bu dosya git'e gönderilmez):

```
GEMINI_API_KEY=buraya-anahtarin
```

```bash
streamlit run streamlit_app.py
```

Tarayıcıda http://localhost:8501 açılır. İlk çalıştırmada embedding modeli (~120 MB)
bir kez indirilir. Belgeler ve hazır indeks repoda olduğu için başka bir şey yapmana gerek yok.

> 🔐 Anahtarını kimseyle paylaşma, koda ya da GitHub'a yazma.

## Belge eklemek

Desteklenen formatlar: **PDF, Word (.docx), Excel (.xlsx), TXT, MD.**

1. Dosyayı `docs/` klasörüne koy (alt klasörler de okunur). Dosya adı cevaplarda kaynak
   olarak görüneceği için anlaşılır bir ad ver.
2. İndeksi yenile ve aramanın doğru yeri bulduğunu kontrol et (Gemini'ye sormaz, kota harcamaz):
   ```bash
   python build_index.py --ara "ders bırakma son gün"
   ```
3. `docs/` ve `index/` klasörlerini commit'le. Yayındaki uygulama kendiliğinden güncellenir.

İpuçları:
- **Eski Word (.doc) dosyaları okunamaz.** Word'de "Farklı Kaydet → .docx" yap ya da Mac'te
  `textutil -convert docx dosya.doc` komutunu kullan. `build_index.py` okunamayan dosyaları listeler.
- **Taranmış (fotoğraf) PDF'lerden metin çıkmaz.** `build_index.py` bunları "⚠️ metin çıkmadı" diye uyarır.
- Excel'deki **gizli sayfalar atlanır.** YTÜ takviminde eski yıllara ait gizli sayfalar var,
  cevaplara karışmasınlar diye böyle.

### Yüklü belgeler

Hepsi YTÜ'nün herkese açık sitelerinden alındı (Aralık 2026). Belgeler güncellenince
[Öğrenci İşleri Mevzuat](https://ogi.yildiz.edu.tr/mevzuat) ve
[Akademik Takvim](https://ogi.yildiz.edu.tr/akademik-takvim) sayfalarından yenisi alınmalı.

| Dosya | Belge | Kaynak |
|---|---|---|
| `yonetmelik-onlisans-lisans.pdf` | YTÜ Önlisans ve Lisans Eğitim-Öğretim Yönetmeliği | [mevzuat.gov.tr](https://www.mevzuat.gov.tr/mevzuat?MevzuatNo=15812&MevzuatTur=8&MevzuatTertip=5) |
| `akademik-takvim-2026-2027.xlsx` | 2026-2027 Akademik Takvim | [ogi.yildiz.edu.tr](https://ogi.yildiz.edu.tr/sites/ogi.yildiz.edu.tr/files/ytu-2026-2027-ytu-egitim-ogretim-yili-akademik-takvimi.xlsx) |
| `sinav-yonergesi.docx` | YÖ-075 Sınav Yönergesi | [kalite.yildiz.edu.tr](https://kalite.yildiz.edu.tr/media/files/Y%C3%96-075-YT%C3%9C%20S%C4%B1nav%20Y%C3%B6nergesi.docx) |
| `ders-kayit-esaslari.docx` | DD-125 Ders Kayıt Esasları | [kalite.yildiz.edu.tr](https://kalite.yildiz.edu.tr/media/files/DD-125-YT%C3%9C%20Ders%20Kay%C4%B1t%20Esaslar%C4%B1.docx) |
| `cift-anadal-yan-dal-yonergesi-2026.pdf` | Geçiş ile Çift Anadal ve Yan Dal Yönergesi (2026) | [ogi.yildiz.edu.tr](https://ogi.yildiz.edu.tr/sites/ogi.yildiz.edu.tr/files/ytu-lisans-duzeyindeki-programlar-icin-gecis-ile-cift-anadal-ve-yan-dal-yonergesi-2026.pdf) |
| `staj-yonergesi.docx` | YÖ-103 Staj Yönergesi (aslı .doc, .docx'e çevrildi) | [kalite.yildiz.edu.tr](https://kalite.yildiz.edu.tr/media/files/Y%C3%96-103-YTU%CC%88%20Staj%20Yo%CC%88nergesi(1).doc) |
| `bitirme-calismasi-ilkeleri.docx` | DD-022 Lisans Bitirme Çalışması İlkeleri | [kalite.yildiz.edu.tr](https://kalite.yildiz.edu.tr/media/files/DD-022-YT%C3%9C%20Lisans%20%C3%96%C4%9Fretimi%20Bitirme%20%C3%87al%C4%B1%C5%9Fmas%C4%B1%20%C4%B0lkeleri.docx) |
| `sinav-sonuclarina-itiraz-esaslari.docx` | DD-042 Sınav Sonuçlarına İtiraz Esasları | [kalite.yildiz.edu.tr](https://kalite.yildiz.edu.tr/media/files/DD-042-S%C4%B1nav%20Sonu%C3%A7lar%C4%B1na%20Yap%C4%B1lacak%20%C4%B0tirazlar%20%C4%B0le%20%C4%B0lgili%20Esaslar.docx) |

## Kendi okulun ya da kulübün için kullan

Kodda YTÜ'ye özel olan tek şey belgeler ve yemek menüsü. Başka bir üniversite, bölüm ya da
şirket içi doküman için:

1. Repoyu fork'la, `docs/` içini kendi belgelerinle değiştir ve `python build_index.py` çalıştır.
2. `.env` dosyasına `MENU_AKTIF=0` yaz (ya da `asistan/canli.py`'deki `FoodMenu`'yü
   kendi sitene uyarla).
3. Başlıkları `streamlit_app.py`'de, asistanın talimatlarını `asistan/rag.py`'deki
   `SYSTEM_PROMPT`'ta değiştir.

## Yayınlama (Streamlit Community Cloud, ücretsiz)

1. https://share.streamlit.io adresine GitHub hesabınla gir.
2. **Create app → Deploy a public app from GitHub**:
   - Repository: `kullanici-adin/ytu-asistan`, Branch: `main`, Main file path: `streamlit_app.py`
3. **Advanced settings** bölümünde Python **3.12**'yi seç ve **Secrets** kutusuna yaz:
   ```
   GEMINI_API_KEY = "buraya-anahtarin"
   ```
4. **Deploy** de. Birkaç dakika sonra `https://<ad>.streamlit.app` adresinde yayında.

Ücretsiz planda uygulama bir süre kullanılmazsa uykuya geçer, sonraki ziyarette bir butonla
1-2 dakikada uyanır. Bellek sınırı yaklaşık 1 GB olduğu için indeks sunucuda değil,
bilgisayarda hazırlanıp repoya konuyor.

> Neden Hugging Face değil? 2026 ortasından beri Hugging Face, Gradio ve Docker uygulamalarını
> ücretsiz planda çalıştırmıyor.

## Ayarlar

Hepsi ortam değişkeniyle, `.env` dosyasıyla ya da Streamlit Cloud'da **Secrets** bölümünden değiştirilebilir:

| Değişken | Varsayılan | Açıklama |
|---|---|---|
| `GEMINI_API_KEY` | — | **Zorunlu.** Gemini API anahtarı |
| `GEMINI_MODEL` | `gemini-3.5-flash,gemini-3.5-flash-lite` | Öncelik sırasıyla modeller. İlki kaldırılmışsa ya da kotası dolduysa sıradakine geçer |
| `EMBED_MODEL` | `Xenova/multilingual-e5-small` | Daha iyi arama için `Xenova/multilingual-e5-base` (daha yavaş, daha çok bellek) |
| `TOP_K` | `6` | Her soruda modele gönderilen parça sayısı |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `1000` / `200` | Parça boyutu ve örtüşme (karakter) |
| `DOCS_DIR` / `INDEX_DIR` | `docs` / `index` | Klasör yolları |
| `MENU_AKTIF` | `1` | `0` yapılırsa yemek menüsü hiç çekilmez |
| `MENU_GUN` | `7` | Bugünden itibaren kaç günlük menü gösterilsin |
| `MENU_YENILEME_DK` | `180` | Menü siteden kaç dakikada bir yeniden çekilsin |

## Proje yapısı

```
streamlit_app.py    Arayüz (Streamlit Cloud bunu çalıştırır)
build_index.py      İndeksi oluşturur ve arama kalitesini test eder
asistan/
  config.py         Tüm ayarlar
  loader.py         PDF/Word/Excel/TXT/MD okuma ve parçalara bölme
  index.py          Embedding (ONNX), kaydetme/yükleme, vektör + hibrit arama
  bm25.py           Anahtar kelime araması (BM25) ve sonuçları birleştirme (RRF)
  canli.py          Canlı kaynaklar: SKS yemek menüsü
  rag.py            Prompt, Gemini çağrısı, kaynak gösterme, hata mesajları
docs/               Belgeler
index/              Hazır arama indeksi
tests/              Testler (internet ve API anahtarı gerektirmez)
```

## Katkıda bulun

Her türlü katkıya açığız: yeni belge, hata bildirimi, yanlış cevap örneği ya da kod.

- Yanlış ya da eksik bir cevap gördüysen soruyu ve beklediğin cevabı bir **issue** olarak aç.
  En değerli katkılardan biri bu.
- Kod değişikliği için fork'la, değişikliğini yap, testleri çalıştır ve **pull request** gönder:
  ```bash
  python -m pytest
  ```
  Testler model indirmez ve Gemini'ye istek atmaz, saniyeler içinde biter.

### Yol haritası

- [x] Hibrit arama: vektör + BM25
- [x] Canlı yemekhane menüsü
- [ ] **Değerlendirme seti:** 30-50 gerçek öğrenci sorusu ve doğru cevapları, her değişiklikte otomatik ölçüm
- [ ] Cevaplara 👍/👎 butonu (`st.feedback`) ve yanlış cevapların toplanması
- [ ] Başka canlı kaynaklar: duyurular, ring saatleri, kütüphane çalışma saatleri
- [ ] Taranmış PDF'ler için OCR
- [ ] Telegram veya Discord botu

## Sorumluluk reddi

Bu proje **Yıldız Teknik Üniversitesi'nin resmi bir hizmeti değildir** ve üniversite tarafından
onaylanmamıştır. Öğrenci kulübü [YTÜ MATE](https://ytumate.com) tarafından gönüllü olarak
geliştirilmektedir. Cevaplar resmi belgelere dayanır ancak yapay zekâ hata yapabilir;
önemli konularda ilgili birimden teyit edin.

`docs/` klasöründeki belgeler YTÜ'ye aittir ve herkese açık kaynaklarından, kolaylık olsun
diye olduğu gibi eklenmiştir. Belgeler MIT lisansının kapsamında değildir.

## Lisans

Kod [MIT lisansı](LICENSE) ile dağıtılır.

<div align="center">

---

[YTÜ MATE](https://ytumate.com) AR-GE ekibi tarafından geliştirildi · Instagram: [@ytu.mate](https://instagram.com/ytu.mate)

</div>
