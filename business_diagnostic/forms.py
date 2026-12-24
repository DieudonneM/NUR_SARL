import re

from django import forms
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.forms import AuthenticationForm


class DiagnosticAuthenticationForm(AuthenticationForm):
    username = forms.CharField(
        label="Nom d’utilisateur ou e-mail",
        widget=forms.TextInput(
            attrs={"autofocus": True, "autocomplete": "username"}
        ),
    )

    def clean(self):
        cleaned_data = forms.Form.clean(self)
        username = cleaned_data.get("username")
        password = cleaned_data.get("password")
        if not username or not password:
            return cleaned_data

        self.user_cache = authenticate(
            self.request, username=username, password=password
        )
        if self.user_cache is None:
            user_model = get_user_model()
            email_matches = list(
                user_model._default_manager.filter(email__iexact=username)[:2]
            )
            if len(email_matches) == 1:
                self.user_cache = authenticate(
                    self.request,
                    username=email_matches[0].get_username(),
                    password=password,
                )

        if self.user_cache is None:
            raise self.get_invalid_login_error()
        self.confirm_login_allowed(self.user_cache)
        return cleaned_data


class DiagnosticApplicationForm(forms.Form):
    def __init__(self, *args, questionnaire, **kwargs):
        super().__init__(*args, **kwargs)
        self.questionnaire = questionnaire
        self._question_fields = []
        for section in questionnaire["sections"]:
            for definition in section["fields"]:
                field_type = definition["type"]
                label = definition["label"]
                required = definition.get("required", False)
                choices = definition.get("choices", [])
                attrs = {"class": "diagnostic-control"}
                if field_type == "text":
                    field = forms.CharField(
                        max_length=definition.get("max_length", 250),
                        required=required,
                        widget=forms.TextInput(attrs=attrs),
                    )
                elif field_type == "phone":
                    field = forms.CharField(
                        max_length=definition.get("max_length", 30),
                        required=required,
                        widget=forms.TextInput(attrs={**attrs, "type": "tel", "autocomplete": "tel"}),
                    )
                elif field_type == "email":
                    field = forms.EmailField(
                        required=required,
                        widget=forms.EmailInput(attrs={**attrs, "autocomplete": "email"}),
                    )
                elif field_type == "integer":
                    field = forms.IntegerField(
                        min_value=definition.get("min_value"),
                        max_value=definition.get("max_value"),
                        required=required,
                        widget=forms.NumberInput(attrs=attrs),
                    )
                elif field_type == "choice":
                    field = forms.ChoiceField(
                        choices=[("", "Sélectionner une réponse")] + choices,
                        required=required,
                        widget=forms.Select(attrs=attrs),
                    )
                elif field_type == "multiple":
                    field = forms.MultipleChoiceField(
                        choices=choices,
                        required=required,
                        widget=forms.CheckboxSelectMultiple(attrs={"class": "diagnostic-choice"}),
                    )
                elif field_type == "textarea":
                    field = forms.CharField(
                        max_length=definition.get("max_length", 2000),
                        required=required,
                        widget=forms.Textarea(attrs={**attrs, "rows": 4}),
                    )
                elif field_type == "checkbox":
                    field = forms.BooleanField(
                        required=required,
                        widget=forms.CheckboxInput(attrs={"class": "diagnostic-choice"}),
                    )
                else:
                    raise ValueError(f"Type de champ de questionnaire inconnu : {field_type}")
                self.fields[definition["id"]] = field
                field.label = label
                self._question_fields.append(definition["id"])

        self.fields["company_website"] = forms.CharField(
            required=False,
            widget=forms.HiddenInput(),
        )

    def clean(self):
        cleaned_data = super().clean()
        for section in self.questionnaire["sections"]:
            for definition in section["fields"]:
                field_id = definition["id"]
                if definition["type"] == "phone" and field_id in cleaned_data:
                    digits = re.sub(r"\D", "", cleaned_data[field_id])
                    if not 7 <= len(digits) <= 15:
                        self.add_error(
                            field_id,
                            "Saisissez un numéro valide de 7 à 15 chiffres, avec l'indicatif du pays si possible.",
                        )
                    else:
                        cleaned_data[field_id] = digits
                if definition["type"] == "multiple" and field_id in cleaned_data:
                    selected_count = len(cleaned_data[field_id])
                    minimum = definition.get("min_choices", 0)
                    maximum = definition.get(
                        "max_choices", len(definition["choices"])
                    )
                    if not minimum <= selected_count <= maximum:
                        if minimum == maximum:
                            message = f"Sélectionnez exactement {minimum} réponses."
                        else:
                            message = f"Sélectionnez entre {minimum} et {maximum} réponses."
                        self.add_error(
                            field_id,
                            message,
                        )
        return cleaned_data
