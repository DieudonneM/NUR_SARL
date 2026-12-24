PHARMACY_QUESTIONNAIRE = {
    "identity_fields": {
        "organization": "pharmacy_name",
        "contact_name": "manager_name",
        "phone": "whatsapp",
        "email": "email",
    },
    "intro": (
        "Quatre étapes, environ 8 minutes. Ne communiquez aucune donnée de patient, "
        "ordonnance, information médicale ou mot de passe."
    ),
    "sections": [
        {
            "id": "identification",
            "title": "A · Identification de la pharmacie",
            "fields": [
                {"id": "pharmacy_name", "label": "Nom de la pharmacie", "type": "text", "required": True, "max_length": 160},
                {"id": "manager_name", "label": "Nom du responsable", "type": "text", "required": True, "max_length": 120},
                {"id": "manager_role", "label": "Fonction du responsable", "type": "text", "required": True, "max_length": 100},
                {"id": "whatsapp", "label": "Numéro WhatsApp", "type": "phone", "required": True, "max_length": 30},
                {"id": "email", "label": "Adresse e-mail (facultative)", "type": "email", "required": False},
                {"id": "city", "label": "Ville", "type": "choice", "required": True, "choices": [
                    ["kinshasa", "Kinshasa"], ["lubumbashi", "Lubumbashi"], ["kolwezi", "Kolwezi"],
                    ["matadi", "Matadi"], ["mbuji-mayi", "Mbuji-Mayi"], ["kananga", "Kananga"],
                    ["bukavu", "Bukavu"], ["other", "Autre"],
                ]},
                {"id": "neighborhood", "label": "Commune / quartier", "type": "text", "required": True, "max_length": 120},
                {"id": "address", "label": "Adresse physique", "type": "text", "required": True, "max_length": 240},
                {"id": "pharmacy_type", "label": "Type de pharmacie", "type": "choice", "required": True, "choices": [
                    ["independent", "Indépendante"], ["network", "En réseau"], ["clinic", "Pharmacie d'une clinique"],
                    ["other", "Autre"],
                ]},
                {"id": "years_active", "label": "Nombre d'années d'activité", "type": "integer", "required": True, "min_value": 0, "max_value": 100},
            ],
        },
        {
            "id": "management",
            "title": "B · Organisation et gestion actuelle",
            "fields": [
                {"id": "stock_management", "label": "Comment gérez-vous actuellement vos stocks ?", "type": "choice", "required": True, "choices": [
                    ["notebook", "Cahier"], ["excel", "Excel"], ["software", "Logiciel de gestion"], ["other", "Autre"],
                ]},
                {"id": "sales_record", "label": "Comment enregistrez-vous vos ventes ?", "type": "choice", "required": True, "choices": [
                    ["manual", "Manuellement"], ["excel", "Excel"], ["software", "Logiciel"],
                ]},
                {"id": "cash_tracking", "label": "Comment suivez-vous les entrées et sorties d'argent ?", "type": "choice", "required": True, "choices": [
                    ["notebook", "Cahier"], ["excel", "Excel"], ["software", "Logiciel"], ["other", "Autre"],
                ]},
                {"id": "expiry_tracking", "label": "Comment détectez-vous les produits proches de la péremption ?", "type": "choice", "required": True, "choices": [
                    ["manual", "Contrôle manuel"], ["alerts", "Alertes informatiques"], ["none", "Pas de suivi régulier"],
                ]},
                {"id": "margin_knowledge", "label": "Connaissez-vous vos marges par produit ?", "type": "choice", "required": True, "choices": [
                    ["yes", "Oui"], ["partial", "Partiellement"], ["no", "Non"],
                ]},
                {"id": "daily_sales", "label": "Pouvez-vous consulter vos ventes quotidiennes ?", "type": "choice", "required": True, "choices": [
                    ["yes", "Oui"], ["no", "Non"],
                ]},
                {"id": "sales_history", "label": "Disposez-vous d'un historique des ventes ?", "type": "choice", "required": True, "choices": [
                    ["yes", "Oui"], ["no", "Non"],
                ]},
                {"id": "employee_count", "label": "Combien de personnes travaillent dans votre pharmacie ?", "type": "choice", "required": True, "choices": [
                    ["1-2", "1 à 2"], ["3-5", "3 à 5"], ["6-10", "6 à 10"], ["over-10", "Plus de 10"],
                ]},
            ],
        },
        {
            "id": "challenges",
            "title": "C · Identification des difficultés",
            "fields": [
                {"id": "top_problems", "label": "Sélectionnez les trois problèmes qui vous préoccupent le plus actuellement.", "type": "multiple", "required": True, "min_choices": 3, "max_choices": 3, "choices": [
                    ["stock_control", "Difficultés à maîtriser les stocks"],
                    ["expired_unsold", "Produits périmés ou invendus"],
                    ["stockouts", "Ruptures fréquentes"],
                    ["cash_control", "Difficultés à contrôler la caisse"],
                    ["profit_visibility", "Manque de visibilité sur les bénéfices"],
                    ["staff_tracking", "Difficultés à suivre les employés"],
                    ["slow_service", "Lenteur dans le traitement des clients"],
                    ["multiple_locations", "Difficultés à gérer plusieurs points de vente"],
                    ["no_it_tools", "Manque d'outils informatiques"],
                    ["other", "Autre"],
                ]},
                {"id": "main_concern", "label": "Quelle est votre principale préoccupation aujourd'hui ?", "type": "textarea", "required": True, "max_length": 1500},
                {"id": "desired_change", "label": "Quel changement aimeriez-vous apporter à votre pharmacie dans les six prochains mois ?", "type": "textarea", "required": True, "max_length": 1500},
            ],
        },
        {
            "id": "readiness",
            "title": "D · Potentiel d'accompagnement",
            "fields": [
                {"id": "has_computer", "label": "Votre pharmacie possède-t-elle un ordinateur ?", "type": "choice", "required": True, "choices": [["yes", "Oui"], ["no", "Non"]]},
                {"id": "has_internet", "label": "Dispose-t-elle d'une connexion Internet ?", "type": "choice", "required": True, "choices": [["yes", "Oui"], ["no", "Non"]]},
                {"id": "interested_software", "label": "Seriez-vous intéressé par un logiciel de gestion pharmaceutique ?", "type": "choice", "required": True, "choices": [["yes", "Oui"], ["no", "Non"], ["unsure", "Je ne sais pas encore"]]},
                {"id": "preferred_payment", "label": "Préféreriez-vous un paiement mensuel ou un achat définitif ?", "type": "choice", "required": True, "choices": [["monthly", "Paiement mensuel"], ["once", "Achat définitif"], ["unsure", "À discuter"]]},
                {"id": "consultant_available", "label": "Seriez-vous disponible pour recevoir un consultant NUR ?", "type": "choice", "required": True, "choices": [["yes", "Oui"], ["no", "Non"], ["to_agree", "À convenir"]]},
                {"id": "demo_acceptance", "label": "Accepteriez-vous une démonstration d'une solution adaptée à votre activité ?", "type": "choice", "required": True, "choices": [["yes", "Oui"], ["no", "Non"], ["unsure", "À discuter"]]},
                {"id": "budget", "label": "Budget disponible (facultatif)", "type": "text", "required": False, "max_length": 120},
                {"id": "data_consent", "label": "J'accepte la collecte et le traitement des informations nécessaires à l'étude de ma candidature.", "type": "checkbox", "required": True},
                {"id": "video_consent", "label": "J'accepte (facultatif) la captation vidéo et la publication de contenus me concernant.", "type": "checkbox", "required": False},
            ],
        },
    ],
}

