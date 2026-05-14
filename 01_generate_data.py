"""
=====================================================================
 GENERADOR DE DATASET E-COMMERCE — 1,000,000 registros
 Uso: python 01_generate_data.py
 Genera archivos JSON/CSV listos para importar en cada motor de BD
=====================================================================
"""

import json
import csv
import random
import time
import os
from datetime import datetime, timedelta
from faker import Faker

fake = Faker("es_ES")
fake_en = Faker("en_US")  # Para ISBN que no funciona bien en es_ES
random.seed(42)

OUTPUT_DIR = "data"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ─────────────────────────────────────────────
# CONFIGURACIÓN DE VOLUMEN
# ─────────────────────────────────────────────
N_USERS      = 100_000
N_PRODUCTS   = 50_000
N_ORDERS     = 500_000
N_LOGS       = 300_000
N_REVIEWS    = 50_000   # para vectorial

# ─────────────────────────────────────────────
# CATÁLOGOS BASE
# ─────────────────────────────────────────────
CATEGORIES = [
    "Electrónica", "Ropa", "Hogar", "Deportes",
    "Libros", "Juguetes", "Belleza", "Automotriz",
    "Alimentación", "Jardín"
]

SUBCATEGORIES = {
    "Electrónica":  ["Smartphones", "Laptops", "Tablets", "Auriculares", "Cámaras"],
    "Ropa":         ["Camisetas", "Pantalones", "Zapatos", "Chaquetas", "Accesorios"],
    "Hogar":        ["Muebles", "Cocina", "Decoración", "Iluminación", "Baño"],
    "Deportes":     ["Fútbol", "Running", "Ciclismo", "Natación", "Gym"],
    "Libros":       ["Ficción", "Ciencia", "Historia", "Programación", "Negocios"],
    "Juguetes":     ["Educativos", "Acción", "Muñecas", "Juegos de Mesa", "LEGO"],
    "Belleza":      ["Skincare", "Maquillaje", "Perfumes", "Cabello", "Uñas"],
    "Automotriz":   ["Accesorios", "Herramientas", "Limpieza", "Electrónica", "Llantas"],
    "Alimentación": ["Orgánico", "Bebidas", "Snacks", "Suplementos", "Gourmet"],
    "Jardín":       ["Plantas", "Herramientas", "Riego", "Semillas", "Macetas"],
}

STATUS_OPTIONS    = ["pending", "processing", "shipped", "delivered", "cancelled", "returned"]
STATUS_WEIGHTS    = [0.05, 0.10, 0.15, 0.55, 0.10, 0.05]
LOG_LEVELS        = ["INFO", "WARNING", "ERROR", "DEBUG"]
LOG_LEVEL_WEIGHTS = [0.60, 0.20, 0.10, 0.10]
SERVICES          = ["api-gateway", "order-service", "payment-service",
                     "inventory-service", "user-service", "search-service",
                     "notification-service", "recommendation-service"]
PAYMENT_METHODS   = ["credit_card", "debit_card", "paypal", "bank_transfer", "crypto"]
COUNTRIES         = ["Ecuador", "Colombia", "Perú", "Chile", "Argentina",
                     "México", "España", "USA", "Brasil", "Uruguay"]

START_DATE = datetime(2023, 1, 1)
END_DATE   = datetime(2024, 12, 31)

def rand_date():
    delta = END_DATE - START_DATE
    return START_DATE + timedelta(seconds=random.randint(0, int(delta.total_seconds())))

