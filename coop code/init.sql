-- Schema chuẩn hóa (snake_case + TIMESTAMPTZ UTC) dùng chung cho C#, Java và Python

CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- 1. Bảng chỉ mục (danh mục sở thích)
CREATE TABLE IF NOT EXISTS categories (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name        VARCHAR(150) NOT NULL,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_categories_name_not_blank CHECK (LENGTH(TRIM(name)) > 0),
    CONSTRAINT uq_categories_name UNIQUE (name)
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_categories_name_ci
    ON categories (LOWER(TRIM(name)));

DROP TRIGGER IF EXISTS trg_categories_updated_at ON categories;
CREATE TRIGGER trg_categories_updated_at
    BEFORE UPDATE ON categories
    FOR EACH ROW
    EXECUTE FUNCTION set_updated_at();

-- 2. Bảng thành phần trong từng chỉ mục
CREATE TABLE IF NOT EXISTS favorite_items (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    category_id BIGINT       NOT NULL,
    title       VARCHAR(255) NOT NULL,
    note        TEXT         NULL,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_favorite_items_category
        FOREIGN KEY (category_id)
        REFERENCES categories (id)
        ON DELETE CASCADE,
    CONSTRAINT chk_favorite_items_title_not_blank CHECK (LENGTH(TRIM(title)) > 0)
);

CREATE INDEX IF NOT EXISTS idx_favorite_items_category_id
    ON favorite_items (category_id);

DROP TRIGGER IF EXISTS trg_favorite_items_updated_at ON favorite_items;
CREATE TRIGGER trg_favorite_items_updated_at
    BEFORE UPDATE ON favorite_items
    FOR EACH ROW
    EXECUTE FUNCTION set_updated_at();

-- 3. Dữ liệu mẫu để test (idempotent)
INSERT INTO categories (name) VALUES
    ('Âm nhạc'),
    ('Sách & Đọc'),
    ('Phim ảnh'),
    ('Lập trình & Công nghệ')
ON CONFLICT (name) DO NOTHING;

INSERT INTO favorite_items (category_id, title, note)
SELECT c.id, v.title, v.note
FROM categories c
JOIN (VALUES
    ('Âm nhạc', 'Lo-fi Chill Beats', 'Nghe khi tập trung làm việc buổi tối'),
    ('Âm nhạc', 'Acoustic Guitar', 'Playlist nhẹ nhàng cuối tuần'),
    ('Sách & Đọc', 'Clean Code', 'Sách kinh điển về viết mã sạch và dễ bảo trì'),
    ('Sách & Đọc', 'Designing Data-Intensive Applications', 'Tham khảo kiến trúc hệ thống dữ liệu'),
    ('Phim ảnh', 'Interstellar', 'Khoa học viễn tưởng và âm nhạc của Hans Zimmer'),
    ('Phim ảnh', 'Spirited Away', 'Hoạt hình Ghibli yêu thích'),
    ('Lập trình & Công nghệ', 'WinUI 3 + MVVM', 'Xây dựng ứng dụng desktop hiện đại trên Windows'),
    ('Lập trình & Công nghệ', 'PostgreSQL + Docker', 'Cơ sở dữ liệu dùng chung cho đa ngôn ngữ')
) AS v(category_name, title, note)
    ON c.name = v.category_name
WHERE NOT EXISTS (
    SELECT 1
    FROM favorite_items fi
    WHERE fi.category_id = c.id
      AND fi.title = v.title
);
