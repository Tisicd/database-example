"""
=====================================================================
 DEMO REDIS — Base de datos en memoria
 Caso de uso: Caché, sesiones, carrito, rate limiting
 Requiere: pip install redis
 Docker:   docker run -p 6379:6379 redis:7
=====================================================================
"""

import redis
import json
import time
import random

print("\n" + "="*60)
print("  DEMO REDIS — Motor en Memoria")
print("="*60)

r = redis.Redis(host="localhost", port=6379, decode_responses=True)
r.flushdb()

# ─── DEMO 1: Caché de productos ────────────────────────────────────
print("\n[DEMO 1] Caché de consultas — Diferencia SIN vs CON caché\n")

def get_product_from_db(product_id):
    """Simula una consulta lenta a PostgreSQL"""
    time.sleep(0.05)  # 50ms simulando I/O a base de datos
    return {"product_id": product_id, "name": f"Producto {product_id}", "price": round(random.uniform(10, 500), 2)}

def get_product_cached(product_id):
    cache_key = f"product:{product_id}"
    cached = r.get(cache_key)
    if cached:
        return json.loads(cached), "HIT"
    product = get_product_from_db(product_id)
    r.setex(cache_key, 300, json.dumps(product))  # TTL: 5 minutos
    return product, "MISS"

# Primera llamada (MISS — va a DB)
product_ids = [101, 202, 303, 101, 202, 101]  # 101 y 202 se repiten
print(f"  {'Product ID':<12} {'Cache':>6} {'Tiempo':>10}")
print("  " + "-"*30)
for pid in product_ids:
    t0 = time.time()
    _, status = get_product_cached(pid)
    elapsed = (time.time() - t0) * 1000
    indicator = "🔴 DB" if status == "MISS" else "🟢 Cache"
    print(f"  product:{pid:<6} {indicator:>10}  {elapsed:>8.1f}ms")

print("\n  → Hits en caché: microsegundos vs 50ms de DB I/O")

# ─── DEMO 2: Carrito de compras ─────────────────────────────────────
print("\n[DEMO 2] Carrito de compras con Hash\n")

user_id = 42
cart_key = f"cart:{user_id}"
r.delete(cart_key)

# Agregar items al carrito
items = {
    "product:101": "2",
    "product:505": "1",
    "product:303": "3"
}
r.hset(cart_key, mapping=items)
r.expire(cart_key, 3600)  # Expira en 1 hora

cart = r.hgetall(cart_key)
print(f"  Carrito del usuario {user_id}:")
for product, qty in cart.items():
    print(f"    {product:<15} → cantidad: {qty}")
print(f"  TTL restante: {r.ttl(cart_key)}s")

# ─── DEMO 3: Rate Limiting ──────────────────────────────────────────
print("\n[DEMO 3] Rate Limiting — Máximo 5 requests por minuto por IP\n")

def check_rate_limit(ip: str, limit: int = 5, window: int = 60) -> dict:
    key = f"ratelimit:{ip}:{int(time.time()) // window}"
    pipe = r.pipeline()
    pipe.incr(key)
    pipe.expire(key, window)
    count, _ = pipe.execute()
    return {"ip": ip, "count": count, "allowed": count <= limit, "limit": limit}

ip = "192.168.1.100"
print(f"  {'Request #':<12} {'IP':<16} {'Count':>6} {'Permitido':>10}")
print("  " + "-"*47)
for i in range(1, 8):
    result = check_rate_limit(ip)
    status = "✅ OK" if result["allowed"] else "🚫 BLOQUEADO"
    print(f"  Request {i:<5}  {ip:<16} {result['count']:>6}/{result['limit']:<6} {status}")

# ─── DEMO 4: Pub/Sub Notificaciones ─────────────────────────────────
print("\n[DEMO 4] Sorted Set — Ranking de productos más vendidos\n")
r.delete("top_products")
sales = {f"product:{random.randint(1,100)}": random.randint(50, 5000) for _ in range(20)}
for product, sales_count in sales.items():
    r.zadd("top_products", {product: sales_count})

print("  Top 5 productos más vendidos:")
top5 = r.zrevrange("top_products", 0, 4, withscores=True)
for rank, (product, score) in enumerate(top5, 1):
    print(f"  #{rank}  {product:<15}  {int(score):,} ventas")

print("\n" + "="*60)
print("  CONCLUSIÓN REDIS:")
print("  ✅ Ideal para: caché, sesiones, rate limiting, rankings")
print("  ✅ Latencia sub-milisegundo, TTL nativo, pub/sub")
print("  ❌ No ideal para: datos persistentes, relaciones, full-text")
print("="*60)
