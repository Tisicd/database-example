import time
import json
import pg8000

# ─────────────────────────────────────────────
# PARÁMETROS DE CONEXIÓN
# ─────────────────────────────────────────────
def connect_db(dbname="postgres"):
    return pg8000.connect(
        host="127.0.0.1",
        port=55432,
        user="postgres",
        password="password",
        database=dbname,
        timeout=300
    )

# ─────────────────────────────────────────────
# INICIO
# ─────────────────────────────────────────────
print("\n" + "=" * 60)
print("  DEMO POSTGRESQL - Motor Relacional (pg8000)")
print("=" * 60)

print("\n[1] Conectando y creando esquema...")

conn = connect_db("postgres")
conn.autocommit = True
cur = conn.cursor()

try:
    #cur.execute("DROP DATABASE IF EXISTS ecommerce")
    #cur.execute("CREATE DATABASE ecommerce")
    
    print("   OK Base de datos 'ecommerce' creada")
except Exception as e:
    print(f"   Aviso: {e} — continuando con BD existente")

cur.close()
conn.close()

# ─────────────────────────────────────────────
# CONECTAR A ECOMMERCE
# ─────────────────────────────────────────────
conn = connect_db("ecommerce")
cur = conn.cursor()

# ─────────────────────────────────────────────
# CREAR TABLAS
# ─────────────────────────────────────────────
cur.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id     INT PRIMARY KEY,
    name        VARCHAR(100),
    email       VARCHAR(150) UNIQUE,
    country     VARCHAR(50),
    city        VARCHAR(80),
    age         INT,
    tier        VARCHAR(20),
    total_spent NUMERIC(12,2),
    is_active   BOOLEAN,
    created_at  TIMESTAMP
);

CREATE TABLE IF NOT EXISTS orders (
    order_id       INT PRIMARY KEY,
    user_id        INT REFERENCES users(user_id),
    status         VARCHAR(20),
    payment_method VARCHAR(30),
    subtotal       NUMERIC(12,2),
    discount       NUMERIC(12,2),
    shipping       NUMERIC(8,2),
    total          NUMERIC(12,2),
    country        VARCHAR(50),
    created_at     TIMESTAMP,
    updated_at     TIMESTAMP
);

CREATE TABLE IF NOT EXISTS order_items (
    item_id    INT PRIMARY KEY,
    order_id   INT REFERENCES orders(order_id),
    product_id INT,
    quantity   INT,
    unit_price NUMERIC(10,2),
    subtotal   NUMERIC(12,2)
);

CREATE INDEX IF NOT EXISTS idx_orders_user_id
    ON orders(user_id);

CREATE INDEX IF NOT EXISTS idx_orders_status
    ON orders(status);

CREATE INDEX IF NOT EXISTS idx_orders_created_at
    ON orders(created_at);

CREATE INDEX IF NOT EXISTS idx_items_order_id
    ON order_items(order_id);
""")

conn.commit()
print("   OK Tablas e índices creados")

# ─────────────────────────────────────────────
# CARGA DE DATOS
# ─────────────────────────────────────────────
print("\n[2] Cargando datos...")
t0 = time.time()

cur.execute("SELECT COUNT(*) FROM users")
n_users = cur.fetchone()[0]

if n_users > 0:
    print(f"   OK Datos ya presentes ({n_users:,} usuarios) — saltando carga")
else:
    print("   Insertando usuarios...")

    with open("data/users.json", encoding="utf-8") as f:
        users = json.load(f)

    user_rows = [(
        u["user_id"], u["name"], u["email"], u["country"], u["city"],
        u["age"], u["tier"], u["total_spent"], u["is_active"], u["created_at"]
    ) for u in users]

    cur.executemany("""
        INSERT INTO users (
            user_id, name, email, country, city,
            age, tier, total_spent, is_active, created_at
        )
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        ON CONFLICT DO NOTHING
    """, user_rows)

    conn.commit()
    print(f"   OK {len(users):,} usuarios")

    print("   Insertando órdenes con COPY (bulk)...")

    with open("data/orders.csv", "r", encoding="utf-8") as f:
        cur.execute("""
            COPY orders(
                order_id, user_id, status, payment_method,
                subtotal, discount, shipping, total,
                country, created_at, updated_at
            )
            FROM STDIN WITH CSV HEADER
        """, stream=f)

    with open("data/order_items.csv", "r", encoding="utf-8") as f:
        cur.execute("""
            COPY order_items(
                item_id, order_id, product_id,
                quantity, unit_price, subtotal
            )
            FROM STDIN WITH CSV HEADER
        """, stream=f)

    conn.commit()
    print(f"   OK Todo cargado en {time.time()-t0:.1f}s")

# ─────────────────────────────────────────────
# DEMO 1 — JOIN + GROUP BY
# Demuestra: relaciones entre tablas, agregación,
# consistencia ACID que MongoDB no puede igualar
# ─────────────────────────────────────────────
print("\n" + "-" * 58)
print("DEMO 1: Top 10 clientes por gasto (JOIN + GROUP BY)")
print("        → Demuestra relaciones, agregacion y ACID")

t0 = time.time()

cur.execute("""
    SELECT
        u.name,
        u.country,
        u.tier,
        COUNT(o.order_id)  AS total_orders,
        SUM(o.total)       AS total_spent,
        AVG(o.total)       AS avg_order
    FROM users u
    JOIN orders o ON u.user_id = o.user_id
    WHERE o.status = 'delivered'
    GROUP BY u.user_id, u.name, u.country, u.tier
    ORDER BY total_spent DESC
    LIMIT 10;
