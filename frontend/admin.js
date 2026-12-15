async function checkAdminApiStatus() {
  const status = document.querySelector('#admin-api-status');
  if (!status) return;

  try {
    const response = await fetch('/health', { headers: { Accept: 'application/json' } });
    if (!response.ok) throw new Error('HTTP ' + response.status);
    const data = await response.json();
    status.textContent = data.status === 'ok' ? 'Работает' : 'Есть проблема';
  } catch (error) {
    status.textContent = 'API недоступен';
    console.error('Admin API health check failed:', error);
  }
}

checkAdminApiStatus();