PHARMACY_SCORING_RULES = {
    "version": 1,
    "bands": [
        {"min": 80, "max": 100, "label": "Priorité très élevée"},
        {"min": 65, "max": 79, "label": "Priorité élevée"},
        {"min": 50, "max": 64, "label": "Priorité moyenne"},
        {"min": 0, "max": 49, "label": "À approfondir"},
    ],
    "dimensions": {
        "operational_difficulty": {
            "label": "Difficultés opérationnelles", "weight": 30,
            "question": "top_problems", "points_per_selection": 10, "maximum": 30,
            "rule": "10 points par difficulté parmi les trois sélectionnées (maximum 30).",
        },
        "digitalization_potential": {
            "label": "Besoin / potentiel de digitalisation", "weight": 25,
            "rules": {
                "stock_management": {"notebook": 7, "other": 7, "excel": 5, "software": 0},
                "sales_record": {"manual": 6, "excel": 4, "software": 0},
                "cash_tracking": {"notebook": 4, "other": 4, "excel": 2, "software": 0},
                "expiry_tracking": {"none": 4, "manual": 2, "alerts": 0},
                "interested_software": {"yes": 4, "unsure": 2, "no": 0},
            },
            "maximum": 25,
        },
        "information_availability": {
            "label": "Disponibilité et qualité des informations", "weight": 15,
            "rules": {
                "daily_sales": {"yes": 5, "no": 0},
                "sales_history": {"yes": 5, "no": 0},
                "margin_knowledge": {"yes": 5, "partial": 3, "no": 0},
            },
        },
        "manager_motivation": {
            "label": "Motivation du responsable", "weight": 15,
            "text_fields": {"main_concern": 5, "desired_change": 5},
            "rules": {
                "interested_software": {"yes": 3, "unsure": 2, "no": 0},
                "demo_acceptance": {"yes": 2, "unsure": 1, "no": 0},
            },
        },
        "intervention_feasibility": {
            "label": "Faisabilité de l'accompagnement", "weight": 15,
            "rules": {
                "has_computer": {"yes": 4, "no": 1},
                "has_internet": {"yes": 4, "no": 1},
                "consultant_available": {"yes": 4, "to_agree": 3, "no": 0},
                "city": {"kinshasa": 3, "lubumbashi": 2, "kolwezi": 2, "matadi": 2, "mbuji-mayi": 2, "kananga": 2, "bukavu": 2, "other": 1},
            },
        },
    },
    "commercial_potential": {
        "label": "Potentiel commercial (indicateur distinct, non inclus dans le score de priorité)",
        "maximum": 100,
        "text_fields": {"budget": 15},
        "rules": {
            "interested_software": {"yes": 35, "unsure": 15, "no": 0},
            "demo_acceptance": {"yes": 25, "unsure": 10, "no": 0},
            "preferred_payment": {"monthly": 15, "once": 15, "unsure": 5},
            "sales_history": {"yes": 10, "no": 0},
        },
    },
}

