const MAX_PHOTOS = 5;
const MAX_IMAGE_BYTES = 10 * 1024 * 1024;

function setApiStatus(message, state) {
  const status = document.querySelector('#api-status');
  if (!status) return;

  const dot = status.querySelector('.status-dot');
  if (dot) {
    dot.classList.remove('ok', 'error');
    if (state) dot.classList.add(state);
  }

  const text = status.lastElementChild;
  if (text) text.textContent = message;
}

async function checkApiStatus() {
  try {
    const response = await fetch('/health', { headers: { Accept: 'application/json' } });
    if (!response.ok) throw new Error('HTTP ' + response.status);
    const data = await response.json();

    if (data.status === 'ok') {
      setApiStatus('Сервер работает.', 'ok');
    } else {
      setApiStatus('Сервер сообщил о проблеме.', 'error');
    }
  } catch (error) {
    setApiStatus('Не удалось получить ответ от API.', 'error');
    console.error('API health check failed:', error);
  }
}

function showFormMessage(message, type) {
  const element = document.querySelector('#form-message');
  if (!element) return;

  element.textContent = message;
  element.className = 'form-message ' + (type || '');
}

function updateDescriptionCounter() {
  const description = document.querySelector('#description');
  const counter = document.querySelector('#description-count');
  if (!description || !counter) return;
  counter.textContent = description.value.length + ' / 2000';
}

function renderPhotoPreview() {
  const input = document.querySelector('#photos');
  const preview = document.querySelector('#photo-preview');
  if (!input || !preview) return;

  preview.replaceChildren();

  Array.from(input.files).forEach((file) => {
    const item = document.createElement('article');
    item.className = 'photo-preview-item';

    const image = document.createElement('img');
    image.alt = file.name;
    image.src = URL.createObjectURL(file);

    const caption = document.createElement('span');
    caption.textContent = file.name;

    item.append(image, caption);
    preview.append(item);

    image.addEventListener('load', () => URL.revokeObjectURL(image.src), { once: true });
  });
}

function validatePhotos(files) {
  if (files.length === 0) {
    return 'Добавьте хотя бы одну фотографию';
  }

  if (files.length > MAX_PHOTOS) {
    return 'Можно загрузить максимум 5 фотографий';
  }

  const allowedTypes = ['image/jpeg', 'image/png', 'image/webp'];
  const allowedExtensions = ['jpg', 'jpeg', 'png', 'webp'];

  for (const file of files) {
    if (file.size > MAX_IMAGE_BYTES) {
      return 'Размер одного файла не должен превышать 10 МБ';
    }

    const extension = file.name.includes('.')
      ? file.name.split('.').pop().toLowerCase()
      : '';
    if (!allowedTypes.includes(file.type) && !allowedExtensions.includes(extension)) {
      return 'Поддерживаются только JPG, JPEG, PNG и WEBP';
    }
  }

  return '';
}

function getLocation() {
  return window.trashReportMap?.getSelectedLocation?.() || null;
}

async function submitReport(event) {
  event.preventDefault();

  const form = event.currentTarget;
  const description = document.querySelector('#description');
  const address = document.querySelector('#address');
  const photosInput = document.querySelector('#photos');
  const submitButton = document.querySelector('#submit-button');

  if (!description || !address || !photosInput || !submitButton) return;

  const text = description.value.trim();
  if (text.length < 10 || text.length > 2000) {
    showFormMessage('Введите описание проблемы', 'error');
    description.focus();
    return;
  }

  const location = getLocation();
  if (!location || !Number.isFinite(location.latitude) || !Number.isFinite(location.longitude)
      || location.latitude < -90 || location.latitude > 90
      || location.longitude < -180 || location.longitude > 180) {
    showFormMessage('Выберите место на карте', 'error');
    return;
  }

  const addressText = address.value.trim();
  if (addressText.length < 3 || addressText.length > 255) {
    showFormMessage('Укажите корректный адрес.', 'error');
    address.focus();
    return;
  }

  const files = Array.from(photosInput.files);
  const photoError = validatePhotos(files);
  if (photoError) {
    showFormMessage(photoError, 'error');
    return;
  }

  submitButton.disabled = true;
  showFormMessage('Отправляем заявку…', 'pending');

  let reportId = null;

  try {
    const reportResponse = await fetch('/api/reports', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({
        title: 'Проблемная мусорка',
        description: text,
        address: addressText,
        latitude: location.latitude,
        longitude: location.longitude
      })
    });

    const reportData = await reportResponse.json().catch(() => ({}));
    if (!reportResponse.ok) {
      throw new Error(reportData.detail || 'Не удалось создать заявку.');
    }

    reportId = reportData.id;

    const formData = new FormData();
    files.forEach((file) => formData.append('files', file));

    const photoResponse = await fetch('/api/reports/' + reportId + '/photos', {
      method: 'POST',
      body: formData
    });

    const photoData = await photoResponse.json().catch(() => ({}));
    if (!photoResponse.ok) {
      throw new Error(photoData.detail || 'Не удалось загрузить фотографии.');
    }

    showFormMessage('Заявка успешно отправлена.', 'success');
    form.reset();
    updateDescriptionCounter();
    renderPhotoPreview();
    window.trashReportMap?.clearSelectedLocation?.();

    const locationMessage = document.querySelector('#location-message');
    if (locationMessage) {
      locationMessage.textContent = 'Нажмите на карту, чтобы указать место.';
      locationMessage.className = 'form-message';
    }
  } catch (error) {
    if (reportId !== null) {
      try {
        await fetch('/api/reports/' + reportId, { method: 'DELETE' });
      } catch (cleanupError) {
        console.error('Failed to clean up incomplete report:', cleanupError);
      }
    }

    showFormMessage(error.message || 'Не удалось отправить заявку.', 'error');
  } finally {
    submitButton.disabled = false;
  }
}

const description = document.querySelector('#description');
const photosInput = document.querySelector('#photos');
const reportForm = document.querySelector('#report-form');

description?.addEventListener('input', updateDescriptionCounter);
photosInput?.addEventListener('change', renderPhotoPreview);
reportForm?.addEventListener('submit', submitReport);

updateDescriptionCounter();
checkApiStatus();
