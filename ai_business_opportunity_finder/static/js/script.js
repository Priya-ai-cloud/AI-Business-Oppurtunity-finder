/**
 * Client-side interactivity for AI Business Opportunity Finder:
 * - Mobile sidebar toggle
 * - Show/hide password toggles
 * - Analyzer loading overlay and quick example presets
 */

document.addEventListener("DOMContentLoaded", () => {
    initSidebarToggle();
    initPasswordToggles();
    initSignupValidation();
    initAnalyzerForm();
    initExampleChips();
});

/**
 * Toggle the responsive sidebar on mobile viewports.
 */
function initSidebarToggle() {
    const toggleBtn = document.getElementById("sidebarToggleBtn");
    const sidebar = document.getElementById("appSidebar");
    const backdrop = document.getElementById("sidebarBackdrop");

    if (!toggleBtn || !sidebar || !backdrop) return;

    const closeSidebar = () => {
        sidebar.classList.remove("open");
        backdrop.classList.remove("open");
    };

    toggleBtn.addEventListener("click", () => {
        sidebar.classList.toggle("open");
        backdrop.classList.toggle("open");
    });

    backdrop.addEventListener("click", closeSidebar);
}

/**
 * Enable eye-icon toggles to show/hide password inputs on Login and Signup pages.
 */
function initPasswordToggles() {
    const toggleButtons = document.querySelectorAll("[data-toggle-password]");
    toggleButtons.forEach((button) => {
        button.addEventListener("click", () => {
            const targetId = button.getAttribute("data-toggle-password");
            const input = document.getElementById(targetId);
            const icon = button.querySelector("i");

            if (!input) return;

            const isHidden = input.type === "password";
            input.type = isHidden ? "text" : "password";

            if (icon) {
                icon.classList.toggle("bi-eye", !isHidden);
                icon.classList.toggle("bi-eye-slash", isHidden);
            }
        });
    });
}

/**
 * Provide instant password-match feedback on the Signup form before submit.
 */
function initSignupValidation() {
    const signupForm = document.getElementById("signupForm");
    if (!signupForm) return;

    const passwordInput = document.getElementById("password");
    const confirmInput = document.getElementById("confirm_password");
    const feedback = document.getElementById("passwordMatchFeedback");

    if (!passwordInput || !confirmInput || !feedback) return;

    const checkMatch = () => {
        if (!confirmInput.value) {
            feedback.textContent = "";
            return true;
        }
        if (passwordInput.value !== confirmInput.value) {
            feedback.textContent = "Passwords do not match.";
            feedback.className = "form-text text-danger mt-1";
            return false;
        }
        feedback.textContent = "Passwords match.";
        feedback.className = "form-text text-success mt-1";
        return true;
    };

    passwordInput.addEventListener("input", checkMatch);
    confirmInput.addEventListener("input", checkMatch);

    signupForm.addEventListener("submit", (event) => {
        if (!checkMatch()) {
            event.preventDefault();
            confirmInput.focus();
        }
    });
}

/**
 * Show the loading animation while Gemini analyzes the submitted activity.
 */
function initAnalyzerForm() {
    const analyzerForm = document.getElementById("analyzerForm");
    const loadingOverlay = document.getElementById("loadingOverlay");

    if (!analyzerForm || !loadingOverlay) return;

    analyzerForm.addEventListener("submit", (event) => {
        if (!analyzerForm.checkValidity()) {
            event.preventDefault();
            analyzerForm.reportValidity();
            return;
        }

        const submitButton = document.getElementById("analyzeSubmitBtn");
        if (submitButton) {
            submitButton.disabled = true;
            submitButton.innerHTML =
                '<span class="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true"></span>Analyzing...';
        }
        loadingOverlay.classList.add("active");
    });
}

/**
 * Populate the Opportunity Analyzer form with helpful sample scenarios when clicked.
 */
function initExampleChips() {
    const chips = document.querySelectorAll("[data-example-dept]");
    if (!chips.length) return;

    const deptSelect = document.getElementById("department");
    const activityInput = document.getElementById("business_activity");
    const problemInput = document.getElementById("business_problem");
    const processInput = document.getElementById("current_process");

    chips.forEach((chip) => {
        chip.addEventListener("click", () => {
            if (deptSelect) deptSelect.value = chip.dataset.exampleDept || "";
            if (activityInput) activityInput.value = chip.dataset.exampleActivity || "";
            if (problemInput) problemInput.value = chip.dataset.exampleProblem || "";
            if (processInput) processInput.value = chip.dataset.exampleProcess || "";
        });
    });
}
