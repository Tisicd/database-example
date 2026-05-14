"""
=====================================================================
 DEMO ELASTICSEARCH — Motor de busqueda y analisis de logs
 FIX 1: DEMO 2 busca por categoria en lugar de "laptop" (no existe en datos)
 FIX 2: DEMO 3 usa resp.body["aggregations"] en vez de resp["aggs"]
         (API 8.x cambio la clave de "aggs" a "aggregations")
=====================================================================
"""

import json
import time
import warnings
warnings.filterwarnings("ignore")  # suprimir DeprecationWarning de request_timeout

from elasticsearch import Elasticsearch, helpers

print("\n" + "="*60)
print("  DEMO ELASTICSEARCH - Busqueda y Analisis de Logs")
print("="*60)

# ─── CONEXION ─────────────────────────────────────────────────────
es = Elasticsearch("http://localhost:9200", request_timeout=60)
info = es.info()
print(f"\n   Conectado a Elasticsearch {info['version']['number']}")
print(f"   Cluster: {info['cluster_name']}")

# ─── INDICES ──────────────────────────────────────────────────────
print("\n[1] Creando indices con mappings optimizados...")

if es.indices.exists(index="products"):
    es.indices.delete(index="products")
if es.indices.exists(index="app-logs"):
    es.indices.delete(index="app-logs")

es.indices.create(index="products", body={
    "settings": {
        "number_of_shards": 2, "number_of_replicas": 0,
        "analysis": {
            "analyzer": {
                "spanish_analyzer": {
                    "type": "custom", "tokenizer": "standard",
                    "filter": ["lowercase", "spanish_stop", "asciifolding"]
                }
            },
            "filter": {
                "spanish_stop": {"type": "stop", "stopwords": "_spanish_"}
            }
        }
    },
    "mappings": {
        "properties": {
            "name":        {"type": "text", "analyzer": "spanish_analyzer",
                            "fields": {"keyword": {"type": "keyword"}}},
            "description": {"type": "text", "analyzer": "spanish_analyzer"},
            "category":    {"type": "keyword"},
            "subcategory": {"type": "keyword"},
            "price":       {"type": "float"},
            "rating":      {"type": "float"},
            "stock":       {"type": "integer"},
            "tags":        {"type": "keyword"},
            "is_active":   {"type": "boolean"},
            "created_at":  {"type": "date"},
        }
    }
})

es.indices.create(index="app-logs", body={
    "settings": {"number_of_shards": 2, "number_of_replicas": 0},
    "mappings": {
        "properties": {
            "timestamp":   {"type": "date"},
            "level":       {"type": "keyword"},
            "service":     {"type": "keyword"},
            "message":     {"type": "text"},
            "host":        {"type": "keyword"},
            "response_ms": {"type": "integer"},
            "status_code": {"type": "integer"},
            "user_id":     {"type": "long"},
            "trace_id":    {"type": "keyword"},
            "ip":          {"type": "ip"},
            "method":      {"type": "keyword"},
            "path":        {"type": "keyword"},
        }
    }
})
print("   OK Indices creados con mappings y analyzer espanol")

# ─── CARGA MASIVA (Bulk API) ──────────────────────────────────────
print("\n[2] Carga masiva con Bulk API...")

def bulk_index(index_name, filepath, id_field):
    with open(filepath, encoding="utf-8") as f:
        data = json.load(f)
    t0 = time.time()
    actions = [{"_index": index_name, "_id": d[id_field], "_source": d} for d in data]
    # Usar es.options() para evitar el DeprecationWarning
    success, failed = helpers.bulk(
        es.options(request_timeout=120),
        actions,
        chunk_size=5000
    )
    print(f"   OK {success:,} docs en '{index_name}' -> {time.time()-t0:.1f}s | Fallidos: {len(failed) if isinstance(failed, list) else failed}")

bulk_index("products", "data/products.json", "product_id")
bulk_index("app-logs", "data/logs.json",     "log_id")
es.indices.refresh(index=["products", "app-logs"])

# ─── DEMOS ────────────────────────────────────────────────────────
print("\n[3] CONSULTAS DE DEMOSTRACION\n")

# DEMO 1: Busqueda full-text con BM25
print("-"*55)
print('DEMO 1: Busqueda full-text - "auriculares"')
print("        Ventaja: fuzziness, boosting, relevancia automatica")
t0 = time.time()
resp = es.search(index="products", body={
    "query": {
        "multi_match": {
            "query":     "auriculares",
            "fields":    ["name^3", "description", "subcategory^2"],
            "fuzziness": "AUTO",
            "type":      "best_fields"
        }
    },
    "_source": ["name", "category", "price", "rating"],
    "size": 5
})
elapsed = time.time() - t0
total = resp["hits"]["total"]["value"]
print(f"\n  {total:,} resultados encontrados:")
print(f"  {'Score':<8} {'Nombre':<38} {'Precio':>8}  {'Rating'}")
print("  " + "-"*65)
for hit in resp["hits"]["hits"]:
    s = hit["_source"]
    print(f"  {hit['_score']:<8.2f} {s['name'][:36]:<38} ${s['price']:>7.2f}  {s['rating']}")
