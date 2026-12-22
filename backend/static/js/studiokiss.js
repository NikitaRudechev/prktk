const $ = (s, r = document) => r.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m]));
const rub = v => Math.round(Number(v || 0)).toLocaleString('ru-RU') + ' ₽';
const isStaff = () => S.user && ['manager', 'admin'].includes(S.user.role);

const REQ_STATUS = {
  new: 'Новая',
  confirmed: 'Подтверждена',
  completed: 'Выполнена',
  cancelled: 'Отменена'
};

// Локальные SVG-иллюстрации (работают без внешних CDN)
const ART_PALETTE = {
  portrait: ['#2b193d', '#b83b5e', '#f08a5d', 'Портретная съёмка'],
  wedding: ['#3d2c3e', '#9c528b', '#e6b89c', 'Свадебная история'],
  commercial: ['#1b2a4a', '#324a5f', '#6b9ac4', 'Коммерческая съёмка'],
  family: ['#3b2f2f', '#8d5b4c', '#d4a373', 'Семейная фотосессия'],
  business: ['#1c2541', '#3a506b', '#5bc0be', 'Деловой портрет'],
  lovestory: ['#4a1942', '#893168', '#e5989b', 'Love Story'],
  kids: ['#2d4059', '#ea5455', '#f07b3f', 'Детский праздник'],
  packshot: ['#222831', '#393e46', '#00adb5', 'Предметная съёмка'],
  fashion: ['#1a1a2e', '#533483', '#e94560', 'Модельное портфолио'],
  milan: ['#433d3c', '#8c7a6b', '#d9cab3', 'Зал «Милан» · 75 м²'],
  loft: ['#2c221e', '#6f4e37', '#c19a6b', 'Зал «Лофт» · 65 м²'],
  garden: ['#1e352f', '#335c49', '#84a98c', 'Зал «Оранжерея» · 60 м²'],
  neon: ['#14142b', '#4e148c', '#ff2e63', 'Зал «Неон» · 55 м²'],
  gal1: ['#2c1654', '#b83b5e', '#f9ed69', 'Вечерняя портретная серия'],
  gal2: ['#162447', '#1f4068', '#e43f5a', 'Свадебная классика в зале «Милан»'],
  gal3: ['#222831', '#4f3a65', '#c06c84', 'Editorial-съёмка для каталога'],
  gal4: ['#1b262c', '#0f4c75', '#3282b8', 'Креативный свет в зале «Неон»'],
  studio: ['#2a1f2d', '#6c3a5c', '#c86d85', 'Фотостудия StudioKiss']
};

function artSVG(key, labelOverride) {
  const [c1, c2, c3, defLabel] = ART_PALETTE[key] || ART_PALETTE.studio;
  const label = esc(labelOverride || defLabel);
  const gid = 'g_' + key + '_' + Math.random().toString(36).slice(2, 7);
  return `<svg viewBox="0 0 800 500" preserveAspectRatio="xMidYMid slice" role="img" aria-label="${label}">
    <defs>
      <linearGradient id="${gid}" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0%" stop-color="${c1}"/>
        <stop offset="55%" stop-color="${c2}"/>
        <stop offset="100%" stop-color="${c3}"/>
      </linearGradient>
    </defs>
    <rect width="800" height="500" fill="url(#${gid})"/>
    <circle cx="640" cy="110" r="140" fill="#ffffff" fill-opacity="0.1"/>
    <circle cx="170" cy="390" r="180" fill="#000000" fill-opacity="0.16"/>
    <rect x="60" y="60" width="680" height="380" rx="8" fill="none" stroke="#ffffff" stroke-opacity="0.22" stroke-width="2"/>
    <circle cx="400" cy="225" r="54" fill="none" stroke="#ffffff" stroke-opacity="0.4" stroke-width="3"/>
    <circle cx="400" cy="225" r="22" fill="#ffffff" fill-opacity="0.25"/>
    <text x="400" y="330" text-anchor="middle" fill="#ffffff" fill-opacity="0.88" font-family="Segoe UI, Arial, sans-serif" font-size="22" font-weight="700">${label}</text>
  </svg>`;
}

