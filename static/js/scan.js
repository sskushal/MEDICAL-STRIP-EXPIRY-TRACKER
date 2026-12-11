/**
 * Scan Medicine Page Script:
 * - File drag & drop / file picker (JPG, JPEG, PNG)
 * - Live Camera capture via MediaDevices API
 * - Asynchronous /api/scan call for OpenCV + EasyOCR extraction
 * - Interactive verification & correction form
 */
document.addEventListener("DOMContentLoaded", () => {
  const dropzone = document.getElementById("uploadDropzone");
  const fileInput = document.getElementById("medicineFileInput");
  const scanBtn = document.getElementById("runOcrBtn");
  const scanSpinner = document.getElementById("ocrLoadingSpinner");
  const previewOriginal = document.getElementById("previewOriginalImg");
  const previewProcessed = document.getElementById("previewProcessedImg");
  const previewPlaceholder = document.getElementById("previewPlaceholder");
  const previewTabs = document.getElementById("previewTabsWrap");
  const statusAlert = document.getElementById("ocrResultAlert");
  const candidatesContainer = document.getElementById("dateCandidatesContainer");
  const rawTextPre = document.getElementById("rawOcrText");

  // Form inputs
  const medNameInput = document.getElementById("scanMedName");
  const mfgInput = document.getElementById("scanMfgDate");
  const expInput = document.getElementById("scanExpDate");
  const batchInput = document.getElementById("scanBatchNumber");
  const imagePathInput = document.getElementById("scanImagePath");

  // Camera elements
  const startCameraBtn = document.getElementById("startCameraBtn");
  const capturePhotoBtn = document.getElementById("capturePhotoBtn");
  const stopCameraBtn = document.getElementById("stopCameraBtn");
  const cameraVideo = document.getElementById("cameraVideo");
  const cameraCanvas = document.getElementById("cameraCanvas");
  const cameraError = document.getElementById("cameraErrorMsg");

  let selectedFile = null;
  let capturedDataUrl = "";
  let cameraStream = null;

  function showStatus(type, htmlContent) {
    if (!statusAlert) return;
    statusAlert.className = `alert alert-${type} mb-3`;
    statusAlert.innerHTML = htmlContent;
    statusAlert.classList.remove("d-none");
  }

  function setPreviewImage(src) {
    if (!previewOriginal) return;
    previewOriginal.src = src;
    previewOriginal.classList.remove("d-none");
    if (previewPlaceholder) previewPlaceholder.classList.add("d-none");
    if (previewTabs) previewTabs.classList.remove("d-none");
  }

  function handleFileSelection(file) {
    if (!file) return;
    const validTypes = ["image/jpeg", "image/png", "image/jpg"];
    const ext = file.name.split(".").pop().toLowerCase();
    if (!validTypes.includes(file.type) && !["jpg", "jpeg", "png"].includes(ext)) {
      showStatus("danger", "Unsupported file type. Please choose a <strong>JPG, JPEG, or PNG</strong> image.");
      return;
    }
    selectedFile = file;
    capturedDataUrl = "";
    const reader = new FileReader();
    reader.onload = (e) => {
      setPreviewImage(e.target.result);
    };
    reader.readAsDataURL(file);
    if (scanBtn) scanBtn.disabled = false;
    if (statusAlert) statusAlert.classList.add("d-none");
  }

  if (dropzone && fileInput) {
    dropzone.addEventListener("click", () => fileInput.click());
    dropzone.addEventListener("dragover", (e) => {
      e.preventDefault();
      dropzone.classList.add("dragover");
    });
    dropzone.addEventListener("dragleave", () => {
      dropzone.classList.remove("dragover");
    });
    dropzone.addEventListener("drop", (e) => {
      e.preventDefault();
      dropzone.classList.remove("dragover");
      if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
        handleFileSelection(e.dataTransfer.files[0]);
      }
    });
    fileInput.addEventListener("change", () => {
      if (fileInput.files && fileInput.files.length > 0) {
        handleFileSelection(fileInput.files[0]);
      }
    });
  }

  // Sample test images loader (fetches real PNG/JPG and passes to standard OCR flow)
  document.querySelectorAll(".sample-strip-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const url = btn.getAttribute("data-sample-url");
      const filename = btn.getAttribute("data-sample-name") || "sample_strip.png";
      try {
        const res = await fetch(url);
        const blob = await res.blob();
        const file = new File([blob], filename, { type: blob.type || "image/png" });
        handleFileSelection(file);
        showStatus("info", `Loaded sample image <strong>${filename}</strong>. Click <strong>Extract Details with OCR</strong> to run OpenCV + OCR.`);
      } catch (err) {
        showStatus("danger", `Failed to load sample image: ${err.message}`);
      }
    });
  });

  // Camera Handling
  function stopCamera() {
    if (cameraStream) {
      cameraStream.getTracks().forEach((t) => t.stop());
      cameraStream = null;
    }
    if (cameraVideo) {
      cameraVideo.srcObject = null;
      cameraVideo.classList.add("d-none");
    }
    if (capturePhotoBtn) capturePhotoBtn.classList.add("d-none");
    if (stopCameraBtn) stopCameraBtn.classList.add("d-none");
    if (startCameraBtn) startCameraBtn.classList.remove("d-none");
  }

  if (startCameraBtn) {
    startCameraBtn.addEventListener("click", async () => {
      if (cameraError) cameraError.classList.add("d-none");
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        if (cameraError) {
          cameraError.textContent = "Camera capture is not supported in this browser/context. Please upload an image instead.";
          cameraError.classList.remove("d-none");
        }
        return;
      }
      try {
        cameraStream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: "environment", width: { ideal: 1280 }, height: { ideal: 720 } },
        });
        cameraVideo.srcObject = cameraStream;
        cameraVideo.classList.remove("d-none");
        startCameraBtn.classList.add("d-none");
        capturePhotoBtn.classList.remove("d-none");
        stopCameraBtn.classList.remove("d-none");
      } catch (err) {
        if (cameraError) {
          cameraError.textContent = `Unable to access camera (${err.message}). Please allow camera permission or upload an image.`;
          cameraError.classList.remove("d-none");
        }
      }
    });
  }

  if (capturePhotoBtn) {
    capturePhotoBtn.addEventListener("click", () => {
      if (!cameraVideo || !cameraCanvas) return;
      cameraCanvas.width = cameraVideo.videoWidth || 1280;
      cameraCanvas.height = cameraVideo.videoHeight || 720;
      const ctx = cameraCanvas.getContext("2d");
      ctx.drawImage(cameraVideo, 0, 0, cameraCanvas.width, cameraCanvas.height);
      capturedDataUrl = cameraCanvas.toDataURL("image/png");
      selectedFile = null;
      setPreviewImage(capturedDataUrl);
      if (scanBtn) scanBtn.disabled = false;
      stopCamera();
      showStatus("info", "Photo captured! Click <strong>Extract Details with OCR</strong> to process the image.");
    });
  }

  if (stopCameraBtn) {
    stopCameraBtn.addEventListener("click", stopCamera);
  }

  // Run OCR Extraction
  if (scanBtn) {
    scanBtn.addEventListener("click", async () => {
      if (!selectedFile && !capturedDataUrl) {
        showStatus("warning", "Please upload an image or capture a photo first.");
        return;
      }

      const formData = new FormData();
      if (selectedFile) {
        formData.append("image", selectedFile);
      } else if (capturedDataUrl) {
        formData.append("camera_image", capturedDataUrl);
      }

      scanBtn.disabled = true;
      if (scanSpinner) scanSpinner.classList.remove("d-none");
      showStatus("info", '<i class="bi bi-cpu me-2"></i>Preprocessing image with OpenCV and running OCR...');

      try {
        const resp = await fetch("/api/scan", {
          method: "POST",
          body: formData,
        });
        const data = await resp.json();

        if (!resp.ok || !data.ok) {
          showStatus("danger", data.error || "Failed to process image.");
          return;
        }

        const ext = data.extracted || {};
        if (imagePathInput) imagePathInput.value = data.image_path || "";
        if (previewOriginal && data.image_url) previewOriginal.src = data.image_url;
        if (previewProcessed && data.preview_url) {
          previewProcessed.src = data.preview_url;
          previewProcessed.classList.remove("d-none");
        }

        if (medNameInput) medNameInput.value = ext.medicine_name || "";
        if (mfgInput) mfgInput.value = ext.manufacturing_date || "";
        if (expInput) expInput.value = ext.expiry_date || "";
        if (batchInput) batchInput.value = ext.batch_number || "";
        if (rawTextPre) rawTextPre.textContent = ext.raw_text || "(No text detected)";

        // Render clickable candidate dates so user can quickly pick if OCR swapped MFG/EXP
        if (candidatesContainer) {
          candidatesContainer.innerHTML = "";
          const candidates = ext.date_candidates || [];
          if (candidates.length > 0) {
            const label = document.createElement("div");
            label.className = "small text-muted mb-1";
            label.textContent = "Detected date candidates (click to assign as Expiry Date):";
            candidatesContainer.appendChild(label);

            candidates.forEach((cand) => {
              const btn = document.createElement("button");
              btn.type = "button";
              btn.className = "btn btn-sm btn-outline-primary me-1 mb-1";
              btn.textContent = `${cand.raw} → ${cand.iso}`;
              btn.addEventListener("click", () => {
                if (expInput) expInput.value = cand.iso;
              });
              candidatesContainer.appendChild(btn);
            });
          }
        }

        const warnings = ext.warnings || [];
        if (ext.needs_verification || warnings.length > 0) {
          const warnHtml = warnings.length
            ? `<ul class="mb-0 mt-1 ps-3">${warnings.map((w) => `<li>${w}</li>`).join("")}</ul>`
            : "";
          showStatus(
            "warning",
            `<strong>Verification Recommended</strong> (OCR Confidence: ${ext.ocr_confidence || 0}%). Please review and correct any fields below before saving.${warnHtml}`
          );
        } else {
          showStatus(
            "success",
            `<strong>OCR Extraction Complete!</strong> (Confidence: ${ext.ocr_confidence || 0}%). Please confirm the details below and click Save.`
          );
        }
      } catch (err) {
        showStatus("danger", `Network or server error during OCR scan: ${err.message}`);
      } finally {
        scanBtn.disabled = false;
        if (scanSpinner) scanSpinner.classList.add("d-none");
      }
    });
  }
});