print(f"\n   Tiempo: {elapsed*1000:.1f}ms  <- BM25 scoring + fuzziness")

# DEMO 2: Bool query con filtros (FIX: buscar por categoria que SI existe)
print("\n" + "-"*55)
print("DEMO 2: Bool query - Electronica activa entre $200-$1000, rating >= 4")
t0 = time.time()
resp = es.search(index="products", body={
    "query": {
        "bool": {
            "must":   [{"term": {"category": "Electronica"}}],
            "filter": [
                {"term":  {"is_active": True}},
                {"range": {"price":  {"gte": 200, "lte": 1000}}},
                {"range": {"rating": {"gte": 4.0}}},
            ]
        }
    },
    "sort": [{"rating": "desc"}, {"price": "asc"}],
    "_source": ["name", "subcategory", "price", "rating"],
    "size": 8
})
elapsed = time.time() - t0
total = resp["hits"]["total"]["value"]
print(f"  {total:,} resultados en {elapsed*1000:.1f}ms")
print(f"  {'Nombre':<38} {'Subcat':<15} {'Precio':>8}  {'Rating'}")
print("  " + "-"*68)
for h in resp["hits"]["hits"]:
    s = h["_source"]
    print(f"  {s['name'][:36]:<38} {s.get('subcategory',''):<15} ${s['price']:>7.2f}  {s['rating']}")
print(f"\n   Tiempo: {elapsed*1000:.1f}ms  <- Filtros sin penalizar score de relevancia")

# DEMO 3: Aggregations en logs (FIX: usar resp.body para API 8.x)
print("\n" + "-"*55)
print("DEMO 3: Aggregations en logs - Dashboard en tiempo real")
t0 = time.time()
resp = es.search(index="app-logs", body={
    "size": 0,
    "query": {"range": {"timestamp": {"gte": "2023-01-01", "lte": "2024-12-31"}}},
    "aggs": {
        "por_nivel": {
            "terms": {"field": "level", "size": 10},
            "aggs": {
                "por_servicio": {"terms": {"field": "service", "size": 4}},
                "avg_response": {"avg": {"field": "response_ms"}}
            }
        },
        "top_paths_lentos": {
            "terms": {"field": "path", "size": 5},
            "aggs": {
                "latencia": {"percentiles": {"field": "response_ms", "percents": [50, 95, 99]}}
            }
        }
    }
})
elapsed = time.time() - t0

# FIX CLAVE: En ES 8.x la respuesta puede estar en "aggregations" O en "aggs"
# resp.body es un dict puro que siempre funciona
resp_dict = resp.body if hasattr(resp, "body") else dict(resp)
aggs = resp_dict.get("aggregations") or resp_dict.get("aggs", {})

print(f"\n  Logs por nivel de severidad:")
for bucket in aggs.get("por_nivel", {}).get("buckets", []):
    avg_ms = bucket.get("avg_response", {}).get("value") or 0
    print(f"  {bucket['key']:<10} {bucket['doc_count']:>8,} logs | Avg: {avg_ms:.0f}ms")
    for sub in bucket.get("por_servicio", {}).get("buckets", [])[:3]:
        print(f"    -> {sub['key']:<32} {sub['doc_count']:>5,} logs")

print(f"\n  Percentiles de latencia por endpoint:")
for bucket in aggs.get("top_paths_lentos", {}).get("buckets", []):
    p = bucket.get("latencia", {}).get("values", {})
    p50  = p.get("50.0")  or p.get(50,  0)
    p95  = p.get("95.0")  or p.get(95,  0)
    p99  = p.get("99.0")  or p.get(99,  0)
    print(f"  {bucket['key']:<32} p50:{p50:.0f}ms  p95:{p95:.0f}ms  p99:{p99:.0f}ms")

print(f"\n   Tiempo aggregation: {elapsed*1000:.1f}ms  <- Analisis en tiempo real sobre 300k logs")

# DEMO 4: Autocompletado
print("\n" + "-"*55)
print("DEMO 4: Autocompletado - Busqueda mientras escribes")
for query in ["Electr", "Auri", "Smart"]:
    t0 = time.time()
    resp = es.search(index="products", body={
        "query": {
            "match_phrase_prefix": {
                "name": {"query": query, "max_expansions": 10}
            }
        },
        "_source": ["name"],
        "size": 3
    })
    elapsed = time.time() - t0
    hits = [h["_source"]["name"][:28] for h in resp["hits"]["hits"]]
    print(f"  '{query}' -> {hits}  ({elapsed*1000:.1f}ms)")

print("\n" + "="*60)
print("  CONCLUSION ELASTICSEARCH:")
print("  [OK] Ideal: busqueda full-text, logs, analisis en tiempo real")
print("  [OK] BM25, aggregations, percentiles, autocompletado")
print("  [OK] ELK Stack: Elasticsearch + Logstash + Kibana")
print("  [NO] No ideal: transacciones, consistencia fuerte, JOINs")
print("="*60)