from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils.translation import gettext as _

from apps.core.i18n import get_by_any_slug

from .models import BlogCategory, Post, Tag

PER_PAGE = 9


def post_list(request, slug=None, by=None):
    posts = Post.objects.published().select_related("category")
    crumbs = [(_("Blog"), reverse("blog:list"))]
    current_category = current_tag = None
    if by == "category":
        current_category, redirect_response = get_by_any_slug(
            BlogCategory.objects.filter(is_active=True), slug
        )
        if redirect_response:
            return redirect_response
        posts = posts.filter(category=current_category)
        crumbs.append((current_category.name, ""))
    elif by == "tag":
        current_tag = get_object_or_404(Tag, slug=slug)
        posts = posts.filter(tags=current_tag)
        crumbs.append((f"#{current_tag.name}", ""))
    else:
        crumbs = [(_("Blog"), "")]
    page = Paginator(posts, PER_PAGE).get_page(request.GET.get("page"))
    context = {
        "page_obj": page,
        "posts": page.object_list,
        "categories": BlogCategory.objects.filter(is_active=True),
        "current_category": current_category,
        "seo_object": current_category,
        "current_tag": current_tag,
        "crumbs": crumbs,
    }
    return render(request, "blog/list.html", context)


def post_detail(request, slug):
    queryset = (
        Post.objects.published().select_related("category", "author").prefetch_related("tags")
    )
    post, redirect_response = get_by_any_slug(queryset, slug)
    if redirect_response:
        return redirect_response
    related = Post.objects.published().exclude(pk=post.pk)
    if post.category_id:
        related = related.filter(category_id=post.category_id)
    crumbs = [(_("Blog"), reverse("blog:list"))]
    if post.category:
        crumbs.append((post.category.name, post.category.get_absolute_url()))
    crumbs.append((post.title, ""))
    context = {"post": post, "seo_object": post, "related": related[:3], "crumbs": crumbs}
    return render(request, "blog/detail.html", context)
