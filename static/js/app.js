/**
 * Global UI scripts for MedTrack AI (Modals, Password Toggles, Confirmations)
 */
document.addEventListener("DOMContentLoaded", () => {
  // Password visibility toggles
  document.querySelectorAll("[data-toggle-password]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetId = btn.getAttribute("data-toggle-password");
      const input = document.getElementById(targetId);
      if (!input) return;
      const isHidden = input.type === "password";
      input.type = isHidden ? "text" : "password";
      const icon = btn.querySelector("i");
      if (icon) {
        icon.className = isHidden ? "bi bi-eye-slash" : "bi bi-eye";
      }
    });
  });

  // Populate Edit Medicine Modal dynamically
  const editModal = document.getElementById("editMedicineModal");
  if (editModal) {
    editModal.addEventListener("show.bs.modal", (event) => {
      const button = event.relatedTarget;
      if (!button) return;
      const id = button.getAttribute("data-id");
      const name = button.getAttribute("data-name") || "";
      const mfg = button.getAttribute("data-mfg") || "";
      const exp = button.getAttribute("data-exp") || "";
      const batch = button.getAttribute("data-batch") || "";
      const notes = button.getAttribute("data-notes") || "";
      const nextPage = button.getAttribute("data-next") || "inventory";

      const form = document.getElementById("editMedicineForm");
      form.action = `/medicine/${id}/edit`;
      document.getElementById("editMedicineName").value = name;
      document.getElementById("editMfgDate").value = mfg;
      document.getElementById("editExpDate").value = exp;
      document.getElementById("editBatchNumber").value = batch;
      document.getElementById("editNotes").value = notes;
      const nextInput = document.getElementById("editNextPage");
      if (nextInput) nextInput.value = nextPage;
    });
  }

  // Populate View Medicine Details Modal dynamically
  const viewModal = document.getElementById("viewMedicineModal");
  if (viewModal) {
    viewModal.addEventListener("show.bs.modal", (event) => {
      const button = event.relatedTarget;
      if (!button) return;
      document.getElementById("viewMedName").textContent = button.getAttribute("data-name") || "—";
      document.getElementById("viewMedMfg").textContent = button.getAttribute("data-mfg") || "Not recorded";
      document.getElementById("viewMedExp").textContent = button.getAttribute("data-exp") || "—";
      document.getElementById("viewMedBatch").textContent = button.getAttribute("data-batch") || "N/A";
      document.getElementById("viewMedStatus").textContent =
        `${button.getAttribute("data-status") || ""} (${button.getAttribute("data-detail") || ""})`;
      document.getElementById("viewMedNotes").textContent = button.getAttribute("data-notes") || "No notes";

      const imgUrl = button.getAttribute("data-image-url") || "";
      const imgWrap = document.getElementById("viewMedImageWrap");
      const imgEl = document.getElementById("viewMedImage");
      const noImgEl = document.getElementById("viewMedNoImage");
      if (imgUrl) {
        imgEl.src = imgUrl;
        imgWrap.classList.remove("d-none");
        noImgEl.classList.add("d-none");
      } else {
        imgEl.removeAttribute("src");
        imgWrap.classList.add("d-none");
        noImgEl.classList.remove("d-none");
      }
    });
  }

  // Populate Delete Confirmation Modal dynamically
  const deleteModal = document.getElementById("deleteMedicineModal");
  if (deleteModal) {
    deleteModal.addEventListener("show.bs.modal", (event) => {
      const button = event.relatedTarget;
      if (!button) return;
      const id = button.getAttribute("data-id");
      const name = button.getAttribute("data-name") || "this medicine";
      const nextPage = button.getAttribute("data-next") || "inventory";
      document.getElementById("deleteMedicineForm").action = `/medicine/${id}/delete`;
      document.getElementById("deleteMedName").textContent = name;
      const nextInput = document.getElementById("deleteNextPage");
      if (nextInput) nextInput.value = nextPage;
    });
  }
});
