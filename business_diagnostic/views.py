import hashlib
import html
import io
import json
import logging
import zipfile
from datetime import datetime
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.cache import cache
from django.core.paginator import Paginator
from django.utils.dateparse import parse_date
from django.db import IntegrityError, OperationalError, transaction
from django.db.models import CharField, Count, F, Q
from django.db.models.functions import Cast, Coalesce, TruncDate
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from .forms import DiagnosticApplicationForm
from .scoring import calculate_score
from .models import (
    DiagnosticCampaign,
    DiagnosticInteraction,
    DiagnosticStatusHistory,
    DiagnosticSubmission,
    DiagnosticUser,
)

logger = logging.getLogger(__name__)

def private_view(view):
    @login_required(login_url="diagnostic-login")
    @wraps(view)
    def protected_view(request, *args, **kwargs):
        user = request.user
        if not user.is_superuser and (
            not user.has_perm("business_diagnostic.view_diagnosticsubmission")
            or not DiagnosticUser.objects.filter(
                user=user, role=DiagnosticUser.ROLE_ADMIN
            ).exists()
        ):
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return protected_view


def _active_campaign(campaign_slug):
    return get_object_or_404(
        DiagnosticCampaign, slug=campaign_slug, is_active=True
    )


@require_http_methods(["GET", "POST"])
def diagnostic_application(request, campaign_slug):
    campaign = _active_campaign(campaign_slug)
    response_status = 200
    form = DiagnosticApplicationForm(
        request.POST or None, questionnaire=campaign.questionnaire
    )
    if request.method == "POST" and form.is_valid():
        if form.cleaned_data.get("company_website"):
            form.add_error(None, "La soumission n'a pas pu être validée. Veuillez réessayer.")
        else:
            remote_address = request.META.get("REMOTE_ADDR", "unknown")
            address_digest = hashlib.sha256(
                remote_address.encode("utf-8")
            ).hexdigest()
            throttle_key = f"diagnostic-submit:{campaign.pk}:{address_digest}"
            if not cache.add(throttle_key, 1, timeout=3600):
                attempts = cache.incr(throttle_key)
            else:
                attempts = 1
            if attempts > 10:
                form.add_error(
                    None,
                    "Trop de tentatives de candidature depuis cette connexion. "
                    "Veuillez réessayer dans une heure.",
                )
                response_status = 429
            else:
                answers = {
                    key: value
                    for key, value in form.cleaned_data.items()
                    if key != "company_website"
                }
                identity = campaign.questionnaire["identity_fields"]
                score, _, score_details = calculate_score(
                    answers, campaign.scoring_rules
                )
                try:
                    with transaction.atomic():
                        submission = DiagnosticSubmission.objects.create(
                            campaign=campaign,
                            organization_name=answers[identity["organization"]],
                            contact_name=answers[identity["contact_name"]],
                            contact_phone=answers[identity["phone"]],
                            contact_email=answers.get(identity.get("email", ""), ""),
                            answers=answers,
                            source=campaign.source,
                            score=score,
                            score_details=score_details,
                        )
                        DiagnosticStatusHistory.objects.create(
                            submission=submission,
                            previous_status="",
                            new_status=submission.status,
                        )
                except IntegrityError:
                    duplicate_exists = DiagnosticSubmission.objects.filter(
                        campaign=campaign,
                        contact_phone=answers[identity["phone"]],
                    ).exists()
                    if duplicate_exists:
                        form.add_error(
                            identity["phone"],
                            "Une candidature a déjà été enregistrée avec ce numéro pour cette campagne. "
                            "Contactez NUR si vous devez corriger vos informations.",
                        )
                    else:
                        logger.exception(
                            "Diagnostic candidature rejected by an unexpected database constraint."
                        )
                        form.add_error(
                            None,
                            "La candidature n'a pas pu être enregistrée. Vos réponses restent affichées ; "
                            "vous pouvez réessayer.",
                        )
                        response_status = 503
                except OperationalError:
                    logger.exception("Database unavailable while saving a diagnostic application.")
                    form.add_error(
                        None,
                        "L'enregistrement est temporairement indisponible. Aucune candidature n'a été confirmée ; "
                        "vos réponses restent affichées pour que vous puissiez réessayer.",
                    )
                    response_status = 503
                else:
                    return redirect(
                        "diagnostic-confirmation",
                        submission_id=submission.public_id,
                    )
    sections = [
        {
            **section,
            "bound_fields": [form[field["id"]] for field in section["fields"]],
        }
        for section in campaign.questionnaire["sections"]
    ]
    return render(
        request,
        "business_diagnostic/application.html",
        {
            "campaign": campaign,
            "form": form,
            "sections": sections,
        },
        status=response_status,
    )


