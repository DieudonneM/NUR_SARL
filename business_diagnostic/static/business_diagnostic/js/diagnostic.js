(() => {
    const form = document.querySelector("[data-wizard]");
    if (!form) return;

    const steps = [...form.querySelectorAll(".wizard-step")];
    const back = form.querySelector("[data-previous]");
    const next = form.querySelector("[data-next]");
    const submit = form.querySelector("[data-submit]");
    const label = form.querySelector("[data-step-label]");
    const progress = form.querySelector("[data-progress-bar]");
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
        progress.style.width = `${((activeStep + 1) / steps.length) * 100}%`;
    };

    next.addEventListener("click", () => {
        const controls = [...steps[activeStep].querySelectorAll("input, select, textarea")];
        const invalid = controls.find((control) => !control.checkValidity());
        if (invalid) {
            invalid.reportValidity();
            return;
        }
        showStep(Math.min(activeStep + 1, steps.length - 1));
        form.scrollIntoView({ behavior: "smooth", block: "start" });
    });

    back.addEventListener("click", () => {
        showStep(Math.max(activeStep - 1, 0));
        form.scrollIntoView({ behavior: "smooth", block: "start" });
    });

    showStep(activeStep);
})();
