const itemForm = document.getElementById("itemForm");
const claimForm = document.getElementById("claimForm");
const itemList = document.getElementById("itemList");
const itemCount = document.getElementById("itemCount");
const claimItemSelect = document.getElementById("claimItemSelect");
const locationSelect = document.getElementById("locationSelect");
const itemFormTitle = document.getElementById("itemFormTitle");
const itemFormDescription = document.getElementById("itemFormDescription");
const itemSubmitButton = document.getElementById("itemSubmitButton");
const cancelEditButton = document.getElementById("cancelEditButton");
const modal = document.getElementById("detailModal");
const modalContent = document.getElementById("modalContent");
const closeModalBtn = document.getElementById("closeModalBtn");
const toast = document.getElementById("toast");
const DEFAULT_LOCATION_OPTIONS = [
  ...Array.from({ length: 10 }, (_, index) => `1학년 ${index + 1}반`),
  ...Array.from({ length: 10 }, (_, index) => `2학년 ${index + 1}반`),
  ...Array.from({ length: 10 }, (_, index) => `3학년 ${index + 1}반`),
  "다목적 교과실",
  "매점",
  "체육관",
  "급식실",
  "보건실",
];

let items = [];
let locationOptions = [...DEFAULT_LOCATION_OPTIONS];
let currentDetailId = null;
let editingItemId = null;

async function requestJson(url, options = {}) {
  const response = await fetch(url, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  });

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.error || "요청 처리 중 오류가 발생했습니다.");
  }
  return data;
}

function renderLocationOptions() {
  locationSelect.innerHTML = [
    '<option value="">위치를 선택하세요</option>',
    ...locationOptions.map(
      (location) => `<option value="${escapeHtml(location)}">${escapeHtml(location)}</option>`,
    ),
  ].join("");
}

function renderClaimItemOptions() {
  if (items.length === 0) {
    claimItemSelect.innerHTML = '<option value="">등록된 물품 없음</option>';
    return;
  }

  claimItemSelect.innerHTML = [
    '<option value="">물품을 선택하세요</option>',
    ...items.map(
      (item) =>
        `<option value="${item.id}">${escapeHtml(item.name)} | ${escapeHtml(item.location)}</option>`,
    ),
  ].join("");
}

function renderItems() {
  itemCount.textContent = `${items.length}건`;

  if (items.length === 0) {
    itemList.innerHTML =
      '<div class="empty-state">등록된 분실물이 없습니다. 위 폼에서 새 분실물을 추가하세요.</div>';
    renderClaimItemOptions();
    return;
  }

  itemList.innerHTML = items
    .map(
      (item) => `
        <article class="item-card" data-id="${item.id}">
          <span class="item-badge">${escapeHtml(item.category)}</span>
          <h3>${escapeHtml(item.name)}</h3>
          <p class="hero-copy">${escapeHtml(item.description)}</p>
          <div class="item-meta">
            <span>${escapeHtml(item.location)}</span>
            <span>${formatDate(item.found_date)}</span>
          </div>
        </article>
      `,
    )
    .join("");

  renderClaimItemOptions();
}

function setCreateMode() {
  editingItemId = null;
  itemFormTitle.textContent = "분실물 추가";
  itemFormDescription.textContent = "새로 접수된 분실물을 등록합니다.";
  itemSubmitButton.textContent = "분실물 등록";
  cancelEditButton.classList.add("hidden");
  itemForm.reset();
  renderLocationOptions();
}

function setEditMode(item) {
  editingItemId = item.id;
  itemFormTitle.textContent = "분실물 수정";
  itemFormDescription.textContent = "등록된 분실물 정보를 수정합니다.";
  itemSubmitButton.textContent = "분실물 수정";
  cancelEditButton.classList.remove("hidden");
  itemForm.elements.name.value = item.name;
  itemForm.elements.category.value = item.category;
  itemForm.elements.location.value = item.location;
  itemForm.elements.date.value = item.found_date;
  itemForm.elements.description.value = item.description;
}

async function loadLocations() {
  const data = await requestJson("/api/locations");
  locationOptions = data.locations;
  renderLocationOptions();
}

async function loadItems() {
  const data = await requestJson("/api/items");
  items = data.items;
  renderItems();
}