def diagnostic_confirmation(request, submission_id):
    submission = get_object_or_404(
        DiagnosticSubmission,
        public_id=submission_id,
    )
    return render(
        request,
        "business_diagnostic/confirmation.html",
        {"campaign": submission.campaign, "submission": submission},
    )


def _filtered_submissions(request):
    submissions = DiagnosticSubmission.objects.select_related(
        "campaign"
    ).annotate(
        current_score=Coalesce("evaluated_score", "score"),
        public_id_search=Cast("public_id", output_field=CharField()),
    )
    query = request.GET.get("q", "").strip()
    if query:
        submissions = submissions.filter(
            Q(organization_name__icontains=query)
            | Q(contact_name__icontains=query)
            | Q(contact_phone__icontains=query)
            | Q(public_id_search__icontains=query)
        )
    for parameter, field in (
        ("city", "answers__city"),
        ("status", "status"),
        ("management", "answers__stock_management"),
        ("campaign", "campaign__slug"),
    ):
        value = request.GET.get(parameter, "").strip()
        if value:
            submissions = submissions.filter(**{field: value})

    priority = request.GET.get("priority")
    if priority == "very_high":
        submissions = submissions.filter(current_score__gte=80)
    elif priority == "high":
        submissions = submissions.filter(current_score__gte=65, current_score__lte=79)
    elif priority == "medium":
        submissions = submissions.filter(current_score__gte=50, current_score__lte=64)
    elif priority == "low":
        submissions = submissions.filter(current_score__lt=50)

    date_from = request.GET.get("date_from", "")
    date_to = request.GET.get("date_to", "")
    if date_from:
        if parse_date(date_from) is None:
            raise ValueError("La date de début n'est pas valide.")
        submissions = submissions.filter(submitted_at__date__gte=date_from)
    if date_to:
        if parse_date(date_to) is None:
            raise ValueError("La date de fin n'est pas valide.")
        submissions = submissions.filter(submitted_at__date__lte=date_to)

    sort_fields = {
        "submitted_at": "submitted_at",
        "organization_name": "organization_name",
        "score": "current_score",
        "status": "status",
        "public_id": "public_id",
    }
    sort = request.GET.get("sort", "submitted_at")
    ordering = sort_fields.get(sort, "submitted_at")
    if request.GET.get("direction") == "asc":
        ordering = ordering.lstrip("-")
    else:
        ordering = f"-{ordering.lstrip('-')}"
    return submissions.order_by(ordering, "-pk")


def _group_counts(queryset, field):
    return list(
        queryset.values(label=F(field)).annotate(total=Count("pk")).order_by("-total")
    )


def _priority_label(score, bands):
    for band in bands:
        if band["min"] <= score <= band["max"]:
            return band["label"]
    raise ValueError(f"Aucune catégorie de priorité ne couvre le score {score}.")


def _column_name(index):
    name = ""
    while index:
        index, remainder = divmod(index - 1, 26)
        name = chr(65 + remainder) + name
    return name


