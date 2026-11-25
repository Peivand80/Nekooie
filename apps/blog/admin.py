from django.contrib import admin

from .models import Category, Post, PostImage


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    prepopulated_fields = {"slug": ["title"]}


class PostImageInline(admin.TabularInline):
    model = PostImage
    extra = 1


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ["title", "category", "status", "is_pinned", "published_at", "views"]
    list_filter = ["status", "category"]
    list_editable = ["status", "is_pinned"]
    search_fields = ["title", "excerpt"]
    prepopulated_fields = {"slug": ["title"]}
    inlines = [PostImageInline]
    fieldsets = [
        (None, {"fields": ["title", "slug", "category", "excerpt", "cover", "body"]}),
        ("ویدیو", {"fields": ["video", "aparat_url"],
                   "description": "ویدیوهای حجیم را در آپارات بارگذاری و لینک آن را وارد کنید."}),
        ("انتشار", {"fields": ["status", "published_at", "is_pinned"]}),
        ("سئو", {"fields": ["seo_title", "seo_description"], "classes": ["collapse"]}),
    ]

    def save_model(self, request, obj, form, change):
        if not obj.author_id:
            obj.author = request.user
        super().save_model(request, obj, form, change)
