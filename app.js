const itemForm = document.getElementById("itemForm");
const claimForm = document.getElementById("claimForm");
const lostReportForm = document.getElementById("lostReportForm");
const adminLoginForm = document.getElementById("adminLoginForm");
const itemList = document.getElementById("itemList");
const claimList = document.getElementById("claimList");
const lostReportList = document.getElementById("lostReportList");
const reviewItemList = document.getElementById("reviewItemList");
const itemCount = document.getElementById("itemCount");
const claimCount = document.getElementById("claimCount");
const lostReportCount = document.getElementById("lostReportCount");
const claimItemSelect = document.getElementById("claimItemSelect");
const locationSelect = document.getElementById("locationSelect");
const lostLocationSelect = document.getElementById("lostLocationSelect");
const itemFormTitle = document.getElementById("itemFormTitle");
const itemFormDescription = document.getElementById("itemFormDescription");
const itemSubmitButton = document.getElementById("itemSubmitButton");
const cancelEditButton = document.getElementById("cancelEditButton");
const itemImagePreview = document.getElementById("itemImagePreview");
const adminGuest = document.getElementById("adminGuest");
const adminContent = document.getElementById("adminContent");
const adminStatusText = document.getElementById("adminStatusText");
const adminLogoutButton = document.getElementById("adminLogoutButton");
const modal = document.getElementById("detailModal");
const modalContent = document.getElementById("modalContent");
const closeModalBtn = document.getElementById("closeModalBtn");
const toast = document.getElementById("toast");

const DEFAULT_LOCATION_OPTIONS = [
  ...Array.from({ length: 10 }, (_, index) => `1학년 ${index + 1}반`),
  ...Array.from({ length: 10 }, (_, index) => `2학년 ${index + 1}반`),
  ...Array.from({ length: 10 }, (_, index) => `3학년 ${index + 1}반`),
  "1학년 교무실",
  "2학년 교무실",
  "3학년 교무실",
  "1층 홈베이스",
  "2층 홈베이스",
  "3층 홈베이스",
  "4층 홈베이스",
  "과학실",
  "과학 준비실",
  "1층 학생 화장실",
  "2층 학생 화장실",
  "3층 학생 화장실",
  "4층 학생 화장실",
  "시청각실",
  "특수학급 1",
  "특수학급 2",
  "1층 탈의실",
  "2층 탈의실",
  "3층 탈의실",
  "4층 탈의실",
  "1층 소인수 학습실",
  "2층 소인수 학습실",
  "3층 소인수 학습실",
  "4층 소인수 학습실",
  "계단",
  "중앙로비",
  "1학년 상담실",
  "2학년 상담실",
  "3학년 상담실",
  "교과 준비실",
  "다목적 교과실",
  "매점",
  "체육관",
  "급식실",
  "보건실",
];

let items = [];
let reviewItems = [];
let locationOptions = [...DEFAULT_LOCATION_OPTIONS];
let currentDetailId = null;
let editingItemId = null;
let editingItemImagePath = null;
let adminToken = localStorage.getItem("lost-found-admin-token") || "";
let adminSummary = null;

async function requestJson(url, options = {}) {
  const nextOptions = { ...options };
  const nextHeaders = { ...(options.headers || {}) };
  const isFormData = nextOptions.body instanceof FormData;

  if (!isFormData && !nextHeaders["Content-Type"]) {
    nextHeaders["Content-Type"] = "application/json";
  }

  nextOptions.headers = nextHeaders;

  const response = await fetch(url, nextOptions);
  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    const error = new Error(data.error || "요청 처리 중 오류가 발생했습니다.");
    error.status = response.status;
    throw error;
  }

  return data;
}

function getAdminHeaders() {
  return adminToken ? { Authorization: `Bearer ${adminToken}` } : {};
}

