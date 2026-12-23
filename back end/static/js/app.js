document.addEventListener("DOMContentLoaded", function () {
  // Login page role selector pills
  const rolePills = document.querySelectorAll(".role-pill[data-role]");
  const roleInput = document.getElementById("selectedRoleInput");
  if (rolePills.length && roleInput) {
    rolePills.forEach((pill) => {
      pill.addEventListener("click", function () {
        rolePills.forEach((p) => p.classList.remove("active"));
        this.classList.add("active");
        roleInput.value = this.getAttribute("data-role");
      });
    });
  }

  // Demo credential quick-fill buttons on Login page
  const demoButtons = document.querySelectorAll("[data-demo-user]");
  demoButtons.forEach((btn) => {
    btn.addEventListener("click", function () {
      const user = this.getAttribute("data-demo-user");
      const pass = this.getAttribute("data-demo-pass");
      const role = this.getAttribute("data-demo-role");
      const userField = document.getElementById("username");
      const passField = document.getElementById("password");
      if (userField) userField.value = user;
      if (passField) passField.value = pass;
      if (role && roleInput) {
        roleInput.value = role;
        rolePills.forEach((p) => {
          p.classList.toggle("active", p.getAttribute("data-role") === role);
        });
      }
    });
  });

  // Student Apply Form: Custom Purpose toggle + Intelligent Frontend Validation + Duplicate Check
  const purposeSelect = document.getElementById("purpose");
  const customPurposeGroup = document.getElementById("customPurposeGroup");
  const customPurposeInput = document.getElementById("custom_purpose");
  const registerInput = document.getElementById("register_number");
  const academicYearInput = document.getElementById("academic_year");
  const letterDetailsInput = document.getElementById("letter_details");
  const dupAlert = document.getElementById("duplicateWarningAlert");
  const dupText = document.getElementById("duplicateWarningText");
  const submitBtn = document.getElementById("submitApplicationBtn");

  function getEffectivePurpose() {
    if (!purposeSelect) return "";
    if (purposeSelect.value === "Other" && customPurposeInput) {
      return customPurposeInput.value.trim();
    }
    return purposeSelect.value.trim();
  }

  function toggleCustomPurpose() {
    if (!purposeSelect || !customPurposeGroup) return;
    if (purposeSelect.value === "Other") {
      customPurposeGroup.classList.remove("d-none");
      if (customPurposeInput) customPurposeInput.required = true;
    } else {
      customPurposeGroup.classList.add("d-none");
      if (customPurposeInput) customPurposeInput.required = false;
    }
  }

  async function checkDuplicateLive() {
    if (!registerInput || !academicYearInput || !dupAlert || !dupText) return;
    const reg = registerInput.value.trim().toUpperCase();
    const purpose = getEffectivePurpose();
    const acad = academicYearInput.value.trim();

    if (!reg || !purpose || !acad) {
      dupAlert.classList.add("d-none");
      if (submitBtn) submitBtn.disabled = false;
      return;
    }

    try {
      const url = `/student/api/check-duplicate?register_number=${encodeURIComponent(
        reg
      )}&purpose=${encodeURIComponent(purpose)}&academic_year=${encodeURIComponent(acad)}`;
      const res = await fetch(url);
      if (!res.ok) return;
      const data = await res.json();
      if (data.blocked) {
        dupText.textContent = data.message;
        dupAlert.classList.remove("d-none");
        if (submitBtn) submitBtn.disabled = true;
      } else {
        dupAlert.classList.add("d-none");
        if (submitBtn) submitBtn.disabled = false;
      }
    } catch (e) {
      // Fail gracefully; server-side validation still enforces the check
    }
  }

  if (purposeSelect) {
    toggleCustomPurpose();
    purposeSelect.addEventListener("change", function () {
      toggleCustomPurpose();
      checkDuplicateLive();
    });
  }
  if (customPurposeInput) {
    customPurposeInput.addEventListener("blur", checkDuplicateLive);
  }
  if (registerInput) {
    registerInput.addEventListener("blur", checkDuplicateLive);
  }
  if (academicYearInput) {
    academicYearInput.addEventListener("blur", checkDuplicateLive);
  }

  // Client-side Intelligent Error Detection before form submit
  const applyForm = document.getElementById("bonafideApplyForm");
  const clientErrorBox = document.getElementById("clientValidationErrors");
  if (applyForm && clientErrorBox) {
    applyForm.addEventListener("submit", function (event) {
      const errors = [];
      const reg = (registerInput?.value || "").trim().toUpperCase();
      const acad = (academicYearInput?.value || "").trim();
      const purpose = getEffectivePurpose();
      const details = (letterDetailsInput?.value || "").trim();

      if (!/^[A-Z0-9]{6,20}$/.test(reg) || !(/[A-Z]/.test(reg) && /[0-9]/.test(reg))) {
        errors.push(
          "Register Number must be 6-20 alphanumeric characters containing both letters and digits (e.g., 22CS101)."
        );
      }

      const yearMatch = /^(\d{4})-(\d{4})$/.exec(acad);
      if (!yearMatch || parseInt(yearMatch[2], 10) !== parseInt(yearMatch[1], 10) + 1) {
        errors.push("Academic Year must be in YYYY-YYYY format (e.g., 2025-2026).");
      }

      if (purpose.length < 4) {
        errors.push("Certificate Purpose must be at least 4 characters.");
      }

      if (details.length < 15) {
        errors.push("Required Letter Details must be at least 15 characters long.");
      }

      if (errors.length > 0) {
        event.preventDefault();
        clientErrorBox.innerHTML =
          "<strong>Please fix the following errors:</strong><ul class='mb-0 mt-1'>" +
          errors.map((e) => `<li>${e}</li>`).join("") +
          "</ul>";
        clientErrorBox.classList.remove("d-none");
        clientErrorBox.scrollIntoView({ behavior: "smooth", block: "center" });
      } else {
        clientErrorBox.classList.add("d-none");
      }
    });
  }
});