def _build_xlsx(rows):
    sheet_rows = []
    for row_number, values in enumerate(rows, start=1):
        cells = []
        for column_number, value in enumerate(values, start=1):
            reference = f"{_column_name(column_number)}{row_number}"
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                cells.append(f'<c r="{reference}"><v>{value}</v></c>')
            else:
                text = "".join(
                    character
                    for character in str(value)
                    if character in "\t\n\r"
                    or 0x20 <= ord(character) <= 0xD7FF
                    or 0xE000 <= ord(character) <= 0xFFFD
                    or 0x10000 <= ord(character) <= 0x10FFFF
                )
                escaped_value = html.escape(text, quote=True)
                cells.append(
                    f'<c r="{reference}" t="inlineStr"><is><t xml:space="preserve">'
                    f"{escaped_value}</t></is></c>"
                )
        sheet_rows.append(f'<row r="{row_number}">{"".join(cells)}</row>')

    files = {
        "[Content_Types].xml": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            "</Types>"
        ),
        "_rels/.rels": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            "</Relationships>"
        ),
        "xl/workbook.xml": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            '<sheets><sheet name="Candidatures" sheetId="1" r:id="rId1"/></sheets>'
            "</workbook>"
        ),
        "xl/_rels/workbook.xml.rels": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
            "</Relationships>"
        ),
        "xl/worksheets/sheet1.xml": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'<sheetData>{"".join(sheet_rows)}</sheetData></worksheet>'
        ),
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as workbook:
        for path, content in files.items():
            workbook.writestr(path, content)
    return buffer.getvalue()


@private_view
def diagnostic_dashboard(request):
    submissions = DiagnosticSubmission.objects.all()
    campaigns = list(
        DiagnosticCampaign.objects.annotate(
            selected_count=Count(
                "submissions",
                filter=Q(submissions__selected_at__isnull=False),
            )
        ).order_by("name")
    )
    campaign_bands = {
        campaign.pk: campaign.scoring_rules["bands"] for campaign in campaigns
    }
    city_labels = {}
    management_labels = {}
    for campaign in campaigns:
        for section in campaign.questionnaire.get("sections", []):
            for definition in section["fields"]:
                if definition["id"] == "city":
                    city_labels.update(dict(definition.get("choices", [])))
                elif definition["id"] == "stock_management":
                    management_labels.update(dict(definition.get("choices", [])))

    priority_totals = {}
    score_counts = (
        submissions.annotate(current_score=Coalesce("evaluated_score", "score"))
        .values("campaign_id", "current_score")
        .annotate(total=Count("pk"))
    )
    for row in score_counts:
        label = _priority_label(
            row["current_score"], campaign_bands[row["campaign_id"]]
        )
        priority_totals[label] = priority_totals.get(label, 0) + row["total"]
    cities = [
        {
            "label": city_labels.get(row["label"], row["label"]),
            "total": row["total"],
        }
        for row in _group_counts(submissions, "answers__city")
    ]
    management = [
        {
            "label": management_labels.get(row["label"], row["label"]),
            "total": row["total"],
        }
        for row in _group_counts(submissions, "answers__stock_management")
    ]
    status_labels = dict(DiagnosticSubmission.STATUS_CHOICES)
    status_counts = {
        row["label"]: row["total"]
        for row in _group_counts(submissions, "status")
    }
    statuses = [
        {
            "value": value,
            "label": label,
            "total": status_counts.get(value, 0),
        }
        for value, label in DiagnosticSubmission.STATUS_CHOICES
    ]
    recent_submissions = list(
        submissions.select_related("campaign").order_by("-submitted_at")[:10]
    )
    follow_up_submissions = list(
        submissions.filter(
            status__in=(
                "new",
                "analyzing",
                "to_contact",
                "contacted",
                "qualified",
                "selected",
            )
        )
        .select_related("campaign")
        .order_by("submitted_at")[:8]
    )
    for submission in recent_submissions + follow_up_submissions:
        submission.current_score = submission.effective_score
        submission.priority_label = _priority_label(
            submission.current_score, submission.campaign.scoring_rules["bands"]
        )

    next_appointments = list(
        DiagnosticInteraction.objects.filter(
            interaction_type="appointment",
            scheduled_at__gte=timezone.now(),
            submission__is_archived=False,
        )
        .select_related("submission", "submission__campaign")
        .order_by("scheduled_at")[:6]
    )
    activity = []
    for history in DiagnosticStatusHistory.objects.select_related(
        "submission", "changed_by"
    ).order_by("-changed_at")[:8]:
        activity.append(
            {
                "timestamp": history.changed_at,
                "submission": history.submission,
                "actor": history.changed_by,
                "label": "Candidature reçue"
                if not history.previous_status
                else f"{history.get_previous_status_display()} → {history.get_new_status_display()}",
                "details": "",
            }
        )
    for interaction in DiagnosticInteraction.objects.select_related(
        "submission", "created_by"
    ).order_by("-created_at")[:8]:
        activity.append(
            {
                "timestamp": interaction.created_at,
                "submission": interaction.submission,
                "actor": interaction.created_by,
                "label": interaction.get_interaction_type_display(),
                "details": interaction.body,
            }
        )
    activity.sort(key=lambda event: event["timestamp"], reverse=True)
    return render(
        request,
        "business_diagnostic/dashboard.html",
        {
            "total": submissions.count(),
            "new_count": submissions.filter(status="new").count(),
            "qualified_count": submissions.filter(status="qualified").count(),
            "to_contact_count": submissions.filter(status="to_contact").count(),
            "appointments_count": submissions.filter(status="appointment").count(),
            "diagnosed_count": submissions.filter(status="diagnosed").count(),
            "proposals_count": submissions.filter(status="proposal").count(),
            "converted_count": submissions.filter(status="converted").count(),
            "cities": cities,
            "management": management,
            "priorities": [
                {"priority": label, "total": total}
                for label, total in sorted(priority_totals.items())
            ],
            "statuses": statuses,
            "recent_submissions": recent_submissions,
            "follow_up_submissions": follow_up_submissions,
            "next_appointments": next_appointments,
            "activity": activity[:10],
            "timeline": list(
                submissions.annotate(day=TruncDate("submitted_at"))
                .values("day")
                .annotate(total=Count("pk"))
                .order_by("day")
            ),
            "campaigns": campaigns,
        },
    )