function showToast(message) {
  toast.textContent = message;
  toast.classList.remove("hidden");
  window.clearTimeout(showToast.timer);
  showToast.timer = window.setTimeout(() => {
    toast.classList.add("hidden");
  }, 2600);
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function formatDate(value) {
  return new Intl.DateTimeFormat("ko-KR", {
    year: "numeric",
    month: "long",
    day: "numeric",
  }).format(new Date(value));
}

function formatDateTime(value) {
  return new Intl.DateTimeFormat("ko-KR", {
    year: "numeric",
    month: "long",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value));
}

function getItemStatusLabel(status) {
  if (status === "approved") {
    return "공개 중";
  }
  if (status === "rejected") {
    return "반려";
  }
  return "승인 대기";
}

function renderLocationOptions() {
  const optionsMarkup = [
    '<option value="">위치를 선택하세요</option>',
    ...locationOptions.map(
      (location) => `<option value="${escapeHtml(location)}">${escapeHtml(location)}</option>`,
    ),
  ].join("");

  locationSelect.innerHTML = optionsMarkup;
  lostLocationSelect.innerHTML = optionsMarkup;
}

function renderClaimItemOptions() {
  if (items.length === 0) {
    claimItemSelect.innerHTML = '<option value="">공개된 물품 없음</option>';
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

function buildImageMarkup(imagePath, altText, className) {
  if (!imagePath) {
    return `<div class="${className} image-placeholder">사진 없음</div>`;
  }

  return `<img class="${className}" src="${escapeHtml(imagePath)}" alt="${escapeHtml(altText)}" />`;
}

function renderItems() {
  if (items.length === 0) {
    itemList.innerHTML =
      '<div class="empty-state">공개 승인된 분실물이 없습니다. 새 등록 건은 관리자 승인 후 목록에 나타납니다.</div>';
    renderClaimItemOptions();
    return;
  }

  itemList.innerHTML = items
    .map(
      (item) => `
        <article class="item-card" data-id="${item.id}">
          ${buildImageMarkup(item.image_path, item.name, "item-image")}
          <div class="item-card-text">
            <span class="item-badge">${escapeHtml(item.category)}</span>
            <h3>${escapeHtml(item.name)}</h3>
            <p class="item-card-description">${escapeHtml(item.description)}</p>
            <div class="item-meta">
              <span>${escapeHtml(item.location)}</span>
              <span>${formatDate(item.found_date)}</span>
            </div>
          </div>
        </article>
      `,
    )
    .join("");

  renderClaimItemOptions();
}

function renderSummary(summary) {
  itemCount.textContent = `${summary.itemCount}건`;
  claimCount.textContent = `${summary.claimCount}건`;
  lostReportCount.textContent = `${summary.lostReportCount}건`;
}

function renderItemImagePreview() {
  if (!editingItemImagePath) {
    itemImagePreview.classList.add("hidden");
    itemImagePreview.innerHTML = "";
    return;
  }

  itemImagePreview.classList.remove("hidden");
  itemImagePreview.innerHTML = `
    <p>현재 등록된 사진</p>
    ${buildImageMarkup(editingItemImagePath, "현재 등록된 분실물 사진", "record-image")}
  `;
}

function setCreateMode() {
  editingItemId = null;
  editingItemImagePath = null;
  itemFormTitle.textContent = "분실물 추가";
  itemFormDescription.textContent = "새로 접수된 분실물을 등록합니다.";
  itemSubmitButton.textContent = "분실물 등록";
  cancelEditButton.classList.add("hidden");
  itemForm.reset();
  renderLocationOptions();
  renderItemImagePreview();
}

function setEditMode(item) {
  editingItemId = item.id;
  editingItemImagePath = item.image_path || null;
  itemFormTitle.textContent = "분실물 수정";
  itemFormDescription.textContent =
    "관리자 편집 모드입니다. 새 사진을 올리지 않으면 기존 사진이 유지됩니다.";
  itemSubmitButton.textContent = "분실물 수정";
  cancelEditButton.classList.remove("hidden");
  itemForm.elements.name.value = item.name;
  itemForm.elements.category.value = item.category;
  itemForm.elements.location.value = item.location;
  itemForm.elements.date.value = item.found_date;
  itemForm.elements.description.value = item.description;
  renderItemImagePreview();
}

function renderAdminState() {
  const isAdmin = Boolean(adminToken);
  adminGuest.classList.toggle("hidden", isAdmin);
  adminContent.classList.toggle("hidden", !isAdmin);
  adminStatusText.textContent = isAdmin
    ? adminSummary
      ? `관리자 로그인 상태입니다. 승인 대기 ${adminSummary.pendingItemCount}건, 반려 ${adminSummary.rejectedItemCount}건을 확인할 수 있습니다.`
      : "관리자 로그인 상태입니다. 승인 대기 항목과 신청 내역을 확인할 수 있습니다."
    : "";

  if (!isAdmin) {
    adminSummary = null;
    reviewItems = [];
    claimList.innerHTML = "";
    lostReportList.innerHTML = "";
    reviewItemList.innerHTML = "";
  }
}

function renderClaims(claims) {
  if (claims.length === 0) {
    claimList.innerHTML = '<div class="empty-state">접수된 신청이 없습니다.</div>';
    return;
  }

  claimList.innerHTML = claims
    .map(
      (claim) => `
        <article class="record-item">
          <div class="record-title">
            <strong>${escapeHtml(claim.item_name)}</strong>
            <span class="item-badge">${formatDateTime(claim.created_at)}</span>
          </div>
          <div class="record-meta">
            <span>신청자: ${escapeHtml(claim.claimer)}</span>
            <span>연락처: ${escapeHtml(claim.contact)}</span>
          </div>
          <div class="record-body">
            <p><strong>확인 정보</strong> ${escapeHtml(claim.proof)}</p>
            <p><strong>추가 메모</strong> ${escapeHtml(claim.message)}</p>
          </div>
        </article>
      `,
    )
    .join("");
}

function renderLostReports(reports) {
  if (reports.length === 0) {
    lostReportList.innerHTML = '<div class="empty-state">등록된 분실 신고가 없습니다.</div>';
    return;
  }

  lostReportList.innerHTML = reports
    .map(
      (report) => `
        <article class="record-item">
          ${buildImageMarkup(report.image_path, report.item_name, "record-image")}
          <div class="record-title">
            <strong>${escapeHtml(report.item_name)}</strong>
            <span class="item-badge">${formatDateTime(report.created_at)}</span>
          </div>
          <div class="record-meta">
            <span>${escapeHtml(report.student_id)} / ${escapeHtml(report.student_name)}</span>
            <span>${escapeHtml(report.location)}</span>
          </div>
          <div class="record-body">
            <p><strong>분실 날짜</strong> ${formatDate(report.lost_date)}</p>
            <p><strong>설명</strong> ${escapeHtml(report.description)}</p>
          </div>
        </article>
      `,
    )
    .join("");
}

function renderReviewItems(nextReviewItems) {
  reviewItems = nextReviewItems;

  if (reviewItems.length === 0) {
    reviewItemList.innerHTML =
      '<div class="empty-state">검토 대기 중이거나 반려된 분실물 등록이 없습니다.</div>';
    return;
  }

  reviewItemList.innerHTML = reviewItems
    .map(
      (item) => `
        <article class="record-item">
          ${buildImageMarkup(item.image_path, item.name, "record-image")}
          <div class="record-title">
            <strong>${escapeHtml(item.name)}</strong>
            <span class="item-badge status-${escapeHtml(item.status)}">${getItemStatusLabel(item.status)}</span>
          </div>
          <div class="record-meta">
            <span>${escapeHtml(item.category)}</span>
            <span>${escapeHtml(item.location)}</span>
            <span>${formatDate(item.found_date)}</span>
          </div>
          <div class="record-body">
            <p><strong>설명</strong> ${escapeHtml(item.description)}</p>
          </div>
          <div class="detail-actions">
            <button
              class="primary-btn"
              type="button"
              data-review-action="approve"
              data-id="${item.id}"
            >
              공개 승인
            </button>
            <button
              class="secondary-btn"
              type="button"
              data-review-action="reject"
              data-id="${item.id}"
            >
              반려
            </button>
            <button
              class="secondary-btn"
              type="button"
              data-review-action="edit"
              data-id="${item.id}"
            >
              수정
            </button>
            <button
              class="secondary-btn danger-btn"
              type="button"
              data-review-action="delete"
              data-id="${item.id}"
            >
              삭제
            </button>
          </div>
        </article>
      `,
    )
    .join("");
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

async function loadSummary() {
  const data = await requestJson("/api/summary");
  renderSummary(data.summary);
}

async function loadAdminDashboard() {
  const data = await requestJson("/api/admin/dashboard", {
    headers: getAdminHeaders(),
  });

  adminSummary = data.summary;
  renderAdminState();
  renderClaims(data.claims);
  renderLostReports(data.lostReports);
  renderReviewItems(data.reviewItems);
  renderSummary(data.summary);
}

async function refreshPublicData() {
  await Promise.all([loadItems(), loadSummary()]);
}

async function refreshAllData() {
  await refreshPublicData();
  if (adminToken) {
    try {
      await loadAdminDashboard();
    } catch (error) {
      if (error.status === 401) {
        adminToken = "";
        localStorage.removeItem("lost-found-admin-token");
        renderAdminState();
        showToast("관리자 인증이 만료되었습니다. 다시 로그인하세요.");
      }
    }
  }
}

async function openDetail(itemId) {
  const data = await requestJson(`/api/items/${itemId}`, {
    headers: adminToken ? getAdminHeaders() : {},
  });
  const item = data.item;
  const adminActions = adminToken
    ? `
        <button class="secondary-btn" type="button" id="editFromModal">수정</button>
        <button class="secondary-btn danger-btn" type="button" id="deleteFromModal">제거</button>
      `
    : "";

  currentDetailId = itemId;
  modalContent.innerHTML = `
    <div class="detail-grid">
      ${buildImageMarkup(item.image_path, item.name, "detail-image")}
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
      <div class="detail-row">
        <span class="detail-label">안내</span>
        <p>신청자 이름, 연락처, 메모는 관리자 확인 센터에서만 조회할 수 있습니다.</p>
      </div>
      ${
        adminToken
          ? `
            <div class="detail-row">
              <span class="detail-label">공개 상태</span>
              <strong>${getItemStatusLabel(item.status)}</strong>
            </div>
          `
          : ""
      }
      <div class="detail-actions">
        <button class="primary-btn" type="button" id="applyFromModal">이 물품 신청하기</button>
        ${adminActions}
        <button class="secondary-btn" type="button" data-close="true">닫기</button>
      </div>
    </div>
  `;

  document.getElementById("applyFromModal").addEventListener("click", () => {
    claimItemSelect.value = item.id;
    closeModal();
    claimForm.scrollIntoView({ behavior: "smooth", block: "start" });
  });

  if (adminToken) {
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
          headers: getAdminHeaders(),
        });
        if (editingItemId === item.id) {
          setCreateMode();
        }
        closeModal();
        await refreshAllData();
        showToast("분실물이 제거되었습니다.");
      } catch (error) {
        if (error.status === 401) {
          adminToken = "";
          localStorage.removeItem("lost-found-admin-token");
          renderAdminState();
        }
        showToast(error.message);
      }
    });
  }

  modal.classList.remove("hidden");
  modal.setAttribute("aria-hidden", "false");
}

