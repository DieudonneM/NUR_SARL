(() => {
    const form = document.querySelector("[data-wizard]");
    if (!form) return;

    const steps = [...form.querySelectorAll(".wizard-step")];
    const back = form.querySelector("[data-previous]");
    const next = form.querySelector("[data-next]");
    const submit = form.querySelector("[data-submit]");
    const label = form.querySelector("[data-step-label]");
    const progressTrack = form.querySelector(".wizard-progress-track");
    const progress = form.querySelector("[data-progress-bar]");
    const reportInvalid = (invalid) => {
        invalid.reportValidity();
        form.dispatchEvent(
            new CustomEvent("diagnostic:validation-error", {
                detail: { step: activeStep + 1, field: invalid.name },
            })
        );
    };
    let activeStep = Math.max(
        0,
        steps.findIndex((step) => step.querySelector(".has-error"))
    );

    const showStep = (index) => {
        activeStep = index;
        steps.forEach((step, stepIndex) => {
            step.hidden = stepIndex !== activeStep;
        });
        back.hidden = activeStep === 0;
        next.hidden = activeStep === steps.length - 1;
        submit.hidden = activeStep !== steps.length - 1;
        label.textContent = `Étape ${activeStep + 1} sur ${steps.length}`;
        progressTrack.setAttribute("aria-valuenow", String(activeStep + 1));
        progress.style.width = `${((activeStep + 1) / steps.length) * 100}%`;
    };

    const focusActiveStep = () => {
        const legend = steps[activeStep].querySelector("legend");
        legend.focus({ preventScroll: true });
        legend.scrollIntoView({
            behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches
                ? "auto"
                : "smooth",
            block: "center",
        });
    };

    next.addEventListener("click", () => {
        const controls = [...steps[activeStep].querySelectorAll("input, select, textarea")];
        const invalid = controls.find((control) => !control.checkValidity());
        if (invalid) {
            reportInvalid(invalid);
            return;
        }
        showStep(Math.min(activeStep + 1, steps.length - 1));
        form.dispatchEvent(
            new CustomEvent("diagnostic:step-view", {
                detail: { step: activeStep + 1 },
            })
        );
        focusActiveStep();
    });

    back.addEventListener("click", () => {
        showStep(Math.max(activeStep - 1, 0));
        form.dispatchEvent(
            new CustomEvent("diagnostic:step-view", {
                detail: { step: activeStep + 1 },
            })
        );
        focusActiveStep();
    });

    form.addEventListener("submit", (event) => {
        const controls = [...steps[activeStep].querySelectorAll("input, select, textarea")];
        const invalid = controls.find((control) => !control.checkValidity());
        if (invalid) {
            event.preventDefault();
            reportInvalid(invalid);
        }
    });

    showStep(activeStep);
})();
