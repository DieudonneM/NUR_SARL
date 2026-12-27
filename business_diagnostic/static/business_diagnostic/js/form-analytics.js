(() => {
    const completedCampaign = document.querySelector("[data-analytics-complete]");
    if (completedCampaign) {
        try {
            sessionStorage.removeItem(
                `nur-form-journey:${completedCampaign.dataset.analyticsComplete}`
            );
        } catch (error) {
            console.warn("La session anonyme du formulaire n'a pas pu être effacée.", error);
        }
        return;
    }

    const form = document.querySelector("[data-form-analytics]");
    if (!form) return;

    const storageKey = `nur-form-journey:${form.dataset.campaign}`;
    let visitId;
    try {
        const saved = JSON.parse(sessionStorage.getItem(storageKey) || "null");
        if (
            saved &&
            typeof saved.id === "string" &&
            Date.now() - saved.createdAt < 30 * 60 * 1000
        ) {
            visitId = saved.id;
        } else {
            visitId = crypto.randomUUID();
            sessionStorage.setItem(
                storageKey,
                JSON.stringify({ id: visitId, createdAt: Date.now() })
            );
        }
    } catch (error) {
        console.warn("Le suivi anonyme du formulaire est indisponible.", error);
        return;
    }

    const visitInput = form.querySelector("[data-analytics-visit-id]");
    const csrfToken = form.querySelector('[name="csrfmiddlewaretoken"]')?.value;
    if (!visitInput || !csrfToken) return;
    visitInput.value = visitId;

    let currentStep = Number(
        form.querySelector(".wizard-step:not([hidden])")?.dataset.step || 1
    );
    let requestQueue = Promise.resolve();
    let submitClickPending = false;

    const track = (event, step = currentStep, field, keepalive = false) => {
        const payload = { visit_id: visitId, event, step };
        if (field) payload.field = field;
        requestQueue = requestQueue
            .then(async () => {
                const response = await fetch(form.dataset.trackUrl, {
                    method: "POST",
                    credentials: "same-origin",
                    keepalive,
                    headers: {
                        "Content-Type": "application/json",
                        "X-CSRFToken": csrfToken,
                    },
                    body: JSON.stringify(payload),
                });
                if (!response.ok) {
                    throw new Error(`Suivi du formulaire : réponse ${response.status}.`);
                }
            })
            .catch((error) => {
                console.error("Impossible d'enregistrer une statistique anonyme.", error);
            });
        return requestQueue;
    };

    track("start", currentStep);
    track("step_view", currentStep);

    const initialErrorFields = new Set();
    form.querySelectorAll(".has-error").forEach((container) => {
        const control = container.querySelector(
            "input:not([type=hidden]), select, textarea"
        );
        const step = Number(container.closest(".wizard-step")?.dataset.step);
        if (control?.name && step && !initialErrorFields.has(control.name)) {
            initialErrorFields.add(control.name);
            track("validation_error", step, control.name);
        }
    });

    form.addEventListener("diagnostic:step-view", (event) => {
        currentStep = event.detail.step;
        track("step_view", currentStep);
    });

    form.addEventListener("diagnostic:validation-error", (event) => {
        track("validation_error", event.detail.step, event.detail.field);
    });

    form.querySelector("[data-next]")?.addEventListener(
        "click",
        () => track("continue", currentStep),
        { capture: true }
    );
    form.querySelector("[data-previous]")?.addEventListener(
        "click",
        () => track("back", currentStep),
        { capture: true }
    );
    form.querySelector("[data-submit]")?.addEventListener(
        "click",
        () => {
            submitClickPending = true;
            track("submit", currentStep);
        },
        { capture: true }
    );

    form.addEventListener("submit", (event) => {
        if (event.defaultPrevented) {
            submitClickPending = false;
            return;
        }
        if (!submitClickPending) track("submit", currentStep);
        submitClickPending = false;
    });

    form.addEventListener("click", (event) => {
        const control = event.target.closest(
            ".wizard-step input, .wizard-step select, .wizard-step textarea"
        );
        if (control?.name) track("field_click", currentStep, control.name);
    });

    form.addEventListener("focusin", (event) => {
        const control = event.target.closest(
            ".wizard-step input, .wizard-step select, .wizard-step textarea"
        );
        if (control?.name) track("field_focus", currentStep, control.name);
    });

    window.addEventListener("pagehide", () => {
        track("exit", currentStep, undefined, true);
    });
})();
