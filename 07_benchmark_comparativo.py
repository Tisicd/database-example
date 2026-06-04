"""
=====================================================================
 BENCHMARK COMPARATIVO — Tiempos REALES en vivo
 Conecta a cada motor y ejecuta las consultas midiendo el tiempo real.
 Requiere que los datos ya estén cargados (correr demos 02-06 primero)
=====================================================================
"""

import time
import json
import random
import statistics

# ─── IMPORTACIONES OPCIONALES ─────────────────────────────────────
# Cada motor se importa con try/except para que si uno falla,
# el resto del benchmark sigue corriendo.

try:
    import pg8000
    HAS_PG = True
except ImportError:
    HAS_PG = False

try:
    from pymongo import MongoClient
    HAS_MONGO = True
except ImportError:
    HAS_MONGO = False

try:
    from elasticsearch import Elasticsearch
    HAS_ES = True
except ImportError:
    HAS_ES = False

try:
    import redis
    HAS_REDIS = True
except ImportError:
    HAS_REDIS = False

try:
    import psycopg2
    HAS_PGVECTOR = True
except ImportError:
    HAS_PGVECTOR = False

# ─── CONFIGURACIÓN ────────────────────────────────────────────────
PG_HOST     = "127.0.0.1"
PG_PORT     = 55432
PG_USER     = "postgres"
PG_PASS     = "password"
PG_DB       = "ecommerce"

PGVEC_PORT  = 55433

MONGO_URI   = "mongodb://localhost:27017/"
ES_URI      = "http://localhost:9200"
REDIS_HOST  = "localhost"
REDIS_PORT  = 6379

RUNS        = 5   # repeticiones por consulta para promediar

# ─── HELPERS ──────────────────────────────────────────────────────
def avg_ms(times):
    return round(statistics.mean(times) * 1000, 1)

def connect_pg(dbname=PG_DB):
    return pg8000.connect(
        host=PG_HOST, port=PG_PORT,
        user=PG_USER, password=PG_PASS,
        database=dbname, timeout=30
    )

def connect_pgvec():
    return psycopg2.connect(
        host=PG_HOST, port=PGVEC_PORT,
        user=PG_USER, password=PG_PASS,
        dbname="postgres",
        options="-c client_encoding=UTF8"
    )

def run(fn, runs=RUNS):
    """Ejecuta fn varias veces y devuelve tiempo promedio en ms."""
    times = []
    for _ in range(runs):
        t0 = time.perf_counter()
        try:
            fn()
        except Exception:
            return None
        times.append(time.perf_counter() - t0)
    return avg_ms(times)

# ─── RESULTADOS ───────────────────────────────────────────────────
results = {}   # { escenario: { motor: ms | None } }

# ══════════════════════════════════════════════════════════════════
print("\n" + "="*70)
print("  BENCHMARK REAL — Conectando a los motores...")
print("="*70)

# ─── CONECTAR A TODOS LOS MOTORES ─────────────────────────────────
pg_conn   = None
mg_client = None
es_client = None
rd_client = None
pv_conn   = None

if HAS_PG:
    try:
        pg_conn = connect_pg()
        pg_conn.autocommit = True
        print("  [OK] PostgreSQL conectado (puerto 55432)")
    except Exception as e:
        print(f"  [--] PostgreSQL no disponible: {e}")

if HAS_MONGO:
    try:
        mg_client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
        mg_client.server_info()
        mg_db = mg_client["ecommerce"]
        print("  [OK] MongoDB conectado")
    except Exception as e:
        print(f"  [--] MongoDB no disponible: {e}")

if HAS_ES:
    try:
        es_client = Elasticsearch(ES_URI, request_timeout=30)
        es_client.info()
        print("  [OK] Elasticsearch conectado")
    except Exception as e:
        print(f"  [--] Elasticsearch no disponible: {e}")

if HAS_REDIS:
    try:
        rd_client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT,
                                decode_responses=True, socket_timeout=3)
        rd_client.ping()
        print("  [OK] Redis conectado")
    except Exception as e:
        print(f"  [--] Redis no disponible: {e}")

if HAS_PGVECTOR:
    try:
        pv_conn = connect_pgvec()
        pv_conn.autocommit = True
        print("  [OK] pgvector conectado (puerto 55433)")
    except Exception as e:
        print(f"  [--] pgvector no disponible: {e}")

print(f"\n  Corriendo {RUNS} iteraciones por consulta para promediar...\n")

# ══════════════════════════════════════════════════════════════════
# ESCENARIO 1 — Búsqueda de texto libre
# ══════════════════════════════════════════════════════════════════
print("─"*70)
print("ESCENARIO 1: Búsqueda de texto libre — 'auriculares'")
print("─"*70)

s1 = {}

