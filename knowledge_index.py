import hashlib
import os
import chromadb

HERE = os.path.dirname(os.path.abspath(__file__))
KNOWLEDGE_FILE = os.path.join(HERE, "knowledge.txt")
DB_PATH = os.path.join(HERE, "chroma_db")       # 💾 the catalog lives here, on disk
COLLECTION = "sunny_pages"

def read_pages():
    with open(KNOWLEDGE_FILE, encoding="utf-8") as f:
        return [p.strip() for p in f.read().split("\n\n") if p.strip()]

# 🔏 A short "fingerprint" of knowledge.txt. It changes if any letter changes.
def knowledge_hash():
    with open(KNOWLEDGE_FILE, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()[:16]

# 🏗️ Build the catalog from scratch
def build_index(embed):
    client = chromadb.PersistentClient(path=DB_PATH)
    try:
        client.delete_collection(COLLECTION)       # throw away the old catalog
    except Exception:
        pass                                       # first time: nothing to delete
    col = client.create_collection(
        name=COLLECTION,
        embedding_function=None,                   # we bring our own embeddings
        configuration={"hnsw": {"space": "cosine"}},
        metadata={"source_hash": knowledge_hash()},
    )
    pages = read_pages()
    col.add(
        ids=[f"page-{i}" for i in range(len(pages))],
        documents=pages,
        embeddings=[embed(p, kind="document") for p in pages],
        metadatas=[{"title": p.split(":")[0].strip()} for p in pages],
    )
    print(f"📒 Indexed {len(pages)} pages")
    return col

# 📖 Open the catalog. Rebuild it only if knowledge.txt changed.
def load_index(embed):
    client = chromadb.PersistentClient(path=DB_PATH)
    try:
        col = client.get_collection(COLLECTION, embedding_function=None)
        if (col.metadata or {}).get("source_hash") == knowledge_hash():
            return col                             # ✅ catalog is up to date
        print("📒 knowledge.txt changed → rebuilding the index...")
    except Exception:
        print("📒 No index yet → building it...")
    return build_index(embed)