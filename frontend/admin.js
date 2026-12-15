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
check('/health', 'admin-api-status', 'Работает', 'API недоступен');
check('/health/db', 'admin-db-status', 'Подключена', 'База данных недоступна');