function closeModal() {
  currentDetailId = null;
  modal.classList.add("hidden");
  modal.setAttribute("aria-hidden", "true");
}

itemForm.addEventListener("submit", async (event) => {
  event.preventDefault();

  const formData = new FormData(itemForm);

  try {
    if (editingItemId) {
      await requestJson(`/api/items/${editingItemId}`, {
        method: "PUT",
        headers: getAdminHeaders(),
        body: formData,
      });
    } else {
      await requestJson("/api/items", {
        method: "POST",
        body: formData,
      });
    }

    const editMode = Boolean(editingItemId);
    setCreateMode();
    await refreshAllData();
    showToast(
      editMode
        ? "분실물이 수정되었습니다."
        : "분실물이 접수되었습니다. 관리자 승인 후 공개됩니다.",
    );
  } catch (error) {
    if (error.status === 401) {
      adminToken = "";
      localStorage.removeItem("lost-found-admin-token");
      renderAdminState();
      setCreateMode();
    }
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
    await refreshAllData();
    showToast("분실물 신청이 접수되었습니다.");
  } catch (error) {
    showToast(error.message);
  }
});

lostReportForm.addEventListener("submit", async (event) => {
  event.preventDefault();

  const formData = new FormData(lostReportForm);

  try {
    await requestJson("/api/lost-reports", {
      method: "POST",
      body: formData,
    });
    lostReportForm.reset();
    await refreshAllData();
    showToast("분실 신고가 등록되었습니다.");
  } catch (error) {
    showToast(error.message);
  }
});