# ─────────────────────────────────────────────
# 1. USUARIOS (para PostgreSQL y MongoDB)
# ─────────────────────────────────────────────
def generate_users():
    print(f"[1/5] Generando {N_USERS:,} usuarios...")
    t0 = time.time()
    users = []
    for i in range(1, N_USERS + 1):
        country = random.choice(COUNTRIES)
        created = rand_date()
        users.append({
            "user_id":       i,
            "name":          fake.name(),
            "email":         f"user{i}@{fake.free_email_domain()}",
            "phone":         fake.phone_number(),
            "country":       country,
            "city":          fake.city(),
            "address":       fake.address().replace("\n", ", "),
            "age":           random.randint(18, 75),
            "gender":        random.choice(["M", "F", "Other"]),
            "tier":          random.choice(["bronze", "silver", "gold", "platinum"]),
            "total_spent":   round(random.uniform(0, 15000), 2),
            "is_active":     random.random() > 0.1,
            "created_at":    created.isoformat(),
            "last_login":    (created + timedelta(days=random.randint(0, 400))).isoformat(),
        })
        if i % 25000 == 0:
            print(f"   ... {i:,} usuarios generados")
    path = f"{OUTPUT_DIR}/users.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(users, f, ensure_ascii=False)
    print(f"   ✅ {path}  ({time.time()-t0:.1f}s)\n")
    return users

# ─────────────────────────────────────────────
# 2. PRODUCTOS (para MongoDB — esquema flexible)
# ─────────────────────────────────────────────
def generate_products():
    print(f"[2/5] Generando {N_PRODUCTS:,} productos...")
    t0 = time.time()
    products = []
    for i in range(1, N_PRODUCTS + 1):
        cat    = random.choice(CATEGORIES)
        subcat = random.choice(SUBCATEGORIES[cat])
        price  = round(random.uniform(1, 2000), 2)

        # Atributos específicos por categoría (esquema variable → ideal MongoDB)
        attrs = {}
        if cat == "Electrónica":
            attrs = {
                "brand":       random.choice(["Samsung", "Apple", "Sony", "LG", "Huawei"]),
                "warranty_yr": random.choice([1, 2, 3]),
                "color":       random.choice(["Negro", "Blanco", "Plateado", "Azul"]),
                "weight_kg":   round(random.uniform(0.1, 5.0), 2),
            }
        elif cat == "Ropa":
            attrs = {
                "brand":    random.choice(["Nike", "Adidas", "Zara", "H&M", "Levi's"]),
                "size":     random.choice(["XS", "S", "M", "L", "XL", "XXL"]),
                "color":    fake.color_name(),
                "material": random.choice(["Algodón", "Poliéster", "Lino", "Cuero"]),
            }
        elif cat == "Libros":
            attrs = {
                "author":   fake.name(),
                "pages":    random.randint(80, 900),
                "language": random.choice(["Español", "Inglés", "Francés"]),
                "isbn":     fake_en.isbn13(),
            }
        else:
            attrs = {
                "brand":  fake.company(),
                "weight": round(random.uniform(0.1, 20), 2),
            }

        products.append({
            "product_id":   i,
            "name":         f"{fake.word().capitalize()} {subcat} {fake.word().capitalize()}",
            "description":  fake.paragraph(nb_sentences=3),
            "category":     cat,
            "subcategory":  subcat,
            "price":        price,
            "stock":        random.randint(0, 500),
            "rating":       round(random.uniform(1, 5), 1),
            "reviews_count":random.randint(0, 5000),
            "is_active":    random.random() > 0.05,
            "created_at":   rand_date().isoformat(),
            "attributes":   attrs,          # <-- esquema variable por categoría
            "tags":         random.sample(
                ["oferta", "nuevo", "popular", "exclusivo",
                 "eco", "premium", "liquidación", "importado"],
                k=random.randint(1, 4)
            ),
            "images": [f"https://cdn.tienda.com/products/{i}/img_{j}.jpg"
                       for j in range(random.randint(1, 5))],
        })
        if i % 10000 == 0:
            print(f"   ... {i:,} productos generados")
    path = f"{OUTPUT_DIR}/products.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(products, f, ensure_ascii=False)
    print(f"   ✅ {path}  ({time.time()-t0:.1f}s)\n")
    return products

