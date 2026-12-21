const $ = (s, r = document) => r.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m]));
const rub = v => Math.round(Number(v || 0)).toLocaleString('ru-RU') + ' ₽';

const STATUS_LABEL = {
  new: 'Новая',
  confirmed: 'Подтверждена',
  paid: 'Оплачена',
  cancelled: 'Отменена'
};
const STATUS_CLASS = { new: 'warn', confirmed: '', paid: 'ok', cancelled: 'bad' };

const S = {
  tab: 'stats',
  countries: [],
  tours: [],
  clients: [],
  bookings: [],
  stats: null,
  tourCountry: '',
  bookingStatus: ''
};

let toastTimer;
function toast(msg, bad) {
  const el = $('#toast');
  el.textContent = msg;
  el.className = 'toast show' + (bad ? ' bad' : '');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove('show'), 3200);
}

async function api(path, method = 'GET', body) {
  const opts = { method, credentials: 'include', headers: {} };
  if (body !== undefined) {
    opts.headers['Content-Type'] = 'application/json';
    opts.body = JSON.stringify(body);
  }
  const r = await fetch(path, opts);
  if (r.status === 204) return null;
  const data = await r.json().catch(() => null);
  if (!r.ok) {
    const d = data?.detail;
    const msg = Array.isArray(d) ? d.map(x => x.msg).join('; ') : (d || `Ошибка ${r.status}`);
    throw new Error(msg);
  }
  return data;
}

function syncThemeBtn() {
  const dark = document.documentElement.dataset.theme === 'dark';
  $('#themeBtn').textContent = dark ? 'Светлая тема' : 'Тёмная тема';
  const m = document.querySelector('meta[name="theme-color"]');
  if (m) m.content = dark ? '#12151a' : '#ffffff';
}

$('#themeBtn').addEventListener('click', () => {
  const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  document.documentElement.dataset.theme = next;
  try { localStorage.setItem('rk_theme', next); } catch {}
  syncThemeBtn();
});
syncThemeBtn();

async function loadAll() {
  const [stats, countries, tours, clients, bookings] = await Promise.all([
    api('/api/comfort/stats'),
    api('/api/comfort/countries'),
    api('/api/comfort/tours' + (S.tourCountry ? '?country_id=' + S.tourCountry : '')),
    api('/api/comfort/clients'),
    api('/api/comfort/bookings' + (S.bookingStatus ? '?status=' + S.bookingStatus : ''))
  ]);
  S.stats = stats;
  S.countries = countries;
  S.tours = tours;
  S.clients = clients;
  S.bookings = bookings;
}

