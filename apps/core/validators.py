from django.conf import settings
from django.core.exceptions import ValidationError
from PIL import Image

ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}
ALLOWED_VIDEO_EXT = {"mp4", "webm"}


def validate_image(f):
    """بررسی واقعی محتوای فایل تصویر (نه فقط پسوند) و حجم آن."""
    if f.size > settings.MAX_IMAGE_UPLOAD_MB * 1024 * 1024:
        raise ValidationError(f"حجم تصویر نباید بیش از {settings.MAX_IMAGE_UPLOAD_MB} مگابایت باشد.")
    pos = f.tell() if hasattr(f, "tell") else 0
    try:
        img = Image.open(f)
        fmt = img.format
        img.verify()
    except Exception:  # noqa: BLE001
        raise ValidationError("فایل تصویر معتبر نیست.") from None
    finally:
        if hasattr(f, "seek"):
            f.seek(pos)
    if fmt not in ALLOWED_IMAGE_FORMATS:
        raise ValidationError("فقط تصاویر JPG، PNG و WEBP مجاز است.")


def validate_video(f):
    ext = f.name.rsplit(".", 1)[-1].lower()
    if ext not in ALLOWED_VIDEO_EXT:
        raise ValidationError("فقط ویدیوهای MP4 و WEBM مجاز است.")
    if f.size > settings.MAX_VIDEO_UPLOAD_MB * 1024 * 1024:
        raise ValidationError(f"حجم ویدیو نباید بیش از {settings.MAX_VIDEO_UPLOAD_MB} مگابایت باشد.")
    head = f.read(16)
    f.seek(0)
    is_mp4 = head[4:8] == b"ftyp"
    is_webm = head[:4] == b"\x1a\x45\xdf\xa3"
    if not (is_mp4 or is_webm):
        raise ValidationError("محتوای فایل ویدیو معتبر نیست.")