# ─────────────────────────────────────────────
# 3. ÓRDENES (para PostgreSQL — transaccional)
# ─────────────────────────────────────────────
def generate_orders(users, products):
    print(f"[3/5] Generando {N_ORDERS:,} órdenes...")
    t0 = time.time()
    orders     = []
    order_items = []
    item_id    = 1

    for i in range(1, N_ORDERS + 1):
        user      = random.choice(users)
        created   = rand_date()
        status    = random.choices(STATUS_OPTIONS, STATUS_WEIGHTS)[0]
        n_items   = random.randint(1, 6)
        chosen    = random.sample(products, n_items)
        subtotal  = sum(p["price"] * random.randint(1, 3) for p in chosen)
        discount  = round(subtotal * random.uniform(0, 0.2), 2)
        shipping  = round(random.uniform(0, 15), 2)
        total     = round(subtotal - discount + shipping, 2)

        orders.append({
            "order_id":       i,
            "user_id":        user["user_id"],
            "status":         status,
            "payment_method": random.choice(PAYMENT_METHODS),
            "subtotal":       round(subtotal, 2),
            "discount":       discount,
            "shipping":       shipping,
            "total":          total,
            "country":        user["country"],
            "created_at":     created.isoformat(),
            "updated_at":     (created + timedelta(hours=random.randint(1, 72))).isoformat(),
        })
        for p in chosen:
            qty = random.randint(1, 3)
            order_items.append({
                "item_id":    item_id,
                "order_id":   i,
                "product_id": p["product_id"],
                "quantity":   qty,
                "unit_price": p["price"],
                "subtotal":   round(p["price"] * qty, 2),
            })
            item_id += 1

        if i % 100000 == 0:
            print(f"   ... {i:,} órdenes generadas")

    # Guardar órdenes como CSV (ideal para importar en PostgreSQL con COPY)
    path_o = f"{OUTPUT_DIR}/orders.csv"
    with open(path_o, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=orders[0].keys())
        w.writeheader(); w.writerows(orders)

    path_i = f"{OUTPUT_DIR}/order_items.csv"
    with open(path_i, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=order_items[0].keys())
        w.writeheader(); w.writerows(order_items)

    print(f"   ✅ {path_o}  ({time.time()-t0:.1f}s)")
    print(f"   ✅ {path_i}\n")
    return orders

# ─────────────────────────────────────────────
# 4. LOGS DE SISTEMA (para Elasticsearch)
# ─────────────────────────────────────────────
def generate_logs():
    print(f"[4/5] Generando {N_LOGS:,} logs de sistema...")
    t0 = time.time()
    logs = []
    error_msgs = [
        "Connection timeout to database",
        "Payment gateway returned 503",
        "Inventory sync failed: product not found",
        "JWT token expired",
        "Rate limit exceeded for IP",
        "Null pointer exception in OrderService",
        "Disk I/O error on shard 3",
        "Memory heap exceeded 80%",
    ]
    info_msgs = [
        "Request processed successfully",
        "User authenticated",
        "Order created",
        "Email notification sent",
        "Cache hit for product query",
        "Payment confirmed",
        "Inventory updated",
        "Search query completed",
    ]
    for i in range(1, N_LOGS + 1):
        level   = random.choices(LOG_LEVELS, LOG_LEVEL_WEIGHTS)[0]
        service = random.choice(SERVICES)
        ts      = rand_date()
        msg     = random.choice(error_msgs if level == "ERROR" else info_msgs)
        logs.append({
            "log_id":       i,
            "timestamp":    ts.isoformat(),
            "level":        level,
            "service":      service,
            "message":      msg,
            "host":         f"node-{random.randint(1, 20)}.cluster.internal",
            "response_ms":  random.randint(5, 5000) if level != "ERROR" else random.randint(3000, 30000),
            "status_code":  random.choice([200, 200, 200, 201, 400, 404, 500, 503])
                            if level != "INFO" else random.choice([200, 201, 204]),
            "user_id":      random.randint(1, N_USERS) if random.random() > 0.3 else None,
            "trace_id":     fake.uuid4(),
            "ip":           fake.ipv4(),
            "method":       random.choice(["GET", "POST", "PUT", "DELETE", "PATCH"]),
            "path":         random.choice([
                "/api/v1/orders", "/api/v1/products", "/api/v1/users",
                "/api/v1/payments", "/api/v1/search", "/api/v1/auth/login",
            ]),
        })
        if i % 75000 == 0:
            print(f"   ... {i:,} logs generados")

    path = f"{OUTPUT_DIR}/logs.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(logs, f, ensure_ascii=False)
    print(f"   ✅ {path}  ({time.time()-t0:.1f}s)\n")
    return logs