function render() {
  const tabs = [
    ['stats', 'Сводка'],
    ['countries', `Страны (${S.countries.length})`],
    ['tours', `Туры (${S.tours.length})`],
    ['clients', `Клиенты (${S.clients.length})`],
    ['bookings', `Бронирования (${S.bookings.length})`]
  ];

  let controls = '';
  let body = '';

  if (S.tab === 'stats' && S.stats) {
    const st = S.stats;
    const max = Math.max(1, ...Object.values(st.bookings_by_status));
    body = `
      <dl class="kv num">
        <div><dt>Стран в базе</dt><dd>${st.countries_total}</dd></div>
        <div><dt>Клиентов</dt><dd>${st.clients_total}</dd></div>
        <div><dt>Активных туров</dt><dd>${st.tours_active} из ${st.tours_total}</dd></div>
        <div><dt>Бронирований всего</dt><dd>${st.bookings_total}</dd></div>
        <div><dt>Выручка (оплаченные)</dt><dd>${rub(st.revenue_paid)}</dd></div>
      </dl>
      <h2 style="margin:24px 0 10px;font-size:20px">Бронирования по статусам</h2>
      ${Object.entries(st.bookings_by_status).map(([k, v]) => `
        <div style="margin-bottom:10px">
          <div style="display:flex;justify-content:space-between"><span>${STATUS_LABEL[k] || k}</span><b class="num">${v}</b></div>
          <div class="bar"><i style="width:${(v / max) * 100}%"></i></div>
        </div>
      `).join('')}
      <p class="mut" style="margin-top:18px">Полная спецификация REST API доступна в <a href="/docs#/КомфортОтдых" target="_blank" rel="noopener">Swagger (/docs)</a>.</p>
    `;
  } else if (S.tab === 'countries') {
    controls = `<div class="bar-controls"><button class="btn" data-a="country-new">Добавить страну</button></div>`;
    body = `
      <div class="orders">
        ${S.countries.map(c => `
          <div class="arow">
            <div class="arow-main">
              <b>${esc(c.name)} <span class="pill">${esc(c.code)}</span></b>
              <span class="meta">${esc(c.description || 'Без описания')}</span>
            </div>
            <div><span class="pill ${c.visa_required ? 'warn' : 'ok'}">${c.visa_required ? 'Нужна виза' : 'Без визы'}</span></div>
            <div class="arow-act">
              <button class="btn ghost small" data-a="country-edit" data-id="${c.id}">Изменить</button>
              <button class="btn ghost small" data-a="country-del" data-id="${c.id}">Удалить</button>
            </div>
          </div>
        `).join('') || '<div class="empty">Стран пока нет.</div>'}
      </div>
    `;
  } else if (S.tab === 'tours') {
    controls = `
      <div class="bar-controls">
        <button class="btn" data-a="tour-new">Добавить тур</button>
        <label class="field">
          <span>Фильтр по стране</span>
          <select id="tourCountrySel">
            <option value="">Все страны</option>
            ${S.countries.map(c => `<option value="${c.id}" ${String(S.tourCountry) === String(c.id) ? 'selected' : ''}>${esc(c.name)}</option>`).join('')}
          </select>
        </label>
      </div>
    `;
    body = `
      <div class="orders">
        ${S.tours.map(t => `
          <div class="arow">
            <div class="arow-main">
              <b>${esc(t.title)}</b>
              <span class="meta">${esc(t.country_name)}${t.city ? ', ' + esc(t.city) : ''} · вылет ${esc(t.start_date)} · ${t.duration_days} дн.</span>
              ${t.description ? `<span class="meta">${esc(t.description)}</span>` : ''}
            </div>
            <div class="num">
              <b>${rub(t.price)}</b><br>
              <span class="meta">Мест: ${t.seats_available} / ${t.seats_total}</span>
              ${!t.is_active ? ' <span class="pill bad">Скрыт</span>' : ''}
            </div>
            <div class="arow-act">
              <button class="btn ghost small" data-a="tour-edit" data-id="${t.id}">Изменить</button>
              <button class="btn ghost small" data-a="tour-del" data-id="${t.id}">Удалить</button>
            </div>
          </div>
        `).join('') || '<div class="empty">Туров не найдено.</div>'}
      </div>
    `;
  } else if (S.tab === 'clients') {
    controls = `<div class="bar-controls"><button class="btn" data-a="client-new">Добавить клиента</button></div>`;
    body = `
      <div class="orders">
        ${S.clients.map(c => `
          <div class="arow">
            <div class="arow-main">
              <b>${esc(c.full_name)}</b>
              <span class="meta">${esc(c.phone)}${c.email ? ' · ' + esc(c.email) : ''}</span>
            </div>
            <div class="meta">
              ${c.passport_number ? 'Паспорт: ' + esc(c.passport_number) : 'Паспорт не указан'}
              ${c.notes ? '<br>' + esc(c.notes) : ''}
            </div>
            <div class="arow-act">
              <button class="btn ghost small" data-a="client-edit" data-id="${c.id}">Изменить</button>
              <button class="btn ghost small" data-a="client-del" data-id="${c.id}">Удалить</button>
            </div>
          </div>
        `).join('') || '<div class="empty">Клиентов пока нет.</div>'}
      </div>
    `;
  } else if (S.tab === 'bookings') {
    controls = `
      <div class="bar-controls">
        <button class="btn" data-a="booking-new">Новое бронирование</button>
        <label class="field">
          <span>Статус</span>
          <select id="bookingStatusSel">
            <option value="">Все</option>
            ${Object.entries(STATUS_LABEL).map(([k, v]) => `<option value="${k}" ${S.bookingStatus === k ? 'selected' : ''}>${v}</option>`).join('')}
          </select>
        </label>
      </div>
    `;
    body = `
      <div class="orders">
        ${S.bookings.map(b => `
          <div class="arow ord">
            <b>№${b.id}</b>
            <div class="arow-main">
              <b>${esc(b.tour_title)}</b>
              <span class="meta">${esc(b.client_name)} · ${esc(b.client_phone)}</span>
            </div>
            <div class="num">
              <b>${rub(b.total_price)}</b><br>
              <span class="meta">${b.people_count} чел.</span>
            </div>
            <div>
              <span class="pill ${STATUS_CLASS[b.status] || ''}">${STATUS_LABEL[b.status] || b.status}</span>
              ${b.comment ? `<div class="meta" style="margin-top:4px">${esc(b.comment)}</div>` : ''}
            </div>
            <div class="arow-act">
              <select data-change="booking-status" data-id="${b.id}" ${b.status === 'cancelled' ? 'disabled' : ''}>
                ${Object.entries(STATUS_LABEL).map(([k, v]) => `<option value="${k}" ${b.status === k ? 'selected' : ''}>${v}</option>`).join('')}
              </select>
            </div>
          </div>
        `).join('') || '<div class="empty">Бронирований нет.</div>'}
      </div>
    `;
  }

  $('#app').innerHTML = `<div class="wrap page scroll-page">
    <div class="scroll-head">
      <h1 style="margin-bottom:4px">Турагентство «КомфортОтдых»</h1>
      <p class="mut">Учёт стран, туров, клиентов и бронирований</p>
      <div class="tabs" role="group" aria-label="Разделы">${tabs.map(([k, t]) => `<button data-a="tab" data-t="${k}" aria-pressed="${S.tab === k}">${t}</button>`).join('')}</div>
      ${controls}
    </div>
    <div class="scroll-body">${body}</div>
  </div>`;

  const tSel = $('#tourCountrySel');
  if (tSel) tSel.addEventListener('change', async () => { S.tourCountry = tSel.value; await refresh(); });
  const bSel = $('#bookingStatusSel');
  if (bSel) bSel.addEventListener('change', async () => { S.bookingStatus = bSel.value; await refresh(); });
}

