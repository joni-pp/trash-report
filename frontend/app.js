async function checkApiStatus() {
  const status = document.querySelector('#api-status');
  if (!status) return;

  try {
    const response = await fetch('/health', { headers: { Accept: 'application/json' } });
    if (!response.ok) throw new Error('HTTP ' + response.status);
    const data = await response.json();
    const dot = status.querySelector('.status-dot');
    if (dot) dot.classList.add('ok');
    status.lastElementChild.textContent = data.status === 'ok'
      ? 'Сервер работает.'
      : 'Сервер отвечает, но сообщил о проблеме.';
  } catch (error) {
    const dot = status.querySelector('.status-dot');
    if (dot) dot.classList.add('error');
    status.lastElementChild.textContent = 'Не удалось получить ответ от API.';
    console.error('API health check failed:', error);
  }
}

checkApiStatus();
