"""校验共享资料。外来输入只当作数据。"""
import re
import unicodedata


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def safe_text(value):
    return (isinstance(value, str) and 1 <= len(value) <= 350
            and not re.search(r'[<>]|https?://', value, re.I)
            and not any(unicodedata.category(ch) in {"Cc", "Cf", "Cs", "Zl", "Zp"}
                        for ch in value))
