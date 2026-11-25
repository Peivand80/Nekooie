from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from apps.blog.views import published
from apps.shop.models import Product


class StaticSitemap(Sitemap):
    changefreq = "daily"
    priority = 0.8

    def items(self):
        return ["core:home", "pricing:prices", "pricing:calculator", "shop:products", "blog:list", "core:about",
                "core:contact", "core:trust", "core:faq"]

    def location(self, item):
        return reverse(item)


class ProductSitemap(Sitemap):
    changefreq = "weekly"

    def items(self):
        return Product.objects.filter(is_active=True)

    def lastmod(self, obj):
        return obj.updated_at


class PostSitemap(Sitemap):
    changefreq = "monthly"

    def items(self):
        return published()

    def lastmod(self, obj):
        return obj.updated_at


sitemaps = {"static": StaticSitemap, "products": ProductSitemap, "posts": PostSitemap}
