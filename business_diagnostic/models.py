import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class DiagnosticUser(models.Model):
    ROLE_ADMIN = "admin"
    ROLE_CHOICES = [(ROLE_ADMIN, "Administrateur")]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="diagnostic_profile",
    )
    role = models.CharField(
        max_length=20, choices=ROLE_CHOICES, default=ROLE_ADMIN
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Utilisateur Business Diagnostic"
        verbose_name_plural = "Utilisateurs Business Diagnostic"

    def __str__(self):
        return f"{self.user.get_username()} — {self.get_role_display()}"


class DiagnosticCampaign(models.Model):
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=180)
    sector = models.CharField(max_length=80)
    source = models.CharField(max_length=120)
    public_content = models.JSONField(default=dict)
    questionnaire = models.JSONField(default=dict)
    scoring_rules = models.JSONField(default=dict)
    selection_limit = models.PositiveSmallIntegerField(null=True, blank=True)
    is_active = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Campagne de diagnostic"
        verbose_name_plural = "Campagnes de diagnostic"

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()
        errors = {}
        section_fields = set()
        if not isinstance(self.public_content, dict):
            errors["public_content"] = (
                "Le contenu de présentation doit être un objet JSON."
            )
        elif any(
            not self.public_content.get(key)
            for key in (
                "eyebrow",
                "headline",
                "lead",
                "places",
                "concept_heading",
                "concept",
                "selection_notice",
                "objectives",
                "dimensions",
                "process_heading",
                "process",
                "privacy_notice",
            )
        ):
            errors["public_content"] = (
                "Complétez le titre, la présentation, les dimensions, le processus "
                "et les informations de confidentialité de la campagne."
            )
        if not isinstance(self.questionnaire, dict):
            errors["questionnaire"] = "Le questionnaire doit être un objet JSON."
        else:
            sections = self.questionnaire.get("sections", [])
            if not isinstance(sections, list):
                errors["questionnaire"] = "Les sections du questionnaire doivent être une liste."
            else:
                for section in sections:
                    if not isinstance(section, dict) or not isinstance(
                        section.get("fields"), list
                    ):
                        errors["questionnaire"] = (
                            "Chaque section doit contenir une liste de champs."
                        )
                        continue
                    for field in section["fields"]:
                        if isinstance(field, dict) and isinstance(
                            field.get("id"), str
                        ):
                            section_fields.add(field["id"])
            identity_fields = self.questionnaire.get("identity_fields", {})
            if not isinstance(identity_fields, dict) or any(
                identity_fields.get(key) not in section_fields
                for key in ("organization", "contact_name", "phone")
            ):
                errors["questionnaire"] = (
                    "Le questionnaire doit définir les champs d'identité organisation, "
                    "responsable et téléphone."
                )

        if not isinstance(self.scoring_rules, dict):
            errors["scoring_rules"] = "La grille de qualification doit être un objet JSON."
            dimensions = {}
        else:
            dimensions = self.scoring_rules.get("dimensions", {})
            if not isinstance(dimensions, dict):
                dimensions = {}
        required_dimensions = {
            "operational_difficulty",
            "digitalization_potential",
            "information_availability",
            "manager_motivation",
            "intervention_feasibility",
        }
        if not required_dimensions.issubset(dimensions):
            errors["scoring_rules"] = (
                "La grille doit définir les cinq dimensions du score de qualification."
            )
        elif any(
            not isinstance(dimensions[name], dict)
            for name in required_dimensions
        ):
            errors["scoring_rules"] = "Chaque dimension doit être un objet JSON."
        elif any(
            not isinstance(dimensions[name].get("weight"), int)
            or isinstance(dimensions[name].get("weight"), bool)
            for name in required_dimensions
        ):
            errors["scoring_rules"] = "Chaque dimension doit avoir un poids entier."
        elif sum(dimensions[name]["weight"] for name in required_dimensions) != 100:
            errors["scoring_rules"] = (
                "Les pondérations des cinq dimensions doivent totaliser 100 points."
            )
        if errors:
            raise ValidationError(errors)


