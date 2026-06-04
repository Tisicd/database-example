# 🚀 DEMO: Bases de Datos Modernas — Exposición Universitaria
## Dataset E-Commerce con 1,000,000 registros

---

## 📁 Estructura del proyecto

```
db_demo/
├── 01_generate_data.py        ← Genera el dataset completo
├── 02_demo_postgresql.py      ← Demo motor relacional
├── 03_demo_mongodb.py         ← Demo motor documental
├── 04_demo_elasticsearch.py   ← Demo búsqueda y logs
├── 05_demo_redis.py           ← Demo caché en memoria
├── 06_demo_vectorial.py       ← Demo búsqueda semántica
├── 07_benchmark_comparativo.py← Comparativa de tiempos
├── docker-compose.yml         ← Levanta todos los motores
├── requirements.txt           ← Dependencias Python
└── data/                      ← Dataset generado (se crea al correr paso 1)
    ├── users.json             (100,000 usuarios)
    ├── products.json          (50,000 productos)
    ├── orders.csv             (500,000 órdenes)
    ├── order_items.csv        (~1.5M items)
    ├── logs.json              (300,000 logs)
    └── reviews_with_embeddings.json (50,000 reviews + vectores)
```

---

## ⚡ Instalación rápida

# 🚀 DEMO: Bases de Datos Modernas — Exposición Universitaria
## Dataset E-Commerce con 1,000,000 registros

---

# ⚙️ Crear entorno virtual (RECOMENDADO)

## Windows PowerShell

```bash
# Crear entorno virtual
py -3.12 -m venv venv   

# Activar entorno virtual
.\venv\Scripts\activate

# Actualizar pip
python -m pip install --upgrade pip

### Paso 1 — Instalar dependencias
```bash
pip install faker psycopg2-binary pymongo elasticsearch redis pgvector
```

### Paso 2 — Levantar todas las bases de datos con Docker
```bash
docker-compose up -d
```
Espera ~30 segundos a que todos los contenedores inicien.

### Paso 3 — Generar el dataset
```bash
python 01_generate_data.py
```
⏱️ Tarda ~3-5 minutos. Genera ~300MB de datos.

---

## 🎬 Orden de ejecución para la demo

```bash
# 1. Verificar que Docker está corriendo
docker-compose ps

# 2. Demo PostgreSQL (relacional, ACID, JOINs)
python 02_demo_postgresql.py

# 3. Demo MongoDB (documental, esquema flexible)
python 03_demo_mongodb.py

# 4. Demo Elasticsearch (búsqueda full-text, logs)
python 04_demo_elasticsearch.py

# 5. Demo Redis (caché, sesiones, ranking)
python 05_demo_redis.py

# 6. Demo Base Vectorial (pgvector, similitud semántica)
python 06_demo_vectorial.py

# 7. Benchmark comparativo (tabla de decisión)
python 07_benchmark_comparativo.py
```

---

## 🐳 Servicios Docker

| Motor | Puerto | URL / Acceso |
|---|---|---|
| PostgreSQL | 5432 | `psql -h localhost -U postgres -W` (pass: demo) |
| MongoDB | 27017 | `mongosh mongodb://localhost:27017` |
| Elasticsearch | 9200 | http://localhost:9200 |
| Kibana | 5601 | http://localhost:5601 |
| Redis | 6379 | `redis-cli -h localhost` |
| pgvector | 5433 | `psql -h localhost -p 5433 -U postgres -W` |

---

## 📊 Qué demuestra cada script

### `02_demo_postgresql.py` — Motor Relacional
- ✅ JOINs complejos entre 3 tablas
- ✅ Window Functions (RANK por país)
- ✅ Agregaciones temporales (ventas por mes)
- ✅ EXPLAIN ANALYZE (plan de ejecución)
- 🎯 **Mensaje clave:** ACID, consistencia, reportes financieros

### `03_demo_mongodb.py` — Motor Documental
- ✅ Consultas en atributos anidados (sin ALTER TABLE)
- ✅ Aggregation Pipeline
- ✅ $facet — múltiples agregaciones en una query
- ✅ Actualización de campo nuevo sin migración
- 🎯 **Mensaje clave:** Esquema flexible, catálogos, APIs rápidas

### `04_demo_elasticsearch.py` — Búsqueda y Análisis
- ✅ Full-text search con BM25 + fuzziness
- ✅ Bool query con filtros combinados
- ✅ Aggregations en logs (percentiles, dashboards)
- ✅ Autocompletado en tiempo real
- 🎯 **Mensaje clave:** Búsqueda inteligente, ELK Stack para logs

### `05_demo_redis.py` — Caché en Memoria
- ✅ Caché de consultas (MISS vs HIT)
- ✅ Carrito de compras con Hash + TTL
- ✅ Rate Limiting por IP
- ✅ Sorted Set para rankings en tiempo real
- 🎯 **Mensaje clave:** Sub-milisegundo, TTL, estructuras de datos

### `06_demo_vectorial.py` — Búsqueda Semántica
- ✅ Inserción de embeddings (vectores 128D)
- ✅ Búsqueda por similitud coseno (<=> operador)
- ✅ Filtered ANN search
- ✅ Sistema de recomendación semántico
- 🎯 **Mensaje clave:** IA generativa, RAG, búsqueda por significado

### `07_benchmark_comparativo.py` — Tabla de Decisión
- ✅ Comparativa de tiempos por escenario
- ✅ Cuadro de decisión con 10 casos de uso
- ✅ Gráfico ASCII de barras
- 🎯 **Mensaje clave:** No hay "la mejor", hay "la correcta"

---

## 🏗️ Arquitectura Polyglot Persistence

```
                    ┌─────────────────────────────────┐
                    │        APLICACIÓN E-COMMERCE     │
                    └──────────────┬──────────────────┘
                                   │
          ┌───────────┬────────────┼───────────┬───────────┐
          ▼           ▼            ▼           ▼           ▼
    ┌──────────┐ ┌─────────┐ ┌────────┐ ┌────────┐ ┌─────────┐
    │PostgreSQL│ │ MongoDB │ │Elastic │ │ Redis  │ │pgvector │
    │          │ │         │ │search  │ │        │ │         │
    │Órdenes   │ │Catálogo │ │Búsqueda│ │Caché   │ │Recom.   │
    │Pagos     │ │Productos│ │Logs    │ │Sesiones│ │Semántica│
    │Usuarios  │ │CMS      │ │Métricas│ │Ranking │ │IA / RAG │
    └──────────┘ └─────────┘ └────────┘ └────────┘ └─────────┘
```

---

## 💡 Tips para la exposición

1. **Ejecuta los scripts en vivo** — los tiempos reales impresionan más que diapositivas
2. **Muestra Kibana** (puerto 5601) para los dashboards de logs de Elasticsearch
3. **Destaca los tiempos** — la diferencia entre 2800ms y 8ms en búsqueda de texto es el argumento más poderoso
4. **El benchmark comparativo** es tu cierre ideal — demuestra que conoces cuándo usar cada herramienta
5. **Para la base vectorial**, explica la conexión con ChatGPT/LLMs y RAG — eso diferencia tu exposición
