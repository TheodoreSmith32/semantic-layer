"""Compiler minimal: spesifikasi terstruktur -> SQL PostgreSQL.

LLM (atau manusia) cukup memilih NAMA metrik/dimensi.
SQL asli hanya berasal dari YAML, jadi tidak ada SQL bebas dari LLM.
"""
import os

import yaml

ALLOWED_OPS = {"=", "!=", ">", ">=", "<", "<=", "IN"}


def run_query(sql, params):
    """Eksekusi SQL hasil compile ke PostgreSQL (koneksi dari .env)."""
    import psycopg
    from dotenv import load_dotenv

    load_dotenv()
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            cols = [c.name for c in cur.description]
            return [dict(zip(cols, row)) for row in cur.fetchall()]


def load_layer(path="semantic_layer.yaml"):
    with open(path) as f:
        return yaml.safe_load(f)


def compile_query(layer, spec):
    metrics, dims = layer["metrics"], layer["dimensions"]
    model = layer["model"]
    params, joins_needed = [], set()

    # validasi nama: yang tidak ada di YAML langsung ditolak
    for m in spec.get("metrics", []):
        if m not in metrics:
            raise ValueError(f"Metrik tidak dikenal: {m}")
    for d in spec.get("dimensions", []):
        if d not in dims:
            raise ValueError(f"Dimensi tidak dikenal: {d}")

    select_parts = []
    for d in spec.get("dimensions", []):
        select_parts.append(f"{dims[d]['sql']} AS {d}")
        if "join" in dims[d]:
            joins_needed.add(dims[d]["join"])
    for m in spec.get("metrics", []):
        select_parts.append(f"{metrics[m]['sql']} AS {m}")

    where_parts = []
    for f in spec.get("filters", []):
        dim, op, val = f["dimension"], f["op"].upper(), f["value"]
        if dim not in dims:
            raise ValueError(f"Dimensi filter tidak dikenal: {dim}")
        if op not in ALLOWED_OPS:
            raise ValueError(f"Operator tidak diizinkan: {op}")
        if "join" in dims[dim]:
            joins_needed.add(dims[dim]["join"])
        if op == "IN":
            where_parts.append(f"{dims[dim]['sql']} = ANY(%s)")
        else:
            where_parts.append(f"{dims[dim]['sql']} {op} %s")
        params.append(val)  # nilai selalu lewat parameter, bukan string SQL

    sql = f"SELECT {', '.join(select_parts)}\nFROM {model['table']} AS transactions"
    for j in sorted(joins_needed):
        jd = model["joins"][j]
        sql += f"\nLEFT JOIN {jd['table']} AS {j} ON {jd['condition']}"
    if where_parts:
        sql += "\nWHERE " + " AND ".join(where_parts)
    if spec.get("dimensions"):
        sql += "\nGROUP BY " + ", ".join(str(i + 1) for i in range(len(spec["dimensions"])))
    if spec.get("order_by") in (spec.get("metrics", []) + spec.get("dimensions", [])):
        sql += f"\nORDER BY {spec['order_by']} DESC"
    sql += f"\nLIMIT {int(spec.get('limit', 100))}"
    return sql, params


if __name__ == "__main__":
    layer = load_layer()
    # contoh: "total transaksi sukses per kota, khusus kanal mobile, Januari 2025"
    spec = {
        "metrics": ["success_amount", "trx_count"],
        "dimensions": ["city"],
        "filters": [
            {"dimension": "channel", "op": "=", "value": "mobile"},
            {"dimension": "txn_month", "op": "=", "value": "2025-01-01"},
        ],
        "order_by": "success_amount",
        "limit": 10,
    }
    sql, params = compile_query(layer, spec)
    print(sql)
    print("params:", params)
    if os.environ.get("RUN_QUERY") == "1":
        for row in run_query(sql, params):
            print(row)
