CREATE SCHEMA IF NOT EXISTS gold;

DROP TABLE IF EXISTS gold.transactions;
DROP TABLE IF EXISTS gold.customers;

CREATE TABLE gold.customers (
    customer_id   integer PRIMARY KEY,
    full_name     text        NOT NULL,
    city          text        NOT NULL,
    segment       text        NOT NULL,
    created_at    timestamptz NOT NULL
);

CREATE TABLE gold.transactions (
    transaction_id bigint PRIMARY KEY,
    customer_id    integer       NOT NULL REFERENCES gold.customers (customer_id),
    txn_date       date          NOT NULL,
    channel        text          NOT NULL,
    amount         numeric(14,2) NOT NULL,
    status         text          NOT NULL
);

-- 10,000 customers (fake names, no real data)
INSERT INTO gold.customers
SELECT g,
       'Customer ' || g,
       (ARRAY['Jakarta','Bandung','Surabaya','Medan','Semarang','Makassar'])[1 + g % 6],
       (ARRAY['retail','premium','sme'])[1 + g % 3],
       now() - (g % 1500) * interval '1 day'
FROM generate_series(1, 10000) g;

-- 1,000,000 transactions
INSERT INTO gold.transactions
SELECT g,
       1 + (random() * 9999)::int,
       date '2024-01-01' + (random() * 650)::int,
       (ARRAY['mobile','atm','branch','web'])[1 + (random() * 3)::int],
       round((random() * 5000000)::numeric, 2),
       (ARRAY['success','success','success','pending','failed'])[1 + (random() * 4)::int]
FROM generate_series(1, 1000000) g;