PHARMACY_CAMPAIGN = {
    "slug": "pharmacy-checkup",
    "name": "NUR Pharmacy Check-Up – Janvier 2027",
    "sector": "pharmacy",
    "source": "nur-pharmacy-check-up-janvier-2027",
}

PHARMACY_PUBLIC_CONTENT = {
    "eyebrow": "NUR BUSINESS DIAGNOSTIC · CAMPAGNE JANVIER 2027",
    "headline": ["NUR Pharmacy", "Check-Up"],
    "lead": (
        "Un diagnostic organisationnel, commercial et numérique offert pour aider "
        "votre pharmacie à mieux piloter son activité."
    ),
    "places": "5 pharmacies seront sélectionnées en République démocratique du Congo.",
    "concept_heading": "Des données plus claires. Des décisions plus fortes.",
    "concept": (
        "Le Pharmacy Check-Up est une première lecture de votre fonctionnement, "
        "de vos enjeux et des leviers d'amélioration adaptés à votre activité. "
        "La candidature est gratuite et ne vous engage pas à acheter une solution."
    ),
    "selection_notice": (
        "Notre équipe étudiera les candidatures et contactera les pharmacies "
        "présélectionnées sur WhatsApp pour la prochaine étape."
    ),
    "objectives": [
        "Repérer les forces et les difficultés opérationnelles de votre pharmacie.",
        "Identifier des pistes concrètes pour mieux piloter les ventes et les stocks.",
        "Évaluer les opportunités d'organisation et de digitalisation adaptées à vos moyens.",
    ],
    "dimensions": [
        "Gestion des stocks",
        "Gestion commerciale",
        "Gestion financière",
        "Organisation",
        "Gestion des données",
        "Digitalisation",
    ],
    "process_heading": "Une sélection en trois temps.",
    "process": [
        {
            "title": "Votre candidature",
            "description": "Répondez au questionnaire sur votre pharmacie et ses besoins.",
        },
        {
            "title": "Notre analyse",
            "description": "Notre équipe examine les informations et les possibilités d'accompagnement.",
        },
        {
            "title": "La prochaine étape",
            "description": "Les pharmacies retenues seront contactées par WhatsApp pour organiser la suite.",
        },
    ],
    "privacy_notice": (
        "Les informations transmises sont confidentielles et utilisées pour l'étude "
        "de cette candidature. Ne partagez aucun nom de patient, ordonnance, mot de "
        "passe ni renseignement médical."
    ),
}
