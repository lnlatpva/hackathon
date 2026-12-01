// Один клиент для нового интерфейса. Токен общий со старым кабинетом.
export async function request(path, method = 'GET', body) {
    const headers = { 'Content-Type': 'application/json' };
    const token = sessionStorage.getItem('udt.access_token');
    if (token)
        headers.Authorization = `Bearer ${token}`;
    let response;
    try {
        response = await fetch('/api' + path, { method, headers, ...(typeof AbortSignal.timeout === 'function' ? { signal: AbortSignal.timeout(90000) } : {}), ...(body === undefined ? {} : { body: JSON.stringify(body) }) });
    }
    catch (error) {
        if (error.name === 'TimeoutError')
            throw new Error('Время ожидания API истекло. Проверьте историю расчётов перед повторным запуском.');
        throw new Error('Не удалось подключиться к API. Проверьте, что бэкенд запущен на порту 8000.');
    }
    if (response.status === 401)
        window.dispatchEvent(new Event('udt:unauthorized'));
    if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        const detail = data.detail;
        throw new Error(Array.isArray(detail) ? detail.map(e => `${e.loc?.slice(1).join(' → ')}: ${e.msg}`).join('\n') : typeof detail === 'string' ? detail : detail?.message || `Ошибка HTTP ${response.status}`);
    }
    return response.status === 204 ? null : response.json();
}
export const planning = {
    projects: () => request('/planning/projects'),
    project: id => request(`/planning/projects/${id}`),
    create: body => request('/planning/projects', 'POST', { request: body }),
    save: (id, body, revision) => request(`/planning/projects/${id}`, 'PUT', { request: body, expected_revision: revision }),
    remove: (id, name) => request(`/planning/projects/${id}`, 'DELETE', { confirm_name: name }),
    analyze: body => request('/planning/analyze', 'POST', body),
    compare: body => request('/planning/compare', 'POST', body),
    history: () => request('/planning/runs'),
    run: id => request(`/planning/runs/${id}`),
};
export const copy = value => JSON.parse(JSON.stringify(value));
export const format = value => value == null ? '—' : typeof value === 'number' ? value.toLocaleString('ru-RU', { maximumFractionDigits: 2 }) : String(value);
export function download(value, name) {
    const url = URL.createObjectURL(new Blob([JSON.stringify(value, null, 2)], { type: 'application/json' }));
    const a = document.createElement('a');
    a.href = url;
    a.download = name;
    a.click();
    URL.revokeObjectURL(url);
}
