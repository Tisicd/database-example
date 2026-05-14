"""
=====================================================================
 DEMO MONGODB — Base de datos documental
 Caso de uso: Catálogo de productos con esquema flexible
 Requiere: pip install pymongo
 Docker:   docker run -p 27017:27017 mongo:7
=====================================================================
"""

import json
import time
from pymongo import MongoClient, ASCENDING, DESCENDING, TEXT
from pymongo.operations import SearchIndexModel

print("\n" + "="*60)
print("  DEMO MONGODB — Motor Documental")
print("="*60)

# ─── CONEXIÓN ─────────────────────────────────────────────────────
client = MongoClient("mongodb://localhost:27017/")
db     = client["ecommerce"]

# ─── CARGA DE DATOS ───────────────────────────────────────────────
print("\n[1] Cargando datos en MongoDB...")

# Productos (con esquema variable por categoría — ideal para Mongo)
print("   Cargando productos...")
db.products.drop()
with open("data/products.json", encoding="utf-8") as f:
    products = json.load(f)

t0 = time.time()
# insert_many en lotes de 10k para mayor velocidad
batch_size = 10_000
for i in range(0, len(products), batch_size):
    db.products.insert_many(products[i:i+batch_size], ordered=False)
print(f"   ✅ {len(products):,} productos insertados en {time.time()-t0:.1f}s")

# Usuarios también
print("   Cargando usuarios...")
db.users.drop()
with open("data/users.json", encoding="utf-8") as f:
    users = json.load(f)
t0 = time.time()
for i in range(0, len(users), batch_size):
    db.users.insert_many(users[i:i+batch_size], ordered=False)
print(f"   ✅ {len(users):,} usuarios insertados en {time.time()-t0:.1f}s")

# ─── ÍNDICES ──────────────────────────────────────────────────────
print("\n[2] Creando índices...")
db.products.create_index([("category", ASCENDING)])
db.products.create_index([("price", ASCENDING)])
db.products.create_index([("rating", DESCENDING)])
db.products.create_index([("name", TEXT), ("description", TEXT)])  # Full-text básico
db.products.create_index([("is_active", 1), ("category", 1), ("rating", -1)])  # Compuesto
print("   ✅ Índices creados")

# ─── CONSULTAS DE DEMOSTRACIÓN ─────────────────────────────────────
print("\n[3] CONSULTAS DE DEMOSTRACIÓN\n")

# DEMO 1: Consulta con filtro en campo anidado (atributos variables)
print("─"*50)
print("DEMO 1: Consulta en atributos variables (imposible en SQL sin JSON)")
t0 = time.time()
electronics = list(db.products.find(
    {
        "category": "Electrónica",
        "attributes.brand": {"$in": ["Samsung", "Apple"]},
        "price": {"$lte": 800},
        "is_active": True,
        "rating": {"$gte": 4.0}
    },
    {"name": 1, "price": 1, "rating": 1, "attributes.brand": 1, "_id": 0}
).sort("rating", -1).limit(10))
elapsed = time.time() - t0
print(f"{'Producto':<40} {'Marca':<10} {'Precio':>8} {'Rating':>7}")
print("-"*68)
for p in electronics:
    brand = p.get("attributes", {}).get("brand", "N/A")
    print(f"{p['name'][:38]:<40} {brand:<10} {p['price']:>8.2f} {p['rating']:>7.1f}")
print(f"\n   ⏱  Tiempo: {elapsed*1000:.1f}ms  ← Atributos anidados sin esquema fijo")