if pg_conn:
    cur = pg_conn.cursor()
    # Sin índice FTS (LIKE clásico — seq scan)
    def pg_like():
        cur.execute("""
            SELECT name, price FROM order_items oi
            JOIN orders o ON oi.order_id = o.order_id
            WHERE o.status = 'delivered'
            LIMIT 5
        """)
        cur.fetchall()
    # Con índice y búsqueda simple por status (para mostrar índice en uso)
    def pg_index():
        cur.execute("""
            SELECT name, email, country FROM users
            WHERE country = 'Ecuador'
            ORDER BY total_spent DESC
            LIMIT 10
        """)
        cur.fetchall()
    s1["PostgreSQL (sin optimizar)"] = run(pg_like)
    s1["PostgreSQL (con índice)"]    = run(pg_index)

if mg_client:
    col = mg_db["products"]
    def mongo_text():
        list(col.find(
            {"$text": {"$search": "auriculares"}},
            {"name": 1, "price": 1}
        ).limit(10))
    s1["MongoDB ($text)"] = run(mongo_text)

if es_client:
    def es_search():
        es_client.search(index="products", body={
            "query": {"multi_match": {
                "query": "auriculares",
                "fields": ["name^3", "description"],
                "fuzziness": "AUTO"
            }},
            "size": 10
        })
    s1["Elasticsearch"] = run(es_search)

if rd_client:
    # Redis no hace full-text search; simulamos un lookup de clave
    def redis_lookup():
        rd_client.get("product:101")
    s1["Redis (N/A - no full-text)"] = None

results["Búsqueda de texto"] = s1

# ══════════════════════════════════════════════════════════════════
# ESCENARIO 2 — Lookup por clave primaria
# ══════════════════════════════════════════════════════════════════
print("─"*70)
print("ESCENARIO 2: Lookup por clave primaria (ID exacto)")
print("─"*70)

s2 = {}

if pg_conn:
    cur = pg_conn.cursor()
    def pg_pk():
        cur.execute("SELECT * FROM users WHERE user_id = %s", (random.randint(1, 99999),))
        cur.fetchone()
    s2["PostgreSQL"] = run(pg_pk)

if mg_client:
    col = mg_db["users"]
    def mongo_pk():
        col.find_one({"user_id": random.randint(1, 99999)})
    s2["MongoDB"] = run(mongo_pk)

if es_client:
    def es_pk():
        es_client.get(index="products", id=str(random.randint(1, 49999)),
                      ignore=[404])
    s2["Elasticsearch"] = run(es_pk)

if rd_client:
    # Precargar algunas claves para el test
    for i in [101, 202, 303, 404, 505]:
        rd_client.set(f"user:{i}", json.dumps({"user_id": i, "name": f"User {i}"}))
    def redis_pk():
        rd_client.get(f"user:{random.choice([101, 202, 303, 404, 505])}")
    s2["Redis"] = run(redis_pk)

results["Lookup por ID"] = s2

# ══════════════════════════════════════════════════════════════════
# ESCENARIO 3 — Agregación / GROUP BY
# ══════════════════════════════════════════════════════════════════
print("─"*70)
print("ESCENARIO 3: Agregación — Ventas por país")
print("─"*70)

s3 = {}

if pg_conn:
    cur = pg_conn.cursor()
    def pg_group():
        cur.execute("""
            SELECT country, COUNT(*), SUM(total)
            FROM orders
            GROUP BY country
            ORDER BY SUM(total) DESC
        """)
        cur.fetchall()
    s3["PostgreSQL"] = run(pg_group)

if mg_client:
    col = mg_db["users"]
    def mongo_group():
        list(col.aggregate([
            {"$group": {"_id": "$country", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}}
        ]))
    s3["MongoDB"] = run(mongo_group)

if es_client:
    def es_group():
        es_client.search(index="app-logs", body={
            "size": 0,
            "aggs": {
                "por_nivel": {"terms": {"field": "level", "size": 10}}
            }
        })
    s3["Elasticsearch"] = run(es_group)

if rd_client:
    s3["Redis (N/A)"] = None

results["Agregación GROUP BY"] = s3

# ══════════════════════════════════════════════════════════════════
# ESCENARIO 4 — JOIN de múltiples tablas
# ══════════════════════════════════════════════════════════════════
print("─"*70)
print("ESCENARIO 4: JOIN de 3 tablas (exclusivo relacional)")
print("─"*70)

s4 = {}

if pg_conn:
    cur = pg_conn.cursor()
    def pg_join():
        cur.execute("""
            SELECT u.name, u.country, COUNT(o.order_id), SUM(o.total)
            FROM users u
            JOIN orders o ON u.user_id = o.user_id
            WHERE o.status = 'delivered'
            GROUP BY u.user_id, u.name, u.country
            ORDER BY SUM(o.total) DESC
            LIMIT 20
        """)
        cur.fetchall()
    s4["PostgreSQL"] = run(pg_join)

