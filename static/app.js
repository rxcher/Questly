const find = (selector) => document.querySelector(selector);
let filter = 'all';
let saving = false;
let timer;

function notify(message) {
    const notice = find('#notice');
    notice.textContent = message;
    notice.hidden = false;
    clearTimeout(timer);
    timer = setTimeout(() => (notice.hidden = true), 3250);
}

function filterQuests(value) {
    if (!find('#empty')) return;
    filter = value;
    for (const btn of document.querySelectorAll('[data-filter]')) {
        btn.setAttribute('aria-pressed', String(btn.dataset.filter === filter));
    }
    const items = document.querySelectorAll('.quest');
    for (const item of items) {
        item.hidden = filter !== 'all' && item.dataset.state !== filter;
    }
    const empty = find('#empty');
    empty.hidden = !!find('.quest:not([hidden])');
    const messages = {
        all: ['Первый квест', 'Нажмите «Новый квест», чтобы добавить привычку.'],
        open: ['Все квесты выполнены!', 'Возвращайтесь завтра за новым опытом.'],
        done: ['Выполненных квестов пока нет', 'Отметьте квест, чтобы получить опыт.'],
    };
    const [title, description] = messages[items.length ? filter : 'all'];
    empty.querySelector('h3').textContent = title;
    empty.querySelector('p').textContent = description;
}

function editor(quest) {
    const dialog = find('#editor');
    const form = find('#quest-form');
    form.reset();
    form.dataset.id = quest?.id || '';
    form.querySelector('h2').textContent = quest ? 'Изменить квест' : 'Новый квест';
    form.querySelector('[type=submit]').textContent = quest ? 'Сохранить' : 'Создать квест';
    form.querySelector('.error').textContent = '';
    if (quest) {
        for (const field of ['title', 'icon', 'difficulty']) {
            form.elements.namedItem(field).value = quest[field];
        }
        for (const tag of form.querySelectorAll('[name=tags]')) {
            tag.checked = quest.tags.includes(Number(tag.value));
        }
    }
    dialog.showModal();
}

async function refresh() {
    const previous = Number(find('.hero')?.dataset.level);
    const response = await fetch(location.href, { cache: 'no-store' });
    if (!response.ok || response.redirected) return location.reload();
    const page = new DOMParser().parseFromString(await response.text(), 'text/html');
    for (const selector of ['header', 'main', 'meta[name=csrf-token]']) {
        find(selector).replaceWith(page.querySelector(selector));
    }
    filterQuests(filter);
    const current = Number(find('.hero')?.dataset.level);
    return current > previous ? 'Новый уровень ' + current + '!' : '';
}

async function change(path, method, message, body) {
    if (saving) return;
    saving = true;
    const submit = find('#editor[open] [type=submit]');
    if (submit) submit.disabled = true;
    try {
        const response = await fetch('/api/quests' + path, {
            method,
            headers: {
                'X-CSRFToken': find('meta[name=csrf-token]').content,
                Accept: 'application/json',
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(body || {}),
        });
        if ([401, 419].includes(response.status)) return location.assign('/login');
        const data = await response.json();
        if (!response.ok) {
            if (response.status === 409) await refresh();
            throw new Error(response.status < 500 ? data.message || data.detail || Object.values(data).flat()[0] : 'Не удалось сохранить изменения.');
        }
        find('dialog[open]')?.close();
        if (method === 'POST' && !path) filter = 'all';
        const level = await refresh();
        const result = data.change ? (data.change > 0 ? '+' : '') + data.change + ' XP' : message;
        notify([result, level].filter(Boolean).join(' · '));
    } catch (error) {
        const text =
            error instanceof TypeError ? 'Проверьте соединение и обновите страницу.' : error.message;
        const alert = find('dialog[open] .error');
        if (alert) alert.textContent = text;
        else notify(text);
    } finally {
        saving = false;
        if (submit) submit.disabled = false;
    }
}

document.addEventListener('submit', (event) => {
    if (event.target.id !== 'quest-form') return;
    event.preventDefault();
    const id = event.target.dataset.id;
    const data = new FormData(event.target);
    const body = Object.fromEntries(data);
    body.tags = data.getAll('tags');
    if (!body.title.trim()) {
        find('#quest-form .error').textContent = 'Введите название квеста.';
        return;
    }
    change(id ? '/' + id : '', id ? 'PUT' : 'POST', id ? 'Квест изменён' : 'Квест создан', body);
});

document.addEventListener('click', (event) => {
    const btn = event.target.closest('button');
    for (const menu of document.querySelectorAll('details[open]')) {
        if (!menu.contains(event.target) || btn) menu.open = false;
    }
    if (!btn || saving) return;
    const row = btn.closest('.quest');
    if (btn.hasAttribute('data-close')) find('dialog').close();
    if (btn.hasAttribute('data-create')) editor();
    if (btn.dataset.filter) filterQuests(btn.dataset.filter);
    if (btn.dataset.edit) editor(JSON.parse(btn.dataset.edit));
    if (btn.classList.contains('toggle')) {
        change('/' + row.dataset.id + '/check', row.dataset.state === 'open' ? 'POST' : 'DELETE');
    }
    if (btn.hasAttribute('data-archive'))
        change('/' + row.dataset.id, 'DELETE', 'Квест в архиве. Вернуть его можно в журнале.');
    if (btn.dataset.restore)
        change('/' + btn.dataset.restore + '/restore', 'POST', 'Квест восстановлен');
});

// Обновляем дневные отметки при возвращении к открытой вкладке.
document.addEventListener('visibilitychange', () => {
    if (!document.hidden && !saving && find('.hero') && !find('dialog[open]')) {
        const today = new Intl.DateTimeFormat('sv-SE', { timeZone: find('.hero').dataset.zone }).format(
            new Date(),
        );
        if (today !== find('.hero').dataset.day) refresh().catch(() => notify('Обновите страницу.'));
    }
});

document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape')
        document.querySelectorAll('details[open]').forEach((menu) => (menu.open = false));
});
filterQuests(filter);