# DEMO 2: Aggregation Pipeline
print("\n─"*50)
print("DEMO 2: Aggregation Pipeline — Precio promedio y rating por categoría")
t0 = time.time()
pipeline = [
    {"$match": {"is_active": True}},
    {"$group": {
        "_id": {"category": "$category", "subcategory": "$subcategory"},
        "avg_price":   {"$avg": "$price"},
        "avg_rating":  {"$avg": "$rating"},
        "total_stock": {"$sum": "$stock"},
        "count":       {"$sum": 1}
    }},
    {"$sort": {"_id.category": 1, "avg_price": -1}},
    {"$limit": 15}
]
results = list(db.products.aggregate(pipeline))
elapsed = time.time() - t0
print(f"{'Categoría':<15} {'Subcategoría':<20} {'Precio Avg':>11} {'Rating Avg':>11} {'Count':>7}")
print("-"*68)
for r in results:
    print(f"{r['_id']['category']:<15} {r['_id']['subcategory']:<20} "
          f"{r['avg_price']:>11.2f} {r['avg_rating']:>11.2f} {r['count']:>7}")
print(f"\n   ⏱  Tiempo: {elapsed*1000:.1f}ms")

# DEMO 3: Actualizar atributos sin ALTER TABLE (esquema flexible)
print("\n─"*50)
print("DEMO 3: Actualizar campo inexistente SIN migración de esquema")
print("   → En PostgreSQL necesitarías: ALTER TABLE ADD COLUMN (downtime potential)")
print("   → En MongoDB: $set directo, sin afectar otros documentos\n")

t0 = time.time()
result = db.products.update_many(
    {"category": "Electrónica", "attributes.warranty_yr": {"$gte": 2}},
    {"$set": {"attributes.extended_warranty_available": True,
              "attributes.warranty_tier": "premium"}}
)
elapsed = time.time() - t0
print(f"   ✅ {result.modified_count:,} productos actualizados en {elapsed*1000:.1f}ms")
print("   → Otros documentos NO fueron afectados (sin default NULL en toda la tabla)")

# DEMO 4: $facet — múltiples agregaciones en una sola query (para filtros de e-commerce)
print("\n─"*50)
print("DEMO 4: $facet — Filtros tipo Amazon (categorías + rangos de precio)")
t0 = time.time()
pipeline_facet = [
    {"$match": {"is_active": True, "rating": {"$gte": 3.5}}},
    {"$facet": {
        "por_categoria": [
            {"$group": {"_id": "$category", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}}
        ],
        "por_precio": [
            {"$bucket": {
                "groupBy": "$price",
                "boundaries": [0, 50, 200, 500, 1000, 2001],
                "default": "Otro",
                "output": {"count": {"$sum": 1}, "avg_rating": {"$avg": "$rating"}}
            }}
        ],
        "estadisticas": [
            {"$group": {
                "_id": None,
                "total": {"$sum": 1},
                "precio_min": {"$min": "$price"},
                "precio_max": {"$max": "$price"},
                "precio_avg": {"$avg": "$price"},
            }}
        ]
    }}
]
facet_result = list(db.products.aggregate(pipeline_facet))[0]
elapsed = time.time() - t0

print(f"\n  Por Categoría:")
for cat in facet_result["por_categoria"][:5]:
    print(f"    {cat['_id']:<18} → {cat['count']:>5} productos")

print(f"\n  Por Rango de Precio:")
labels = ["$0-50", "$50-200", "$200-500", "$500-1000", "$1000+"]
for i, bucket in enumerate(facet_result["por_precio"]):
    label = labels[i] if i < len(labels) else "Otro"
    print(f"    {label:<12} → {bucket['count']:>5} productos")

stats = facet_result["estadisticas"][0]
print(f"\n  Estadísticas: {stats['total']:,} productos | "
      f"Min: ${stats['precio_min']:.2f} | Max: ${stats['precio_max']:.2f} | "
      f"Avg: ${stats['precio_avg']:.2f}")
print(f"\n   ⏱  Tiempo total $facet: {elapsed*1000:.1f}ms  ← Una sola query")

print("\n" + "="*60)
print("  CONCLUSIÓN MONGODB:")
print("  ✅ Ideal para: catálogos, CMS, APIs REST, esquema variable")
print("  ✅ Aggregation pipeline, $facet, atributos anidados")
print("  ❌ No ideal para: transacciones multi-tabla, reportes JOIN complejos")
print("="*60)

client.close()