function openDialog(html) {
  const dlg = $('#dlg');
  dlg.innerHTML = html;
  dlg.showModal();
}

function countryDialog(c) {
  const v = c || { name: '', code: '', visa_required: false, description: '' };
  openDialog(`
    <form class="dlg" data-form="country" data-id="${c ? c.id : ''}">
      <div class="dlg-head"><h2 id="dlgTitle">${c ? 'Изменить страну' : 'Новая страна'}</h2><button class="icon-btn" type="button" data-a="dlg-close">×</button></div>
      <div class="form-grid">
        <label class="field"><span>Название</span><input type="text" name="name" required value="${esc(v.name)}"></label>
        <label class="field"><span>Код (2–5 букв)</span><input type="text" name="code" required maxlength="5" value="${esc(v.code)}" placeholder="TR"></label>
      </div>
      <label class="check"><input type="checkbox" name="visa_required" ${v.visa_required ? 'checked' : ''}><span>Требуется виза</span></label>
      <label class="field"><span>Описание</span><textarea name="description">${esc(v.description || '')}</textarea></label>
      <div class="error" id="dlgErr"></div>
      <button class="btn block" type="submit">Сохранить</button>
    </form>
  `);
}

function tourDialog(t) {
  const v = t || { country_id: S.countries[0]?.id || '', title: '', city: '', start_date: '2027-06-01', duration_days: 7, price: 50000, seats_total: 20, seats_available: 20, is_active: true, description: '' };
  openDialog(`
    <form class="dlg" data-form="tour" data-id="${t ? t.id : ''}">
      <div class="dlg-head"><h2 id="dlgTitle">${t ? 'Изменить тур' : 'Новый тур'}</h2><button class="icon-btn" type="button" data-a="dlg-close">×</button></div>
      <label class="field"><span>Страна</span>
        <select name="country_id" required>
          ${S.countries.map(c => `<option value="${c.id}" ${Number(v.country_id) === c.id ? 'selected' : ''}>${esc(c.name)}</option>`).join('')}
        </select>
      </label>
      <label class="field"><span>Название тура</span><input type="text" name="title" required value="${esc(v.title)}"></label>
      <div class="form-grid">
        <label class="field"><span>Город / курорт</span><input type="text" name="city" value="${esc(v.city || '')}"></label>
        <label class="field"><span>Дата вылета (ГГГГ-ММ-ДД)</span><input type="text" name="start_date" required value="${esc(v.start_date)}" placeholder="2027-06-15"></label>
        <label class="field"><span>Дней</span><input type="number" name="duration_days" min="1" max="90" required value="${v.duration_days}"></label>
        <label class="field"><span>Цена (₽)</span><input type="number" name="price" min="0" step="0.01" required value="${v.price}"></label>
        <label class="field"><span>Всего мест</span><input type="number" name="seats_total" min="1" required value="${v.seats_total}"></label>
        <label class="field"><span>Свободно мест</span><input type="number" name="seats_available" min="0" required value="${v.seats_available}"></label>
      </div>
      <label class="check"><input type="checkbox" name="is_active" ${v.is_active ? 'checked' : ''}><span>Активен (доступен к бронированию)</span></label>
      <label class="field"><span>Описание</span><textarea name="description">${esc(v.description || '')}</textarea></label>
      <div class="error" id="dlgErr"></div>
      <button class="btn block" type="submit">Сохранить</button>
    </form>
  `);
}

