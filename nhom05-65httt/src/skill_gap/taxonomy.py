"""
Từ điển kỹ năng chuẩn (skill taxonomy) và ánh xạ xu hướng WEF -> kỹ năng.

- SKILLS: tên kỹ năng chuẩn -> nhóm lĩnh vực + danh sách alias (tiếng Anh / tiếng Việt).
  Alias có tiền tố "=" là alias PHÂN BIỆT HOA THƯỜNG (dùng cho từ viết tắt ngắn như "AI", "BI"
  để tránh khớp nhầm).
- WEF_ITEM_SKILLS: ánh xạ tên mục trong báo cáo WEF (item_name) -> các kỹ năng chuẩn liên quan.
  Đây là ánh xạ do nhóm xây dựng thủ công (giả định chuyên môn), cần được rà soát khi đổi nguồn WEF.
"""

SKILLS = {
    # ---- AI & Data Science ----
    "Artificial Intelligence": {"group": "AI & Data Science",
                                "aliases": ["artificial intelligence", "trí tuệ nhân tạo", "=AI"]},
    "Machine Learning": {"group": "AI & Data Science",
                         "aliases": ["machine learning", "học máy", "=ML"]},
    "Deep Learning": {"group": "AI & Data Science", "aliases": ["deep learning", "học sâu"]},
    "NLP": {"group": "AI & Data Science",
            "aliases": ["natural language processing", "xử lý ngôn ngữ tự nhiên", "=NLP"]},
    "Generative AI & LLM": {"group": "AI & Data Science",
                            "aliases": ["generative ai", "genai", "large language model", "=LLM", "=LLMs",
                                        "ai tạo sinh", "prompt engineering"]},
    "Computer Vision": {"group": "AI & Data Science", "aliases": ["computer vision", "thị giác máy tính"]},
    "TensorFlow": {"group": "AI & Data Science", "aliases": ["tensorflow"]},
    "PyTorch": {"group": "AI & Data Science", "aliases": ["pytorch"]},
    "Scikit-Learn": {"group": "AI & Data Science", "aliases": ["scikit-learn", "scikit learn", "sklearn"]},
    "Data Analysis": {"group": "AI & Data Science",
                      "aliases": ["data analysis", "data analytics", "phân tích dữ liệu", "data analyst"]},
    "Statistics": {"group": "AI & Data Science", "aliases": ["statistics", "thống kê", "xác suất thống kê"]},
    "Pandas": {"group": "AI & Data Science", "aliases": ["pandas"]},
    # ---- Data Engineering & Big Data ----
    "ETL Pipeline": {"group": "Data Engineering & Big Data",
                     "aliases": ["etl pipeline", "etl", "data pipeline", "elt"]},
    "Apache Airflow": {"group": "Data Engineering & Big Data", "aliases": ["apache airflow", "airflow"]},
    "Apache Spark": {"group": "Data Engineering & Big Data", "aliases": ["apache spark", "pyspark", "spark"]},
    "Hadoop": {"group": "Data Engineering & Big Data", "aliases": ["hadoop", "hdfs"]},
    "Big Data": {"group": "Data Engineering & Big Data", "aliases": ["big data", "dữ liệu lớn"]},
    # ---- Database & BI ----
    "SQL": {"group": "Database & BI", "aliases": ["sql"]},
    "PostgreSQL": {"group": "Database & BI", "aliases": ["postgresql", "postgres"]},
    "Data Warehouse": {"group": "Database & BI", "aliases": ["data warehouse", "kho dữ liệu", "data warehousing"]},
    "Data Modeling": {"group": "Database & BI",
                      "aliases": ["data modeling", "data modelling", "mô hình hóa dữ liệu", "star schema"]},
    "Business Intelligence": {"group": "Database & BI",
                              "aliases": ["business intelligence", "=BI", "trí tuệ kinh doanh",
                                          "kinh doanh thông minh"]},
    "Power BI": {"group": "Database & BI", "aliases": ["power bi", "powerbi"]},
    "Tableau": {"group": "Database & BI", "aliases": ["tableau"]},
    "Excel": {"group": "Database & BI", "aliases": ["excel"]},
    # ---- Cloud & DevOps ----
    "Cloud Computing": {"group": "Cloud & DevOps",
                        "aliases": ["cloud computing", "điện toán đám mây"]},
    "AWS": {"group": "Cloud & DevOps", "aliases": ["=AWS", "amazon web services"]},
    "Azure": {"group": "Cloud & DevOps", "aliases": ["azure"]},
    "GCP": {"group": "Cloud & DevOps", "aliases": ["=GCP", "google cloud"]},
    "Docker": {"group": "Cloud & DevOps", "aliases": ["docker"]},
    "Kubernetes": {"group": "Cloud & DevOps", "aliases": ["kubernetes", "=K8s"]},
    "CI/CD": {"group": "Cloud & DevOps", "aliases": ["ci/cd", "continuous integration"]},
    "Git": {"group": "Cloud & DevOps", "aliases": ["git", "github", "gitlab"]},
    # ---- Programming & Backend ----
    "Python": {"group": "Programming & Backend", "aliases": ["python"]},
    "Django": {"group": "Programming & Backend", "aliases": ["django"]},
    "FastAPI": {"group": "Programming & Backend", "aliases": ["fastapi"]},
    "Java": {"group": "Programming & Backend", "aliases": ["java"]},
    # ---- Security / IoT / Automation ----
    "Cybersecurity": {"group": "Security",
                      "aliases": ["cybersecurity", "cyber security", "information security", "an toàn thông tin",
                                  "an ninh mạng", "bảo mật thông tin"]},
    "IoT": {"group": "IoT & Automation", "aliases": ["internet of things", "=IoT", "vạn vật kết nối"]},
    "Robotics & Automation": {"group": "IoT & Automation",
                              "aliases": ["robotics", "robot", "=RPA", "tự động hóa"]},
    # ---- Core / Business skills ----
    "Analytical Thinking": {"group": "Core Skills",
                            "aliases": ["analytical thinking", "tư duy phân tích", "problem solving",
                                        "giải quyết vấn đề"]},
    "Creative Thinking": {"group": "Core Skills",
                          "aliases": ["creative thinking", "tư duy sáng tạo", "đổi mới sáng tạo"]},
    "Resilience & Agility": {"group": "Core Skills",
                             "aliases": ["resilience", "agility", "khả năng thích ứng"]},
    "Digital Transformation": {"group": "Core Skills",
                               "aliases": ["digital transformation", "chuyển đổi số"]},
}

