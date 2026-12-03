-- Indexes on foreign keys and on the date columns used by dashboard filters.
-- (Primary keys and UNIQUE constraints are indexed automatically.)
CREATE INDEX idx_supplier_products_product   ON supplier_products (product_id);
CREATE INDEX idx_inventory_warehouse         ON inventory (warehouse_id);
CREATE INDEX idx_po_supplier                 ON purchase_orders (supplier_id);
CREATE INDEX idx_po_order_date               ON purchase_orders (order_date);
CREATE INDEX idx_po_items_po                 ON purchase_order_items (po_id);
CREATE INDEX idx_po_items_product            ON purchase_order_items (product_id);
CREATE INDEX idx_orders_customer             ON orders (customer_id);
CREATE INDEX idx_orders_warehouse            ON orders (warehouse_id);
CREATE INDEX idx_orders_order_date           ON orders (order_date);
CREATE INDEX idx_order_items_product         ON order_items (product_id);
CREATE INDEX idx_shipments_order             ON shipments (order_id);
CREATE INDEX idx_shipments_shipped_date      ON shipments (shipped_date);
CREATE INDEX idx_shipments_expected_delivery ON shipments (expected_delivery);
-- Partial index: open shipments are a small, frequently scanned subset.
CREATE INDEX idx_shipments_open              ON shipments (expected_delivery) WHERE actual_delivery IS NULL;
CREATE INDEX idx_movements_inventory         ON inventory_movements (inventory_id, changed_at DESC);
