"""
=====================================================================
 DEMO BASE VECTORIAL — pgvector (extensión de PostgreSQL)
 Caso de uso: Recomendaciones semánticas, búsqueda por similitud
 Requiere: pip install psycopg2-binary pgvector sentence-transformers
 Docker:   docker run -e POSTGRES_PASSWORD=demo -p 5433:5432 pgvector/pgvector:pg16
 
 ALTERNATIVA SIN GPU: usa los embeddings pre-generados del dataset
=====================================================================
"""

import json
import time
import random
import psycopg2
import psycopg2.extras
import numpy as np

print("\n" + "="*60)
print("  DEMO BASE VECTORIAL — pgvector")
print("="*60)

# ─── CONEXIÓN ─────────────────────────────────────────────────────
conn = psycopg2.connect(
    host="localhost", port=55433,
    options="-c client_encoding=UTF8", # Fix Windows UnicodeDecodeError
    dbname="postgres", user="postgres", password="password"
)
conn.autocommit = True
cur = conn.cursor()

cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")
cur.execute("DROP TABLE IF EXISTS product_embeddings;")
cur.execute("""
    CREATE TABLE product_embeddings (
        review_id  INT PRIMARY KEY,
        product_id INT,
        user_id    INT,
        rating     INT,
        sentiment  TEXT,
        text       TEXT,
        embedding  vector(128),   -- dimensión del vector
        created_at TIMESTAMPTZ
    );
""")

# Índice HNSW (Hierarchical Navigable Small World) — el mejor para similitud
cur.execute("""
    CREATE INDEX ON product_embeddings
    USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);
""")
print("   ✅ Tabla con índice HNSW creada")

# ─── CARGA DE DATOS ───────────────────────────────────────────────
print("\n[1] Cargando embeddings...")
with open("data/reviews_with_embeddings.json", encoding="utf-8") as f:
    reviews = json.load(f)

t0 = time.time()
batch = []
for r_data in reviews:
    batch.append((
        r_data["review_id"],
        r_data["product_id"],
        r_data["user_id"],
        r_data["rating"],
        r_data["sentiment"],
        r_data["text"],
        r_data["embedding"],
        r_data["created_at"]
    ))
    if len(batch) == 5000:
        psycopg2.extras.execute_values(cur, """
            INSERT INTO product_embeddings
            VALUES %s
        """, batch)
        batch = []

if batch:
    psycopg2.extras.execute_values(cur, "INSERT INTO product_embeddings VALUES %s", batch)

conn.commit()
print(f"   ✅ {len(reviews):,} embeddings insertados en {time.time()-t0:.1f}s")

# ─── DEMO 1: Búsqueda por similitud coseno ─────────────────────────
print("\n[2] CONSULTAS DE DEMOSTRACIÓN\n")
print("─"*50)
print("DEMO 1: Búsqueda por similitud — 'Encontrar reviews similares a este texto'")
print("        (Operador <=> = distancia coseno; menor = más similar)\n")

# Simular el embedding de una consulta de usuario
# En producción: embedding = modelo.encode("auriculares con buena batería")
query_vector = [round(random.gauss(0.3, 0.5), 4) for _ in range(128)]

t0 = time.time()
cur.execute("""
    SELECT
        review_id,
        product_id,
        sentiment,
        rating,
        LEFT(text, 80) AS text_preview,
        1 - (embedding <=> %s::vector) AS similarity
    FROM product_embeddings
    ORDER BY embedding <=> %s::vector
    LIMIT 5;
""", (query_vector, query_vector))
results = cur.fetchall()
elapsed = time.time() - t0

print(f"  {'ID':>6} {'Prod':>6} {'Sent':<10} {'⭐':>3} {'Similitud':>10}")
print("  " + "-"*60)
for row in results:
    print(f"  {row[0]:>6} {row[1]:>6} {row[2]:<10} {row[3]:>3} {row[5]:>10.4f}")
    print(f"        \"{row[4]}...\"")
print(f"\n   ⏱  Búsqueda en {len(reviews):,} vectores: {elapsed*1000:.1f}ms  ← HNSW index")

# ─── DEMO 2: Recomendaciones "clientes similares también compraron" ─
print("\n─"*50)
print("DEMO 2: Sistema de recomendación — 'Productos con reviews similares'")

t0 = time.time()
cur.execute("""
    WITH base_review AS (
        SELECT embedding FROM product_embeddings WHERE review_id = 1
    )
    SELECT
        pe.product_id,
        pe.sentiment,
        pe.rating,
        LEFT(pe.text, 70) AS preview,
        1 - (pe.embedding <=> br.embedding) AS similarity
    FROM product_embeddings pe, base_review br
    WHERE pe.review_id != 1
    ORDER BY pe.embedding <=> br.embedding
    LIMIT 5;
""")
rows = cur.fetchall()
elapsed = time.time() - t0
print(f"\n  Productos con experiencia similar al review #1:")
for row in rows:
    print(f"  Prod {row[0]:>6} | {row[1]:<9} | ★{row[2]} | sim: {row[4]:.3f}")
    print(f"    \"{row[3]}...\"")
print(f"\n   ⏱  Tiempo: {elapsed*1000:.1f}ms")

# ─── DEMO 3: Filtros + similitud (filtered ANN) ────────────────────
print("\n─"*50)
print("DEMO 3: Filtered vector search — Solo positivos con rating >= 4")

t0 = time.time()
cur.execute("""
    SELECT product_id, sentiment, rating, LEFT(text, 60),
           1 - (embedding <=> %s::vector) AS sim
    FROM product_embeddings
    WHERE sentiment = 'positivo' AND rating >= 4
    ORDER BY embedding <=> %s::vector
    LIMIT 5;
""", (query_vector, query_vector))
rows = cur.fetchall()
elapsed = time.time() - t0
print(f"\n  Solo reviews positivos y rating >= 4:")
for row in rows:
    print(f"  Prod {row[0]:>5} | ★{row[2]} | sim: {row[4]:.3f} | \"{row[3]}...\"")
print(f"\n   ⏱  Tiempo: {elapsed*1000:.1f}ms  ← Pre-filtrado antes del ANN search")

print("\n" + "="*60)
print("  CONCLUSIÓN BASE VECTORIAL (pgvector):")
print("  ✅ Ideal para: RAG con LLMs, recomendaciones semánticas")
print("  ✅ Búsqueda por significado, no por texto exacto")
print("  ✅ Ventaja pgvector: ya tienes PostgreSQL, solo agregas la extensión")
print("  🆚 Pinecone/Weaviate: mejor a escala masiva (100M+ vectores)")
print("  ❌ No ideal para: búsqueda exacta, transacciones, texto libre")
print("="*60)

cur.close()
conn.close()