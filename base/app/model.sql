CREATE TABLE IF NOT EXISTS inventario (
 sku text PRIMARY KEY, stock integer NOT NULL CHECK (stock >= 0)
);
CREATE TABLE IF NOT EXISTS ordenes (
 id uuid PRIMARY KEY, cliente uuid NOT NULL, fecha timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS historial_cliente ON ordenes(cliente, fecha DESC);
CREATE TABLE IF NOT EXISTS partidas (
 orden uuid REFERENCES ordenes(id), sku text REFERENCES inventario(sku),
 cantidad integer NOT NULL CHECK (cantidad > 0),
 precio_centavos integer NOT NULL CHECK (precio_centavos >= 0),
 PRIMARY KEY (orden, sku)
);
INSERT INTO inventario VALUES
 ('TV-SAMSUNG-55', 12),
 ('TV-LG-65', 5),
 ('CEL-IPHONE-15', 20),
 ('CEL-SAMSUNG-S24', 15),
 ('LAP-DELL-5530', 8),
 ('CAM-POLO-M', 50),
 ('PANT-SLIM-32', 40),
 ('VEST-DAMA-M', 35),
 ('SOFA-3P-GRS', 4),
 ('CAMA-QUEEN-BLN', 3),
 ('BICI-MNTÑA-26', 7),
 ('COLCH-YOGA-6MM', 30)
ON CONFLICT DO NOTHING;
