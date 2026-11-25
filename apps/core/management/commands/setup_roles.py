"""
ایجاد نقش‌های کاری با حداقل دسترسی لازم (اصل حداقل دسترسی):
  مدیر فروشگاه | صندوق‌دار/تحویل | ویراستار محتوا | پشتیبانی
"""
from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand

ROLES = {
    "مدیر فروشگاه": [
        "shop.view_order", "shop.change_order", "shop.add_product", "shop.change_product", "shop.view_product",
        "pricing.view_priceitem", "pricing.change_priceitem", "pricing.view_shoprate", "pricing.change_shoprate",
        "pricing.view_pricefeed", "pricing.change_pricefeed", "pricing.view_pricesnapshot",
        "payments.view_payment", "invoices.view_invoice", "invoices.change_invoice",
        "appointments.view_appointment", "appointments.change_appointment", "appointments.add_workinghours",
        "appointments.change_workinghours", "appointments.view_workinghours", "appointments.add_holiday",
        "appointments.change_holiday", "appointments.view_holiday", "accounts.view_user", "accounts.change_user",
        "core.view_sitesettings", "core.change_sitesettings", "core.view_auditlog", "core.view_contactmessage",
        "core.change_contactmessage",
    ],
    "صندوق‌دار / تحویل": [
        "shop.view_order", "shop.change_order", "appointments.view_appointment", "appointments.change_appointment",
        "invoices.view_invoice", "payments.view_payment",
    ],
    "ویراستار محتوا": [
        "blog.add_post", "blog.change_post", "blog.view_post", "blog.delete_post", "blog.add_category",
        "blog.change_category", "blog.view_category", "blog.add_postimage", "blog.change_postimage",
        "blog.view_postimage", "blog.delete_postimage", "chatbot.add_faq", "chatbot.change_faq", "chatbot.view_faq",
        "chatbot.view_chatlog",
    ],
    "پشتیبانی": [
        "shop.view_order", "accounts.view_user", "core.view_contactmessage", "core.change_contactmessage",
        "chatbot.view_chatlog", "appointments.view_appointment",
    ],
}


class Command(BaseCommand):
    help = "ایجاد گروه‌های دسترسی کارکنان"

    def handle(self, *args, **opts):
        for name, perms in ROLES.items():
            g, _ = Group.objects.get_or_create(name=name)
            objs = []
            for p in perms:
                app, codename = p.split(".")
                try:
                    objs.append(Permission.objects.get(content_type__app_label=app, codename=codename))
                except Permission.DoesNotExist:
                    self.stderr.write(f"مجوز یافت نشد: {p}")
            g.permissions.set(objs)
            self.stdout.write(self.style.SUCCESS(f"نقش «{name}» با {len(objs)} مجوز ایجاد شد."))
