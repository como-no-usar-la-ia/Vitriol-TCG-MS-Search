-- Migration 001: Add set_name and price columns to catalog_item
-- Date: 2026-02-06
-- Description: Add columns that were missing from the original schema

-- Add set_name column
ALTER TABLE catalog_item
  ADD COLUMN IF NOT EXISTS set_name VARCHAR(300);

-- Add price columns (stored in cents/eurocents)
ALTER TABLE catalog_item
  ADD COLUMN IF NOT EXISTS price_usd INTEGER;

ALTER TABLE catalog_item
  ADD COLUMN IF NOT EXISTS price_usd_foil INTEGER;

ALTER TABLE catalog_item
  ADD COLUMN IF NOT EXISTS price_eur INTEGER;

-- Add indexes for price filtering
CREATE INDEX IF NOT EXISTS idx_catalog_item_price_usd ON catalog_item(price_usd) WHERE price_usd IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_catalog_item_price_usd_foil ON catalog_item(price_usd_foil) WHERE price_usd_foil IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_catalog_item_price_eur ON catalog_item(price_eur) WHERE price_eur IS NOT NULL;

-- Create index for set_name
CREATE INDEX IF NOT EXISTS idx_catalog_item_set_name ON catalog_item(set_name) WHERE set_name IS NOT NULL;

-- Populate set_name from attributes (Scryfall includes this in the data)
UPDATE catalog_item
SET set_name = attributes->>'set_name'
WHERE set_name IS NULL
  AND attributes->>'set_name' IS NOT NULL;

-- Populate prices from attributes (if available from Scryfall)
UPDATE catalog_item
SET price_usd = CAST((attributes->>'price_usd') AS INTEGER)
WHERE price_usd IS NULL
  AND attributes->>'price_usd' IS NOT NULL;

UPDATE catalog_item
SET price_usd_foil = CAST((attributes->>'price_usd_foil') AS INTEGER)
WHERE price_usd_foil IS NULL
  AND attributes->>'price_usd_foil' IS NOT NULL;

UPDATE catalog_item
SET price_eur = CAST((attributes->>'price_eur') AS INTEGER)
WHERE price_eur IS NULL
  AND attributes->>'price_eur' IS NOT NULL;

-- Verify data
SELECT
  'set_name populated' as status,
  COUNT(*) FILTER (WHERE set_name IS NOT NULL) as with_set_name,
  COUNT(*) FILTER (WHERE set_name IS NULL) as without_set_name
FROM catalog_item
UNION ALL
SELECT
  'price_usd populated' as status,
  COUNT(*) FILTER (WHERE price_usd IS NOT NULL) as with_set_name,
  COUNT(*) FILTER (WHERE price_usd IS NULL) as without_set_name
FROM catalog_item;
