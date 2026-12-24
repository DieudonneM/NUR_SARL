def _mapped_points(rules, answers, key):
    value = rules.get(key, 0)
    if isinstance(value, dict):
        return value.get(answers.get(key), 0)
    return value


def _bounded_score(points, maximum, dimension):
    if not isinstance(points, int) or not isinstance(maximum, int):
        raise ValueError(f"Grille de scoring invalide pour la dimension « {dimension} ».")
    if maximum < 0 or points < 0:
        raise ValueError(f"Les points de « {dimension} » ne peuvent pas être négatifs.")
    return min(points, maximum)


def calculate_score(answers, scoring_rules):
    dimensions = scoring_rules["dimensions"]
    details = {}

    difficulty_rules = dimensions["operational_difficulty"]
    difficulty_score = _bounded_score(
        min(
            len(answers.get(difficulty_rules["question"], []))
            * difficulty_rules["points_per_selection"],
            difficulty_rules["maximum"],
        ),
        difficulty_rules["weight"],
        "difficultés opérationnelles",
    )
    details["operational_difficulty"] = {
        "label": difficulty_rules["label"],
        "score": difficulty_score,
        "maximum": difficulty_rules["weight"],
    }

    digital = dimensions["digitalization_potential"]
    digital_points = sum(
        _mapped_points(digital["rules"], answers, key)
        for key in digital["rules"]
    )
    details["digitalization_potential"] = {
        "label": digital["label"],
        "score": _bounded_score(digital_points, digital["maximum"], "digitalisation"),
        "maximum": digital["weight"],
    }

    information = dimensions["information_availability"]
    information_points = sum(
        _mapped_points(information["rules"], answers, key)
        for key in information["rules"]
    )
    details["information_availability"] = {
        "label": information["label"],
        "score": _bounded_score(
            information_points, information["weight"], "informations disponibles"
        ),
        "maximum": information["weight"],
    }

    motivation = dimensions["manager_motivation"]
    motivation_rules = motivation["rules"]
    motivation_points = sum(
        points * bool(answers.get(key, "").strip())
        for key, points in motivation["text_fields"].items()
    ) + sum(
        _mapped_points(motivation_rules, answers, key)
        for key in motivation_rules
    )
    details["manager_motivation"] = {
        "label": motivation["label"],
        "score": _bounded_score(motivation_points, motivation["weight"], "motivation"),
        "maximum": motivation["weight"],
    }

    feasibility = dimensions["intervention_feasibility"]
    feasibility_points = sum(
        _mapped_points(feasibility["rules"], answers, key)
        for key in feasibility["rules"]
    )
    details["intervention_feasibility"] = {
        "label": feasibility["label"],
        "score": _bounded_score(feasibility_points, feasibility["weight"], "faisabilité"),
        "maximum": feasibility["weight"],
    }

    priority_score = sum(item["score"] for item in details.values())
    band = next(
        (
            item["label"]
            for item in scoring_rules["bands"]
            if item["min"] <= priority_score <= item["max"]
        ),
        None,
    )
    if band is None:
        raise ValueError("Aucune catégorie de priorité ne couvre le score calculé.")

    commercial_rules = scoring_rules["commercial_potential"]
    commercial = commercial_rules["rules"]
    commercial_points = sum(
        _mapped_points(commercial, answers, key)
        for key in commercial
        if isinstance(commercial[key], dict)
    ) + sum(
        points * bool(answers.get(key, "").strip())
        for key, points in commercial_rules["text_fields"].items()
    )
    details["commercial_potential"] = {
        "label": commercial_rules["label"],
        "score": _bounded_score(
            commercial_points, commercial_rules["maximum"], "potentiel commercial"
        ),
        "maximum": commercial_rules["maximum"],
    }
    return priority_score, band, details
