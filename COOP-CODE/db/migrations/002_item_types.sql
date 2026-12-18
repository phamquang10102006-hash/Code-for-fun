-- Migration 002: Bổ sung 2 loại thành phần (1 = note / ghi chú, 2 = account / tài khoản)
-- An toàn chạy lại nhiều lần (idempotent) trên volume PostgreSQL đã tồn tại.

SET TIME ZONE 'UTC';

ALTER TABLE favorite_items
    ADD COLUMN IF NOT EXISTS item_type VARCHAR(20) NOT NULL DEFAULT 'note',
    ADD COLUMN IF NOT EXISTS account_username VARCHAR(200),
    ADD COLUMN IF NOT EXISTS account_password TEXT;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'chk_favorite_items_item_type'
    ) THEN
        ALTER TABLE favorite_items
            ADD CONSTRAINT chk_favorite_items_item_type
            CHECK (item_type IN ('note', 'account'));
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'chk_favorite_items_type_fields'
    ) THEN
        ALTER TABLE favorite_items
            ADD CONSTRAINT chk_favorite_items_type_fields CHECK (
                (item_type = 'note' AND account_username IS NULL AND account_password IS NULL)
                OR
                (item_type = 'account'
                    AND LENGTH(BTRIM(COALESCE(account_username, ''))) > 0
                    AND LENGTH(COALESCE(account_password, '')) > 0)
            );
    END IF;
END $$;
