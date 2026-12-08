DROP TABLE IF EXISTS
    public.ds507_hidden_notes,
    public.ds507_order_items,
    public.ds507_orders,
    public.ds507_products,
    public.ds507_customers;

CREATE TABLE public.ds507_customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name TEXT NOT NULL,
    city TEXT NOT NULL
);

CREATE TABLE public.ds507_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES public.ds507_customers(customer_id),
    order_date DATE NOT NULL,
    delivery_city TEXT NOT NULL
);

CREATE TABLE public.ds507_products (
    product_id INTEGER PRIMARY KEY,
    product_name TEXT NOT NULL
);

CREATE TABLE public.ds507_order_items (
    item_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL
        REFERENCES public.ds507_orders(order_id),
    product_id INTEGER NOT NULL
        REFERENCES public.ds507_products(product_id),
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(10, 2) NOT NULL
);

CREATE TABLE public.ds507_hidden_notes (
    note_id INTEGER PRIMARY KEY,
    note TEXT NOT NULL
);

COMMENT ON COLUMN public.ds507_order_items.quantity
    IS 'Number of units sold per order item';
COMMENT ON COLUMN public.ds507_order_items.unit_price
    IS 'Revenue amount per item';

INSERT INTO public.ds507_customers (customer_id, customer_name, city)
VALUES
    (1, 'Alice', 'Paris'),
    (2, 'Bob', 'Lyon'),
    (3, 'Cara', 'Paris');

INSERT INTO public.ds507_orders
    (order_id, customer_id, order_date, delivery_city)
VALUES
    (100, 1, '2025-01-03', 'Paris'),
    (101, 2, '2025-01-04', 'Lyon'),
    (102, 3, '2025-02-01', 'Marseille'),
    (103, 1, '2025-02-03', 'Paris');

INSERT INTO public.ds507_products (product_id, product_name)
VALUES
    (10, 'Widget'),
    (11, 'Gadget');

INSERT INTO public.ds507_order_items
    (item_id, order_id, product_id, quantity, unit_price)
VALUES
    (1000, 100, 10, 2, 10.00),
    (1001, 100, 11, 1, 20.00),
    (1002, 101, 10, 3, 10.00),
    (1003, 102, 11, 4, 20.00),
    (1004, 103, 10, 1, 10.00);

INSERT INTO public.ds507_hidden_notes (note_id, note)
VALUES (1, 'This table is intentionally excluded from the dataset allowlist.');
