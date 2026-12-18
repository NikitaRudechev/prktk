import re


def normalize_phone(raw: str) -> str:
    """Привести российский номер к формату 7XXXXXXXXXX."""
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 10:
        digits = "7" + digits
    elif len(digits) == 11 and digits.startswith("8"):
        digits = "7" + digits[1:]
    if len(digits) != 11 or not digits.startswith("7"):
        raise ValueError("Некорректный номер телефона")
    return digits