@private_view
def diagnostic_submission_list(request):
    try:
        queryset = _filtered_submissions(request)
    except ValueError as error:
        messages.error(request, str(error))
        queryset = DiagnosticSubmission.objects.none()
    page = Paginator(queryset, 25).get_page(request.GET.get("page"))
    for submission in page.object_list:
        submission.priority_label = _priority_label(
            submission.current_score, submission.campaign.scoring_rules["bands"]
        )
    return render(
        request,
        "business_diagnostic/submission_list.html",
        {
            "page": page,
            "statuses": DiagnosticSubmission.STATUS_CHOICES,
            "campaigns": DiagnosticCampaign.objects.order_by("name"),
            "filters": request.GET,
        },
    )


def _change_status(submission, new_status, user):
    if new_status not in dict(DiagnosticSubmission.STATUS_CHOICES):
        raise ValueError("Statut de candidature invalide.")
    if submission.status == new_status:
        return
    if new_status == "selected" and submission.selected_at is None:
        campaign = DiagnosticCampaign.objects.select_for_update().get(
            pk=submission.campaign_id
        )
        selected_count = campaign.submissions.filter(
            selected_at__isnull=False
        ).count()
        if (
            campaign.selection_limit is not None
            and selected_count >= campaign.selection_limit
        ):
            raise ValueError(
                f"Les {campaign.selection_limit} places de cette campagne sont déjà attribuées."
            )
        submission.selected_at = timezone.now()
    elif new_status == "rejected":
        submission.selected_at = None
    old_status = submission.status
    submission.status = new_status
    submission.is_archived = new_status == "archived"
    submission.save(update_fields=["status", "is_archived", "selected_at"])
    DiagnosticStatusHistory.objects.create(
        submission=submission,
        previous_status=old_status,
        new_status=new_status,
        changed_by=user,
    )


