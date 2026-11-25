from django.contrib import admin

from .models import FAQ, ChatLog


@admin.register(FAQ)
class FAQAdmin(admin.ModelAdmin):
    list_display = ["question", "sort", "show_on_faq_page", "is_active"]
    list_editable = ["sort", "show_on_faq_page", "is_active"]
    search_fields = ["question", "keywords", "answer"]


@admin.register(ChatLog)
class ChatLogAdmin(admin.ModelAdmin):
    list_display = ["message", "intent", "created_at"]
    list_filter = ["intent"]
    search_fields = ["message"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
