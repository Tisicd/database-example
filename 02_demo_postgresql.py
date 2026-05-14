import time
import json
import pg8000

# ─────────────────────────────────────────────
# PARÁMETROS DE CONEXIÓN
# ─────────────────────────────────────────────
def connect_db(dbname="postgres"):
    return pg8000.connect(
        host="127.0.0.1",
        port=5432,
        user="postgres",
        password="password",
        database=dbname,
        timeout=10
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

# Recrear BD limpia
try:
    cur.execute("DROP DATABASE IF EXISTS ecommerce")
    cur.execute("CREATE DATABASE ecommerce")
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
    print(f"   OK Datos ya presentes ({n_users:,} usuarios)")
else:
    print("   Insertando usuarios...")

    with open("data/users.json", encoding="utf-8") as f:
        users = json.load(f)

    user_rows = [(
        u["user_id"],
        u["name"],
        u["email"],
        u["country"],
        u["city"],
        u["age"],
        u["tier"],
        u["total_spent"],
        u["is_active"],
        u["created_at"]
    ) for u in users]

    cur.executemany("""
        INSERT INTO users (
            user_id,
            name,
            email,
            country,
            city,
            age,
            tier,
            total_spent,
            is_active,
            created_at
        )
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        ON CONFLICT DO NOTHING
    """, user_rows)

    conn.commit()

    print(f"   OK {len(users):,} usuarios")

    # ─────────────────────────────────────────
    # COPY orders
    # ─────────────────────────────────────────
    print("   Insertando órdenes con COPY...")

    with open("data/orders.csv", "r", encoding="utf-8") as f:
        cur.execute("""
            COPY orders(
                order_id,
                user_id,
                status,
                payment_method,
                subtotal,
                discount,
                shipping,
                total,
                country,
                created_at,
                updated_at
            )
            FROM STDIN WITH CSV HEADER
        """, stream=f)

    with open("data/order_items.csv", "r", encoding="utf-8") as f:
        cur.execute("""
            COPY order_items(
                item_id,
                order_id,
                product_id,
                quantity,
                unit_price,
                subtotal
            )
            FROM STDIN WITH CSV HEADER
        """, stream=f)

    conn.commit()

    print(f"   OK Todo cargado en {time.time()-t0:.1f}s")

# ─────────────────────────────────────────────
# DEMO 1
# ─────────────────────────────────────────────
print("\n" + "-" * 58)
print("DEMO 1: Top 10 clientes por gasto (JOIN + GROUP BY)")

t0 = time.time()

cur.execute("""
    SELECT
        u.name,
        u.country,
        u.tier,
        COUNT(o.order_id) AS total_orders,
        SUM(o.total) AS total_spent,
        AVG(o.total) AS avg_order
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

print(f"\n  Tiempo: {elapsed*1000:.1f}ms")

# ─────────────────────────────────────────────
# CIERRE
# ─────────────────────────────────────────────
cur.close()
conn.close()

print("\n" + "=" * 60)
print("  DEMO FINALIZADA")
print("=" * 60)