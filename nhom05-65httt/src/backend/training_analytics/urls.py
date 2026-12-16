from django.conf import settings
from django.urls import include, path
from django.contrib import admin

from wagtail.admin import urls as wagtailadmin_urls
from wagtail import urls as wagtail_urls
from wagtail.documents import urls as wagtaildocs_urls

from search import views as search_views
from django.contrib.auth import views as auth_views
from dashboard import views as dashboard_views
from dashboard import mcp_views

urlpatterns = [
    path("", dashboard_views.home_redirect, name="home"),
    path("login/", auth_views.LoginView.as_view(template_name="dashboard/login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("dashboard/", dashboard_views.dashboard, name="dashboard"),
    path("dashboard/hoc-tap/", dashboard_views.learning, name="learning"),
    path("dashboard/chat-luong/", dashboard_views.quality, name="quality"),
    path("dashboard/nganh-nghe/", dashboard_views.careers, name="careers"),
    path("dashboard/skill-gap/", dashboard_views.skill_gap, name="skill_gap"),
    path("dashboard/du-bao-nguy-co/", dashboard_views.ml_risk_analysis, name="ml_risk"),
    path("dashboard/de-xuat/", dashboard_views.recommendations, name="recommendations"),
    path(
        "api/bi/<str:dashboard_key>/guest-token/",
        dashboard_views.api_superset_guest_token,
        name="superset_guest_token",
    ),
    path(
        "api/learning/bottlenecks/",
        dashboard_views.api_learning_bottlenecks,
        name="api_learning_bottlenecks",
    ),
    path("api/mcp/", mcp_views.api_mcp, name="api_mcp"),
    path("api/assistant/chat/", mcp_views.api_assistant_chat, name="api_assistant_chat"),
    path("api/ml/risk-predictions/", dashboard_views.api_risk_predictions, name="api_risk_predictions"),
    path("api/ml/risk-model-report/", dashboard_views.api_risk_model_report, name="api_risk_model_report"),
    path("api/skill-gap/", dashboard_views.api_skill_gap, name="api_skill_gap"),
    path("api/skill-gap/details/", dashboard_views.api_skill_gap_details, name="api_skill_gap_details"),
    path(
        "api/training-recommendations/",
        dashboard_views.api_training_recommendations,
        name="api_training_recommendations",
    ),
    path(
        "api/training-recommendations/<slug:program_key>/review/",
        dashboard_views.api_training_program_review,
        name="api_training_program_review",
    ),
    path("django-admin/", admin.site.urls),
    path("admin/", include(wagtailadmin_urls)),
    path("documents/", include(wagtaildocs_urls)),
    path("search/", search_views.search, name="search"),
]


if settings.DEBUG:
    from django.conf.urls.static import static
    from django.contrib.staticfiles.urls import staticfiles_urlpatterns

    # Serve static and media files from development server
    urlpatterns += staticfiles_urlpatterns()
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

urlpatterns = urlpatterns + [
    # For anything not caught by a more specific rule above, hand over to
    # Wagtail's page serving mechanism. This should be the last pattern in
    # the list:
    path("", include(wagtail_urls)),
    # Alternatively, if you want Wagtail pages to be served from a subpath
    # of your site, rather than the site root:
    #    path("pages/", include(wagtail_urls)),
]
