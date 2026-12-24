from django.db import migrations


def create_pharmacy_campaign(apps, schema_editor):
    campaign_model = apps.get_model("nur_core", "DiagnosticCampaign")
    from business_diagnostic.config import (
        PHARMACY_CAMPAIGN,
        PHARMACY_QUESTIONNAIRE,
        PHARMACY_SCORING_RULES,
    )

    campaign_model.objects.get_or_create(
        slug=PHARMACY_CAMPAIGN["slug"],
        defaults={
            "name": PHARMACY_CAMPAIGN["name"],
            "sector": PHARMACY_CAMPAIGN["sector"],
            "source": PHARMACY_CAMPAIGN["source"],
            "questionnaire": PHARMACY_QUESTIONNAIRE,
            "scoring_rules": PHARMACY_SCORING_RULES,
            "is_active": True,
        },
    )


def remove_pharmacy_campaign(apps, schema_editor):
    campaign_model = apps.get_model("nur_core", "DiagnosticCampaign")
    campaign_model.objects.filter(
        slug__in=["pharmacy-checkup", "pharmacy-checkup-janvier-2027"]
    ).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("nur_core", "0002_diagnosticcampaign_diagnosticsubmission_and_more"),
    ]

    operations = [
        migrations.RunPython(create_pharmacy_campaign, remove_pharmacy_campaign),
    ]
