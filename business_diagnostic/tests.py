import io
import json
import uuid
import zipfile
from datetime import timedelta
from io import StringIO
from unittest.mock import patch
from xml.etree import ElementTree

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .config import PHARMACY_SCORING_RULES
from .scoring import calculate_score
from .models import (
    DiagnosticCampaign,
    DiagnosticFormVisit,
    DiagnosticInteraction,
    DiagnosticStatusHistory,
    DiagnosticSubmission,
    DiagnosticUser,
)


class DiagnosticScoringTests(TestCase):
    def test_scoring_keeps_operational_difficulty_separate_from_commercial_potential(self):
        answers = {
            "top_problems": ["stock_control", "stockouts", "cash_control"],
            "interested_software": "no",
            "demo_acceptance": "no",
            "preferred_payment": "unsure",
            "sales_history": "no",
            "budget": "",
        }

        score, priority, details = calculate_score(
            answers, PHARMACY_SCORING_RULES
        )

        self.assertEqual(details["operational_difficulty"]["score"], 30)
        self.assertEqual(details["commercial_potential"]["score"], 5)
        self.assertEqual(score, 30)
        self.assertEqual(priority, "À approfondir")


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    }
)
class MainNavigationTests(TestCase):
    def test_anonymous_menu_is_simplified_and_has_no_dashboard(self):
        response = self.client.get(reverse("home"))

        self.assertContains(response, "Nos expertises")
        self.assertContains(response, "Réalisations")
        self.assertContains(response, "Pharmacy Check-Up")
        self.assertNotContains(response, "Dashboard")
        self.assertNotContains(response, 'href="/a-propos/"')
        self.assertNotContains(response, '#partenaires')

    def test_connected_menu_contains_dashboard(self):
        user = get_user_model().objects.create_user(
            username="connected-user",
            password="test-password",
        )
        self.client.force_login(user)

        response = self.client.get(reverse("home"))

        self.assertContains(
            response,
            f'href="{reverse("diagnostic-dashboard")}"',
        )
        self.assertContains(response, "Dashboard")


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    }
)
class DiagnosticApplicationTests(TestCase):
    def setUp(self):
        self.campaign = DiagnosticCampaign.objects.get(slug="pharmacy-checkup")
        self.url = reverse(
            "diagnostic-application", kwargs={"campaign_slug": self.campaign.slug}
        )

    def test_dedicated_application_form_has_its_own_url(self):
        form_url = reverse(
            "diagnostic-application-form",
            kwargs={"campaign_slug": self.campaign.slug},
        )

        self.assertEqual(
            form_url,
            "/business-diagnostic/pharmacy-checkup/candidature/",
        )
        response = self.client.get(form_url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response,
            "business_diagnostic/application_form.html",
        )

    def application_data(self, phone="243999123456"):
        return {
            "pharmacy_name": "Pharmacie du Centre",
            "manager_name": "Aline Kasongo",
            "manager_role": "Gérante",
            "whatsapp": phone,
            "email": "",
            "city": "kinshasa",
            "neighborhood": "Gombe",
            "address": "Avenue de la Paix 12",
            "pharmacy_type": "independent",
            "years_active": "6",
            "stock_management": "notebook",
            "sales_record": "manual",
            "cash_tracking": "notebook",
            "expiry_tracking": "none",
            "margin_knowledge": "yes",
            "daily_sales": "yes",
            "sales_history": "yes",
            "employee_count": "3-5",
            "top_problems": ["stock_control", "stockouts", "cash_control"],
            "main_concern": "Manque de visibilité sur les stocks",
            "desired_change": "Mieux suivre les ventes et les stocks",
            "has_computer": "yes",
            "has_internet": "yes",
            "interested_software": "yes",
            "preferred_payment": "monthly",
            "consultant_available": "yes",
            "demo_acceptance": "yes",
            "budget": "",
            "data_consent": "on",
            "company_website": "",
        }

    def test_valid_submission_is_stored_scored_and_confirmed(self):
        analytics_visit_id = uuid.uuid4()
        track_response = self.client.post(
            reverse(
                "diagnostic-form-track",
                kwargs={"campaign_slug": self.campaign.slug},
            ),
            data=json.dumps(
                {
                    "visit_id": str(analytics_visit_id),
                    "event": "start",
                    "step": 1,
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(track_response.status_code, 200)

        response = self.client.post(
            self.url,
            {
                **self.application_data(),
                "analytics_visit_id": str(analytics_visit_id),
            },
        )

        self.assertEqual(response.status_code, 302)
        submission = DiagnosticSubmission.objects.get()
        visit = DiagnosticFormVisit.objects.get(pk=analytics_visit_id)
        self.assertEqual(submission.status, "new")
        self.assertEqual(submission.source, self.campaign.source)
        self.assertEqual(submission.score, 100)
        self.assertEqual(submission.answers["video_consent"], False)
        self.assertTrue(visit.completed)
        self.assertEqual(visit.highest_step, 4)
        self.assertTrue(
            DiagnosticStatusHistory.objects.filter(
                submission=submission, previous_status="", new_status="new"
            ).exists()
        )
        confirmation = self.client.get(
            reverse(
                "diagnostic-confirmation",
                kwargs={"submission_id": submission.public_id},
            )
        )
        self.assertContains(confirmation, "Candidature reçue !")
        self.assertContains(confirmation, "Notre équipe va étudier les informations transmises.")
        self.assertContains(confirmation, "Notre analyse")
        self.assertContains(
            confirmation, reverse("home") + "#realisations"
        )
        self.assertNotContains(confirmation, submission.contact_phone)

    def test_duplicate_phone_is_rejected_without_overwriting_first_application(self):
        self.client.post(self.url, self.application_data())
        response = self.client.post(
            self.url, self.application_data(phone="+243 999 123 456")
        )

        self.assertEqual(DiagnosticSubmission.objects.count(), 1)
        self.assertContains(response, "Une candidature a déjà été enregistrée")

    def test_honeypot_submission_is_not_saved(self):
        data = self.application_data()
        data["company_website"] = "spam.example"

        response = self.client.post(self.url, data)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(DiagnosticSubmission.objects.count(), 0)

    def test_exactly_three_problems_are_required(self):
        data = self.application_data()
        data["top_problems"] = ["stock_control", "stockouts"]

        response = self.client.post(self.url, data)

        self.assertEqual(DiagnosticSubmission.objects.count(), 0)
        self.assertContains(response, "Sélectionnez exactement 3 réponses")


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    }
)
class DiagnosticBackofficeTests(TestCase):
    def setUp(self):
        self.campaign = DiagnosticCampaign.objects.get(slug="pharmacy-checkup")
        self.submission = DiagnosticSubmission.objects.create(
            campaign=self.campaign,
            organization_name="Pharmacie Test",
            contact_name='=HYPERLINK("https://example.invalid")',
            contact_phone="243999123456",
            answers={"city": "kinshasa", "stock_management": "excel"},
            source=self.campaign.source,
            score=70,
            score_details={},
        )

    def create_authorized_user(self, *permissions):
        user = get_user_model().objects.create_user(
            username="nur-staff", password="test-password"
        )
        user.user_permissions.add(
            *Permission.objects.filter(
                content_type__app_label="business_diagnostic",
                codename__in=permissions,
            )
        )
        DiagnosticUser.objects.create(
            user=user,
            role=DiagnosticUser.ROLE_ADMIN,
        )
        self.client.force_login(user)
        return user

    def test_private_backoffice_requires_permission(self):
        response = self.client.get(reverse("diagnostic-dashboard"))
        analytics_response = self.client.get(
            reverse("diagnostic-form-analytics")
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("/connexion/", response["Location"])
        self.assertEqual(analytics_response.status_code, 302)

    def test_form_tracker_stores_only_allowlisted_anonymous_events(self):
        visit_id = uuid.uuid4()
        url = reverse(
            "diagnostic-form-track",
            kwargs={"campaign_slug": self.campaign.slug},
        )
        events = [
            {"event": "start", "step": 1},
            {"event": "field_focus", "step": 1, "field": "pharmacy_name"},
            {"event": "field_click", "step": 1, "field": "pharmacy_name"},
            {"event": "continue", "step": 1},
            {"event": "step_view", "step": 2},
            {"event": "exit", "step": 2},
        ]

        for event in events:
            response = self.client.post(
                url,
                data=json.dumps({"visit_id": str(visit_id), **event}),
                content_type="application/json",
            )
            self.assertEqual(response.status_code, 200)

        visit = DiagnosticFormVisit.objects.get(pk=visit_id)
        self.assertEqual(visit.current_step, 2)
        self.assertEqual(visit.highest_step, 2)
        self.assertEqual(visit.continue_clicks, 1)
        self.assertEqual(visit.field_focuses, {"pharmacy_name": 1})
        self.assertEqual(visit.field_clicks, {"pharmacy_name": 1})

        response = self.client.post(
            url,
            data=json.dumps(
                {
                    "visit_id": str(uuid.uuid4()),
                    "event": "field_focus",
                    "step": 1,
                    "field": "pharmacy_name",
                    "value": "Réponse personnelle",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(DiagnosticFormVisit.objects.count(), 1)

    def test_user_without_diagnostic_admin_role_is_denied(self):
        user = get_user_model().objects.create_user(
            username="unrelated-user", password="test-password"
        )
        user.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="business_diagnostic",
                codename="view_diagnosticsubmission",
            )
        )
        self.client.force_login(user)

        response = self.client.get(reverse("diagnostic-dashboard"))

        self.assertEqual(response.status_code, 403)

    def test_login_page_authenticates_diagnostic_admin_and_has_no_signup_link(self):
        user = get_user_model().objects.create_user(
            username="diagnostic-admin",
            email="diagnostic-admin@nursarl.com",
            password="test-password",
        )
        user.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="business_diagnostic",
                codename="view_diagnosticsubmission",
            )
        )
        DiagnosticUser.objects.create(user=user, role=DiagnosticUser.ROLE_ADMIN)

        page = self.client.get(reverse("diagnostic-login"))
        response = self.client.post(
            reverse("diagnostic-login"),
            {"username": "diagnostic-admin", "password": "test-password"},
        )

        self.assertContains(page, "Connexion")
        self.assertNotContains(page, "Créer un compte")
        self.assertRedirects(response, reverse("diagnostic-dashboard"))

    def test_login_accepts_admin_email_and_redirects_to_dashboard(self):
        user = get_user_model().objects.create_user(
            username="email-admin",
            email="email-admin@nursarl.com",
            password="test-password",
        )
        user.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="business_diagnostic",
                codename="view_diagnosticsubmission",
            )
        )
        DiagnosticUser.objects.create(user=user, role=DiagnosticUser.ROLE_ADMIN)

        response = self.client.post(
            reverse("diagnostic-login"),
            {"username": "email-admin@nursarl.com", "password": "test-password"},
        )

        self.assertRedirects(response, reverse("diagnostic-dashboard"))
        self.assertEqual(
            self.client.get(reverse("diagnostic-dashboard")).status_code,
            200,
        )

    def test_terminal_command_creates_admin_profile_and_permissions(self):
        output = StringIO()
        with patch(
            "business_diagnostic.management.commands.create_diagnostic_admin.getpass.getpass",
            side_effect=["StrongTestPassword#2026", "StrongTestPassword#2026"],
        ):
            call_command(
                "create_diagnostic_admin",
                "terminal-admin",
                email="admin@nursarl.com",
                stdout=output,
            )

        user = get_user_model().objects.get(username="terminal-admin")
        self.assertTrue(user.check_password("StrongTestPassword#2026"))
        self.assertFalse(user.is_staff)
        self.assertEqual(user.diagnostic_profile.role, DiagnosticUser.ROLE_ADMIN)
        self.assertTrue(user.has_perm("business_diagnostic.view_diagnosticsubmission"))
        self.assertTrue(user.has_perm("business_diagnostic.change_diagnosticsubmission"))

    def test_status_change_is_attributed_and_history_is_preserved(self):
        user = self.create_authorized_user(
            "view_diagnosticsubmission", "change_diagnosticsubmission"
        )
        response = self.client.post(
            reverse(
                "diagnostic-submission-detail",
                kwargs={"submission_id": self.submission.public_id},
            ),
            {"action": "status", "status": "selected"},
        )

        self.submission.refresh_from_db()
        history = DiagnosticStatusHistory.objects.get(
            submission=self.submission, new_status="selected"
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.submission.status, "selected")
        self.assertIsNotNone(self.submission.selected_at)
        self.assertEqual(history.changed_by, user)

    def test_campaign_selection_limit_prevents_a_sixth_selection(self):
        user = self.create_authorized_user(
            "view_diagnosticsubmission", "change_diagnosticsubmission"
        )
        for index in range(5):
            DiagnosticSubmission.objects.create(
                campaign=self.campaign,
                organization_name=f"Pharmacie déjà retenue {index}",
                contact_name="Responsable",
                contact_phone=f"2439991234{index:02}",
                answers={},
                source=self.campaign.source,
                score=80,
                score_details={},
                status="selected",
                selected_at=timezone.now(),
            )

        response = self.client.post(
            reverse(
                "diagnostic-submission-detail",
                kwargs={"submission_id": self.submission.public_id},
            ),
            {"action": "status", "status": "selected"},
        )

        self.submission.refresh_from_db()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.submission.status, "new")
        self.assertIsNone(self.submission.selected_at)
        self.assertFalse(
            DiagnosticStatusHistory.objects.filter(
                submission=self.submission, new_status="selected"
            ).exists()
        )

    def test_dashboard_and_filtered_list_render_for_authorized_user(self):
        self.create_authorized_user("view_diagnosticsubmission")

        dashboard = self.client.get(reverse("diagnostic-dashboard"))
        listing = self.client.get(
            reverse("diagnostic-submission-list"), {"city": "kinshasa"}
        )
        detail = self.client.get(
            reverse(
                "diagnostic-submission-detail",
                kwargs={"submission_id": self.submission.public_id},
            )
        )

        self.assertContains(dashboard, "NUR Business Diagnostic")
        self.assertContains(dashboard, "0 / 5")
        self.assertContains(listing, "Pharmacie Test")
        self.assertContains(detail, "Priorité élevée")
        self.assertContains(detail, "Kinshasa")
        self.assertContains(dashboard, "Pharmacie Test")
        self.assertContains(dashboard, "File de suivi")

    def test_form_analytics_dashboard_shows_aggregates_not_visit_ids(self):
        self.create_authorized_user("view_diagnosticsubmission")
        now = timezone.now()
        anonymous_visit_id = uuid.uuid4()
        DiagnosticFormVisit.objects.create(
            visit_id=anonymous_visit_id,
            campaign=self.campaign,
            started_at=now - timedelta(hours=1),
            last_seen_at=now - timedelta(minutes=31),
            current_step=2,
            highest_step=2,
            continue_clicks=1,
            field_clicks={"pharmacy_name": 2},
            field_focuses={"pharmacy_name": 1},
            validation_errors={"pharmacy_name": 1},
        )
        DiagnosticFormVisit.objects.create(
            visit_id=uuid.uuid4(),
            campaign=self.campaign,
            started_at=now - timedelta(minutes=5),
            last_seen_at=now,
            current_step=4,
            highest_step=4,
            completed=True,
        )

        response = self.client.get(reverse("diagnostic-form-analytics"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total_visits"], 2)
        self.assertEqual(response.context["completed_visits"], 1)
        self.assertEqual(response.context["completion_rate"], 50)
        self.assertEqual(response.context["abandoned_visits"], 1)
        self.assertEqual(response.context["funnels"][0]["steps"][1]["stopped"], 1)
        self.assertContains(response, "Erreurs de validation")
        self.assertNotContains(response, str(anonymous_visit_id))

    def test_detail_renders_when_audit_users_are_missing(self):
        self.create_authorized_user("view_diagnosticsubmission")
        DiagnosticInteraction.objects.create(
            submission=self.submission,
            interaction_type="note",
            body="Note sans auteur associé",
        )
        DiagnosticStatusHistory.objects.create(
            submission=self.submission,
            previous_status="",
            new_status="new",
        )

        response = self.client.get(
            reverse(
                "diagnostic-submission-detail",
                kwargs={"submission_id": self.submission.public_id},
            )
        )

        self.assertContains(response, "Note sans auteur associé")
        self.assertContains(response, "Compte désactivé")
        self.assertContains(response, "Soumission initiale")

    def test_dashboard_shows_future_appointments_for_authorized_admin(self):
        self.create_authorized_user("view_diagnosticsubmission")
        DiagnosticInteraction.objects.create(
            submission=self.submission,
            interaction_type="appointment",
            body="Visite de suivi",
            scheduled_at=timezone.now() + timedelta(days=1),
        )

        response = self.client.get(reverse("diagnostic-dashboard"))

        self.assertContains(response, "Prochains rendez-vous")
        self.assertContains(response, "Pharmacie Test")
        self.assertContains(response, reverse(
            "diagnostic-submission-detail",
            kwargs={"submission_id": self.submission.public_id},
        ))

    def test_appointment_interaction_updates_pipeline_and_audits_user(self):
        user = self.create_authorized_user(
            "view_diagnosticsubmission", "change_diagnosticsubmission"
        )
        response = self.client.post(
            reverse(
                "diagnostic-submission-detail",
                kwargs={"submission_id": self.submission.public_id},
            ),
            {
                "action": "interaction",
                "interaction_type": "appointment",
                "scheduled_at": "2027-01-15T10:30",
                "body": "Visite de diagnostic confirmée.",
            },
        )

        self.submission.refresh_from_db()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.submission.status, "appointment")
        self.assertEqual(
            self.submission.interactions.get().created_by,
            user,
        )
        self.assertEqual(
            self.submission.status_history.get(new_status="appointment").changed_by,
            user,
        )

    def test_evaluation_change_is_recorded_as_an_internal_interaction(self):
        user = self.create_authorized_user(
            "view_diagnosticsubmission", "change_diagnosticsubmission"
        )
        response = self.client.post(
            reverse(
                "diagnostic-submission-detail",
                kwargs={"submission_id": self.submission.public_id},
            ),
            {
                "action": "evaluation",
                "evaluated_score": "76",
                "evaluation_comment": "Informations commerciales vérifiées.",
            },
        )

        self.submission.refresh_from_db()
        audit_entry = self.submission.interactions.get()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.submission.effective_score, 76)
        self.assertEqual(audit_entry.created_by, user)
        self.assertIn("70/100 (score calculé) → 76/100", audit_entry.body)

    def test_export_is_permission_protected_and_includes_filtered_submission(self):
        self.create_authorized_user("view_diagnosticsubmission")
        response = self.client.get(
            reverse("diagnostic-export"), {"city": "kinshasa"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            response["Content-Type"],
        )
        with zipfile.ZipFile(io.BytesIO(response.content)) as workbook:
            for path in workbook.namelist():
                if path.endswith(".xml") or path.endswith(".rels"):
                    ElementTree.fromstring(workbook.read(path))
            worksheet = workbook.read("xl/worksheets/sheet1.xml").decode("utf-8")
        self.assertIn("Pharmacie Test", worksheet)
        self.assertIn("inlineStr", worksheet)
        self.assertNotIn("<f>", worksheet)
