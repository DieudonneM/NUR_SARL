from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path
from django.views.generic import TemplateView

from business_diagnostic.forms import DiagnosticAuthenticationForm
from business_diagnostic.views import (
    diagnostic_application,
    diagnostic_confirmation,
    diagnostic_dashboard,
    diagnostic_export,
    diagnostic_form_analytics,
    diagnostic_form_track,
    diagnostic_submission_detail,
    diagnostic_submission_list,
)
from .views import contact, home

urlpatterns = [
    path("", home, name="home"),
    path("a-propos/", TemplateView.as_view(template_name="about.html"), name="about"),
    path("contact/", contact, name="contact"),
    path("contact/envoye/", contact, {"sent": True}, name="contact-sent"),
    path(
        "connexion/",
        LoginView.as_view(
            template_name="business_diagnostic/login.html",
            authentication_form=DiagnosticAuthenticationForm,
            redirect_authenticated_user=True,
        ),
        name="diagnostic-login",
    ),
    path(
        "deconnexion/",
        LogoutView.as_view(next_page="home"),
        name="diagnostic-logout",
    ),
    path(
        "business-diagnostic/<slug:campaign_slug>/",
        diagnostic_application,
        name="diagnostic-application",
    ),
    path(
        "business-diagnostic/<slug:campaign_slug>/candidature/",
        diagnostic_application,
        {"template_name": "business_diagnostic/application_form.html"},
        name="diagnostic-application-form",
    ),
    path(
        "business-diagnostic/<slug:campaign_slug>/form-events/",
        diagnostic_form_track,
        name="diagnostic-form-track",
    ),
    path(
        "business-diagnostic/confirmation/<uuid:submission_id>/",
        diagnostic_confirmation,
        name="diagnostic-confirmation",
    ),
    path("gestion/business-diagnostic/", diagnostic_dashboard, name="diagnostic-dashboard"),
    path(
        "gestion/business-diagnostic/parcours/",
        diagnostic_form_analytics,
        name="diagnostic-form-analytics",
    ),
    path(
        "gestion/business-diagnostic/candidatures/",
        diagnostic_submission_list,
        name="diagnostic-submission-list",
    ),
    path(
        "gestion/business-diagnostic/candidature/<uuid:submission_id>/",
        diagnostic_submission_detail,
        name="diagnostic-submission-detail",
    ),
    path(
        "gestion/business-diagnostic/export/",
        diagnostic_export,
        name="diagnostic-export",
    ),
    path("admin/", admin.site.urls),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)