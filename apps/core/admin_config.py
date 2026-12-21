from django.contrib.admin.apps import AdminConfig


class SiteAdminConfig(AdminConfig):
    """django.contrib.admin o'rniga: o'zimizning admin sayti (unfold + login ratelimit)."""

    default_site = "apps.core.admin_site.SiteAdmin"
