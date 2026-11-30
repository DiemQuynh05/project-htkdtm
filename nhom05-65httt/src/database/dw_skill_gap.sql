-- =====================================================================
-- Tích hợp kết quả Phân tích khoảng trống đào tạo (Skill Gap) vào Data Warehouse
-- Nguồn: data/processed/skill_gap/skill_gap_analysis.csv (src/skill_gap/run_skill_gap.py)
-- Bảng được nạp bởi etl_warehouse.py -> load_skill_gap_to_dw()
-- Không dùng khóa ngoại tới dw.dim_skill vì danh mục kỹ năng của Skill Gap gồm cả kỹ năng
-- toàn cầu (WEF) chưa xuất hiện trong tin tuyển dụng.
-- =====================================================================

DROP TABLE IF EXISTS dw.fact_skill_gap CASCADE;
CREATE TABLE dw.fact_skill_gap (
    skill_gap_id BIGSERIAL PRIMARY KEY,
    skill_name VARCHAR(100) NOT NULL UNIQUE,
    skill_group VARCHAR(100),
    -- 4.1 Toàn cầu
    global_score NUMERIC(6, 4),
    global_level VARCHAR(20),                 -- High / Medium / Low / Unknown
    global_direction VARCHAR(20),
    max_growth_rate_pct NUMERIC(7, 2),
    related_items TEXT,
    -- 4.2 Việt Nam
    vn_frequency INT DEFAULT 0,               -- Frequency_i = số tin tuyển dụng chứa kỹ năng
    vn_share NUMERIC(6, 4) DEFAULT 0,         -- Frequency_i / N
    vn_level VARCHAR(20),
    vn_trend VARCHAR(20),                     -- Increasing / Stable / Decreasing / Insufficient
    trend_rel_change NUMERIC(10, 4),
    -- 4.3 Chương trình đào tạo
    n_courses INT DEFAULT 0,
    n_programs INT DEFAULT 0,
    max_depth SMALLINT DEFAULT 0,             -- 0 chưa tìm thấy, 1 cơ bản, 2 vận dụng, 3 chuyên sâu
    coverage_status VARCHAR(30),
    -- 4.4 Kết luận
    gap_case VARCHAR(100) NOT NULL,
    recommendation TEXT,
    priority_score NUMERIC(6, 4),
    confidence VARCHAR(10),
    confidence_reasons TEXT,
    scope_note TEXT,
    loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_dw_skillgap_case ON dw.fact_skill_gap(gap_case);

-- Danh sách đề xuất cho dashboard (Superset / Django)
CREATE OR REPLACE VIEW dw.v_bi_skill_gap AS
SELECT
    skill_name, skill_group, gap_case, recommendation, priority_score, confidence,
    global_level, global_direction, vn_frequency, vn_share, vn_level, vn_trend,
    coverage_status, n_courses, scope_note, confidence_reasons
FROM dw.fact_skill_gap
ORDER BY
    CASE gap_case
        WHEN 'Khoảng trống đào tạo đáng chú ý' THEN 1
        WHEN 'Thiếu hụt về chiều sâu đào tạo' THEN 2
        WHEN 'Lĩnh vực có tiềm năng phát triển' THEN 3
        WHEN 'Đào tạo đã đáp ứng tương đối' THEN 4
        ELSE 5
    END,
    priority_score DESC;

-- Tổng hợp số kỹ năng theo trường hợp và nhóm lĩnh vực
CREATE OR REPLACE VIEW dw.v_bi_skill_gap_summary AS
SELECT gap_case, skill_group, COUNT(*) AS skill_count, ROUND(AVG(priority_score), 4) AS avg_priority
FROM dw.fact_skill_gap
GROUP BY gap_case, skill_group;