@private_view
@require_http_methods(["GET", "POST"])
def diagnostic_submission_detail(request, submission_id):
    submission = get_object_or_404(
        DiagnosticSubmission.objects.select_related("campaign"),
        public_id=submission_id,
    )
    if request.method == "POST":
        if not request.user.has_perm(
            "business_diagnostic.change_diagnosticsubmission"
        ):
            raise PermissionDenied
        action = request.POST.get("action")
        try:
            with transaction.atomic():
                if action == "status":
                    _change_status(
                        submission, request.POST.get("status", ""), request.user
                    )
                    messages.success(request, "Le statut a été mis à jour et historisé.")
                elif action == "archive":
                    _change_status(submission, "archived", request.user)
                    messages.success(request, "La candidature a été archivée.")
                elif action == "evaluation":
                    previous_evaluated_score = submission.evaluated_score
                    previous_comment = submission.evaluation_comment
                    raw_score = request.POST.get("evaluated_score", "").strip()
                    if raw_score:
                        try:
                            evaluated_score = int(raw_score)
                        except ValueError as error:
                            raise ValueError(
                                "Saisissez un score entier compris entre 0 et 100."
                            ) from error
                        if not 0 <= evaluated_score <= 100:
                            raise ValueError("L'évaluation doit être comprise entre 0 et 100.")
                        submission.evaluated_score = evaluated_score
                    else:
                        submission.evaluated_score = None
                    submission.evaluation_comment = request.POST.get(
                        "evaluation_comment", ""
                    ).strip()
                    submission.save(
                        update_fields=["evaluated_score", "evaluation_comment"]
                    )
                    if (
                        previous_evaluated_score != submission.evaluated_score
                        or previous_comment != submission.evaluation_comment
                    ):
                        previous_label = (
                            f"{previous_evaluated_score}/100"
                            if previous_evaluated_score is not None
                            else f"{submission.score}/100 (score calculé)"
                        )
                        new_label = (
                            f"{submission.evaluated_score}/100"
                            if submission.evaluated_score is not None
                            else f"{submission.score}/100 (score calculé)"
                        )
                        audit_note = (
                            f"Évaluation modifiée par "
                            f"{request.user.get_full_name() or request.user.username} : "
                            f"{previous_label} → {new_label}."
                        )
                        if submission.evaluation_comment:
                            audit_note += (
                                f" Justification : {submission.evaluation_comment}"
                            )
                        DiagnosticInteraction.objects.create(
                            submission=submission,
                            interaction_type="note",
                            body=audit_note,
                            created_by=request.user,
                        )
                    messages.success(request, "L'évaluation a été enregistrée.")
                elif action == "interaction":
                    interaction_type = request.POST.get("interaction_type", "")
                    body = request.POST.get("body", "").strip()
                    if interaction_type not in dict(DiagnosticInteraction.TYPE_CHOICES):
                        raise ValueError("Choisissez un type d'interaction valide.")
                    if not body:
                        raise ValueError("Le compte rendu ou la note ne peut pas être vide.")
                    scheduled_at = None
                    raw_schedule = request.POST.get("scheduled_at", "").strip()
                    if raw_schedule:
                        try:
                            scheduled_at = datetime.fromisoformat(raw_schedule)
                        except ValueError as error:
                            raise ValueError(
                                "Saisissez une date de rendez-vous valide."
                            ) from error
                        if timezone.is_naive(scheduled_at):
                            scheduled_at = timezone.make_aware(scheduled_at)
                    DiagnosticInteraction.objects.create(
                        submission=submission,
                        interaction_type=interaction_type,
                        body=body,
                        scheduled_at=scheduled_at,
                        created_by=request.user,
                    )
                    if interaction_type == "appointment":
                        _change_status(submission, "appointment", request.user)
                    elif interaction_type == "proposal":
                        _change_status(submission, "proposal", request.user)
                    messages.success(request, "L'interaction a été enregistrée.")
                else:
                    raise ValueError("Action de candidature inconnue.")
        except (ValueError, TypeError) as error:
            messages.error(request, str(error))
        return redirect(
            "diagnostic-submission-detail", submission_id=submission.public_id
        )

    label_lookup = {}
    for section in submission.campaign.questionnaire.get("sections", []):
        for field in section["fields"]:
            label_lookup[field["id"]] = {
                "label": field["label"],
                "choices": dict(field.get("choices", [])),
            }
    answer_rows = []
    for key, value in submission.answers.items():
        if key in label_lookup:
            labels = label_lookup[key]["choices"]
            if isinstance(value, list):
                display = ", ".join(labels.get(item, item) for item in value)
            elif isinstance(value, bool):
                display = "Oui" if value else "Non"
            else:
                display = labels.get(value, value)
            answer_rows.append(
                {"label": label_lookup[key]["label"], "value": display or "—"}
            )
    return render(
        request,
        "business_diagnostic/submission_detail.html",
        {
            "submission": submission,
            "priority_label": _priority_label(
                submission.effective_score,
                submission.campaign.scoring_rules["bands"],
            ),
            "answer_rows": answer_rows,
            "statuses": DiagnosticSubmission.STATUS_CHOICES,
            "interaction_types": DiagnosticInteraction.TYPE_CHOICES,
        },
    )


