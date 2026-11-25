from django.core.paginator import Paginator
from django.db.models import F, Q
from django.shortcuts import get_object_or_404, render
from django.utils import timezone

from .models import Category, Post


def published():
    return Post.objects.filter(status=Post.Status.PUBLISHED, published_at__lte=timezone.now())


def post_list(request):
    qs = published().select_related("category")
    cat = request.GET.get("cat")
    q = (request.GET.get("q") or "").strip()[:80]
    if cat:
        qs = qs.filter(category__slug=cat)
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(excerpt__icontains=q))
    page = Paginator(qs, 9).get_page(request.GET.get("page"))
    return render(request, "blog/list.html", {"page": page, "categories": Category.objects.all(), "q": q,
                                              "cat": cat})


def post_detail(request, slug):
    post = get_object_or_404(published().select_related("category", "author"), slug=slug)
    Post.objects.filter(pk=post.pk).update(views=F("views") + 1)
    related = published().filter(category=post.category).exclude(pk=post.pk)[:3]
    return render(request, "blog/detail.html", {"post": post, "related": related})
