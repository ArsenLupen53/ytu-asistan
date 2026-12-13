"""YTÜ Asistanı — Gradio arayüzü. Hugging Face Spaces bu dosyayı çalıştırır.

Yerelde çalıştırmak için:  python app.py
"""

import gradio as gr

from asistan import config
from asistan.index import E5Embedder, load_or_build
from asistan.rag import Assistant, gemini_generator


def create_assistant() -> Assistant:
    print(f"Embedding modeli yükleniyor: {config.EMBED_MODEL}")
    embedder = E5Embedder(config.EMBED_MODEL)

    index, rebuilt = load_or_build(
        config.DOCS_DIR, config.INDEX_DIR, embedder, config.CHUNK_SIZE, config.CHUNK_OVERLAP
    )
    state = "yeniden oluşturuldu" if rebuilt else "diskten yüklendi"
    print(f"İndeks {state}: {len(index.meta['documents'])} belge, {len(index)} parça")

    key = config.gemini_api_key()
    if not key:
        print("UYARI: GEMINI_API_KEY ayarlı değil, sorular cevaplanamayacak.")
    generate = gemini_generator(key, config.GEMINI_MODELS) if key else None
    return Assistant(index, embedder, generate, config.TOP_K)


assistant = create_assistant()


def respond(message: str, history: list[dict]) -> str:
    return assistant.answer(message, history)


documents = assistant.index.meta.get("documents", [])
doc_list = ", ".join(documents) if documents else "henüz belge yok"

demo = gr.ChatInterface(
    fn=respond,
    title="🎓 YTÜ Asistanı",
    description=(
        "Yönetmelik, akademik takvim ve diğer resmi belgelere dayanarak cevap verir, "
        "her cevapta kaynağını gösterir. Önemli konularda ilgili birimden teyit edin.\n\n"
        f"**Yüklü belgeler:** {doc_list}"
    ),
    examples=[
        "Ders bırakma için son gün ne zaman?",
        "Zorunlu staj kaç iş günü?",
        "Mezun olmak için genel not ortalaması en az kaç olmalı?",
        "Bütünleme sınavına kimler girebilir?",
    ],
    run_examples_on_click=True,
    cache_examples=False,
    flagging_mode="manual",
    flagging_options=["👍 Doğru", "👎 Yanlış"],
)

if __name__ == "__main__":
    demo.launch()
