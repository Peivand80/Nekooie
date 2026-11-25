import json

from django.http import JsonResponse
from django.views.decorators.http import require_POST

from apps.core.utils import get_client_ip, rate_limited

from .engine import answer
from .models import ChatLog


@require_POST
def chat_api(request):
    if rate_limited(f"chat:{get_client_ip(request)}", 30, 60):
        return JsonResponse({"reply": "پیام‌ها زیاد شد؛ یک دقیقه صبر کنید 🙏", "suggestions": []}, status=429)
    try:
        msg = str(json.loads(request.body or b"{}").get("message", ""))[:500]
    except (ValueError, AttributeError):
        return JsonResponse({"error": "bad request"}, status=400)
    r = answer(msg, request.user)
    ChatLog.objects.create(message=msg[:500], intent=r["intent"])
    return JsonResponse(r)
