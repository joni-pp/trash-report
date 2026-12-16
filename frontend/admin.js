const ADMIN_MAP_CENTER = [55.751, 37.618];
const ADMIN_MAP_ZOOM = 10;
const REPORTS_LIMIT = 100;

const STATUS_LABELS = {
  new: 'Новая',
  in_progress: 'В работе',
  resolved: 'Решена',
  rejected: 'Отклонена'
};

let adminMap = null;
let adminMarkers = [];

function setText(selector, value) {
  const element = document.querySelector(selector);
  if (element) element.textContent = value;
}

function formatDate(value) {
  if (!value) return 'Дата не указана';

  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;

  return new Intl.DateTimeFormat('ru-RU', {
    dateStyle: 'medium',
    timeStyle: 'short'
  }).format(date);
}

function formatCoordinates(report) {
  return Number.isFinite(Number(report.latitude)) && Number.isFinite(Number(report.longitude))
    ? Number(report.latitude).toFixed(6) + ', ' + Number(report.longitude).toFixed(6)
    : 'Координаты не указаны';
}

function getStatusLabel(status) {
  return STATUS_LABELS[status] || status || 'Не указан';
}

function clearMapMarkers() {
  adminMarkers.forEach((marker) => marker.remove());
  adminMarkers = [];
}

function initializeAdminMap() {
  const element = document.querySelector('#admin-map');
  if (!element || typeof L === 'undefined') {
    setText('#map-status', 'Карта недоступна');
    return;
  }

  adminMap = L.map(element).setView(ADMIN_MAP_CENTER, ADMIN_MAP_ZOOM);

  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    attribution: '&copy; OpenStreetMap contributors'
  }).addTo(adminMap);

  window.setTimeout(() => adminMap.invalidateSize(), 100);
}

function renderMap(reports) {
  if (!adminMap) return;

  clearMapMarkers();
  const bounds = [];

  reports.forEach((report) => {
    const latitude = Number(report.latitude);
    const longitude = Number(report.longitude);

    if (
      !Number.isFinite(latitude) ||
      !Number.isFinite(longitude) ||
      latitude < -90 ||
      latitude > 90 ||
      longitude < -180 ||
      longitude > 180
    ) {
      return;
    }

    const marker = L.marker([latitude, longitude]).addTo(adminMap);
    marker.bindPopup(
      '<strong>Заявка №' + report.id + '</strong><br>' +
      escapeHtml(report.address) + '<br>' +
      '<a href="/api/reports/' + report.id + '" target="_blank" rel="noopener">Подробнее</a>'
    );

    adminMarkers.push(marker);
    bounds.push([latitude, longitude]);
  });

  if (bounds.length > 0) {
    adminMap.fitBounds(bounds, { padding: [30, 30], maxZoom: 15 });
    setText('#map-status', 'Отображено точек: ' + bounds.length);
  } else {
    setText('#map-status', 'Нет заявок с корректными координатами');
  }
}

function escapeHtml(value) {
  return String(value ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#039;');
}

function createReportCard(report) {
  const card = document.createElement('article');
  card.className = 'report-item';

  const header = document.createElement('div');
  header.className = 'report-item-header';

  const title = document.createElement('h3');
  title.textContent = 'Заявка №' + report.id;

  const status = document.createElement('span');
  status.className = 'report-status status-' + (report.status || 'unknown');
  status.textContent = getStatusLabel(report.status);

  header.append(title, status);

  const description = document.createElement('p');
  const text = String(report.description || '');
  description.textContent = text.length > 180 ? text.slice(0, 177) + '…' : text;

  const meta = document.createElement('dl');
  meta.className = 'report-meta';

  const addressTerm = document.createElement('dt');
  addressTerm.textContent = 'Адрес';
  const addressValue = document.createElement('dd');
  addressValue.textContent = report.address || 'Не указан';

  const coordinatesTerm = document.createElement('dt');
  coordinatesTerm.textContent = 'Координаты';
  const coordinatesValue = document.createElement('dd');
  coordinatesValue.textContent = formatCoordinates(report);

  const dateTerm = document.createElement('dt');
  dateTerm.textContent = 'Дата';
  const dateValue = document.createElement('dd');
  dateValue.textContent = formatDate(report.created_at);

  meta.append(addressTerm, addressValue, coordinatesTerm, coordinatesValue, dateTerm, dateValue);

  const actions = document.createElement('div');
  actions.className = 'report-item-actions';

  const details = document.createElement('a');
  details.className = 'button button-secondary compact-button';
  details.href = '/api/reports/' + report.id;
  details.target = '_blank';
  details.rel = 'noopener';
  details.textContent = 'Подробнее';

  actions.append(details);
  card.append(header, description, meta, actions);

  return card;
}

function renderReports(reports) {
  const list = document.querySelector('#reports-list');
  if (!list) return;

  list.replaceChildren();

  if (reports.length === 0) {
    const empty = document.createElement('p');
    empty.className = 'empty-state';
    empty.textContent = 'Заявок пока нет.';
    list.append(empty);
    return;
  }

  reports.forEach((report) => list.append(createReportCard(report)));
}

async function loadReports() {
  try {
    const response = await fetch('/api/reports?limit=' + REPORTS_LIMIT + '&offset=0', {
      headers: { Accept: 'application/json' }
    });

    if (!response.ok) throw new Error('HTTP ' + response.status);

    const reports = await response.json();

    setText('#reports-total', String(reports.length));
    setText('#reports-new', String(reports.filter((report) => report.status === 'new').length));
    setText('#reports-status', 'Обновлено: ' + formatDate(new Date().toISOString()));

    renderReports(reports);
    renderMap(reports);
  } catch (error) {
    setText('#reports-total', '—');
    setText('#reports-new', '—');
    setText('#reports-status', 'Не удалось загрузить заявки');

    const list = document.querySelector('#reports-list');
    if (list) {
      list.replaceChildren();
      const errorElement = document.createElement('p');
      errorElement.className = 'empty-state error-text';
      errorElement.textContent = 'Не удалось получить список заявок. Повторите попытку позже.';
      list.append(errorElement);
    }

    setText('#map-status', 'Данные недоступны');
    console.error('Reports loading failed:', error);
  }
}

async function check(url, elementId, okText, errorText) {
  const element = document.querySelector('#' + elementId);
  if (!element) return;

  try {
    const response = await fetch(url, { headers: { Accept: 'application/json' } });
    if (!response.ok) throw new Error('HTTP ' + response.status);

    const data = await response.json();
    element.textContent = data.status === 'ok' ? okText : errorText;
  } catch (error) {
    element.textContent = errorText;
    console.error(url + ' check failed:', error);
  }
}

initializeAdminMap();
loadReports();
check('/health', 'admin-api-status', 'Работает', 'API недоступен');
check('/health/db', 'admin-db-status', 'Подключена', 'База данных недоступна');
