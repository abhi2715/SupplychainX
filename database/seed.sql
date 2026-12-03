-- Run after the CSV load (data/load_data.py executes this file automatically).
-- CSVs carry explicit primary keys, so move each identity sequence past the max id,
-- then refresh planner statistics.
SELECT setval(pg_get_serial_sequence('suppliers','supplier_id'), COALESCE(MAX(supplier_id),1)) FROM suppliers;
SELECT setval(pg_get_serial_sequence('warehouses','warehouse_id'), COALESCE(MAX(warehouse_id),1)) FROM warehouses;
SELECT setval(pg_get_serial_sequence('products','product_id'), COALESCE(MAX(product_id),1)) FROM products;
SELECT setval(pg_get_serial_sequence('customers','customer_id'), COALESCE(MAX(customer_id),1)) FROM customers;
SELECT setval(pg_get_serial_sequence('supplier_products','supplier_product_id'), COALESCE(MAX(supplier_product_id),1)) FROM supplier_products;
SELECT setval(pg_get_serial_sequence('inventory','inventory_id'), COALESCE(MAX(inventory_id),1)) FROM inventory;
SELECT setval(pg_get_serial_sequence('purchase_orders','po_id'), COALESCE(MAX(po_id),1)) FROM purchase_orders;
SELECT setval(pg_get_serial_sequence('purchase_order_items','po_item_id'), COALESCE(MAX(po_item_id),1)) FROM purchase_order_items;
SELECT setval(pg_get_serial_sequence('orders','order_id'), COALESCE(MAX(order_id),1)) FROM orders;
SELECT setval(pg_get_serial_sequence('order_items','order_item_id'), COALESCE(MAX(order_item_id),1)) FROM order_items;
SELECT setval(pg_get_serial_sequence('shipments','shipment_id'), COALESCE(MAX(shipment_id),1)) FROM shipments;
ANALYZE;
