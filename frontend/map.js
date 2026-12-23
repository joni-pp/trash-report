const DEFAULT_MAP_CENTER = [55.751, 37.618];
const DEFAULT_MAP_ZOOM = 10;
const MIN_LATITUDE = -90;
const MAX_LATITUDE = 90;
const MIN_LONGITUDE = -180;
const MAX_LONGITUDE = 180;

let reportMap = null;
let locationMarker = null;
let selectedLocation = null;

function setLocationMessage(message, type = '') {
  const element = document.querySelector('#location-message');
  if (!element) return;

  element.textContent = message;
  element.className = 'form-message ' + type;
}

function updateCoordinateFields(latitude, longitude) {
  const latitudeElement = document.querySelector('#latitude-value');
  const longitudeElement = document.querySelector('#longitude-value');

  if (latitudeElement) {
    latitudeElement.textContent = Number.isFinite(latitude) ? latitude.toFixed(6) : '—';
  }
  if (longitudeElement) {
    longitudeElement.textContent = Number.isFinite(longitude) ? longitude.toFixed(6) : '—';
  }
}

function setSelectedLocation(latitude, longitude, message = 'Место выбрано на карте.') {
  if (
    !Number.isFinite(latitude) ||
    !Number.isFinite(longitude) ||
    latitude < MIN_LATITUDE ||
    latitude > MAX_LATITUDE ||
    longitude < MIN_LONGITUDE ||
    longitude > MAX_LONGITUDE
  ) {
    setLocationMessage('Получены некорректные координаты.', 'error');
    return false;
  }

  selectedLocation = { latitude, longitude };
  updateCoordinateFields(latitude, longitude);

  if (reportMap) {
    const latLng = [latitude, longitude];

    if (!locationMarker) {
      locationMarker = L.marker(latLng).addTo(reportMap);
    } else {
      locationMarker.setLatLng(latLng);
    }

    locationMarker.bindPopup('Выбранное место').openPopup();
    reportMap.setView(latLng, Math.max(reportMap.getZoom(), 15));
  }

  const address = document.querySelector('#address');
  if (address && !address.value.trim()) {
    address.value = 'Координаты: ' + latitude.toFixed(6) + ', ' + longitude.toFixed(6);
  }

  setLocationMessage(message, 'success');
  return true;
}

function clearSelectedLocation() {
  selectedLocation = null;
  if (locationMarker && reportMap) {
    reportMap.removeLayer(locationMarker);
  }
  locationMarker = null;
  updateCoordinateFields(NaN, NaN);
}

function getSelectedLocation() {
  return selectedLocation;
}

function locateUser() {
  if (!navigator.geolocation) {
    setLocationMessage('Браузер не поддерживает определение местоположения.', 'error');
    return;
  }

  const button = document.querySelector('#locate-button');
  if (button) button.disabled = true;

  setLocationMessage('Определяем ваше местоположение…', 'pending');

  navigator.geolocation.getCurrentPosition(
    (position) => {
      const { latitude, longitude } = position.coords;

      if (setSelectedLocation(latitude, longitude, 'Местоположение определено.')) {
        if (reportMap) reportMap.setView([latitude, longitude], 16);
      }

      if (button) button.disabled = false;
    },
    (error) => {
      const messages = {
        1: 'Доступ к местоположению запрещён.',
        2: 'Не удалось определить местоположение.',
        3: 'Определение местоположения заняло слишком много времени.'
      };

      setLocationMessage(messages[error.code] || 'Не удалось определить местоположение.', 'error');
      if (button) button.disabled = false;
    },
    {
      enableHighAccuracy: true,
      timeout: 10000,
      maximumAge: 60000
    }
  );
}

function initializeMap() {
  const mapElement = document.querySelector('#map');
  if (!mapElement || typeof L === 'undefined') {
    setLocationMessage('Карта недоступна. Укажите адрес вручную.', 'error');
    return;
  }

  reportMap = L.map(mapElement, {
    worldCopyJump: false,
    maxBounds: [[-90, -180], [90, 180]],
    maxBoundsViscosity: 1.0
  }).setView(DEFAULT_MAP_CENTER, DEFAULT_MAP_ZOOM);

  const tileLayer = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    noWrap: true,
    attribution: '&copy; OpenStreetMap contributors'
  }).addTo(reportMap);

  tileLayer.on('tileerror', () => {
    setLocationMessage(
      'Не удалось загрузить карту. Проверьте подключение к интернету и обновите страницу.',
      'error'
    );
  });

  reportMap.on('click', (event) => {
    setSelectedLocation(
      event.latlng.lat,
      event.latlng.lng,
      'Место выбрано на карте.'
    );
  });

  window.setTimeout(() => reportMap.invalidateSize(), 100);
}

document.querySelector('#locate-button')?.addEventListener('click', locateUser);

window.trashReportMap = {
  getSelectedLocation,
  setSelectedLocation,
  clearSelectedLocation
};

initializeMap();