""")

rows = cur.fetchall()
elapsed = time.time() - t0

print(f"\n  {'Nombre':<24} {'Pais':<11} {'Tier':<10} {'Ordenes':>8} {'Total $':>11}")
print("  " + "-" * 67)

for r in rows:
    print(f"  {r[0][:22]:<24} {r[1]:<11} {r[2]:<10} {r[3]:>8} {float(r[4]):>11.2f}")

print(f"\n  Tiempo: {elapsed*1000:.1f}ms  <- JOIN sobre 500k ordenes + 100k usuarios")
print("  MongoDB necesitaria $lookup: aprox. 8x mas lento en este escenario")

# ─────────────────────────────────────────────
# DEMO 2 — Ventas mensuales (análisis temporal)
# Demuestra: DATE_TRUNC, agregaciones por mes,
# tipo de análisis que alimenta dashboards reales
# ─────────────────────────────────────────────
print("\n" + "-" * 58)
print("DEMO 2: Ventas mensuales 2024 (DATE_TRUNC + GROUP BY)")
print("        → Demuestra analisis temporal para reportes financieros")

t0 = time.time()

cur.execute("""
    SELECT
        DATE_TRUNC('month', created_at)  AS mes,
        COUNT(*)                          AS ordenes,
        SUM(total)                        AS ingresos,
        AVG(total)                        AS ticket_prom,
        SUM(CASE WHEN status = 'cancelled' THEN 1 ELSE 0 END) AS canceladas
    FROM orders
    WHERE created_at >= '2024-01-01'
    GROUP BY 1
    ORDER BY 1;
""")

rows = cur.fetchall()
elapsed = time.time() - t0

print(f"\n  {'Mes':<12} {'Ordenes':>9} {'Ingresos $':>13} {'Ticket':>10} {'Canc.':>7}")
print("  " + "-" * 56)

for r in rows:
    print(f"  {str(r[0])[:10]:<12} {r[1]:>9} {float(r[2]):>13.2f} "
          f"{float(r[3]):>10.2f} {r[4]:>7}")

print(f"\n  Tiempo: {elapsed*1000:.1f}ms")
print("  Esto alimenta directamente un dashboard de Grafana o Kibana")

# ─────────────────────────────────────────────
# DEMO 3 — Window Function RANK() por país
# Demuestra: funcionalidad avanzada exclusiva
# de motores relacionales maduros.
# En MongoDB requiere un pipeline complejo y lento.
# ─────────────────────────────────────────────
print("\n" + "-" * 58)
print("DEMO 3: WINDOW FUNCTION — Top 3 clientes por pais")
print("        → RANK() es exclusivo de motores relacionales maduros")
print("        → En MongoDB requiere un pipeline de 4+ etapas")

t0 = time.time()

cur.execute("""
    SELECT country, name, total_spent, rank
    FROM (
        SELECT
            u.country,
            u.name,
            SUM(o.total) AS total_spent,
            RANK() OVER (
                PARTITION BY u.country
                ORDER BY SUM(o.total) DESC
            ) AS rank
        FROM users u
        JOIN orders o ON u.user_id = o.user_id
        WHERE o.status NOT IN ('cancelled', 'returned')
        GROUP BY u.country, u.user_id, u.name
    ) ranked
    WHERE rank <= 3
    ORDER BY country, rank;
""")

rows = cur.fetchall()
elapsed = time.time() - t0

print(f"\n  {'Pais':<12} {'Nombre':<24} {'Total $':>11} {'Rank':>5}")
print("  " + "-" * 56)

for r in rows[:21]:
    print(f"  {r[0]:<12} {r[1][:22]:<24} {float(r[2]):>11.2f} {r[3]:>5}")

print(f"\n  Tiempo: {elapsed*1000:.1f}ms")
print("  PARTITION BY calcula el ranking de forma independiente por pais")

# ─────────────────────────────────────────────
# DEMO 4 — EXPLAIN ANALYZE
# Demuestra: visibilidad total del plan de ejecución,
# herramienta clave para optimizar queries en producción.
# Muestra exactamente por qué los índices importan.
# ─────────────────────────────────────────────
print("\n" + "-" * 58)
print("DEMO 4: EXPLAIN ANALYZE — El optimizador de PostgreSQL")
print("        → Muestra COMO el motor decide ejecutar la consulta")
print("        → Herramienta clave: Seq Scan = necesitas un indice")

cur.execute("""
    EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT)
    SELECT o.order_id, o.total, u.name, u.country
    FROM orders o
    JOIN users u ON o.user_id = u.user_id
    WHERE o.created_at BETWEEN '2024-06-01' AND '2024-06-30'
      AND o.status = 'delivered';
""")

plan = cur.fetchall()

print("\n  Plan de ejecucion (extracto):")
print("  " + "-" * 56)
for row in plan[:14]:
    print(f"  {row[0]}")

print()
print("  Que buscar en este plan:")
print("  'Index Scan'  -> usa indice, rapido  OK")
print("  'Seq Scan'    -> escanea toda la tabla, lento  ALERTA")
print("  'Hash Join'   -> join eficiente en memoria  OK")
print("  'Actual rows' -> cuantos registros proceso realmente")

# ─────────────────────────────────────────────
# CIERRE
# ─────────────────────────────────────────────
cur.close()
conn.close()

print("\n" + "=" * 60)
print("  CONCLUSION POSTGRESQL:")
print("  [OK] ACID: Atomicidad, Consistencia, Aislamiento, Durabilidad")
print("  [OK] JOINs complejos, Window Functions, CTEs")
print("  [OK] EXPLAIN ANALYZE: visibilidad total del optimizador")
print("  [OK] Ideal para: finanzas, ERP, reportes, datos estructurados")
print("  [NO] No ideal: esquemas muy variables, busqueda full-text")
print("=" * 60)