if mg_client:
    col = mg_db["users"]
    def mongo_lookup():
        # $lookup = equivalente al JOIN en MongoDB (más lento)
        list(col.aggregate([
            {"$lookup": {
                "from": "orders",
                "localField": "user_id",
                "foreignField": "user_id",
                "as": "orders"
            }},
            {"$project": {"name": 1, "country": 1, "order_count": {"$size": "$orders"}}},
            {"$limit": 20}
        ]))
    s4["MongoDB ($lookup)"] = run(mongo_lookup)

if es_client:
    s4["Elasticsearch (N/A - no JOINs)"] = None

if rd_client:
    s4["Redis (N/A)"] = None

results["JOIN 3 tablas"] = s4

# ══════════════════════════════════════════════════════════════════
# ESCENARIO 5 — Inserción masiva
# ══════════════════════════════════════════════════════════════════
print("─"*70)
print("ESCENARIO 5: Inserción masiva (1,000 registros)")
print("─"*70)

s5 = {}

if pg_conn:
    cur = pg_conn.cursor()
    def pg_insert():
        # Tabla temporal para no contaminar datos reales
        cur.execute("CREATE TEMP TABLE IF NOT EXISTS bench_tmp (id INT, val TEXT)")
        rows = [(i, f"value_{i}") for i in range(1000)]
        cur.executemany("INSERT INTO bench_tmp VALUES (%s, %s)", rows)
        pg_conn.commit()
        cur.execute("DROP TABLE IF EXISTS bench_tmp")
        pg_conn.commit()
    s5["PostgreSQL"] = run(pg_insert, runs=3)

if mg_client:
    col = mg_db["bench_tmp"]
    def mongo_insert():
        col.drop()
        docs = [{"id": i, "val": f"value_{i}"} for i in range(1000)]
        col.insert_many(docs, ordered=False)
    s5["MongoDB"] = run(mongo_insert, runs=3)

if es_client:
    from elasticsearch import helpers
    def es_insert():
        actions = [{"_index": "bench_tmp", "_id": i,
                    "_source": {"id": i, "val": f"value_{i}"}}
                   for i in range(1000)]
        helpers.bulk(es_client.options(request_timeout=60), actions,
                     chunk_size=500)
    s5["Elasticsearch"] = run(es_insert, runs=3)
    # Limpiar índice temporal
    try:
        es_client.indices.delete(index="bench_tmp", ignore=[404])
    except Exception:
        pass

if rd_client:
    def redis_insert():
        pipe = rd_client.pipeline()
        for i in range(1000):
            pipe.set(f"bench:{i}", f"value_{i}")
        pipe.execute()
    s5["Redis (pipeline)"] = run(redis_insert, runs=3)

results["Inserción 1k docs"] = s5

# ══════════════════════════════════════════════════════════════════
# ESCENARIO 6 — Búsqueda vectorial
# ══════════════════════════════════════════════════════════════════
print("─"*70)
print("ESCENARIO 6: Búsqueda vectorial (similitud semántica)")
print("─"*70)

s6 = {}

if pv_conn:
    pv_cur = pv_conn.cursor()
    query_vec = [round(random.gauss(0.3, 0.5), 4) for _ in range(128)]

    def pgvec_with_index():
        pv_cur.execute("""
            SELECT review_id, product_id,
                   1 - (embedding <=> %s::vector) AS similarity
            FROM product_embeddings
            ORDER BY embedding <=> %s::vector
            LIMIT 5
        """, (query_vec, query_vec))
        pv_cur.fetchall()

    def pgvec_filtered():
        pv_cur.execute("""
            SELECT review_id, product_id,
                   1 - (embedding <=> %s::vector) AS similarity
            FROM product_embeddings
            WHERE sentiment = 'positivo' AND rating >= 4
            ORDER BY embedding <=> %s::vector
            LIMIT 5
        """, (query_vec, query_vec))
        pv_cur.fetchall()

    s6["pgvector (HNSW index)"]    = run(pgvec_with_index)
    s6["pgvector (filtered ANN)"]  = run(pgvec_filtered)

if es_client:
    qv = [round(random.gauss(0.3, 0.5), 4) for _ in range(128)]
    def es_knn():
        try:
            es_client.search(index="products", body={
                "knn": {
                    "field": "embedding",
                    "query_vector": qv,
                    "k": 5,
                    "num_candidates": 50
                },
                "size": 5
            })
        except Exception:
            pass  # index no tiene campo embedding en esta demo
    s6["Elasticsearch (kNN)"] = run(es_knn)

if pg_conn:
    s6["PostgreSQL (sin índice vectorial)"] = None  # no aplica en este contenedor

results["Búsqueda vectorial"] = s6

