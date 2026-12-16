const API = window.TRASH_REPORT_API || "";

const $ = (id) => document.getElementById(id);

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

async function request(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}

async function loadStats() {
  const data = await request("/api/admin/stats");
  $("total").textContent = data.total;
  $("new").textContent = data.new;
  $("in-progress").textContent = data.in_progress;
  $("resolved").textContent = data.resolved;
}

function renderReports(reports) {
  const body = $("reports-body");
  body.replaceChildren();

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

function escapeHtml(value) {
  const div = document.createElement("div");
  div.textContent = value ?? "";
  return div.innerHTML;
}

async function loadReports() {
  const status = $("status-filter").value;
  const query = status ? `?status=${encodeURIComponent(status)}` : "";
  renderReports(await request(`/api/admin/reports${query}`));
}

async function openDetails(id) {
  try {
    const report = await request(`/api/admin/reports/${id}`);
    $("detail-title").textContent = `Заявка #${report.id}: ${report.title}`;
    $("detail-list").innerHTML = `
      <dt>Описание</dt><dd>${escapeHtml(report.description)}</dd>
      <dt>Адрес</dt><dd>${escapeHtml(report.address)}</dd>
      <dt>Координаты</dt><dd>${report.latitude}, ${report.longitude}</dd>
      <dt>Статус</dt><dd>${statusLabel(report.status)}</dd>
      <dt>Пользователь</dt><dd>${report.user_id ?? "Анонимно"}</dd>
      <dt>Дата создания</dt><dd>${formatDate(report.created_at)}</dd>
      <dt>Дата изменения</dt><dd>${formatDate(report.updated_at)}</dd>`;

    const photos = $("detail-photos");
    photos.replaceChildren();
    for (const path of report.photo_paths || []) {
      const image = document.createElement("img");
      image.src = photoUrl(path);
      image.alt = "Фотография заявки";
      image.loading = "lazy";
      photos.appendChild(image);
    }

    $("details-dialog").showModal();
  } catch (error) {
    showError(`Не удалось загрузить заявку: ${error.message}`);
  }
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
$("status-filter").addEventListener("change", () => loadReports().catch((error) => showError(error.message)));
$("close-dialog").addEventListener("click", () => $("details-dialog").close());
$("details-dialog").addEventListener("click", (event) => {
  if (event.target === $("details-dialog")) $("details-dialog").close();
});
refresh();
