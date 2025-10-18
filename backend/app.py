# app.py — MiniChat RAG con auto-index y tolerante a fallos
from __future__ import annotations
from pathlib import Path
from typing import List, Tuple
import json, os

from fastapi import FastAPI, UploadFile, File, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from pypdf import PdfReader
from langchain_text_splitters import RecursiveCharacterTextSplitter

# Vector store (para modo con OpenAI)
from qdrant_client import QdrantClient
from langchain_qdrant import Qdrant
from langchain_openai import OpenAIEmbeddings

# ---------- Paths ----------
BASE_DIR   = Path(__file__).parent
DATA_DIR   = BASE_DIR / "data"
UPLOADS    = DATA_DIR / "uploads"
VDB_DIR    = DATA_DIR / "qdrant_local"   # persistencia local de qdrant por colección
UPLOADS.mkdir(parents=True, exist_ok=True)
VDB_DIR.mkdir(parents=True, exist_ok=True)

# ---------- API key ----------
OPENAI_API_KEY = None
env_path = BASE_DIR / ".env"
if env_path.exists():
    try:
        OPENAI_API_KEY = env_path.read_text(encoding="utf-8").strip()
    except Exception:
        OPENAI_API_KEY = None
if not OPENAI_API_KEY:
    OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")

def has_openai() -> bool:
    return bool(OPENAI_API_KEY)

MANDATORY_MSG = "No poseo información sobre ese tema en el documento cargado."

# ---------- FastAPI ----------
app = FastAPI(title="minichat backend - RAG")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"],
)

# ---------- Utils ----------
def pdf_path(collection: str) -> Path:
    return UPLOADS / f"{collection}.pdf"

def qdrant_client(collection: str) -> QdrantClient:
    # cada colección usa su propio directorio de almacenamiento
    return QdrantClient(path=str(VDB_DIR / collection))

def pdf_to_chunks(path: Path, chunk_size=1000, overlap=150) -> List[str]:
    reader = PdfReader(str(path))
    pages = []
    for i, p in enumerate(reader.pages):
        txt = p.extract_text() or ""
        pages.append(f"[p.{i+1}]\n{txt}")
    splitter = RecursiveCharacterTextSplitter(chunk_size=chunk_size, chunk_overlap=overlap)
    return splitter.split_text("\n\n".join(pages))

def ensure_index(collection: str) -> int:
    """
    Si hay API key y NO existe colección, crea embeddings e índice en disco.
    Devuelve número de chunks indexados (o 0 si no hizo nada).
    """
    if not has_openai():
        return 0
    p = pdf_path(collection)
    if not p.exists():
        return 0
    chunks = pdf_to_chunks(p)
    if not chunks:
        return 0
    client = qdrant_client(collection)
    embeddings = OpenAIEmbeddings(api_key=OPENAI_API_KEY, model="text-embedding-3-small")
    # from_texts crea la colección si no existe
    Qdrant.from_texts(texts=chunks, embedding=embeddings, collection_name=collection, client=client)
    return len(chunks)

def retrieve_openai(collection: str, query: str, k=4) -> List[Tuple[str, float]]:
    """
    Recupera con OpenAI+Qdrant; si la colección no existe, la crea e intenta de nuevo.
    """
    client = qdrant_client(collection)
    embeddings = OpenAIEmbeddings(api_key=OPENAI_API_KEY, model="text-embedding-3-small")

    try:
        vs = Qdrant(client=client, collection_name=collection, embeddings=embeddings)
        res = vs.similarity_search_with_score(query, k=k)
        return [(doc.page_content, float(score)) for doc, score in res]
    except Exception as e:
        # Si la colección no existe → auto-index y reintentar una vez
        if "not found" in str(e).lower() or "does not exist" in str(e).lower():
            n = ensure_index(collection)
            if n > 0:
                vs = Qdrant(client=client, collection_name=collection, embeddings=embeddings)
                res = vs.similarity_search_with_score(query, k=k)
                return [(doc.page_content, float(score)) for doc, score in res]
        # Si algo más falla, propagamos para que el caller haga fallback a demo
        raise

def retrieve_demo(collection: str, query: str, k=4) -> List[Tuple[str, float]]:
    """Modo demo: búsqueda por keywords sobre chunks (sin embeddings)."""
    p = pdf_path(collection)
    if not p.exists():
        return []
    chunks = pdf_to_chunks(p)
    q = query.lower()
    scored = []
    for ch in chunks:
        t = ch.lower()
        score = sum(1.0 for tok in set(q.split()) if tok and tok in t)
        if score > 0:
            scored.append((ch, score + 1.0 / (1.0 + len(t))))
    scored.sort(key=lambda x: x[1], reverse=True)
    return scored[:k]

