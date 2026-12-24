from django.conf import settings
from django.core.management.color import no_style
from django.db import migrations


CAMPAIGN_FIELDS = (
    "slug",
    "name",
    "sector",
    "source",
    "public_content",
    "questionnaire",
    "scoring_rules",
    "selection_limit",
    "is_active",
    "created_at",
)
SUBMISSION_FIELDS = (
    "public_id",
    "campaign_id",
    "organization_name",
    "contact_name",
    "contact_phone",
    "contact_email",
    "answers",
    "submitted_at",
    "source",
    "score",
    "score_details",
    "selected_at",
    "status",
    "evaluated_score",
    "evaluation_comment",
    "is_archived",
)
STATUS_FIELDS = (
    "submission_id",
    "previous_status",
    "new_status",
    "changed_by_id",
    "changed_at",
)
INTERACTION_FIELDS = (
    "submission_id",
    "interaction_type",
    "body",
    "scheduled_at",
    "created_by_id",
    "created_at",
)


def _copy_model_rows(source_model, destination_model, fields, using, timestamp_fields=()):
    source_rows = source_model.objects.using(using).order_by("pk").iterator(
        chunk_size=500
    )
    batch = []
    for row in source_rows:
        batch.append(
            destination_model(
                pk=row.pk,
                **{field: getattr(row, field) for field in fields},
            )
        )
        if len(batch) == 500:
            _save_batch(destination_model, batch, using, timestamp_fields)
            batch = []
    if batch:
        _save_batch(destination_model, batch, using, timestamp_fields)


def _save_batch(model, batch, using, timestamp_fields):
    manager = model.objects.using(using)
    manager.bulk_create(batch, batch_size=500)
    if timestamp_fields:
        manager.bulk_update(batch, timestamp_fields, batch_size=500)


def _transfer(apps, schema_editor, source_app, destination_app):
    using = schema_editor.connection.alias
    source = {
        model_name: apps.get_model(source_app, model_name)
        for model_name in (
            "DiagnosticCampaign",
            "DiagnosticSubmission",
            "DiagnosticStatusHistory",
            "DiagnosticInteraction",
        )
    }
    destination = {
        model_name: apps.get_model(destination_app, model_name)
        for model_name in source
    }
    for model_name, fields, timestamps in (
        ("DiagnosticCampaign", CAMPAIGN_FIELDS, ("created_at",)),
        ("DiagnosticSubmission", SUBMISSION_FIELDS, ()),
        ("DiagnosticStatusHistory", STATUS_FIELDS, ("changed_at",)),
        ("DiagnosticInteraction", INTERACTION_FIELDS, ("created_at",)),
    ):
        _copy_model_rows(
            source[model_name],
            destination[model_name],
            fields,
            using,
            timestamps,
        )

    with schema_editor.connection.cursor() as cursor:
        sequence_sql = schema_editor.connection.ops.sequence_reset_sql(
            no_style(), list(destination.values())
        )
        for sql in sequence_sql:
            cursor.execute(sql)

    content_type_model = apps.get_model("contenttypes", "ContentType")
    permission_model = apps.get_model("auth", "Permission")
    owner_models = [
        (apps.get_model("auth", "Group"), "permissions"),
        (
            apps.get_model(*settings.AUTH_USER_MODEL.split(".")),
            "user_permissions",
        ),
    ]
    for model_name in source:
        old_content_type = content_type_model.objects.using(using).filter(
            app_label=source_app, model=model_name.lower()
        ).first()
        if old_content_type is None:
            continue
        new_content_type, _ = content_type_model.objects.using(using).get_or_create(
            app_label=destination_app,
            model=model_name.lower(),
        )
        for old_permission in permission_model.objects.using(using).filter(
            content_type_id=old_content_type.pk
        ):
            new_permission, _ = permission_model.objects.using(using).get_or_create(
                content_type_id=new_content_type.pk,
                codename=old_permission.codename,
                defaults={"name": old_permission.name},
            )
            for owner_model, field_name in owner_models:
                through = owner_model._meta.get_field(
                    field_name
                ).remote_field.through
                owner_field = next(
                    field
                    for field in through._meta.fields
                    if field.is_relation
                    and field.remote_field.model._meta.label_lower
                    == owner_model._meta.label_lower
                )
                permission_field = next(
                    field
                    for field in through._meta.fields
                    if field.is_relation
                    and field.remote_field.model._meta.label_lower
                    == permission_model._meta.label_lower
                )
                owner_ids = through.objects.using(using).filter(
                    **{permission_field.attname: old_permission.pk}
                ).values_list(owner_field.attname, flat=True)
                batch = []
                for owner_id in owner_ids.iterator(chunk_size=500):
                    batch.append(
                        through(
                            **{
                                owner_field.attname: owner_id,
                                permission_field.attname: new_permission.pk,
                            }
                        )
                    )
                    if len(batch) == 500:
                        through.objects.using(using).bulk_create(
                            batch, ignore_conflicts=True, batch_size=500
                        )
                        batch = []
                if batch:
                    through.objects.using(using).bulk_create(
                        batch, ignore_conflicts=True, batch_size=500
                    )


def copy_to_business_diagnostic(apps, schema_editor):
    _transfer(apps, schema_editor, "nur_core", "business_diagnostic")


def restore_to_nur_core(apps, schema_editor):
    _transfer(apps, schema_editor, "business_diagnostic", "nur_core")


class Migration(migrations.Migration):
    dependencies = [
        ("nur_core", "0006_diagnosticcampaign_public_content"),
        ("business_diagnostic", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(copy_to_business_diagnostic, restore_to_nur_core),
    ]