@private_view
def diagnostic_export(request):
    try:
        submissions = _filtered_submissions(request)
    except ValueError as error:
        return HttpResponse(str(error), status=400, content_type="text/plain; charset=utf-8")
    columns = [
        ("Identifiant", "public_id"),
        ("Campagne", "campaign__name"),
        ("Organisation", "organization_name"),
        ("Responsable", "contact_name"),
        ("Téléphone", "contact_phone"),
        ("E-mail", "contact_email"),
        ("Statut", "status"),
        ("Priorité", "priority_label"),
        ("Score de priorité", "current_score"),
        ("Score initial", "score"),
        ("Score évalué", "evaluated_score"),
        ("Justification de l'évaluation", "evaluation_comment"),
        ("Date de sélection", "selected_at"),
        ("Détail des scores", "score_details"),
        ("Date de soumission", "submitted_at"),
        ("Source", "source"),
    ]
    campaigns = list(DiagnosticCampaign.objects.all())
    campaign_lookup = {campaign.pk: campaign for campaign in campaigns}
    for campaign in campaigns:
        for section in campaign.questionnaire.get("sections", []):
            for definition in section["fields"]:
                columns.append(
                    (
                        f"{campaign.name} — {definition['label']}",
                        f"answer:{campaign.pk}:{definition['id']}",
                    )
                )
    rows = [[label for label, _ in columns]]
    for submission in submissions:
        cells = []
        for _, path in columns:
            if path.startswith("answer:"):
                _, campaign_id, field_id = path.split(":", 2)
                field_campaign = campaign_lookup[int(campaign_id)]
                field_definition = next(
                    field
                    for section in field_campaign.questionnaire.get(
                        "sections", []
                    )
                    for field in section["fields"]
                    if field["id"] == field_id
                )
                if submission.campaign_id != int(campaign_id):
                    value = ""
                else:
                    value = submission.answers.get(field_id, "")
                    choice_labels = dict(field_definition.get("choices", []))
                    if isinstance(value, list):
                        value = ", ".join(
                            choice_labels.get(item, item) for item in value
                        )
                    elif isinstance(value, bool):
                        value = "Oui" if value else "Non"
                    else:
                        value = choice_labels.get(value, value)
            elif path == "priority_label":
                value = _priority_label(
                    submission.current_score, submission.campaign.scoring_rules["bands"]
                )
            elif path == "score_details":
                value = json.dumps(submission.score_details, ensure_ascii=False)
            else:
                value = submission
                for part in path.split("__"):
                    value = getattr(value, part)
            if path == "status":
                value = submission.get_status_display()
            elif path == "submitted_at":
                value = timezone.localtime(value).strftime("%Y-%m-%d %H:%M")
            elif path == "selected_at" and value:
                value = timezone.localtime(value).strftime("%Y-%m-%d %H:%M")
            elif value is None:
                value = ""
            cells.append(value)
        rows.append(cells)
    response = HttpResponse(
        _build_xlsx(rows),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = 'attachment; filename="nur-diagnostic.xlsx"'
    return response