async function openDetail(itemId) {
  const data = await requestJson(`/api/items/${itemId}`);
  const item = data.item;
  currentDetailId = itemId;

  modalContent.innerHTML = `
    <div class="detail-grid">
      <span class="item-badge">${escapeHtml(item.category)}</span>
      <h2>${escapeHtml(item.name)}</h2>
      <div class="detail-row">
        <span class="detail-label">분실 위치</span>
        <strong>${escapeHtml(item.location)}</strong>
      </div>
      <div class="detail-row">
        <span class="detail-label">습득 날짜</span>
        <strong>${formatDate(item.found_date)}</strong>
      </div>
      <div class="detail-row">
        <span class="detail-label">상세 설명</span>
        <p>${escapeHtml(item.description)}</p>
      </div>
      <div class="detail-row">
        <span class="detail-label">신청 현황</span>
        <strong>${item.claim_count}건 접수됨</strong>
      </div>
      <div class="detail-actions">
        <button class="primary-btn" type="button" id="applyFromModal">이 물품 신청하기</button>
        <button class="secondary-btn" type="button" id="editFromModal">수정</button>
        <button class="secondary-btn danger-btn" type="button" id="deleteFromModal">제거</button>
        <button class="secondary-btn" type="button" data-close="true">닫기</button>
      </div>
    </div>
  `;

  document.getElementById("applyFromModal").addEventListener("click", () => {
    claimItemSelect.value = item.id;
    closeModal();
    claimForm.scrollIntoView({ behavior: "smooth", block: "start" });
  });

  document.getElementById("editFromModal").addEventListener("click", () => {
    setEditMode(item);
    closeModal();
    itemForm.scrollIntoView({ behavior: "smooth", block: "start" });
  });

  document.getElementById("deleteFromModal").addEventListener("click", async () => {
    const shouldDelete = window.confirm("이 분실물을 제거하시겠습니까?");
    if (!shouldDelete) {
      return;
    }

    try {
      await requestJson(`/api/items/${item.id}`, {
        method: "DELETE",
      });
      if (editingItemId === item.id) {
        setCreateMode();
      }
      closeModal();
      await loadItems();
      showToast("분실물이 제거되었습니다.");
    } catch (error) {
      showToast(error.message);
    }
  });

  modal.classList.remove("hidden");
  modal.setAttribute("aria-hidden", "false");
}

function closeModal() {
  currentDetailId = null;
  modal.classList.add("hidden");
  modal.setAttribute("aria-hidden", "true");
}

function showToast(message) {
  toast.textContent = message;
  toast.classList.remove("hidden");
  window.clearTimeout(showToast.timer);
  showToast.timer = window.setTimeout(() => {
    toast.classList.add("hidden");
  }, 2400);
}

function formatDate(value) {
  return new Intl.DateTimeFormat("ko-KR", {
    year: "numeric",
    month: "long",
    day: "numeric",
  }).format(new Date(value));
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

itemForm.addEventListener("submit", async (event) => {
  event.preventDefault();

  const formData = new FormData(itemForm);
  const payload = {
    name: formData.get("name").trim(),
    category: formData.get("category").trim(),
    location: formData.get("location"),
    date: formData.get("date"),
    description: formData.get("description").trim(),
  };

  try {
    const url = editingItemId ? `/api/items/${editingItemId}` : "/api/items";
    const method = editingItemId ? "PUT" : "POST";

    await requestJson(url, {
      method,
      body: JSON.stringify(payload),
    });
    const isEditMode = editingItemId !== null;
    setCreateMode();
    await loadItems();
    showToast(isEditMode ? "분실물이 수정되었습니다." : "분실물이 등록되었습니다.");
  } catch (error) {
    showToast(error.message);
  }
});

claimForm.addEventListener("submit", async (event) => {
  event.preventDefault();

  if (items.length === 0) {
    showToast("먼저 분실물을 등록하세요.");
    return;
  }

  const formData = new FormData(claimForm);
  const payload = {
    itemId: formData.get("itemId"),
    claimer: formData.get("claimer").trim(),
    contact: formData.get("contact").trim(),
    proof: formData.get("proof").trim(),
    message: formData.get("message").trim(),
  };

  try {
    await requestJson("/api/claims", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    claimForm.reset();
    renderClaimItemOptions();
    await loadItems();
    if (currentDetailId) {
      await openDetail(currentDetailId);
    }
    showToast("분실물 신청이 접수되었습니다.");
  } catch (error) {
    showToast(error.message);
  }
});

itemList.addEventListener("click", async (event) => {
  const card = event.target.closest(".item-card");
  if (!card) {
    return;
  }

  try {
    await openDetail(card.dataset.id);
  } catch (error) {
    showToast(error.message);
  }
});

modal.addEventListener("click", (event) => {
  if (event.target.dataset.close === "true") {
    closeModal();
  }
});

closeModalBtn.addEventListener("click", closeModal);
cancelEditButton.addEventListener("click", setCreateMode);

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !modal.classList.contains("hidden")) {
    closeModal();
  }
});

async function bootstrap() {
  setCreateMode();
  renderLocationOptions();

  try {
    await loadLocations();
  } catch (error) {
    locationOptions = [...DEFAULT_LOCATION_OPTIONS];
    renderLocationOptions();
  }

  try {
    await loadItems();
  } catch (error) {
    renderClaimItemOptions();
    itemList.innerHTML =
      '<div class="empty-state">서버 연결 후 분실물 목록을 불러올 수 있습니다.</div>';
    showToast("서버 연결에 실패했습니다.");
  }
}

bootstrap();
