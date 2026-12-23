const $ = (id) => document.getElementById(id);

let adminMap = null;
let adminMarkers = null;
let detailMap = null;
let detailMarker = null;
let activeReportId = null;

const WORLD_BOUNDS = [[-90, -180], [90, 180]];
const DEFAULT_MAP_CENTER = [55.751, 37.618];
const DEFAULT_MAP_ZOOM = 10;

function showError(message) {
  $("error").textContent = message;
  $("error").hidden = false;
}

function clearError() {
  $("error").hidden = true;
}

function formatDate(value) {
  return new Date(value).toLocaleString("ru-RU");
}

function statusLabel(status) {
  return ({
    new: "Новая",
    in_progress: "В работе",
    resolved: "Решена",
    rejected: "Отклонена"
  })[status] || status;
}

function photoUrl(path) {
  if (!path) return "";
  return path.startsWith("http") || path.startsWith("/") ? path : "/" + path;
}

async function request(path, options = {}) {
  const response = await fetch(path, options);
  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const data = await response.json();
      if (data.detail) detail = data.detail;
    } catch (_) {
      // Keep the HTTP status when the response is not JSON.
    }
    throw new Error(detail);
  }
  if (response.status === 204) return null;
  return response.json();
}

async function loadStats() {
  const data = await request("/api/admin/stats");
  $("total").textContent = data.total;
  $("new").textContent = data.new;
  $("in-progress").textContent = data.in_progress;
  $("resolved").textContent = data.resolved;
}

function escapeHtml(value) {
  const div = document.createElement("div");
  div.textContent = value ?? "";
  return div.innerHTML;
}

function initializeAdminMap() {
  if (adminMap) return;
  if (typeof L === "undefined") {
    showError("Библиотека карты не загрузилась. Обновите страницу.");
    return;
  }

  adminMap = L.map("admin-map", {
    zoomControl: true,
    worldCopyJump: false,
    maxBounds: WORLD_BOUNDS,
    maxBoundsViscosity: 1.0
  }).setView(DEFAULT_MAP_CENTER, DEFAULT_MAP_ZOOM);

  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    noWrap: true,
    attribution: "&copy; OpenStreetMap contributors"
  }).addTo(adminMap);

  adminMarkers = L.layerGroup().addTo(adminMap);
  window.setTimeout(() => adminMap.invalidateSize(true), 100);
}

function renderAdminMap(reports) {
  initializeAdminMap();
  if (!adminMap || !adminMarkers) return;

  adminMarkers.clearLayers();
  const bounds = [];

  for (const report of reports) {
    const latitude = Number(report.latitude);
    const longitude = Number(report.longitude);

    if (!Number.isFinite(latitude) || !Number.isFinite(longitude)) continue;

    const marker = L.marker([latitude, longitude]);
    marker.bindPopup(
      `<strong>Заявка #${report.id}</strong><br>` +
      `${escapeHtml(report.title)}<br>` +
      `<span>${escapeHtml(report.address)}</span><br>` +
      `<span>Статус: ${statusLabel(report.status)}</span>`
    );
    marker.addTo(adminMarkers);
    bounds.push([latitude, longitude]);
  }

  $("map-report-count").textContent = `${reports.length} ${reports.length === 1 ? "заявка" : "заявок"}`;

  if (bounds.length === 1) {
    adminMap.setView(bounds[0], 15);
  } else if (bounds.length > 1) {
    adminMap.fitBounds(bounds, { padding: [30, 30], maxZoom: 15 });
  } else {
    adminMap.setView(DEFAULT_MAP_CENTER, DEFAULT_MAP_ZOOM);
  }

  window.setTimeout(() => adminMap.invalidateSize(true), 50);
}

function renderReports(reports) {
  const body = $("reports-body");
  body.replaceChildren();

  if (!reports.length) {
    const row = document.createElement("tr");
    row.innerHTML = '<td colspan="6" class="empty-state">Заявок нет.</td>';
    body.appendChild(row);
    return;
  }

  for (const report of reports) {
    const row = document.createElement("tr");
    row.innerHTML = `
      <td>#${report.id}</td>
      <td>${escapeHtml(report.title)}</td>
      <td>${escapeHtml(report.address)}</td>
      <td><span class="badge badge-${report.status}">${statusLabel(report.status)}</span></td>
      <td>${formatDate(report.created_at)}</td>
      <td><button class="link-button" data-id="${report.id}">Подробнее</button></td>`;
    body.appendChild(row);
  }

  body.querySelectorAll("[data-id]").forEach((button) => {
    button.addEventListener("click", () => openDetails(button.dataset.id));
  });
}

async function loadReports() {
  const status = $("status-filter").value;
  const query = status
    ? `?status=${encodeURIComponent(status)}&limit=100`
    : "?limit=100";

  const reports = await request(`/api/admin/reports${query}`);
  renderReports(reports);
  renderAdminMap(reports);
}

function initializeDetailMap() {
  if (detailMap) return;
  if (typeof L === "undefined") {
    showError("Библиотека карты не загрузилась. Обновите страницу.");
    return;
  }

  detailMap = L.map("detail-map", {
    zoomControl: true,
    worldCopyJump: false,
    maxBounds: WORLD_BOUNDS,
    maxBoundsViscosity: 1.0
  }).setView(DEFAULT_MAP_CENTER, DEFAULT_MAP_ZOOM);

  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    noWrap: true,
    attribution: "&copy; OpenStreetMap contributors"
  }).addTo(detailMap);
}

