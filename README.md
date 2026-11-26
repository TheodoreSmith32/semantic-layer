# Semantic Layer dengan PostgreSQL (versi sederhana)

Proyek belajar: membuat **semantic layer** di atas PostgreSQL lokal, dengan user **read-only** yang aman dipakai oleh LLM.

## Apa itu Semantic Layer?

Semantic layer adalah **"kamus" di antara pengguna (atau LLM) dan database**.

Tanpa semantic layer, LLM harus menebak nama tabel, kolom, dan rumus, lalu menulis SQL sendiri. Hasilnya bisa salah, tidak konsisten, atau berbahaya.

Dengan semantic layer, definisi bisnis ditulis **sekali** di satu file. Pengguna atau LLM hanya memilih **nama**:

| Konsep | Arti | Contoh di proyek ini |
|---|---|---|
| **Metric** | Angka yang dihitung | `trx_count`, `total_amount`, `failed_count` |
| **Dimension** | Cara mengelompokkan atau memfilter | `channel`, `status`, `txn_month`, `city` |

Contoh: permintaan "total nominal per kota" berarti `metrics: [total_amount]` dan `dimensions: [city]`. SQL-nya dibuat otomatis dari kamus, bukan ditulis LLM.

**Manfaat:**
- **Konsisten:** "total nominal" selalu dihitung dengan rumus yang sama.
- **Aman:** LLM tidak bisa menulis SQL bebas. Nama yang tidak ada di kamus ditolak.
- **Mudah dirawat:** ubah definisi di satu tempat (YAML).

## Cara Kerja

```
Pertanyaan (manusia / LLM)
        │  memilih nama metric & dimension
        ▼
  spec (JSON/dict)  ──►  compile_query()  ──►  SQL berparameter
                         (baca semantic_layer.yaml)        │
                                                           ▼
                                  PostgreSQL (user read-only) ──► hasil
```

1. `semantic_layer.yaml` berisi kamus: tabel utama, join, metrics, dimensions.
2. `src/main.py` memvalidasi spec dan menyusun SQL (`compile_query`).
3. Nilai filter selalu dikirim sebagai **parameter** (`%s`), bukan disisipkan ke string SQL.
4. SQL dijalankan (`run_query`) memakai user read-only.

## Struktur Proyek

```
.
├── semantic_layer.yaml   # kamus: model, metrics, dimensions
├── src/main.py           # compiler spec -> SQL + runner
├── sql/
│   ├── seed_gold.sql     # data dummy schema gold (10rb customers, 1jt transaksi)
│   └── create_user.sql   # role read-only semantic_ro
├── .env.example          # contoh konfigurasi koneksi
└── requirements.txt
```

## Keamanan: User Read-Only

Role `semantic_ro` (lihat `sql/create_user.sql`) dibatasi:
- Hanya `SELECT` pada `gold.customers` dan `gold.transactions`.
- `default_transaction_read_only = on`, jadi tidak bisa INSERT, UPDATE, atau DELETE.
- `statement_timeout = 30s`, jadi query yang terlalu lama dihentikan.

Ada dua lapis pengaman: **semantic layer** (hanya nama yang dikenal) dan **hak akses database** (hanya baca).

## Cara Menjalankan

```bash
# 1. Install dependency
pip install -r requirements.txt

# 2. Siapkan data dummy & user read-only (sebagai superuser)
psql -U postgres -d <nama_db> -f sql/seed_gold.sql
psql -U postgres -d <nama_db> -f sql/create_user.sql   # ganti password dulu!

# 3. Buat .env dari contoh, lalu isi DATABASE_URL
cp .env.example .env
#    DATABASE_URL=postgresql://semantic_ro:<password>@localhost:<port>/<nama_db>

# 4. Jalankan
RUN_QUERY=1 python3 src/main.py
```

> Kode membaca `DATABASE_URL` dari `.env`. Pastikan host, port, dan nama database sesuai Postgres lokal kamu. `.env` jangan di-commit.

## Contoh Penggunaan

```python
from src.main import load_layer, compile_query, run_query

layer = load_layer()
spec = {
    "metrics": ["total_amount", "trx_count"],
    "dimensions": ["city"],
    "filters": [{"dimension": "channel", "op": "=", "value": "mobile"}],
    "order_by": "total_amount",
    "limit": 10,
}
sql, params = compile_query(layer, spec)
print(sql)
rows = run_query(sql, params)
```

SQL yang dihasilkan:

```sql
SELECT customers.city AS city, SUM(transactions.amount) AS total_amount, COUNT(*) AS trx_count
FROM gold.transactions AS transactions
LEFT JOIN gold.customers AS customers ON transactions.customer_id = customers.customer_id
WHERE transactions.channel = %s
GROUP BY 1
ORDER BY total_amount DESC
LIMIT 10
```

Operator filter yang diizinkan: `=`, `!=`, `>`, `>=`, `<`, `<=`, `IN`.

## Langkah Selanjutnya

- Bungkus `compile_query` / `run_query` menjadi **MCP server**, supaya LLM bisa memanggilnya sebagai tool.
- Dukung `order_by` multi-kolom (ASC/DESC) dan batas maksimum `limit`.
- Tambah metric dan dimension baru di YAML.
