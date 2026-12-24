import getpass

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from business_diagnostic.models import DiagnosticUser


class Command(BaseCommand):
    help = "Crée un compte administrateur Business Diagnostic depuis le terminal."

    def add_arguments(self, parser):
        parser.add_argument("username")
        parser.add_argument("--email", default="")

    def handle(self, *args, **options):
        user_model = get_user_model()
        username = options["username"].strip()
        email = options["email"].strip()
        if not username:
            raise CommandError("Le nom d’utilisateur est obligatoire.")
        if user_model.objects.filter(username=username).exists():
            raise CommandError(f"Le nom d’utilisateur « {username} » existe déjà.")

        password = getpass.getpass("Mot de passe : ")
        password_confirmation = getpass.getpass("Confirmez le mot de passe : ")
        if not password or password != password_confirmation:
            raise CommandError("Les mots de passe sont vides ou ne correspondent pas.")

        user = user_model(username=username, email=email)
        try:
            validate_password(password, user=user)
        except ValidationError as error:
            raise CommandError(" ".join(error.messages)) from error

        with transaction.atomic():
            user.set_password(password)
            user.save()
            DiagnosticUser.objects.create(
                user=user,
                role=DiagnosticUser.ROLE_ADMIN,
            )
            permissions = list(
                Permission.objects.filter(
                    content_type__app_label="business_diagnostic",
                    codename__in=[
                        "view_diagnosticsubmission",
                        "change_diagnosticsubmission",
                    ],
                )
            )
            if len(permissions) != 2:
                raise CommandError(
                    "Les permissions Business Diagnostic sont introuvables. "
                    "Appliquez les migrations avant de créer ce compte."
                )
            user.user_permissions.add(*permissions)

        self.stdout.write(
            self.style.SUCCESS(
                f"Compte administrateur Business Diagnostic « {username} » créé."
            )
        )
