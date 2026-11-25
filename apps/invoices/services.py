import base64
import io

import jdatetime
import qrcode
from django.conf import settings
from django.db import transaction

from apps.core.models import SiteSettings

from .models import Invoice, InvoiceCounter


def next_invoice_number() -> str:
    year = jdatetime.date.today().year
    with transaction.atomic():
        counter, _ = InvoiceCounter.objects.select_for_update().get_or_create(year=year)
        counter.last_number += 1
        counter.save(update_fields=["last_number"])
        return f"{year}-{counter.last_number:06d}"


def issue_invoice(order, payment=None) -> Invoice:
    """صدور فاکتور رسمی پس از پرداخت موفق. تفکیک اصل طلا، اجرت، حق‌العمل، سود و مالیات الزامی است."""
    if hasattr(order, "invoice"):
        return order.invoice
    s = SiteSettings.load()
    user = order.user
    seller = {
        "name": s.legal_name, "shop": s.shop_name, "economic_code": s.economic_code,
        "license": s.business_license_no, "union_no": s.union_member_no,
        "address": s.address, "postal_code": s.postal_code, "phone": s.phone,
    }
    lines = [
        {"title": i.title, "ayar": i.ayar, "weight": str(i.weight), "qty": i.quantity, "gram_price": i.gram_price,
         "assay_passport": i.assay_passport,
         "gold_value": i.gold_value, "wage": i.wage, "commission": i.commission, "profit": i.profit,
         "vat": i.vat, "total": i.total}
        for i in order.items.all()
    ]
    return Invoice.objects.create(
        order=order, payment=payment, number=next_invoice_number(), seller=seller,
        buyer_name=user.get_full_name(), buyer_mobile=user.mobile, buyer_national_code=user.national_code,
        lines=lines, gold_value=order.gold_value, wage=order.wage, commission=order.commission,
        profit=order.profit, vat=order.vat, total=order.total, vat_percent=order.vat_percent,
    )


def qr_data_uri(text: str) -> str:
    img = qrcode.make(text, box_size=4, border=1)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def verify_url(invoice: Invoice) -> str:
    return settings.SITE_URL + invoice.get_verify_url()