# Mục WEF -> kỹ năng chuẩn (giả định chuyên môn của nhóm; mục không ánh xạ được để danh sách rỗng)
WEF_ITEM_SKILLS = {
    "AI and Machine Learning Specialist": ["Artificial Intelligence", "Machine Learning", "Deep Learning",
                                           "TensorFlow", "PyTorch", "Scikit-Learn"],
    "AI, Machine Learning & Big Data Literacy": ["Artificial Intelligence", "Machine Learning", "Big Data"],
    "Generative AI & LLMs": ["Generative AI & LLM", "NLP", "Deep Learning"],
    "Data Analyst and Scientist": ["Data Analysis", "Statistics", "Python", "SQL", "Pandas", "Machine Learning"],
    "Big Data Specialist": ["Big Data", "Hadoop", "Apache Spark", "ETL Pipeline", "Apache Airflow",
                            "Data Warehouse"],
    "Big Data Analytics & BI Platforms": ["Big Data", "Business Intelligence", "Power BI", "Tableau",
                                          "Data Warehouse", "Data Modeling"],
    "Business Intelligence Specialist": ["Business Intelligence", "Power BI", "Tableau", "Data Modeling", "SQL"],
    "DevOps & Cloud Architect": ["Cloud Computing", "Docker", "Kubernetes", "CI/CD", "AWS", "Azure", "GCP", "Git"],
    "Cloud Computing Platforms": ["Cloud Computing", "AWS", "Azure", "GCP"],
    "Information Security Analyst (Cybersecurity)": ["Cybersecurity"],
    "Cybersecurity and Systems Thinking": ["Cybersecurity"],
    "Internet of Things (IoT) & Connected Devices": ["IoT"],
    "Robotics & Autonomous Automation": ["Robotics & Automation"],
    "Robotics Engineer": ["Robotics & Automation"],
    "Digital Transformation Specialist": ["Digital Transformation"],
    "Analytical Thinking & Problem Solving": ["Analytical Thinking"],
    "Creative Thinking & Innovation": ["Creative Thinking"],
    "Resilience, Flexibility and Agility": ["Resilience & Agility"],
    "Fintech Engineer": [],
    "Renewable Energy Engineer": [],
    # Nghề suy giảm: không ánh xạ sang kỹ năng cần đào tạo
    "Data Entry Clerk": [],
    "Administrative and Executive Secretary": [],
    "Accounting and Bookkeeping Clerk": [],
    "Bank Teller and Related Clerks": [],
    "Postal Service Clerk": [],
}


def skill_group(skill: str) -> str:
    return SKILLS.get(skill, {}).get("group", "Khác")


def validate_taxonomy() -> list:
    """Trả về danh sách lỗi cấu hình (rỗng = hợp lệ)."""
    errors = []
    for item, skills in WEF_ITEM_SKILLS.items():
        for s in skills:
            if s not in SKILLS:
                errors.append(f"WEF item '{item}' ánh xạ tới kỹ năng chưa khai báo: '{s}'")
    seen = {}
    for skill, cfg in SKILLS.items():
        if not cfg.get("aliases"):
            errors.append(f"Kỹ năng '{skill}' chưa có alias")
        for a in cfg.get("aliases", []):
            key = a if a.startswith("=") else a.lower()
            if key in seen and seen[key] != skill:
                errors.append(f"Alias '{a}' bị trùng giữa '{seen[key]}' và '{skill}'")
            seen[key] = skill
    return errors
