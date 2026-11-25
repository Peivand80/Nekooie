import logging
import re

_MOBILE = re.compile(r"(09\d{2})\d{3}(\d{4})")
_NATCODE = re.compile(r"(?<!\d)(\d{3})\d{4}(\d{3})(?!\d)")


class MaskPIIFilter(logging.Filter):
    """پوشاندن شماره موبایل و کد ملی در لاگ‌ها (حریم خصوصی)."""

    def filter(self, record):
        try:
            msg = record.getMessage()
        except Exception:  # noqa: BLE001
            return True
        masked = _NATCODE.sub(r"\1****\2", _MOBILE.sub(r"\1***\2", msg))
        if masked != msg:
            record.msg, record.args = masked, ()
        return True