function showReportOnMap(report) {
  initializeDetailMap();
  if (!detailMap) {
    showError("Карта недоступна.");
    return;
  }

  const coordinates = [Number(report.latitude), Number(report.longitude)];
  if (!coordinates.every(Number.isFinite)) {
    showError("У заявки некорректные координаты.");
    return;
  }

  if (!detailMarker) {
    detailMarker = L.marker(coordinates).addTo(detailMap);
  } else {
    detailMarker.setLatLng(coordinates);
  }

  detailMarker.bindPopup(
    `<strong>Заявка #${report.id}</strong><br>${escapeHtml(report.address)}`
  ).openPopup();

  detailMap.setView(coordinates, 16);
  window.setTimeout(() => detailMap.invalidateSize(true), 100);
}

function renderPhotos(paths) {
  const photos = $("detail-photos");
  photos.replaceChildren();

  for (const path of paths || []) {
    const image = document.createElement("img");
    image.src = photoUrl(path);
    image.alt = "Фотография заявки";
    image.loading = "lazy";
    image.tabIndex = 0;
    image.addEventListener("click", () => openPhoto(path));
    image.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        openPhoto(path);
      }
    });
    photos.appendChild(image);
  }

  if (!paths?.length) {
    photos.innerHTML = '<p class="empty-state">Фотографии отсутствуют.</p>';
  }
}

function openPhoto(path) {
  $("full-photo").src = photoUrl(path);
  $("photo-dialog").showModal();
}

async function openDetails(id) {
  try {
    const report = await request(`/api/admin/reports/${id}`);
    activeReportId = report.id;

    $("detail-title").textContent = `Заявка #${report.id}: ${report.title}`;
    $("detail-status").value = report.status;
    $("detail-list").innerHTML = `
      <dt>Описание</dt><dd>${escapeHtml(report.description)}</dd>
      <dt>Адрес</dt><dd>${escapeHtml(report.address)}</dd>
      <dt>Координаты</dt><dd>${report.latitude}, ${report.longitude}</dd>
      <dt>Статус</dt><dd>${statusLabel(report.status)}</dd>
      <dt>Пользователь</dt><dd>${report.user_id ?? "Анонимно"}</dd>
      <dt>Дата создания</dt><dd>${formatDate(report.created_at)}</dd>
      <dt>Дата изменения</dt><dd>${formatDate(report.updated_at)}</dd>`;

    renderPhotos(report.photo_paths);
    $("details-dialog").showModal();
    window.setTimeout(() => showReportOnMap(report), 150);
  } catch (error) {
    showError(`Не удалось загрузить заявку: ${error.message}`);
  }
}

async function updateActiveStatus() {
  if (!activeReportId) return;

  const status = $("detail-status").value;
  const button = $("save-status");
  button.disabled = true;

  try {
    const report = await request(`/api/admin/reports/${activeReportId}/status`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status })
    });

    $("detail-status").value = report.status;
    await refresh();
    $("detail-list").querySelector("dd:nth-of-type(4)").textContent = statusLabel(report.status);
    clearError();
  } catch (error) {
    showError(`Не удалось изменить статус: ${error.message}`);
  } finally {
    button.disabled = false;
  }
}

async function deleteActiveReport() {
  if (!activeReportId) return;

  const confirmed = window.confirm(
    `Удалить заявку #${activeReportId}? Будут удалены связанные фотографии и записи о них.`
  );
  if (!confirmed) return;

  const reportId = activeReportId;
  const response = await fetch(`/api/reports/${reportId}`, { method: "DELETE" });
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`);
  }

  activeReportId = null;
  $("details-dialog").close();
  await refresh();
}

async function refresh() {
  clearError();
  try {
    await Promise.all([loadStats(), loadReports()]);
  } catch (error) {
    showError(`Не удалось загрузить данные: ${error.message}`);
  }
}

$("refresh").addEventListener("click", refresh);
$("status-filter").addEventListener("change", () => {
  loadReports().catch((error) => showError(error.message));
});
$("close-dialog").addEventListener("click", () => $("details-dialog").close());
$("save-status").addEventListener("click", () => {
  updateActiveStatus().catch((error) => showError(`Не удалось изменить статус: ${error.message}`));
});
$("delete-report").addEventListener("click", () => {
  deleteActiveReport().catch((error) => showError(`Не удалось удалить заявку: ${error.message}`));
});
$("show-on-map").addEventListener("click", async () => {
  if (!activeReportId) return;
  try {
    const report = await request(`/api/admin/reports/${activeReportId}`);
    showReportOnMap(report);
  } catch (error) {
    showError(`Не удалось показать заявку на карте: ${error.message}`);
  }
});

$("details-dialog").addEventListener("click", (event) => {
  if (event.target === $("details-dialog")) $("details-dialog").close();
});
$("photo-dialog").addEventListener("click", (event) => {
  if (event.target === $("photo-dialog")) $("photo-dialog").close();
});
$("close-photo-dialog").addEventListener("click", () => $("photo-dialog").close());

refresh();