adminLoginForm.addEventListener("submit", async (event) => {
  event.preventDefault();

  const formData = new FormData(adminLoginForm);
  const password = formData.get("password").trim();

  try {
    const data = await requestJson("/api/admin/login", {
      method: "POST",
      body: JSON.stringify({ password }),
    });
    adminToken = data.token;
    localStorage.setItem("lost-found-admin-token", adminToken);
    adminLoginForm.reset();
    renderAdminState();
    await loadAdminDashboard();
    showToast("관리자 로그인이 완료되었습니다.");
  } catch (error) {
    showToast(error.message);
  }
});

adminLogoutButton.addEventListener("click", () => {
  adminToken = "";
  localStorage.removeItem("lost-found-admin-token");
  renderAdminState();
  setCreateMode();
  showToast("관리자 로그아웃되었습니다.");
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

reviewItemList.addEventListener("click", async (event) => {
  const button = event.target.closest("[data-review-action]");
  if (!button) {
    return;
  }

  const itemId = button.dataset.id;
  const action = button.dataset.reviewAction;
  const item = reviewItems.find((entry) => entry.id === itemId);

  if (!item) {
    return;
  }

  try {
    if (action === "edit") {
      setEditMode(item);
      itemForm.scrollIntoView({ behavior: "smooth", block: "start" });
      return;
    }

    if (action === "delete") {
      const shouldDelete = window.confirm("이 등록 항목을 삭제하시겠습니까?");
      if (!shouldDelete) {
        return;
      }

      await requestJson(`/api/items/${itemId}`, {
        method: "DELETE",
        headers: getAdminHeaders(),
      });

      if (editingItemId === itemId) {
        setCreateMode();
      }

      await refreshAllData();
      showToast("등록 항목이 삭제되었습니다.");
      return;
    }

    const nextStatus = action === "approve" ? "approved" : "rejected";
    await requestJson(`/api/items/${itemId}/status`, {
      method: "POST",
      headers: getAdminHeaders(),
      body: JSON.stringify({ status: nextStatus }),
    });
    await refreshAllData();
    showToast(
      nextStatus === "approved"
        ? "분실물이 공개 목록에 반영되었습니다."
        : "분실물 등록이 반려되었습니다.",
    );
  } catch (error) {
    if (error.status === 401) {
      adminToken = "";
      localStorage.removeItem("lost-found-admin-token");
      renderAdminState();
      setCreateMode();
    }
    showToast(error.message);
  }
});

cancelEditButton.addEventListener("click", setCreateMode);
closeModalBtn.addEventListener("click", closeModal);

modal.addEventListener("click", (event) => {
  if (event.target.dataset.close === "true") {
    closeModal();
  }
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !modal.classList.contains("hidden")) {
    closeModal();
  }
});

async function bootstrap() {
  setCreateMode();
  renderAdminState();
  renderLocationOptions();
  renderClaimItemOptions();

  try {
    await loadLocations();
  } catch (error) {
    locationOptions = [...DEFAULT_LOCATION_OPTIONS];
    renderLocationOptions();
  }

  try {
    await refreshPublicData();
  } catch (error) {
    itemList.innerHTML =
      '<div class="empty-state">서버 연결 후 승인된 분실물 목록을 불러올 수 있습니다.</div>';
    showToast("서버 연결에 실패했습니다.");
  }

  if (adminToken) {
    try {
      await loadAdminDashboard();
    } catch (error) {
      adminToken = "";
      localStorage.removeItem("lost-found-admin-token");
      renderAdminState();
      showToast("관리자 인증이 만료되었습니다. 다시 로그인하세요.");
    }
  }
}

bootstrap();
