"""Persistent SQLite embedding store; exact cosine search for small collections."""
import json
import math
import sqlite3
from contextlib import contextmanager
from pathlib import Path

def normalized(vector):
    if not vector or not all(math.isfinite(x) for x in vector):
        raise ValueError("Invalid embedding.")
    norm = math.sqrt(sum(x*x for x in vector))
    if norm == 0:
        raise ValueError("Empty embedding.")
    return [x/norm for x in vector]

class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY, name TEXT NOT NULL, digest TEXT NOT NULL UNIQUE,
                model TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS chunks (
                document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                seq INTEGER NOT NULL, location TEXT NOT NULL, text TEXT NOT NULL,
                vector TEXT NOT NULL, PRIMARY KEY(document_id, seq)
            );
            """)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=20)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def list(self):
        with self.connect() as db:
            return [dict(row) for row in db.execute("""
                SELECT d.id,d.name,d.model,d.created,COUNT(c.seq) AS chunks
                FROM documents d JOIN chunks c ON c.document_id=d.id
                GROUP BY d.id ORDER BY d.created DESC,d.name
            """)]

    def add(self, doc_id, name, digest, model, chunks, vectors):
        if len(chunks) != len(vectors):
            raise ValueError("Embedding count mismatch.")
        with self.connect() as db:
            db.execute("INSERT INTO documents(id,name,digest,model) VALUES(?,?,?,?)",
                       (doc_id,name,digest,model))
            db.executemany("INSERT INTO chunks VALUES(?,?,?,?,?)", [
                (doc_id,i,c["location"],c["text"],json.dumps(normalized(v)))
                for i,(c,v) in enumerate(zip(chunks,vectors))
            ])

    def delete(self, doc_id):
        with self.connect() as db:
            return db.execute("DELETE FROM documents WHERE id=?", (doc_id,)).rowcount > 0

    def search(self, vector, model, document_ids=None, k=5):
        q = normalized(vector)
        sql = """SELECT d.id,d.name,c.seq,c.location,c.text,c.vector
                 FROM chunks c JOIN documents d ON d.id=c.document_id WHERE d.model=?"""
        params = [model]
        if document_ids:
            sql += " AND d.id IN (" + ",".join("?" for _ in document_ids) + ")"
            params.extend(document_ids)
        with self.connect() as db:
            rows = db.execute(sql, params).fetchall()
        results = []
        for row in rows:
            d = dict(row)
            vec = json.loads(d.pop("vector"))
            if len(vec) != len(q):
                continue
            d["score"] = round(sum(a*b for a,b in zip(q,vec)), 4)
            results.append(d)
        return sorted(results, key=lambda x:x["score"], reverse=True)[:k]