async def stream_openai(ws, system_prompt: str, user_prompt: str, context: str):
    """
    Intenta streamear con OpenAI; si falla, cae a demo con el contexto.
    """
    try:
        from openai import AsyncOpenAI
        client = AsyncOpenAI(api_key=OPENAI_API_KEY)
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Contexto del documento:\n{context}\n\nPregunta:\n{user_prompt}"},
        ]
        stream = await client.chat.completions.create(
            model="gpt-4o-mini",
            messages=messages,
            stream=True,
            temperature=0.2,
        )
        async for event in stream:
            try:
                delta = event.choices[0].delta.content or ""
            except Exception:
                delta = ""
            if delta:
                await ws.send_json({"type": "chunk", "text": delta})
        await ws.send_json({"type": "done"})
    except Exception:
        demo = f"(demo) Respuesta basada en el documento:\n\n{context[:1200]}\n\n[Fin demo]"
        for i in range(0, len(demo), 80):
            await ws.send_json({"type": "chunk", "text": demo[i:i+80]})
        await ws.send_json({"type": "done"})

# ---------- Rutas ----------
@app.get("/health")
def health():
    return {"ok": True, "openai": has_openai()}

@app.post("/upload")
async def upload_pdf(collection: str, file: UploadFile = File(...)):
    c = (collection or "").strip()
    if not c:
        raise HTTPException(status_code=400, detail="Colección requerida")
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Solo PDF")
    dest = pdf_path(c)
    with open(dest, "wb") as f:
        f.write(await file.read())

    # Si hay key, intentamos indexar al subir
    if has_openai():
        try:
            n = ensure_index(c)
            return {"ok": True, "collection": c, "indexed_chunks": n, "mode": "openai"}
        except Exception as e:
            # si falla el indexado, igual queda el PDF y luego auto-indexará al preguntar
            return {"ok": True, "collection": c, "indexed_chunks": 0, "mode": "demo", "warn": str(e)}
    else:
        return {"ok": True, "collection": c, "indexed_chunks": 0, "mode": "demo"}

@app.websocket("/ws/test")
async def ws_test(ws: WebSocket):
    await ws.accept()
    try:
        await ws.send_text("eco listo")
        while True:
            msg = await ws.receive_text()
            await ws.send_text(f"eco: {msg}")
    except WebSocketDisconnect:
        pass

@app.websocket("/ws/chat/{collection}")
async def ws_chat(ws: WebSocket, collection: str):
    await ws.accept()
    try:
        await ws.send_json({"type": "status", "text": "connected"})
        while True:
            # recibir
            try:
                raw = await ws.receive_text()
            except WebSocketDisconnect:
                break
            except Exception as e:
                await ws.send_json({"type": "error", "text": f"receive error: {e}"})
                continue

            # parsear
            try:
                payload  = json.loads(raw)
                question = (payload.get("question") or "").strip()
                top_k    = int(payload.get("k") or 4)
            except Exception as e:
                await ws.send_json({"type": "error", "text": f"bad payload: {e}"})
                continue

            if not question:
                await ws.send_json({"type": "error", "text": "faltó 'question'"})
                continue

            p = pdf_path(collection)
            if not p.exists():
                await ws.send_json({"type": "answer", "text": "Primero sube un PDF para esta colección."})
                continue

            # recuperar con parachoques
            try:
                if has_openai():
                    try:
                        hits = retrieve_openai(collection, question, k=top_k)
                    except Exception as e:
                        # si algo truena (incluye “not found”), caemos a demo
                        hits = retrieve_demo(collection, question, k=top_k)
                else:
                    hits = retrieve_demo(collection, question, k=top_k)

                if not hits:
                    await ws.send_json({"type": "answer", "text": MANDATORY_MSG})
                    continue

                # contexto limitado
                context = ""
                for ch, _ in hits:
                    context += ch + "\n\n"
                    if len(context) > 6000:
                        break

                system = (
                    "Eres un asistente que responde SOLO con información del documento adjunto. "
                    f"Si la respuesta no está en el documento, responde EXACTAMENTE: '{MANDATORY_MSG}'."
                )

                if has_openai():
                    await stream_openai(ws, system, question, context)
                else:
                    demo = f"(demo) Respuesta basada en el documento:\n\n{context[:1200]}\n\n[Fin demo]"
                    for i in range(0, len(demo), 80):
                        await ws.send_json({"type": "chunk", "text": demo[i:i+80]})
                    await ws.send_json({"type": "done"})

            except Exception as e:
                await ws.send_json({"type": "error", "text": f"server error: {e}"})
                continue
    except WebSocketDisconnect:
        pass