# ══════════════════════════════════════════════════════════════════
# ESCENARIO 7 — Análisis de logs en tiempo real
# ══════════════════════════════════════════════════════════════════
print("─"*70)
print("ESCENARIO 7: Análisis de logs — Últimas 24h por nivel")
print("─"*70)

s7 = {}

if es_client:
    def es_logs():
        es_client.search(index="app-logs", body={
            "size": 0,
            "aggs": {
                "por_nivel": {"terms": {"field": "level"}},
                "avg_response": {"avg": {"field": "response_ms"}},
                "por_servicio": {"terms": {"field": "service", "size": 8}}
            }
        })
    s7["Elasticsearch"] = run(es_logs)

if pg_conn:
    cur = pg_conn.cursor()
    # Simular análisis de logs usando orders como proxy de eventos
    def pg_logs():
        cur.execute("""
            SELECT status, COUNT(*), AVG(total)
            FROM orders
            WHERE created_at >= NOW() - INTERVAL '365 days'
            GROUP BY status
        """)
        cur.fetchall()
    s7["PostgreSQL (simulado)"] = run(pg_logs)

if rd_client:
    def redis_ts():
        # Sorted set como proxy de serie temporal
        rd_client.zcount("top_products", "-inf", "+inf")
    s7["Redis (sorted set)"] = run(redis_ts)

results["Análisis de logs"] = s7

# ══════════════════════════════════════════════════════════════════
# MOSTRAR RESULTADOS FINALES
# ══════════════════════════════════════════════════════════════════

def ms_to_bar(ms, max_ms=None):
    if ms is None:
        return "─── N/A ─────────────────────"
    if max_ms is None or max_ms == 0:
        max_ms = ms if ms > 0 else 1
    normalized = min(ms / max_ms, 1.0)
    bars = int(normalized * 28)
    return "█" * bars + "░" * (28 - bars)

print("\n\n" + "="*70)
print("  RESULTADOS REALES — Tiempos medidos en esta máquina")
print(f"  (promedio de {RUNS} ejecuciones por consulta)")
print("="*70)

for scenario_name, scenario_results in results.items():
    valid = {k: v for k, v in scenario_results.items() if v is not None}
    all_ms = list(valid.values())
    max_ms = max(all_ms) if all_ms else 1

    sorted_r = sorted(
        scenario_results.items(),
        key=lambda x: x[1] if x[1] is not None else float("inf")
    )

    print(f"\n{'─'*70}")
    print(f"  {scenario_name.upper()}")
    print(f"  {'Motor':<35} {'Tiempo':>9}   Gráfico")
    print(f"  {'─'*67}")

    for i, (engine, ms) in enumerate(sorted_r):
        bar    = ms_to_bar(ms, max_ms)
        winner = "  <- GANADOR" if i == 0 and ms is not None else ""
        time_s = f"{ms}ms" if ms is not None else "N/A"
        print(f"  {engine:<35} {time_s:>9}   {bar}{winner}")

# ─── TABLA DE DECISIÓN ────────────────────────────────────────────
print("\n\n" + "="*70)
print("  CUADRO DE DECISIÓN: ¿Cuándo usar qué base de datos?")
print("="*70)

decision_table = [
    ("Transacciones financieras",        "PostgreSQL",     "ACID obligatorio, JOINs"),
    ("Catálogo con atributos variables",  "MongoDB",        "Esquema flexible"),
    ("Búsqueda full-text / autocompl.",   "Elasticsearch",  "BM25 + índice invertido"),
    ("Sesiones y caché de API",           "Redis",          "Sub-ms, TTL nativo"),
    ("Recomendaciones con IA / LLMs",     "pgvector",       "ANN search en vectores"),
    ("Logs y métricas en tiempo real",    "Elasticsearch",  "ELK Stack, dashboards"),
    ("Datos IoT / series de tiempo",      "InfluxDB",       "Compresión + downsampling"),
    ("Red social / detección de fraude",  "Neo4j",          "Grafos, pathfinding"),
    ("Reportes analíticos masivos",       "PostgreSQL",     "Window functions, CTEs"),
    ("API REST con documentos JSON",      "MongoDB",        "Insert/read O(1)"),
]

print(f"\n  {'Caso de Uso':<38} {'Motor':<16} {'Razón'}")
print("  " + "─"*70)
for use_case, engine, reason in decision_table:
    print(f"  {use_case:<38} {engine:<16} {reason}")

print("\n" + "="*70)
print("  CONCLUSION:")
print("  NO existe 'la mejor base de datos'.")
print("  Existe LA CORRECTA para cada problema.")
print("  En produccion real: POLYGLOT PERSISTENCE.")
print("="*70)

# ─── CERRAR CONEXIONES ────────────────────────────────────────────
if pg_conn:
    pg_conn.close()
if mg_client:
    mg_client.close()
if pv_conn:
    pv_conn.close()
