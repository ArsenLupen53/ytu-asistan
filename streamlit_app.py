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


def api_key() -> str | None:
    """Streamlit Cloud'da anahtar "Secrets" bölümünden, bilgisayarda .env dosyasından gelir."""
    try:
        for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
            value = str(st.secrets.get(name, "")).strip()
            if value:
                return value
    except Exception:  # secrets dosyası yoksa ya da bozuksa Streamlit hata fırlatır
        pass
    return config.gemini_api_key()


@st.cache_resource
def generator_for(key: str):
    return gemini_generator(key, config.GEMINI_MODELS)


assistant = create_assistant()
# Anahtar her açılışta yeniden okunur: Secrets'a sonradan eklenen ya da değiştirilen
# anahtar, uygulamayı yeniden başlatmadan devreye girer.
key = api_key()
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
