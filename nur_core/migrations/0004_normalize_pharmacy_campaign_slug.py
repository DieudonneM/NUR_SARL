from django.db import migrations


def normalize_campaign_slug(apps, schema_editor):
    campaign_model = apps.get_model("nur_core", "DiagnosticCampaign")
    if not campaign_model.objects.filter(slug="pharmacy-checkup").exists():
        campaign_model.objects.filter(
            slug="pharmacy-checkup-janvier-2027"
        ).update(slug="pharmacy-checkup")


def restore_campaign_slug(apps, schema_editor):
    campaign_model = apps.get_model("nur_core", "DiagnosticCampaign")
    campaign_model.objects.filter(slug="pharmacy-checkup").update(
        slug="pharmacy-checkup-janvier-2027"
    )


class Migration(migrations.Migration):
    dependencies = [
        ("nur_core", "0003_seed_pharmacy_campaign"),
    ]

    operations = [
        migrations.RunPython(normalize_campaign_slug, restore_campaign_slug),
    ]