class DiagnosticSubmission(models.Model):
    STATUS_CHOICES = [
        ("new", "Nouveau"),
        ("analyzing", "En cours d'analyse"),
        ("to_contact", "À contacter"),
        ("contacted", "Contacté"),
        ("qualified", "Qualifié"),
        ("selected", "Sélectionné"),
        ("appointment", "Rendez-vous programmé"),
        ("diagnosed", "Diagnostic réalisé"),
        ("report_sent", "Rapport transmis"),
        ("proposal", "Proposition commerciale envoyée"),
        ("negotiation", "En négociation"),
        ("converted", "Converti"),
        ("rejected", "Non retenu"),
        ("archived", "Archivé"),
    ]

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    campaign = models.ForeignKey(
        DiagnosticCampaign, on_delete=models.PROTECT, related_name="submissions"
    )
    organization_name = models.CharField(max_length=160)
    contact_name = models.CharField(max_length=120)
    contact_phone = models.CharField(max_length=20)
    contact_email = models.EmailField(blank=True)
    answers = models.JSONField(default=dict)
    submitted_at = models.DateTimeField(default=timezone.now, db_index=True)
    source = models.CharField(max_length=120)
    score = models.PositiveSmallIntegerField()
    score_details = models.JSONField(default=dict)
    selected_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default="new", db_index=True
    )
    evaluated_score = models.PositiveSmallIntegerField(null=True, blank=True)
    evaluation_comment = models.TextField(blank=True)
    is_archived = models.BooleanField(default=False, db_index=True)

    class Meta:
        ordering = ["-submitted_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["campaign", "contact_phone"],
                name="unique_bd_diagnostic_campaign_phone",
            ),
            models.CheckConstraint(
                condition=models.Q(score__lte=100),
                name="diagnostic_score_at_most_100",
            ),
            models.CheckConstraint(
                condition=models.Q(evaluated_score__isnull=True)
                | models.Q(evaluated_score__lte=100),
                name="diagnostic_evaluated_score_at_most_100",
            ),
        ]
        verbose_name = "Candidature de diagnostic"
        verbose_name_plural = "Candidatures de diagnostic"

    def __str__(self):
        return f"{self.organization_name} ({self.public_id})"

    @property
    def effective_score(self):
        return self.evaluated_score if self.evaluated_score is not None else self.score


class DiagnosticFormVisit(models.Model):
    visit_id = models.UUIDField(primary_key=True, editable=False)
    campaign = models.ForeignKey(
        DiagnosticCampaign, on_delete=models.CASCADE, related_name="form_visits"
    )
    started_at = models.DateTimeField(default=timezone.now, db_index=True)
    last_seen_at = models.DateTimeField(default=timezone.now, db_index=True)
    current_step = models.PositiveSmallIntegerField(default=1)
    highest_step = models.PositiveSmallIntegerField(default=1)
    continue_clicks = models.PositiveIntegerField(default=0)
    previous_clicks = models.PositiveIntegerField(default=0)
    submit_attempts = models.PositiveIntegerField(default=0)
    field_clicks = models.JSONField(default=dict)
    field_focuses = models.JSONField(default=dict)
    validation_errors = models.JSONField(default=dict)
    completed = models.BooleanField(default=False, db_index=True)

    class Meta:
        ordering = ["-started_at"]
        verbose_name = "Visite anonyme du formulaire"
        verbose_name_plural = "Visites anonymes du formulaire"


class DiagnosticStatusHistory(models.Model):
    submission = models.ForeignKey(
        DiagnosticSubmission, on_delete=models.CASCADE, related_name="status_history"
    )
    previous_status = models.CharField(max_length=20, choices=DiagnosticSubmission.STATUS_CHOICES, blank=True)
    new_status = models.CharField(max_length=20, choices=DiagnosticSubmission.STATUS_CHOICES)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-changed_at"]
        verbose_name = "Changement de statut"
        verbose_name_plural = "Historique des statuts"


class DiagnosticInteraction(models.Model):
    TYPE_CHOICES = [
        ("note", "Note interne"),
        ("call", "Appel"),
        ("whatsapp", "Contact WhatsApp"),
        ("appointment", "Rendez-vous"),
        ("visit_report", "Compte rendu de visite"),
        ("proposal", "Proposition commerciale"),
        ("other", "Autre interaction"),
    ]

    submission = models.ForeignKey(
        DiagnosticSubmission, on_delete=models.CASCADE, related_name="interactions"
    )
    interaction_type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    body = models.TextField()
    scheduled_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Interaction commerciale"
        verbose_name_plural = "Interactions commerciales"

    def __str__(self):
        return f"{self.get_interaction_type_display()} — {self.submission}"