const GALLERY = [
  { key: 'gal1', title: 'Вечерняя портретная серия', desc: 'Мягкий контровой свет и естественная цветопередача в зале «Милан».' },
  { key: 'gal2', title: 'Свадебная классика', desc: 'Постановочная и репортажная съёмка с естественным светом из панорамных окон.' },
  { key: 'gal3', title: 'Editorial для брендов', desc: 'Коммерческая съёмка коллекций одежды и аксессуаров под ключ.' },
  { key: 'gal4', title: 'Креативный цветной свет', desc: 'Импульсные и постоянные RGB-источники в тёмном зале «Неон».' }
];

const S = {
  user: null,
  featured: [],
  interiors: [],
  servicesPage: { items: [], categories: [], total: 0, page: 1, page_size: 3, pages: 1 },
  selectedCat: '',
  page: 1,
  requests: [],
  galIdx: 0,
  intIdx: 0,
  timers: []
};

let toastTimer;
function toast(msg) {
  const el = $('#skToast');
  el.textContent = msg;
  el.classList.add('show');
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
  $('#themeBtn').textContent = dark ? 'Светлая' : 'Тёмная';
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

$('#burgerBtn').addEventListener('click', () => {
  const open = $('#skNav').classList.toggle('open');
  $('#burgerBtn').setAttribute('aria-expanded', String(open));
});

function clearTimers() {
  S.timers.forEach(clearInterval);
  S.timers = [];
}

function currentRoute() {
  return (location.hash.replace(/^#\/?/, '').split('/')[0]) || '';
}

function renderNav(active) {
  const items = [
    ['#/', 'Главная', ''],
    ['#/about', 'О нас', 'about'],
    ['#/services', 'Наши услуги', 'services'],
    ['#/contacts', 'Контакты', 'contacts']
  ];
  if (isStaff()) items.push(['#/requests', 'Заявки', 'requests']);
  $('#skNav').innerHTML = items
    .map(([h, t, k]) => `<a href="${h}" ${active === k ? 'aria-current="page"' : ''}>${t}</a>`)
    .join('');
}

function updateSlider(id, idx, total) {
  const track = $(`#${id} .sk-slides`);
  if (!track) return;
  const safe = ((idx % total) + total) % total;
  track.style.transform = `translateX(-${safe * 100}%)`;
  document.querySelectorAll(`#${id} .sk-dots button`).forEach((b, i) => {
    b.setAttribute('aria-current', i === safe ? 'true' : 'false');
  });
  if (id === 'galSlider') S.galIdx = safe;
  if (id === 'intSlider') S.intIdx = safe;
}

function startSliders() {
  clearTimers();
  if ($('#galSlider')) {
    S.timers.push(setInterval(() => updateSlider('galSlider', S.galIdx + 1, GALLERY.length), 5000));
  }
  if ($('#intSlider') && S.interiors.length > 1) {
    S.timers.push(setInterval(() => updateSlider('intSlider', S.intIdx + 1, S.interiors.length), 5500));
  }
}

function serviceCardHTML(s) {
  return `<article class="sk-card">
    <div class="sk-card-img">${artSVG(s.image_key, s.title)}</div>
    <div class="sk-card-body">
      <span class="sk-cat">${esc(s.category)}</span>
      <h3>${esc(s.title)}</h3>
      <p class="sk-mut">${esc(s.short_description)}</p>
      <div class="sk-card-foot">
        <span class="sk-price">${rub(s.price)}</span>
        <button class="sk-btn-sm ghost" type="button" data-a="svc-detail" data-id="${s.id}">Подробнее</button>
      </div>
    </div>
  </article>`;
}

function renderHome() {
  const galSlides = GALLERY.map(g => `
    <div class="sk-slide">
      <div class="sk-slide-art">
        ${artSVG(g.key, g.title)}
        <div class="sk-slide-cap">
          <h2>${esc(g.title)}</h2>
          <p>${esc(g.desc)}</p>
        </div>
      </div>
    </div>
  `).join('');

  const intSlides = S.interiors.map(z => `
    <div class="sk-slide">
      <div class="sk-slide-art">
        ${artSVG(z.image_key, z.name)}
        <div class="sk-slide-cap">
          <h3>${esc(z.name)} · ${z.area_sqm} м²</h3>
          <p>${esc(z.short_description)}</p>
          <span class="sk-price-tag">${rub(z.price_per_hour)} / час</span>
        </div>
      </div>
    </div>
  `).join('');

  $('#skMain').innerHTML = `
    <section class="sk-section" id="gallery">
      <div class="sk-wrap">
        <div class="sk-section-head">
          <h1>Фотостудия StudioKiss</h1>
          <a class="sk-btn" href="#orderBlock" data-a="scroll-order">Заказать мероприятие</a>
        </div>
        <div class="sk-slider" id="galSlider" aria-label="Галерея работ">
          <div class="sk-slides">${galSlides}</div>
          <div class="sk-slider-ctrl">
            <button type="button" data-a="slide" data-target="galSlider" data-dir="-1" aria-label="Предыдущий слайд">‹</button>
            <button type="button" data-a="slide" data-target="galSlider" data-dir="1" aria-label="Следующий слайд">›</button>
          </div>
          <div class="sk-dots">${GALLERY.map((_, i) => `<button type="button" data-a="dot" data-target="galSlider" data-idx="${i}" aria-current="${i === 0}" aria-label="Слайд ${i + 1}"></button>`).join('')}</div>
        </div>
      </div>
    </section>

    <section class="sk-section" aria-label="Блок меню">
      <div class="sk-wrap">
        <div class="sk-quick-menu">
          <a class="sk-qcard" href="#/about"><h3>О нас</h3><span class="sk-mut">История студии, свет и команда</span></a>
          <a class="sk-qcard" href="#/services"><h3>Наши услуги</h3><span class="sk-mut">Каталог съёмок с категориями и ценами</span></a>
          <a class="sk-qcard" href="#/contacts"><h3>Контакты</h3><span class="sk-mut">Адрес, телефоны, почта и схема проезда</span></a>
        </div>
      </div>
    </section>

    <section class="sk-section" id="servicesPreview">
      <div class="sk-wrap">
        <div class="sk-section-head">
          <h2>Наши услуги</h2>
          <a class="sk-btn-sm ghost" href="#/services">Все услуги →</a>
        </div>
        <div class="sk-grid">${S.featured.slice(0, 3).map(serviceCardHTML).join('')}</div>
      </div>
    </section>

    <section class="sk-section" id="interiors">
      <div class="sk-wrap">
        <div class="sk-section-head">
          <h2>Интерьерные студии</h2>
          <span class="sk-mut">4 оборудованных зала с естественным и импульсным светом</span>
        </div>
        <div class="sk-slider" id="intSlider" aria-label="Интерьерные студии">
          <div class="sk-slides">${intSlides}</div>
          <div class="sk-slider-ctrl">
            <button type="button" data-a="slide" data-target="intSlider" data-dir="-1" aria-label="Предыдущий зал">‹</button>
            <button type="button" data-a="slide" data-target="intSlider" data-dir="1" aria-label="Следующий зал">›</button>
          </div>
          <div class="sk-dots">${S.interiors.map((_, i) => `<button type="button" data-a="dot" data-target="intSlider" data-idx="${i}" aria-current="${i === 0}" aria-label="Зал ${i + 1}"></button>`).join('')}</div>
        </div>
      </div>
    </section>

    <section class="sk-section" id="orderBlock">
      <div class="sk-wrap">
        <div class="sk-panel">
          <h2 style="margin-bottom:6px">Заказать мероприятие</h2>
          <p class="sk-mut" style="margin-bottom:16px">Оставьте заявку — администратор свяжется с вами для подтверждения даты и выбора зала.</p>
          <form data-form="event-req" novalidate>
            <div class="sk-form-grid">
              <label class="sk-field"><span>Мероприятие</span>
                <input type="text" name="event_type" required placeholder="Например: Свадебная съёмка / День рождения">
              </label>
              <label class="sk-field"><span>ФИО</span>
                <input type="text" name="full_name" required placeholder="Иванова Анна Сергеевна">
              </label>
              <label class="sk-field"><span>Телефон</span>
                <input type="tel" name="phone" required placeholder="+7 900 123-45-67">
              </label>
              <label class="sk-field"><span>Электронная почта</span>
                <input type="email" name="email" required placeholder="name@example.com">
              </label>
              <label class="sk-field"><span>Предполагаемая дата</span>
                <input type="date" name="event_date" required>
              </label>
            </div>
            <div class="sk-err" id="reqErr"></div>
            <div id="reqOk"></div>
            <button class="sk-btn" type="submit">Отправить</button>
          </form>
        </div>
      </div>
    </section>
  `;
  S.galIdx = 0;
  S.intIdx = 0;
  startSliders();
}

function renderAbout() {
  clearTimers();
  $('#skMain').innerHTML = `
    <section class="sk-section">
      <div class="sk-wrap">
        <h1 style="margin-bottom:18px">О фотостудии StudioKiss</h1>
        <div class="sk-two-col">
          <div class="sk-card">
            <div class="sk-card-img" style="aspect-ratio:4/3">${artSVG('studio', 'Пространство StudioKiss')}</div>
          </div>
          <div class="sk-panel" style="display:flex;flex-direction:column;gap:12px;justify-content:center">
            <h2>Свет, пространство и команда</h2>
            <p>StudioKiss — современная фотостудия с четырьмя интерьерными залами общей площадью более 250 м². Мы работаем с частными клиентами, семьями, парами и коммерческими брендами.</p>
            <p class="sk-mut">В каждом зале установлены профессиональные импульсные и постоянные источники света, гримёрные столы, отпариватель и базовый реквизит. Можно прийти со своим фотографом или заказать съёмку под ключ у нашей команды.</p>
            <div style="margin-top:6px;display:flex;gap:10px;flex-wrap:wrap">
              <a class="sk-btn" href="#/services">Посмотреть услуги</a>
              <a class="sk-btn ghost" href="#/contacts">Контакты</a>
            </div>
          </div>
        </div>
      </div>
    </section>
  `;
}

async function loadServicesPage() {
  const params = new URLSearchParams({ page: String(S.page), page_size: '3' });
  if (S.selectedCat) params.set('category', S.selectedCat);
  S.servicesPage = await api('/api/studiokiss/services?' + params.toString());
}

function renderServices() {
  clearTimers();
  const sp = S.servicesPage;
  const pageBtns = [];
  for (let i = 1; i <= sp.pages; i++) {
    pageBtns.push(`<button class="sk-btn-sm ${i === sp.page ? '' : 'ghost'}" type="button" data-a="page" data-p="${i}">${i}</button>`);
  }
  $('#skMain').innerHTML = `
    <section class="sk-section">
      <div class="sk-wrap">
        <div class="sk-section-head">
          <h1>Наши услуги</h1>
          <span class="sk-mut">Найдено: ${sp.total}</span>
        </div>
        <div class="sk-filters" role="group" aria-label="Категории услуг">
          <button class="sk-chip" type="button" data-a="cat" data-c="" aria-pressed="${S.selectedCat === ''}">Все категории</button>
          ${sp.categories.map(c => `<button class="sk-chip" type="button" data-a="cat" data-c="${esc(c)}" aria-pressed="${S.selectedCat === c}">${esc(c)}</button>`).join('')}
        </div>
        <div class="sk-grid">
          ${sp.items.map(s => `<article class="sk-card">
            <div class="sk-card-img">${artSVG(s.image_key, s.title)}</div>
            <div class="sk-card-body">
              <span class="sk-cat">${esc(s.category)}</span>
              <h3>${esc(s.title)}</h3>
              <p class="sk-mut">${esc(s.description)}</p>
              <div class="sk-card-foot">
                <span class="sk-price">${rub(s.price)}</span>
                <a class="sk-btn-sm" href="#/" data-a="goto-order">Заказать</a>
              </div>
            </div>
          </article>`).join('') || '<p class="sk-mut">Услуг в этой категории нет.</p>'}
        </div>
        <div class="sk-pager" aria-label="Пагинация">
          <button class="sk-btn-sm ghost" type="button" data-a="page" data-p="${Math.max(1, sp.page - 1)}" ${sp.page <= 1 ? 'disabled' : ''}>← Назад</button>
          ${pageBtns.join('')}
          <button class="sk-btn-sm ghost" type="button" data-a="page" data-p="${Math.min(sp.pages, sp.page + 1)}" ${sp.page >= sp.pages ? 'disabled' : ''}>Вперёд →</button>
        </div>
      </div>
    </section>
  `;
}

function renderContacts() {
  clearTimers();
  $('#skMain').innerHTML = `
    <section class="sk-section">
      <div class="sk-wrap">
        <h1 style="margin-bottom:18px">Контакты</h1>
        <div class="sk-two-col">
          <div class="sk-panel" style="display:grid;gap:10px">
            <h2>Фотостудия StudioKiss</h2>
            <p><b>Адрес:</b> г. Петрозаводск, пр. Ленина, д. 24, 3 этаж, вход со стороны двора</p>
            <p><b>Телефоны:</b> +7 (8142) 55-01-02, +7 (900) 555-01-02</p>
            <p><b>Email:</b> hello@studiokiss.local</p>
            <p><b>Режим работы:</b> ежедневно с 09:00 до 22:00 по предварительной записи</p>
            <p class="sk-mut">Парковка для клиентов во дворе бесплатная, пропуск оформляется по звонку администратору.</p>
          </div>
          <div class="sk-panel" style="display:grid;gap:10px">
            <h2>Реквизиты организации</h2>
            <p><b>Организация:</b> ООО «СтудиоКисс» (учебный проект)</p>
            <p><b>ИНН:</b> 1001998877</p>
            <p><b>ОГРН:</b> 1241000012345</p>
            <p><b>Юридический адрес:</b> 185035, Республика Карелия, г. Петрозаводск, пр. Ленина, д. 24</p>
            <div style="margin-top:6px"><a class="sk-btn" href="#/" data-a="goto-order">Перейти к форме заказа</a></div>
          </div>
        </div>
      </div>
    </section>
  `;
}

async function renderRequests() {
  clearTimers();
  if (!isStaff()) {
    $('#skMain').innerHTML = `<section class="sk-section"><div class="sk-wrap"><div class="sk-panel"><h2>Нет доступа</h2><p class="sk-mut" style="margin-top:8px">Раздел заявок доступен только администратору и менеджеру.</p></div></div></section>`;
    return;
  }
  S.requests = await api('/api/studiokiss/admin/requests');
  $('#skMain').innerHTML = `
    <section class="sk-section">
      <div class="sk-wrap">
        <div class="sk-section-head">
          <h1>Заявки на мероприятия</h1>
          <span class="sk-mut">Всего: ${S.requests.length}</span>
        </div>
        <div class="sk-panel">
          ${S.requests.map(r => `
            <div class="sk-req-row">
              <b>#${r.id}</b>
              <div>
                <b>${esc(r.event_type)}</b>
                <div class="sk-mut">${esc(r.full_name)} · дата: ${esc(r.event_date)}</div>
              </div>
              <div class="sk-mut">
                ${esc(r.phone)}<br>${esc(r.email)}
              </div>
              <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
                <span class="sk-pill ${r.status}">${REQ_STATUS[r.status] || r.status}</span>
                <select data-change="req-status" data-id="${r.id}" style="min-height:36px;padding:4px 8px;border:1px solid var(--sk-line);border-radius:4px;background:var(--sk-surface)">
                  ${Object.entries(REQ_STATUS).map(([k, v]) => `<option value="${k}" ${r.status === k ? 'selected' : ''}>${v}</option>`).join('')}
                </select>
              </div>
            </div>
          `).join('') || '<p class="sk-mut">Заявок пока нет.</p>'}
        </div>
      </div>
    </section>
  `;
}

function openServiceModal(id) {
  const s = S.featured.find(x => x.id === id) || S.servicesPage.items.find(x => x.id === id);
  if (!s) return;
  $('#skDlg').innerHTML = `
    <div class="sk-dlg">
      <div class="sk-dlg-head">
        <h2 id="skDlgTitle">${esc(s.title)}</h2>
        <button class="sk-x" type="button" data-a="dlg-close" aria-label="Закрыть">×</button>
      </div>
      <div class="sk-card-img" style="border-radius:4px;margin-bottom:12px">${artSVG(s.image_key, s.title)}</div>
      <span class="sk-cat">${esc(s.category)}</span>
      <p style="margin:10px 0">${esc(s.description)}</p>
      <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;margin-top:14px">
        <span class="sk-price">${rub(s.price)}</span>
        <a class="sk-btn" href="#/" data-a="goto-order">Заказать мероприятие</a>
      </div>
    </div>
  `;
  $('#skDlg').showModal();
}

async function route() {
  const r = currentRoute();
  renderNav(r);
  $('#skNav').classList.remove('open');
  $('#burgerBtn').setAttribute('aria-expanded', 'false');

  if (r === 'about') renderAbout();
  else if (r === 'services') { await loadServicesPage(); renderServices(); }
  else if (r === 'contacts') renderContacts();
  else if (r === 'requests') await renderRequests();
  else renderHome();
}

document.addEventListener('click', async e => {
  const el = e.target.closest('[data-a]');
  if (!el) return;
  const act = el.dataset.a;
  if (act === 'slide') {
    const t = el.dataset.target;
    const dir = Number(el.dataset.dir);
    if (t === 'galSlider') updateSlider('galSlider', S.galIdx + dir, GALLERY.length);
    if (t === 'intSlider') updateSlider('intSlider', S.intIdx + dir, S.interiors.length);
  } else if (act === 'dot') {
    const t = el.dataset.target;
    const idx = Number(el.dataset.idx);
    if (t === 'galSlider') updateSlider('galSlider', idx, GALLERY.length);
    if (t === 'intSlider') updateSlider('intSlider', idx, S.interiors.length);
  } else if (act === 'svc-detail') {
    openServiceModal(Number(el.dataset.id));
  } else if (act === 'dlg-close') {
    $('#skDlg').close();
  } else if (act === 'scroll-order') {
    e.preventDefault();
    $('#orderBlock')?.scrollIntoView({ behavior: 'smooth' });
  } else if (act === 'goto-order') {
    e.preventDefault();
    if ($('#skDlg').open) $('#skDlg').close();
    location.hash = '#/';
    await route();
    $('#orderBlock')?.scrollIntoView({ behavior: 'smooth' });
  } else if (act === 'cat') {
    S.selectedCat = el.dataset.c;
    S.page = 1;
    await loadServicesPage();
    renderServices();
  } else if (act === 'page') {
    S.page = Number(el.dataset.p);
    await loadServicesPage();
    renderServices();
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }
});

document.addEventListener('change', async e => {
  const el = e.target.closest('[data-change="req-status"]');
  if (!el) return;
  try {
    await api(`/api/studiokiss/admin/requests/${el.dataset.id}`, 'PATCH', { status: el.value });
    toast('Статус заявки обновлён');
    await renderRequests();
  } catch (err) {
    toast(err.message);
  }
});

document.addEventListener('submit', async e => {
  const f = e.target.closest('[data-form="event-req"]');
  if (!f) return;
  e.preventDefault();
  const errEl = $('#reqErr');
  const okEl = $('#reqOk');
  errEl.textContent = '';
  okEl.innerHTML = '';
  try {
    const saved = await api('/api/studiokiss/requests', 'POST', {
      event_type: f.event_type.value,
      full_name: f.full_name.value,
      phone: f.phone.value,
      email: f.email.value,
      event_date: f.event_date.value
    });
    f.reset();
    okEl.innerHTML = `<div class="sk-ok-msg">Заявка №${saved.id} отправлена. Мы свяжемся с вами в ближайшее время.</div>`;
    toast('Заявка отправлена');
  } catch (err) {
    errEl.textContent = err.message;
  }
});

window.addEventListener('hashchange', route);

(async function boot() {
  try { S.user = (await api('/api/auth/me')).user; } catch { S.user = null; }
  const [feat, ints] = await Promise.all([
    api('/api/studiokiss/services?featured=true&page_size=3'),
    api('/api/studiokiss/interiors')
  ]);
  S.featured = feat.items;
  S.interiors = ints;
  await route();
})();
