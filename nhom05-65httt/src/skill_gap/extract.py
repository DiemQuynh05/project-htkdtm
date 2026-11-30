"""
Trích xuất & chuẩn hóa kỹ năng từ văn bản (tiêu đề, mô tả công việc, đề cương học phần).

Thuật toán:
1. Biên dịch mọi alias thành regex có ranh giới từ (hỗ trợ ký tự đặc biệt như "C++", "CI/CD").
2. Tìm tất cả vị trí khớp, ưu tiên alias DÀI hơn trước ("Power BI" thắng "BI",
   "Apache Spark" thắng "Spark", "ETL Pipeline" thắng "ETL").
3. Bỏ các khớp chồng lấn lên đoạn đã nhận -> mỗi đoạn văn bản chỉ thuộc 1 kỹ năng.
4. Trả về tập kỹ năng chuẩn (mỗi kỹ năng tối đa 1 lần / văn bản).
"""

import re
import unicodedata
from functools import lru_cache

from taxonomy import SKILLS

# Ranh giới: không đứng liền chữ/số/_ hoặc các ký tự thường gắn với tên công nghệ
_LEFT = r"(?<![\w+#.])"
_RIGHT = r"(?![\w+#])"


def normalize_text(text) -> str:
    """Chuẩn hóa Unicode (NFC) và khoảng trắng; giá trị rỗng/NaN -> ''."""
    if text is None:
        return ""
    if isinstance(text, float) and text != text:  # NaN
        return ""
    text = unicodedata.normalize("NFC", str(text))
    return re.sub(r"\s+", " ", text).strip()


@lru_cache(maxsize=1)
def _compiled_patterns():
    patterns = []
    for skill, cfg in SKILLS.items():
        for alias in cfg["aliases"]:
            case_sensitive = alias.startswith("=")
            raw = alias[1:] if case_sensitive else alias
            raw = unicodedata.normalize("NFC", raw)
            body = r"\s+".join(re.escape(part) for part in raw.split())
            flags = 0 if case_sensitive else re.IGNORECASE
            patterns.append((len(raw), skill, re.compile(_LEFT + body + _RIGHT, flags)))
    patterns.sort(key=lambda x: -x[0])  # alias dài trước
    return patterns


def extract_skills(*texts) -> set:
    """Trích tập kỹ năng chuẩn từ một hoặc nhiều đoạn văn bản."""
    found = set()
    for text in texts:
        text = normalize_text(text)
        if not text:
            continue
        taken = []  # các đoạn (start, end) đã được gán
        for _, skill, pat in _compiled_patterns():
            for m in pat.finditer(text):
                s, e = m.span()
                if any(s < te and ts < e for ts, te in taken):
                    continue
                taken.append((s, e))
                found.add(skill)
    return found


def split_skill_list(value) -> list:
    """Tách chuỗi danh sách kỹ năng phân tách bởi , ; | / xuống dòng."""
    if value is None or (isinstance(value, float) and value != value):
        return []
    # Tách TRƯỚC khi chuẩn hóa khoảng trắng (normalize_text gộp '\n' thành dấu cách)
    parts = re.split(r"[,;|\r\n]", str(value))
    return [p for p in (normalize_text(x) for x in parts) if p]


def normalize_skill_name(name):
    """Chuẩn hóa một tên kỹ năng đơn lẻ về tên chuẩn; None nếu không nhận diện được."""
    hits = extract_skills(name)
    if len(hits) == 1:
        return next(iter(hits))
    if not hits:
        return None
    # Nhiều kỹ năng khớp trong 1 tên -> chọn kỹ năng có alias khớp dài nhất
    text = normalize_text(name)
    for _, skill, pat in _compiled_patterns():
        if skill in hits and pat.search(text):
            return skill
    return None
