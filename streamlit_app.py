"""YTÜ Asistanı — Streamlit arayüzü. Streamlit Community Cloud bu dosyayı çalıştırır.

Bilgisayarda çalıştırmak için:  streamlit run streamlit_app.py
"""

import streamlit as st

st.set_page_config(page_title="YTÜ Asistanı", page_icon="🎓")

from asistan import config  # noqa: E402
from asistan.canli import FoodMenu  # noqa: E402
from asistan.index import E5Embedder, load_or_build  # noqa: E402
from asistan.rag import Assistant, gemini_generator  # noqa: E402

EXAMPLES = [
    "Ders bırakma için son gün ne zaman?",
    "Zorunlu staj kaç iş günü?",
    "Yarın yemekhanede ne var?",
    "Bütünleme sınavına kimler girebilir?",
]


@st.cache_resource(show_spinner="Belgeler hazırlanıyor, ilk açılışta 1-2 dakika sürebilir…")
def create_assistant() -> Assistant:
    """Uygulama açıkken bir kez çalışır; tüm kullanıcılar aynı asistanı paylaşır."""
    embedder = E5Embedder(config.EMBED_MODEL)
    index, rebuilt = load_or_build(
        config.DOCS_DIR, config.INDEX_DIR, embedder, config.CHUNK_SIZE, config.CHUNK_OVERLAP
    )
    print(f"İndeks {'yeniden oluşturuldu' if rebuilt else 'diskten yüklendi'}: "
          f"{len(index.meta['documents'])} belge, {len(index)} parça")
    live = [FoodMenu(days=config.MENU_GUN, ttl_minutes=config.MENU_YENILEME_DK)] if config.MENU_AKTIF else []
    return Assistant(index, embedder, None, config.TOP_K, live_sources=live)


KEY_NAMES = ("GEMINI_API_KEY", "GOOGLE_API_KEY")
SECRETS_EXAMPLE = 'GEMINI_API_KEY = "anahtarın"'


def _find_key(secrets: dict) -> str | None:
    """Anahtarı büyük/küçük harfe bakmadan, [bölüm] başlıklarının altında da arar."""
    for name, value in secrets.items():
        if isinstance(value, dict):
            found = _find_key(value)
            if found:
                return found
        elif str(name).strip().upper() in KEY_NAMES and str(value).strip():
            return str(value).strip()
    return None


def _all_names(secrets: dict) -> list[str]:
    names = []
    for name, value in secrets.items():
        names += [f"{name}.{n}" for n in _all_names(value)] if isinstance(value, dict) else [name]
    return names


def api_key() -> tuple[str | None, str | None]:
    """(anahtar, sorun). Streamlit Cloud'da anahtar "Secrets" bölümünden, bilgisayarda
    .env dosyasından gelir. Anahtar yoksa "sorun" yayınlayan kişiye ne yapacağını söyler;
    anahtarın değerini asla göstermez."""
    try:
        secrets = st.secrets.to_dict()
        problem = None
    except Exception as e:  # Secrets hiç yoksa ya da yazımı bozuksa Streamlit hata fırlatır
        secrets = {}
        if "pars" in str(e).lower() or "toml" in str(e).lower():
            problem = ("Secrets kutusundaki yazı okunamıyor (biçim hatası). En sık neden anahtarın "
                       "tırnak içinde olmaması ya da düz tırnak (\") yerine eğri tırnak (“ ”) "
                       f"kullanılması. Kutuyu temizleyip sadece şu satırı yazın: `{SECRETS_EXAMPLE}`")
        else:
            problem = ("Secrets boş görünüyor. Kutuya şu satırı yazıp **Save** deyin, bir dakika "
                       f"bekleyip sayfayı yenileyin: `{SECRETS_EXAMPLE}`")
    key = _find_key(secrets) or config.gemini_api_key()
    if key:
        return key, None
    if problem is None:
        names = _all_names(secrets)
        problem = (f"Secrets'ta şu adlar var: {', '.join(f'`{n}`' for n in names)}, ama "
                   f"`GEMINI_API_KEY` yok ya da boş. Satırı tam olarak şöyle yazın: `{SECRETS_EXAMPLE}`"
                   if names else
                   f"Secrets boş görünüyor. Kutuya şu satırı yazıp **Save** deyin: `{SECRETS_EXAMPLE}`")
    return None, problem


@st.cache_resource
def generator_for(key: str):
    return gemini_generator(key, config.GEMINI_MODELS)


assistant = create_assistant()
# Anahtar her açılışta yeniden okunur: Secrets'a sonradan eklenen ya da değiştirilen
# anahtar, uygulamayı yeniden başlatmadan devreye girer.
key, key_problem = api_key()
assistant.generate = generator_for(key) if key else None

with st.sidebar:
    st.subheader("Yüklü belgeler")
    for doc in assistant.index.meta.get("documents", []) or ["Henüz belge yok"]:
        st.markdown(f"- {doc}")
    if config.MENU_AKTIF:
        st.markdown("- Yemek menüsü (sks.yildiz.edu.tr, canlı)")
    st.divider()
    if st.button("🗑️ Sohbeti temizle", use_container_width=True):
        st.session_state.messages = []
        st.rerun()
    st.caption("Cevaplar resmi belgelere dayanır ama hata olabilir. "
               "Önemli konularda ilgili birimden teyit edin.")
    st.caption("Bu, YTÜ'nün resmi bir hizmeti değildir. [YTÜ MATE](https://ytumate.com) "
               "AR-GE ekibinin açık kaynak öğrenci projesidir. "
               "[Kaynak kod](https://github.com/ArsenLupen53/ytu-asistan)")

st.title("🎓 YTÜ Asistanı")
st.caption("Yönetmelik, akademik takvim ve diğer resmi belgelere dayanarak cevap verir, "
           "her cevapta kaynağını gösterir. Yemekhane menüsünü SKS sitesinden canlı çeker.")

INTERRUPTED = "_(Bu soru cevaplanırken yeni soru geldiği için yarıda kaldı. Tekrar sorabilirsin.)_"

if key_problem:
    st.warning("**Gemini API anahtarı bulunamadı.** " + key_problem, icon="🔑")

if "messages" not in st.session_state:
    st.session_state.messages = []
messages = st.session_state.messages

question = st.chat_input("Sorunu yaz…")

examples = st.empty()
if not messages and not question:
    with examples.container():
        st.markdown("**Örnek sorular:**")
        cols = st.columns(2)
        for i, example in enumerate(EXAMPLES):
            if cols[i % 2].button(example, use_container_width=True):
                question = example
if question:
    examples.empty()
    # Önceki soru cevaplanırken yeni soru gelirse Streamlit çalışmayı keser; o soru
    # cevapsız kalır. Sessizce kaybolmasın diye altına not düşüyoruz.
    if messages and messages[-1]["role"] == "user":
        messages.append({"role": "assistant", "content": INTERRUPTED})
    messages.append({"role": "user", "content": question})

for msg in messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if messages and messages[-1]["role"] == "user":
    with st.chat_message("assistant"):
        with st.spinner("Belgelere bakıyorum…"):
            answer = assistant.answer(messages[-1]["content"], messages[:-1])
        st.markdown(answer)
    messages.append({"role": "assistant", "content": answer})
