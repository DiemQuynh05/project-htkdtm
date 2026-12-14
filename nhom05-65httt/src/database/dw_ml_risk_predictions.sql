-- =====================================================================
-- Tích hợp kết quả AI/ML vào Data Warehouse
-- Phụ trách: Nguyễn Anh Quân - 2351160541 (AI & Machine Learning, Nhóm 05)
-- Nguồn: data/processed/ml/student_risk_predictions.csv (src/ml/predict_risk.py)
-- Bảng dw.fact_risk_prediction được nạp bởi etl_warehouse.py -> load_risk_predictions_to_dw()
-- =====================================================================

-- Bảng dw.fact_risk_prediction được định nghĩa trong dw_star_schema.sql (cùng các bảng fact khác).
-- Tệp này chỉ tạo các view ML, nên chạy lại nhiều lần không xóa dữ liệu dự báo
-- và không xóa các view phụ thuộc (dw.v_bi_high_risk_students, dw.v_bi_academic_kpi).

-- "Phiên bản mới nhất" = MAX(model_version) trên kiểu chuỗi. Đúng vì model_version luôn có
-- định dạng YYYYMMDDHHMM (12 chữ số, sinh bởi make_model_version() trong src/ml/train_risk_model.py,
-- có kiểm thử trong src/ml/tests). Nếu đổi định dạng phiên bản phải sửa lại cách chọn ở các view này
-- và ở dw_views_academic.sql.

-- View cho Superset / Django: danh sách cảnh báo sớm theo mô hình ML (phiên bản mới nhất)
CREATE OR REPLACE VIEW dw.v_bi_ml_risk_predictions AS
WITH latest AS (
    SELECT MAX(model_version) AS model_version FROM dw.fact_risk_prediction
)
SELECT
    ds.id_student,
    dc.code_module,
    dc.code_presentation,
    ds.gender,
    ds.age_band,
    ds.region,
    ds.highest_education,
    p.model_name,
    p.model_version,
    p.cutoff_day,
    p.risk_probability,
    p.predicted_label,
    p.predicted_risk_level,
    f.total_clicks,
    f.active_days,
    f.assessments_completed,
    f.avg_score,
    f.final_result,                                -- kết quả thực tế (để đối chiếu)
    CASE
        WHEN p.predicted_label = -1 THEN NULL
        WHEN p.predicted_label = f.is_dropout THEN 1 ELSE 0
    END AS is_prediction_correct
FROM dw.fact_risk_prediction p
JOIN latest l ON l.model_version = p.model_version
JOIN dw.dim_student ds ON ds.student_sk = p.student_sk
JOIN dw.dim_course dc ON dc.course_sk = p.course_sk
LEFT JOIN dw.fact_ket_qua_hoc_tap f
       ON f.student_sk = p.student_sk AND f.course_sk = p.course_sk
ORDER BY
    CASE p.predicted_risk_level WHEN 'High' THEN 1 WHEN 'Medium' THEN 2
                                WHEN 'Low' THEN 3 ELSE 4 END,
    p.risk_probability DESC NULLS LAST;

-- View tổng hợp phân bố mức nguy cơ theo học phần
CREATE OR REPLACE VIEW dw.v_bi_ml_risk_summary AS
SELECT
    code_module,
    code_presentation,
    predicted_risk_level,
    COUNT(*) AS student_count,
    ROUND(AVG(risk_probability), 4) AS avg_risk_probability
FROM dw.v_bi_ml_risk_predictions
GROUP BY code_module, code_presentation, predicted_risk_level;
