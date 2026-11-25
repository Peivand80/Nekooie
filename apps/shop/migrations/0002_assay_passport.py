import django.core.validators
from decimal import Decimal
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('shop', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='orderitem',
            name='assay_passport',
            field=models.JSONField(blank=True, editable=False, null=True, verbose_name='شناسنامه ری\u200cگیری هنگام سفارش'),
        ),
        migrations.AddField(
            model_name='product',
            name='assay_code',
            field=models.CharField(blank=True, help_text='کد حک\u200cشده روی همین قطعه یا محموله، با حفظ صفرهای ابتدا', max_length=64, verbose_name='کد انگ (شماره ری\u200cگیری)'),
        ),
        migrations.AddField(
            model_name='product',
            name='assay_fineness',
            field=models.DecimalField(blank=True, decimal_places=3, help_text='مقدار دقیق گزارش ری\u200cگیری. عیار مبنای قیمت در فیلد «عیار (در هزار)» تعیین می\u200cشود.', max_digits=7, null=True, validators=[django.core.validators.MinValueValidator(Decimal('0.001')), django.core.validators.MaxValueValidator(Decimal('1000'))], verbose_name='عیار آزمایشگاهی (در هزار)'),
        ),
        migrations.AddField(
            model_name='product',
            name='assay_lab',
            field=models.CharField(blank=True, max_length=160, verbose_name='آزمایشگاه ری\u200cگیری'),
        ),
    ]