function clientDialog(c) {
  const v = c || { full_name: '', phone: '', email: '', passport_number: '', notes: '' };
  openDialog(`
    <form class="dlg" data-form="client" data-id="${c ? c.id : ''}">
      <div class="dlg-head"><h2 id="dlgTitle">${c ? 'Изменить клиента' : 'Новый клиент'}</h2><button class="icon-btn" type="button" data-a="dlg-close">×</button></div>
      <label class="field"><span>ФИО</span><input type="text" name="full_name" required value="${esc(v.full_name)}"></label>
      <div class="form-grid">
        <label class="field"><span>Телефон</span><input type="tel" name="phone" required value="${esc(v.phone)}" placeholder="+7 900 123-45-67"></label>
        <label class="field"><span>Email</span><input type="email" name="email" value="${esc(v.email || '')}"></label>
      </div>
      <label class="field"><span>Паспорт</span><input type="text" name="passport_number" value="${esc(v.passport_number || '')}"></label>
      <label class="field"><span>Заметки</span><textarea name="notes">${esc(v.notes || '')}</textarea></label>
      <div class="error" id="dlgErr"></div>
      <button class="btn block" type="submit">Сохранить</button>
    </form>
  `);
}

function bookingDialog() {
  const activeTours = S.tours.filter(t => t.is_active && t.seats_available > 0);
  openDialog(`
    <form class="dlg" data-form="booking">
      <div class="dlg-head"><h2 id="dlgTitle">Новое бронирование</h2><button class="icon-btn" type="button" data-a="dlg-close">×</button></div>
      <label class="field"><span>Тур</span>
        <select name="tour_id" required>
          ${activeTours.map(t => `<option value="${t.id}">${esc(t.title)} (${esc(t.country_name)}, мест: ${t.seats_available}, ${rub(t.price)})</option>`).join('')}
        </select>
      </label>
      <label class="field"><span>Клиент</span>
        <select name="client_id" required>
          ${S.clients.map(c => `<option value="${c.id}">${esc(c.full_name)} (${esc(c.phone)})</option>`).join('')}
        </select>
      </label>
      <label class="field"><span>Количество человек</span><input type="number" name="people_count" min="1" max="50" required value="1"></label>
      <label class="field"><span>Комментарий</span><textarea name="comment"></textarea></label>
      <div class="error" id="dlgErr"></div>
      <button class="btn block" type="submit">Создать бронирование</button>
    </form>
  `);
}

async function refresh() {
  await loadAll();
  render();
}

