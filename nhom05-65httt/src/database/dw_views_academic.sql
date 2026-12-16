-- =============================================================================
-- BI VIEWS - DASHBOARD 1: QUẢN LÝ HỌC VỤ (ACADEMIC MANAGEMENT)
-- PHỤ TRÁCH: Nguyễn Quang Đức (Data Warehouse & BI)
-- =============================================================================

-- LƯU Ý VỀ MỨC NGUY CƠ:
-- Cột dw.fact_ket_qua_hoc_tap.risk_level được gán trực tiếp từ final_result
-- (Withdrawn -> High, Fail -> Medium), tức là kết quả CUỐI KHÓA, không phải cảnh báo sớm.
-- Các chỉ số/danh sách cảnh báo dưới đây vì vậy lấy mức nguy cơ từ mô hình ML
-- (dw.fact_risk_prediction, phiên bản mô hình mới nhất, dự báo tại ngày cutoff_day).

-- 1. KPI Tổng quan Quản lý học vụ (Big Numbers)
CREATE OR REPLACE VIEW dw.v_bi_academic_kpi AS
WITH latest_model AS (
    SELECT MAX(model_version) AS model_version FROM dw.fact_risk_prediction
),
ml AS (
    SELECT
        COUNT(*) FILTER (WHERE p.predicted_risk_level = 'High') AS high_cnt,
        COUNT(*) FILTER (WHERE p.predicted_risk_level = 'Medium') AS medium_cnt,
        COUNT(*) FILTER (WHERE p.predicted_risk_level = 'Low') AS low_cnt
    FROM dw.fact_risk_prediction p
    JOIN latest_model l ON l.model_version = p.model_version
)
SELECT
    COUNT(*) AS total_enrollments,
    COUNT(DISTINCT f.student_sk) AS total_unique_students,
    SUM(f.is_completed) AS completed_count,
    SUM(f.is_dropout) AS not_completed_count,
    ROUND(AVG(f.is_completed) * 100.0, 2) AS completion_rate_pct,
    ROUND(AVG(f.is_dropout) * 100.0, 2) AS non_completion_rate_pct,
    (SELECT high_cnt FROM ml) AS high_risk_students,       -- theo mô hình ML
    (SELECT medium_cnt FROM ml) AS medium_risk_students,   -- theo mô hình ML
    (SELECT low_cnt FROM ml) AS low_risk_students,         -- theo mô hình ML
    ROUND(AVG(f.avg_score), 2) AS overall_avg_score,
    ROUND(AVG(f.total_clicks), 1) AS overall_avg_clicks
FROM dw.fact_ket_qua_hoc_tap f;

-- 2. Funnel Chart: Tỷ lệ học viên duy trì / rời bỏ qua từng giai đoạn học tập
CREATE OR REPLACE VIEW dw.v_bi_academic_funnel AS
WITH base AS (
    SELECT
        COUNT(*) AS stage1_enrolled,
        COUNT(*) FILTER (WHERE total_clicks > 0 AND active_days > 0) AS stage2_active_vle,
        COUNT(*) FILTER (WHERE assessments_completed >= 3) AS stage3_submitted_assessments,
        COUNT(*) FILTER (WHERE is_completed = 1) AS stage4_completed_course
    FROM dw.fact_ket_qua_hoc_tap
)
SELECT 1 AS stage_order, '1. Đã đăng ký khóa học' AS stage_name, stage1_enrolled AS student_count, 100.00 AS retention_pct FROM base
UNION ALL
SELECT 2, '2. Có tương tác VLE', stage2_active_vle, ROUND(stage2_active_vle * 100.0 / NULLIF(stage1_enrolled, 0), 2) FROM base
UNION ALL
SELECT 3, '3. Nộp >= 3 bài đánh giá', stage3_submitted_assessments, ROUND(stage3_submitted_assessments * 100.0 / NULLIF(stage1_enrolled, 0), 2) FROM base
UNION ALL
SELECT 4, '4. Hoàn thành khóa học (Pass/Distinction)', stage4_completed_course, ROUND(stage4_completed_course * 100.0 / NULLIF(stage1_enrolled, 0), 2) FROM base;