# ─────────────────────────────────────────────
# 5. REVIEWS / EMBEDDINGS (para Vectorial)
# ─────────────────────────────────────────────
def generate_reviews(users, products):
    print(f"[5/5] Generando {N_REVIEWS:,} reviews (para base vectorial)...")
    t0 = time.time()
    reviews = []
    sentiments = ["positivo", "negativo", "neutro"]
    positive_phrases = [
        "Excelente producto, superó mis expectativas.",
        "Muy buena calidad, lo recomendaría sin dudar.",
        "Llegó rápido y en perfecto estado.",
        "Relación calidad-precio inmejorable.",
        "Increíble, exactamente lo que necesitaba.",
    ]
    negative_phrases = [
        "No llegó en el tiempo prometido.",
        "La calidad es inferior a lo mostrado.",
        "Tuve problemas con el servicio al cliente.",
        "El producto vino dañado.",
        "No cumplió con las expectativas.",
    ]
    neutral_phrases = [
        "El producto cumple su función básica.",
        "Ni muy bueno ni muy malo, es lo que esperaba.",
        "Está bien para el precio que tiene.",
        "Normal, sin sorpresas.",
        "Aceptable pero hay mejores opciones.",
    ]
    for i in range(1, N_REVIEWS + 1):
        sentiment = random.choice(sentiments)
        if sentiment == "positivo":
            text = random.choice(positive_phrases) + " " + fake.sentence()
        elif sentiment == "negativo":
            text = random.choice(negative_phrases) + " " + fake.sentence()
        else:
            text = random.choice(neutral_phrases) + " " + fake.sentence()

        reviews.append({
            "review_id":  i,
            "product_id": random.randint(1, N_PRODUCTS),
            "user_id":    random.randint(1, N_USERS),
            "rating":     random.randint(1, 5),
            "sentiment":  sentiment,
            "text":       text,
            # En un caso real, aquí iría el vector embedding (ej: 1536 dims de OpenAI)
            # Para demo se genera un vector pequeño simulado
            "embedding":  [round(random.gauss(0, 1), 4) for _ in range(128)],
            "created_at": rand_date().isoformat(),
        })
        if i % 10000 == 0:
            print(f"   ... {i:,} reviews generados")

    path = f"{OUTPUT_DIR}/reviews_with_embeddings.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(reviews, f, ensure_ascii=False)
    print(f"   ✅ {path}  ({time.time()-t0:.1f}s)\n")

# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────
if __name__ == "__main__":
    total_start = time.time()
    print("=" * 60)
    print("  GENERADOR DE DATASET E-COMMERCE — 1M registros")
    print("=" * 60 + "\n")

    users    = generate_users()
    products = generate_products()
    orders   = generate_orders(users, products)
    _        = generate_logs()
    _        = generate_reviews(users, products)

    total_records = N_USERS + N_PRODUCTS + N_ORDERS + N_LOGS + N_REVIEWS
    print("=" * 60)
    print(f"  ✅ COMPLETADO — {total_records:,} registros totales")
    print(f"  ⏱  Tiempo total: {time.time()-total_start:.1f}s")
    print(f"  📁 Archivos en: ./{OUTPUT_DIR}/")
    print("=" * 60)