document.addEventListener('click', async e => {
  const el = e.target.closest('[data-a]');
  if (!el) return;
  const act = el.dataset.a;
  const id = Number(el.dataset.id);
  try {
    if (act === 'tab') { S.tab = el.dataset.t; render(); }
    else if (act === 'dlg-close') $('#dlg').close();
    else if (act === 'country-new') countryDialog(null);
    else if (act === 'country-edit') countryDialog(S.countries.find(x => x.id === id));
    else if (act === 'country-del') { await api('/api/comfort/countries/' + id, 'DELETE'); toast('Страна удалена'); await refresh(); }
    else if (act === 'tour-new') tourDialog(null);
    else if (act === 'tour-edit') tourDialog(S.tours.find(x => x.id === id));
    else if (act === 'tour-del') { await api('/api/comfort/tours/' + id, 'DELETE'); toast('Тур удалён'); await refresh(); }
    else if (act === 'client-new') clientDialog(null);
    else if (act === 'client-edit') clientDialog(S.clients.find(x => x.id === id));
    else if (act === 'client-del') { await api('/api/comfort/clients/' + id, 'DELETE'); toast('Клиент удалён'); await refresh(); }
    else if (act === 'booking-new') bookingDialog();
  } catch (err) {
    toast(err.message, true);
  }
});

document.addEventListener('change', async e => {
  const el = e.target.closest('[data-change="booking-status"]');
  if (!el) return;
  try {
    await api('/api/comfort/bookings/' + el.dataset.id, 'PATCH', { status: el.value });
    toast('Статус обновлён');
    await refresh();
  } catch (err) {
    toast(err.message, true);
    await refresh();
  }
});

document.addEventListener('submit', async e => {
  const f = e.target.closest('[data-form]');
  if (!f) return;
  e.preventDefault();
  const kind = f.dataset.form;
  const id = f.dataset.id;
  const errEl = $('#dlgErr');
  if (errEl) errEl.textContent = '';
  try {
    if (kind === 'country') {
      const body = { name: f.name.value, code: f.code.value, visa_required: f.visa_required.checked, description: f.description.value };
      await api('/api/comfort/countries' + (id ? '/' + id : ''), id ? 'PATCH' : 'POST', body);
    } else if (kind === 'tour') {
      const body = {
        country_id: Number(f.country_id.value),
        title: f.title.value,
        city: f.city.value,
        start_date: f.start_date.value,
        duration_days: Number(f.duration_days.value),
        price: Number(f.price.value),
        seats_total: Number(f.seats_total.value),
        seats_available: Number(f.seats_available.value),
        is_active: f.is_active.checked,
        description: f.description.value
      };
      await api('/api/comfort/tours' + (id ? '/' + id : ''), id ? 'PATCH' : 'POST', body);
    } else if (kind === 'client') {
      const body = {
        full_name: f.full_name.value,
        phone: f.phone.value,
        email: f.email.value,
        passport_number: f.passport_number.value,
        notes: f.notes.value
      };
      await api('/api/comfort/clients' + (id ? '/' + id : ''), id ? 'PATCH' : 'POST', body);
    } else if (kind === 'booking') {
      const body = {
        tour_id: Number(f.tour_id.value),
        client_id: Number(f.client_id.value),
        people_count: Number(f.people_count.value),
        comment: f.comment.value
      };
      await api('/api/comfort/bookings', 'POST', body);
    }
    $('#dlg').close();
    toast('Сохранено');
    await refresh();
  } catch (err) {
    if (errEl) errEl.textContent = err.message;
  }
});

(async function boot() {
  try {
    const me = await api('/api/auth/me');
    if (!me?.user || !['manager', 'admin'].includes(me.user.role)) {
      $('#app').innerHTML = `<div class="wrap page"><div class="panel" style="max-width:560px"><h1>Нет доступа</h1><p class="mut" style="margin:10px 0 16px">Для администрирования «КомфортОтдых» нужен аккаунт менеджера или администратора.</p><a class="btn" href="/#/admin">Вернуться в магазин</a></div></div>`;
      return;
    }
    await refresh();
  } catch {
    $('#app').innerHTML = `<div class="wrap page"><div class="panel" style="max-width:560px"><h1>Требуется вход</h1><p class="mut" style="margin:10px 0 16px">Войдите под менеджером или администратором в магазине «Рога и копыта».</p><a class="btn" href="/#/admin">Перейти к входу</a></div></div>`;
  }
})();