-- 3. Danh sách học viên có nguy cơ không hoàn thành khóa học (Early Warning Table)
-- risk_level = mức nguy cơ do mô hình ML dự báo (phiên bản mới nhất).
-- Lượt học chưa có bản ghi dự báo được gán 'Not Predicted' (không suy ra từ final_result).
-- final_result chỉ dùng để đối chiếu, không dùng để xếp mức nguy cơ.
CREATE OR REPLACE VIEW dw.v_bi_high_risk_students AS
WITH latest_model AS (
    SELECT MAX(model_version) AS model_version FROM dw.fact_risk_prediction
),
ml AS (
    SELECT p.*
    FROM dw.fact_risk_prediction p
    JOIN latest_model l ON l.model_version = p.model_version
)
SELECT
    ds.id_student,
    dc.code_module,
    dc.code_presentation,
    dsem.semester_label,
    ds.gender,
    ds.age_band,
    ds.region,
    ds.highest_education,
    f.total_clicks,
    f.active_days,
    f.assessments_completed,
    f.avg_score,
    f.final_result,
    COALESCE(ml.predicted_risk_level, 'Not Predicted') AS risk_level,
    ml.risk_probability,
    ml.model_name,
    ml.model_version,
    ml.cutoff_day,
    CASE WHEN ml.prediction_id IS NULL THEN 'Chưa có dự báo ML'
         ELSE 'Mô hình ML' END AS risk_source
FROM dw.fact_ket_qua_hoc_tap f
JOIN dw.dim_student ds ON ds.student_sk = f.student_sk
JOIN dw.dim_course dc ON dc.course_sk = f.course_sk
JOIN dw.dim_semester dsem ON dsem.semester_sk = f.semester_sk
LEFT JOIN ml ON ml.student_sk = f.student_sk AND ml.course_sk = f.course_sk
ORDER BY
    CASE COALESCE(ml.predicted_risk_level, 'Not Predicted')
        WHEN 'High' THEN 1
        WHEN 'Medium' THEN 2
        WHEN 'Low' THEN 3
        WHEN 'Insufficient Data' THEN 4
        ELSE 5
    END,
    ml.risk_probability DESC NULLS LAST,
    f.avg_score ASC,
    f.total_clicks ASC;

-- 4. Thống kê kết quả học tập theo học phần & học kỳ
CREATE OR REPLACE VIEW dw.v_bi_learning_outcomes_by_course AS
SELECT
    dc.code_module,
    dc.code_presentation,
    dsem.semester_label,
    f.final_result,
    f.risk_level,
    ds.age_band,
    ds.highest_education,
    COUNT(*) AS student_count,
    ROUND(AVG(f.avg_score), 2) AS avg_score,
    ROUND(AVG(f.total_clicks), 1) AS avg_clicks,
    ROUND(AVG(f.active_days), 1) AS avg_active_days
FROM dw.fact_ket_qua_hoc_tap f
JOIN dw.dim_course dc ON dc.course_sk = f.course_sk
JOIN dw.dim_semester dsem ON dsem.semester_sk = f.semester_sk
JOIN dw.dim_student ds ON ds.student_sk = f.student_sk
GROUP BY
    dc.code_module, dc.code_presentation, dsem.semester_label,
    f.final_result, f.risk_level, ds.age_band, ds.highest_education;

-- 5. Phân tích mức độ tương tác tài nguyên học tập VLE theo học phần & loại hoạt động
CREATE OR REPLACE VIEW dw.v_bi_vle_engagement AS
SELECT
    dc.code_module,
    dc.code_presentation,
    dsem.semester_label,
    v.activity_type,
    COALESCE(f.final_result, 'Unknown') AS final_result,
    COUNT(DISTINCT v.student_sk) AS active_students,
    SUM(v.total_clicks) AS total_clicks,
    ROUND(AVG(v.total_clicks), 1) AS avg_clicks_per_student,
    ROUND(AVG(v.active_days_count), 1) AS avg_active_days
FROM dw.fact_vle_engagement v
JOIN dw.dim_course dc ON dc.course_sk = v.course_sk
JOIN dw.dim_semester dsem ON dsem.code_presentation = dc.code_presentation
LEFT JOIN dw.fact_ket_qua_hoc_tap f
    ON f.student_sk = v.student_sk
   AND f.course_sk = v.course_sk
GROUP BY
    dc.code_module, dc.code_presentation, dsem.semester_label,
    v.activity_type, COALESCE(f.final_result, 'Unknown');
