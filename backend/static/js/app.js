'use strict';
/* Контакты учебные: замените на реальные данные при сдаче */
const SHOP = { phone: '+7 000 000-00-00', email: 'info@example.ru', address: 'Адрес уточняется' };

const $ = (s, r = document) => r.querySelector(s);
const esc = t => String(t ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const rub = n => Number(n).toLocaleString('ru-RU', { maximumFractionDigits: 2 }) + '\u00a0₽';
const isStaff = () => S.user && ['manager', 'admin'].includes(S.user.role);

const S = {
  user: null, cats: [], products: [],
  cart: { items: [], retail_total: 0, effective_total: 0 },
  f: { cat: 0, tag: '', q: '', stock: false, sort: 'name' },
  authMode: 'login', adminTab: 'stats', adminOrderFilter: '', note: ''
};

const ORDER_STATUS = { new: 'Новый', confirmed: 'Подтверждён', delivering: 'В доставке', completed: 'Выполнен', cancelled: 'Отменён' };
const PAY_STATUS = { pending: 'Ждёт оплаты', paid: 'Оплачен', failed: 'Ошибка оплаты', refunded: 'Возврат' };
const payClass = s => ({ paid: 'ok', pending: 'warn', failed: 'bad', refunded: 'bad' }[s] || '');

/* ---------- API ---------- */
async function api(path, method = 'GET', body) {
  const opts = { method, headers: {} };
  if (body instanceof FormData) opts.body = body;
  else if (body !== undefined) { opts.headers['Content-Type'] = 'application/json'; opts.body = JSON.stringify(body); }
  let r;
  try { r = await fetch('/api' + path, opts); } catch { throw new Error('Нет связи с сервером. Проверьте, что бэкенд запущен.'); }
  const d = await r.json().catch(() => ({}));
  if (!r.ok) {
    const e = d.detail;
    throw new Error(typeof e === 'string' ? e
      : Array.isArray(e) ? 'Проверьте поля: ' + e.map(x => (x.msg || '').replace('Value error, ', '')).join('; ')
      : 'Ошибка ' + r.status);
  }
  return d;
}

function toast(msg, bad) {
  const t = $('#toast');
  t.textContent = msg; t.classList.toggle('bad', !!bad); t.classList.add('show');
  clearTimeout(toast.t); toast.t = setTimeout(() => t.classList.remove('show'), 3200);
}

/* ---------- иконки и картинки ---------- */
const MAX_QTY = 9999;
const GLYPH = {
  'roga-kopyta': '<path d="M14 50c0-18 8-30 22-34 6-2 12 0 14 6-8-2-14 2-16 10-2 8-8 14-20 18z"/>',
  'shkury': '<path d="M18 14l10 4h8l10-4 8 10-6 8 4 14-8 10H22l-8-10 4-14-6-8z"/>',
  'kosti': '<g transform="rotate(-35 32 32)"><rect x="14" y="27" width="36" height="10" rx="5"/><circle cx="16" cy="25" r="5"/><circle cx="16" cy="39" r="5"/><circle cx="48" cy="25" r="5"/><circle cx="48" cy="39" r="5"/></g>',
  'sherst-puh-pero': '<path d="M48 12C30 14 18 28 16 48l4 4c4-2 8-6 10-10 10-2 18-12 18-30z"/><path d="M20 48L36 28"/>',
  'lakomstva': '<circle cx="20" cy="28" r="5"/><circle cx="30" cy="19" r="5"/><circle cx="43" cy="19" r="5"/><circle cx="53" cy="28" r="5"/><path d="M36 32c-8 0-14 8-14 14 0 5 4 6 8 5 4-1 6-1 12 0 4 1 8 0 8-5 0-6-6-14-14-14z"/>',
  'tehnicheskoe': '<path d="M32 10C24 22 18 30 18 40a14 14 0 0 0 28 0c0-10-6-18-14-30z"/>'
};
const catById = id => S.cats.find(c => c.id === id);
const catName = id => (catById(id) || {}).name || '';
function art(p) {
  if (p.image_url) return `<img src="${esc(p.image_url)}" alt="" loading="lazy">`;
  return '<span class="nophoto">нет фото</span>';
}
const ICON = {
  home: '<path d="M4 11l8-7 8 7v9H4z"/><path d="M10 20v-6h4v6"/>',
  list: '<path d="M4 6h16M4 12h16M4 18h10"/>',
  cart: '<path d="M3 4h3l2 11h10l2-8H7"/><circle cx="9" cy="19" r="1.5"/><circle cx="17" cy="19" r="1.5"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c1-4 4-6 8-6s7 2 8 6"/>'
};
const tabIcon = n => `<svg viewBox="0 0 24 24" aria-hidden="true">${ICON[n]}</svg>`;

/* ---------- данные ---------- */
const weightText = g => !g ? '' : g >= 1000 ? (g / 1000).toString().replace('.', ',') + '\u00a0кг' : g + '\u00a0г';
const cartCount = () => S.cart.items.reduce((s, i) => s + i.quantity, 0);

async function loadCatalog() {
  const [cats, prods] = await Promise.all([api('/categories'), api('/products')]);
  S.cats = cats; S.products = prods.items;
}
async function loadUser() {
  try { S.user = (await api('/auth/me')).user; S.cart = await api('/cart'); }
  catch { S.user = null; S.cart = { items: [], retail_total: 0, effective_total: 0 }; }
}


/* ---------- тема (светлая / тёмная) ---------- */
function currentTheme() {
  return document.documentElement.dataset.theme === 'dark' ? 'dark' : 'light';
}
function applyTheme(theme) {
  const t = theme === 'dark' ? 'dark' : 'light';
  document.documentElement.dataset.theme = t;
  try { localStorage.setItem('rk_theme', t); } catch {}
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.content = t === 'dark' ? '#12151a' : '#ffffff';
  const btn = $('#themeBtn');
  if (btn) btn.textContent = t === 'dark' ? 'Светлая тема' : 'Тёмная тема';
}

/* ---------- каркас: шапка, вкладки ---------- */
function chrome(page) {
  const n = cartCount();
  const links = [['#/', 'Главная', ''], ['#/catalog', 'Каталог', 'catalog'], ['#/about', 'О нас и контакты', 'about']];
  if (isStaff()) links.push(['#/admin', 'Менеджер-панель', 'admin']);
  $('#topNav').innerHTML = links.map(([h, t, k]) => `<a href="${h}" ${page === k ? 'aria-current="page"' : ''}>${t}</a>`).join('');
  $('#topActions').innerHTML = `<button class="btn" data-a="cart-open">Корзина${n ? ` (${n})` : ''}</button>` +
    (S.user ? `<a class="btn" href="#/account">${esc(S.user.name)}</a>` : `<button class="btn cta" data-a="auth-open">Войти</button>`);
  $('#tabbar').innerHTML =
    `<a class="tab" href="#/" ${page === '' ? 'aria-current="page"' : ''}>${tabIcon('home')}Главная</a>` +
    `<a class="tab" href="#/catalog" ${page === 'catalog' || page === 'product' ? 'aria-current="page"' : ''}>${tabIcon('list')}Каталог</a>` +
    `<button class="tab" data-a="cart-open">${tabIcon('cart')}Корзина${n ? `<span class="badge">${n}</span>` : ''}</button>` +
    `<a class="tab" href="#/account" ${['account', 'admin'].includes(page) ? 'aria-current="page"' : ''}>${tabIcon('user')}${S.user ? 'Кабинет' : 'Войти'}</a>`;
  const tb = $('#themeBtn');
  if (tb) tb.textContent = currentTheme() === 'dark' ? 'Светлая тема' : 'Тёмная тема';
}

/* ---------- блоки ---------- */
function priceTag(p, big) {
  return `<span class="tag num${big ? ' big' : ''}">${rub(p.retail_price)}<small>за ${esc(p.unit)}</small></span>`;
}
function tierLine(p) {
  return `<p class="tier-line">Опт от ${p.wholesale_min_qty}\u00a0${esc(p.unit)}: <b class="num">${rub(p.wholesale_price)}</b></p>`;
}
function itemCard(p) {
  const meta = [p.tags.join(', '), weightText(p.weight_grams)].filter(Boolean).join(' · ');
  return `<article class="item">
    <a class="item-art" href="#/product/${p.id}" aria-label="${esc(p.name)}">${art(p)}</a>
    <div class="item-body">
      <h3><a href="#/product/${p.id}">${esc(p.name)}</a></h3>
      <p class="meta">${esc(meta)}</p>
      <div>${priceTag(p)}</div>
      ${tierLine(p)}
      ${p.in_stock ? `<p class="stock num">В наличии: ${p.stock_quantity}\u00a0${esc(p.unit)}</p>` : ''}
    </div>
    <div class="item-act">${p.in_stock
      ? `<div class="buy-row"><input class="qty-in" type="number" min="1" max="${MAX_QTY}" value="1" inputmode="numeric" aria-label="Количество, ${esc(p.unit)}"><span class="unit">${esc(p.unit)}</span><button class="btn small" data-a="add" data-id="${p.id}">В корзину</button></div>`
      : '<span class="out">Нет в наличии</span>'}</div>
  </article>`;
}
function authForm() {
  const reg = S.authMode === 'register';
  return `<form data-form="auth" novalidate>
    <div class="seg" role="group" aria-label="Вход или регистрация">
      <button type="button" data-a="auth-mode" data-m="login" aria-pressed="${!reg}">Вход</button>
      <button type="button" data-a="auth-mode" data-m="register" aria-pressed="${reg}">Регистрация</button>
    </div>
    <label class="field"><span>Телефон</span><input type="tel" name="phone" autocomplete="tel" placeholder="+7 900 123-45-67" required></label>
    ${reg ? '<label class="field"><span>Имя</span><input type="text" name="name" autocomplete="name" required></label>' : ''}
    <label class="field"><span>Пароль${reg ? ' (от 6 символов)' : ''}</span><input type="password" name="password" autocomplete="${reg ? 'new-password' : 'current-password'}" required></label>
    <p class="error" data-err></p>
    <button class="btn block" type="submit">${reg ? 'Создать аккаунт' : 'Войти'}</button>
  </form>`;
}

/* ---------- страницы ---------- */
const pages = {};

pages[''] = () => {
  const counts = id => S.products.filter(p => p.category_id === id).length;
  const sample = S.products.find(p => p.in_stock && p.wholesale_price < p.retail_price) || S.products[0];
  return `<div class="wrap">
  <section class="hero">
    <div>
      <h1>Всё от животного, кроме мяса</h1>
      <p class="lead">Рога, копыта, шкуры, кости, шерсть и лакомства для собак. С одной штуки по розничной цене, от порога на карточке по оптовой.</p>
      <ul class="ledger" aria-label="Разделы каталога">
        ${S.cats.map(c => `<li><a href="#/catalog/${c.id}">${esc(c.name)}<span class="n">${counts(c.id)}</span></a></li>`).join('')}
      </ul>
    </div>
    <div class="panel">
      ${S.user
        ? `<h2>${esc(S.user.name)}</h2><p class="mut" style="margin:6px 0 16px">Вы вошли как ${esc(S.user.phone)}</p>
           <a class="btn block" href="#/catalog">Открыть каталог</a>
           <a class="btn ghost block" style="margin-top:10px" href="#/account">Мои заказы</a>`
        : `<h2>Вход и регистрация</h2><p class="mut">Нужны, чтобы собрать корзину и оформить заказ.</p>${authForm()}`}
    </div>
  </section>
  ${sample ? `<section class="explain" aria-labelledby="exp">
    <div><h2 id="exp">Чем больше берёте, тем ниже цена</h2>
      <p class="mut" style="margin-top:10px;max-width:32em">Порог опта указан на каждой карточке. Как только в корзине набирается нужное количество, цена этой позиции пересчитывается автоматически.</p></div>
    <div><p style="margin-bottom:8px;font-weight:700">${esc(sample.name)}</p>
      <div class="tiers num"><div>От 1\u00a0${esc(sample.unit)}<b>${rub(sample.retail_price)}</b></div><div>От ${sample.wholesale_min_qty}\u00a0${esc(sample.unit)}<b>${rub(sample.wholesale_price)}</b></div></div></div>
  </section>` : ''}
  </div>`;
};

const norm = (s) => String(s || '').toLowerCase().replace(/ё/g, 'е');
const SORTS = {
  name: ['А → Я', (a, b) => a.name.localeCompare(b.name, 'ru')],
  'name-desc': ['Я → А', (a, b) => b.name.localeCompare(a.name, 'ru')],
  new: ['Сначала новые', (a, b) => Date.parse(b.created_at) - Date.parse(a.created_at)],
  old: ['Сначала старые', (a, b) => Date.parse(a.created_at) - Date.parse(b.created_at)],
  'qty-desc': ['Количество: больше', (a, b) => b.stock_quantity - a.stock_quantity],
  'qty-asc': ['Количество: меньше', (a, b) => a.stock_quantity - b.stock_quantity],
  cheap: ['Цена: по возрастанию', (a, b) => a.retail_price - b.retail_price],
  rich: ['Цена: по убыванию', (a, b) => b.retail_price - a.retail_price]
};
function filtered() {
  const f = S.f, q = norm(f.q).trim();
  const l = S.products.filter(p => (!f.cat || p.category_id === f.cat) && (!f.tag || p.tags.includes(f.tag)) &&
    (!f.stock || p.in_stock) && (!q || norm(`${p.name} ${p.description || ''} ${p.tags.join(' ')}`).includes(q)));
  return l.sort((SORTS[f.sort] || SORTS.name)[1]);
}
function filtersHTML() {
  const tags = [...new Set(S.products.flatMap(p => p.tags))].sort((a, b) => a.localeCompare(b, 'ru'));
  const n = filtered().length;
  return `<div class="sheet-head only-phone" style="display:flex;justify-content:space-between;align-items:center"><h2>Фильтры</h2><button class="icon-btn" data-a="filter-close" aria-label="Закрыть">×</button></div>
  <label class="check stock-check"><input type="checkbox" data-change="stock" ${S.f.stock ? 'checked' : ''}><span>Только в наличии</span></label>
  <h3>Категория</h3>
  <ul class="flist">
    <li><button data-a="set-cat" data-id="0" aria-pressed="${!S.f.cat}">Все товары <span class="num">${S.products.length}</span></button></li>
    ${S.cats.map(c => `<li><button data-a="set-cat" data-id="${c.id}" aria-pressed="${S.f.cat === c.id}">${esc(c.name)} <span class="num">${S.products.filter(p => p.category_id === c.id).length}</span></button></li>`).join('')}
  </ul>
  <h3>Животное</h3>
  <ul class="flist">
    ${tags.map(t => `<li><button data-a="set-tag" data-t="${esc(t)}" aria-pressed="${S.f.tag === t}">${esc(t)}</button></li>`).join('')}
  </ul>
  <div class="sheet-foot only-phone" style="display:grid;gap:8px"><button class="btn block" data-a="filter-close">Показать ${n}</button><button class="btn ghost block" data-a="filter-reset">Сбросить</button></div>
  <button class="btn ghost small only-desk" data-a="filter-reset">Сбросить фильтры</button>`;
}
function chipsHTML() {
  return `<button class="chip" data-a="set-cat" data-id="0" aria-pressed="${!S.f.cat}">Все</button>` +
    S.cats.map(c => `<button class="chip" data-a="set-cat" data-id="${c.id}" aria-pressed="${S.f.cat === c.id}">${esc(c.name)}</button>`).join('');
}
pages.catalog = (arg) => {
  if (arg !== undefined && arg !== '') S.f.cat = Number(arg) || 0;
  return `<div class="wrap page cat-page">
    <div class="toolbar">
      <h1>Каталог</h1>
      <input type="search" id="q" data-input="q" placeholder="Поиск: часть названия, например «коп»" value="${esc(S.f.q)}" aria-label="Поиск по буквам в названии, описании и метках">
      <select id="catSel" data-change="cat" aria-label="Категория">
        <option value="0">Все категории</option>
        ${S.cats.map(c => `<option value="${c.id}" ${S.f.cat === c.id ? 'selected' : ''}>${esc(c.name)}</option>`).join('')}
      </select>
      <select data-change="sort" aria-label="Сортировка">
        ${Object.entries(SORTS).map(([k, v]) => `<option value="${k}" ${S.f.sort === k ? 'selected' : ''}>${v[0]}</option>`).join('')}
      </select>
      <button class="btn ghost only-phone" data-a="filter-open">Фильтры</button>
    </div>
    <div class="chips only-phone" id="chips"></div>
    <div class="catalog-grid">
      <aside class="filters" id="filters" aria-label="Фильтры"></aside>
      <section class="res" id="res"><p class="count" id="count"></p><div class="items" id="results"></div></section>
    </div></div>`;
};
function updateCatalog() {
  if (!$('#results')) return;
  const l = filtered();
  $('#chips').innerHTML = chipsHTML();
  if ($('#catSel')) $('#catSel').value = String(S.f.cat);
  $('#filters').innerHTML = filtersHTML();
  $('#count').textContent = l.length ? `Найдено: ${l.length}` : '';
  $('#results').innerHTML = l.map(itemCard).join('') ||
    `<div class="empty">Ничего не найдено. <button class="btn ghost small" data-a="filter-reset">Сбросить фильтры</button></div>`;
}

pages.product = (id) => {
  const p = S.products.find(x => x.id === Number(id));
  if (!p) return `<div class="wrap page"><div class="empty">Такого товара нет или он скрыт.<br><a class="btn" href="#/catalog">В каталог</a></div></div>`;
  return `<div class="wrap page">
   <p class="crumbs"><a href="#/catalog/${p.category_id}">${esc(catName(p.category_id))}</a></p>
   <div class="product">
    <div class="item-art" style="aspect-ratio:4/3">${art(p)}</div>
    <div style="display:grid;gap:16px;align-content:start">
      <h1 style="font-size:clamp(26px,7vw,40px)">${esc(p.name)}</h1>
      <div>${priceTag(p, true)}</div>
      <div class="tiers num"><div>От 1\u00a0${esc(p.unit)}<b>${rub(p.retail_price)}</b></div><div>От ${p.wholesale_min_qty}\u00a0${esc(p.unit)}<b>${rub(p.wholesale_price)}</b></div></div>
      ${p.description ? `<p style="max-width:40em">${esc(p.description)}</p>` : ''}
      <dl class="facts">
        ${p.tags.length ? `<dt>Животное</dt><dd>${esc(p.tags.join(', '))}</dd>` : ''}
        ${p.weight_grams ? `<dt>Вес единицы</dt><dd>${weightText(p.weight_grams)}</dd>` : ''}
        ${p.composition ? `<dt>Состав</dt><dd>${esc(p.composition)}</dd>` : ''}
        <dt>Наличие</dt><dd>${p.in_stock ? `В наличии: ${p.stock_quantity}\u00a0${esc(p.unit)}` : 'Нет в наличии'}</dd>
      </dl>
      ${p.in_stock ? `<div class="buybar">
        <div class="stepper"><button data-a="pq" data-d="-1" aria-label="Меньше">−</button><input type="number" id="pq" value="1" min="1" max="${MAX_QTY}" inputmode="numeric" aria-label="Количество"><button data-a="pq" data-d="1" aria-label="Больше">+</button></div>
        <button class="btn" data-a="add-qty" data-id="${p.id}">В корзину</button></div>` : ''}
    </div>
   </div></div>`;
};

pages.about = () => `<div class="wrap page" style="max-width:820px;margin:0 auto">
  <h1>О нас</h1>
  <p style="margin:14px 0;max-width:40em">«Рога и копыта» торгует побочными продуктами животного происхождения, кроме мяса: рогами, копытами, шкурами, костями, шерстью и пухом, лакомствами для собак и техническим сырьём.</p>
  <p class="note">Это учебный проект. Описание, товары, цены и контакты ниже демонстрационные.</p>
  <h2 style="margin:28px 0 8px">Контакты</h2>
  <dl class="kv"><div><dt>Телефон</dt><dd>${esc(SHOP.phone)}</dd></div><div><dt>Почта</dt><dd>${esc(SHOP.email)}</dd></div><div><dt>Адрес</dt><dd>${esc(SHOP.address)}</dd></div></dl>
  <h2 style="margin:28px 0 8px">Как устроены цены</h2>
  <p style="max-width:40em">С одной единицы товар стоит как в рознице. Когда количество одной позиции в корзине достигает порога опта, цена этой позиции становится оптовой. Для оптового заказа и оплаты по счёту нужны название компании и ИНН.</p>
</div>`;

/* ---- корзина ---- */
function cartHTML() {
  const c = S.cart;
  let body;
  if (!S.user) body = `<div class="empty">Войдите, чтобы собирать корзину и оформлять заказы.<br><button class="btn" data-a="auth-open">Войти</button></div>`;
  else if (!c.items.length) body = `<div class="empty">В корзине пусто. Выберите товары в каталоге.<br><a class="btn" href="#/catalog" data-a="cart-close">Открыть каталог</a></div>`;
  else body = c.items.map(i => {
    const wins = i.applied_price < i.retail_price;
    const left = i.wholesale_min_qty - i.quantity;
    return `<div class="line">
      <div><b>${esc(i.name)}</b><div class="meta num">${rub(i.applied_price)} за ${esc(i.unit)}</div></div>
      <b class="num" style="text-align:right">${rub(i.line_total)}</b>
      <div class="stepper"><button data-a="qty" data-id="${i.product_id}" data-q="${i.quantity - 1}" aria-label="Меньше">−</button><input type="number" class="qty-cart" min="1" max="${MAX_QTY}" value="${i.quantity}" inputmode="numeric" data-change="cart-qty" data-id="${i.product_id}" aria-label="Количество"><button data-a="qty" data-id="${i.product_id}" data-q="${i.quantity + 1}" aria-label="Больше">+</button></div>
      <button class="btn ghost small" data-a="qty" data-id="${i.product_id}" data-q="0">Убрать</button>
      <p class="hint ${wins ? 'win' : ''}">${wins ? `Оптовая цена: ${rub(i.wholesale_price)}` : `Ещё ${left}\u00a0${esc(i.unit)}, и цена станет ${rub(i.wholesale_price)}`}</p>
    </div>`;
  }).join('');
  const foot = S.user && c.items.length ? `<div class="drawer-foot">
      ${c.effective_total < c.retail_total ? `<p class="meta num" style="margin-bottom:4px">По рознице было бы ${rub(c.retail_total)}</p>` : ''}
      <div class="total num"><span>Итого</span><span>${rub(c.effective_total)}</span></div>
      <a class="btn block" href="#/checkout" data-a="cart-close">Оформить заказ</a></div>` : '';
  return `<div class="drawer-head"><h2>Корзина</h2><button class="icon-btn" data-a="cart-close" aria-label="Закрыть корзину">×</button></div><div class="drawer-body">${body}</div>${foot}`;
}
function openCart() { $('#cart').innerHTML = cartHTML(); $('#cart').classList.add('open'); $('#cart').setAttribute('aria-hidden', 'false'); $('#scrim').hidden = false; $('#cart .icon-btn')?.focus(); }
function closeOverlays() {
  $('#cart').classList.remove('open'); $('#cart').setAttribute('aria-hidden', 'true');
  $('#filters')?.classList.remove('open'); $('#scrim').hidden = true;
}
function refreshCart() { chrome(currentPage()); if ($('#cart').classList.contains('open')) $('#cart').innerHTML = cartHTML(); }

/* ---- оформление ---- */
pages.checkout = () => {
  if (!S.user) return needAuth('Войдите, чтобы оформить заказ.');
  if (!S.cart.items.length) return `<div class="wrap page"><div class="empty">В корзине пусто.<br><a class="btn" href="#/catalog">В каталог</a></div></div>`;
  const c = S.cart;
  return `<div class="wrap page"><h1 style="margin-bottom:16px">Оформление заказа</h1>
  <div class="cols">
   <form data-form="checkout" novalidate>
    <div class="form-grid">
      <label class="field"><span>Тип заказа</span><select name="order_type"><option value="retail">Розница</option><option value="wholesale">Опт, для компаний</option></select></label>
      <label class="field"><span>Получение</span><select name="delivery_type"><option value="pickup">Самовывоз</option><option value="city_courier">Курьер по городу</option><option value="region_tk">Транспортная компания</option></select></label>
      <label class="field full" data-show="addr" hidden><span>Адрес доставки</span><input type="text" name="delivery_address" autocomplete="street-address"></label>
      <label class="field"><span>Имя получателя</span><input type="text" name="customer_name" value="${esc(S.user.name)}" autocomplete="name"></label>
      <label class="field"><span>Телефон</span><input type="tel" name="customer_phone" value="${esc(S.user.phone)}" autocomplete="tel"></label>
      <label class="field" data-show="firm" hidden><span>Компания</span><input type="text" name="company_name" autocomplete="organization"></label>
      <label class="field" data-show="firm" hidden><span>ИНН</span><input type="text" name="inn" inputmode="numeric" maxlength="12"><small>10 цифр для организации, 12 для ИП</small></label>
      <label class="field full"><span>Оплата</span><select name="payment_method"><option value="card">Банковская карта</option><option value="sbp">СБП</option><option value="yandex_split">Яндекс Сплит</option><option value="invoice">Счёт для компании</option></select></label>
      <label class="field full"><span>Комментарий</span><textarea name="comment" rows="2"></textarea></label>
    </div>
    <label class="check"><input type="checkbox" name="consent_pd"><span>Согласен на обработку персональных данных</span></label>
    <p class="error" data-err></p>
    <button class="btn" type="submit">Подтвердить заказ</button>
   </form>
   <aside class="sum"><h2 style="font-size:20px;margin-bottom:8px">Ваш заказ</h2>
    ${c.items.map(i => `<div class="l"><span>${esc(i.name)} × ${i.quantity}</span><b class="num">${rub(i.line_total)}</b></div>`).join('')}
    <div class="total num" style="margin:10px 0 0;border-top:2px solid var(--ink);padding-top:10px"><span>К оплате</span><span>${rub(c.effective_total)}</span></div>
   </aside></div></div>`;
};
function payStep(o, method) {
  $('#view').innerHTML = `<div class="wrap page" style="max-width:560px;margin:0 auto"><h1>Заказ №${o.order_id} оформлен</h1>
   <p style="margin:12px 0">Сумма: <b class="num">${rub(o.total_amount)}</b></p>
   <p class="note">Тестовая оплата: деньги не списываются.</p>
   <p class="error" data-err></p>
   <button class="btn" data-a="pay" data-id="${o.order_id}">Оплатить (тест)</button>
   <a class="btn ghost" style="margin-left:8px" href="#/account">Оплатить позже</a></div>`;
}

/* ---- кабинет ---- */
function needAuth(text) {
  return `<div class="wrap page" style="max-width:480px;margin:0 auto"><div class="panel"><h2>${text}</h2>${authForm()}</div></div>`;
}
pages.account = async () => {
  if (!S.user) return needAuth('Войдите в кабинет');
  const list = await api('/orders/my');
  return `<div class="wrap page"><div class="cols acc">
   <aside><h1 style="font-size:30px">${esc(S.user.name)}</h1>
    <p class="mut" style="margin:4px 0 16px">${esc(S.user.phone)}</p>
    <div style="display:grid;gap:8px">${isStaff() ? '<a class="btn" href="#/admin">Менеджер-панель</a>' : ''}<button class="btn ghost" data-a="logout">Выйти</button></div></aside>
   <section><h2 style="margin-bottom:12px">Мои заказы</h2>
    <div class="orders">${list.map(o => `<article class="order">
      <div class="order-h"><b>Заказ №${o.id}</b><b class="num">${rub(o.total_amount)}</b></div>
      <div class="meta">${new Date(o.created_at).toLocaleString('ru-RU', { dateStyle: 'medium', timeStyle: 'short' })}</div>
      <div><span class="pill">${ORDER_STATUS[o.status] || o.status}</span> <span class="pill ${payClass(o.payment_status)}">${PAY_STATUS[o.payment_status] || o.payment_status}</span></div>
      <ul>${o.items.map(i => `<li>${esc(i.product_name)} × ${i.quantity}, ${rub(i.line_total)}</li>`).join('')}</ul>
      ${o.payment_status === 'pending' && o.payment_method !== 'invoice' ? `<div><button class="btn small" data-a="pay" data-id="${o.id}">Оплатить (тест)</button></div>` : ''}
    </article>`).join('') || '<div class="empty">Заказов пока нет. <a href="#/catalog">Открыть каталог</a></div>'}</div></section>
  </div></div>`;
};

/* ---- админка ---- */
pages.admin = async () => {
  if (!S.user) return needAuth('Войдите как менеджер');
  if (!isStaff()) return `<div class="wrap page"><div class="empty">У этого аккаунта нет доступа к админке.</div></div>`;
  const tabs = [['stats', 'Сводка'], ['products', 'Товары'], ['orders', 'Заказы']];
  let inner = '';
  if (S.adminTab === 'stats') {
    const s = await api('/admin/stats'), max = Math.max(1, ...Object.values(s.orders_by_status));
    inner = `<dl class="kv num"><div><dt>Заказов всего</dt><dd>${s.orders_total}</dd></div><div><dt>Выручка по оплаченным</dt><dd>${rub(s.revenue_paid)}</dd></div><div><dt>Товаров в каталоге</dt><dd>${s.products_active}</dd></div><div><dt>Скрытых товаров</dt><dd>${s.products_hidden}</dd></div><div><dt>Клиентов</dt><dd>${s.customers}</dd></div></dl>
     <h2 style="margin:24px 0 8px;font-size:20px">Заказы по статусам</h2>
     ${Object.entries(s.orders_by_status).map(([k, v]) => `<div style="margin-bottom:10px"><div style="display:flex;justify-content:space-between"><span>${ORDER_STATUS[k] || k}</span><b class="num">${v}</b></div><div class="bar"><i style="width:${v / max * 100}%"></i></div></div>`).join('')}`;
  } else if (S.adminTab === 'products') {
    const l = (await api('/admin/products')).items; S.adminProducts = l;
    inner = `<div style="margin-bottom:12px"><button class="btn" data-a="p-new">Добавить товар</button></div>
     <div class="orders">${l.map(p => `<div class="arow"><div class="arow-main"><b>${esc(p.name)}</b><span class="meta">${esc(catName(p.category_id))}</span></div>
       <div class="num">${rub(p.retail_price)} · опт ${rub(p.wholesale_price)} от ${p.wholesale_min_qty}${!p.is_active ? ' <span class="pill bad">Скрыт</span>' : ''}${!p.in_stock ? ' <span class="pill warn">Нет в наличии</span>' : ''}</div>
       <div class="arow-act"><button class="btn ghost small" data-a="p-edit" data-id="${p.id}">Изменить</button><button class="btn ghost small" data-a="p-toggle" data-id="${p.id}">${p.is_active ? 'Скрыть' : 'Показать'}</button></div></div>`).join('')}</div>`;
  } else {
    const q = S.adminOrderFilter ? '?status=' + S.adminOrderFilter : '';
    const l = await api('/admin/orders' + q);
    inner = `<label class="field" style="max-width:260px"><span>Статус</span><select data-change="order-filter"><option value="">Все</option>${Object.entries(ORDER_STATUS).map(([k, v]) => `<option value="${k}" ${S.adminOrderFilter === k ? 'selected' : ''}>${v}</option>`).join('')}</select></label>
     <div class="orders">${l.map(o => `<div class="arow ord"><b>№${o.id}</b>
       <div class="arow-main"><span>${esc(o.customer_name)}</span><span class="meta">${esc(o.customer_phone)}${o.company_name ? ' · ' + esc(o.company_name) : ''}</span></div>
       <div class="num"><b>${rub(o.total_amount)}</b><br><span class="pill ${payClass(o.payment_status)}">${PAY_STATUS[o.payment_status]}</span></div>
       <div class="meta">${o.items.map(i => esc(i.product_name) + ' × ' + i.quantity).join('<br>')}</div>
       <div class="arow-act"><select data-change="order-status" data-id="${o.id}" aria-label="Статус заказа ${o.id}">${Object.entries(ORDER_STATUS).map(([k, v]) => `<option value="${k}" ${o.status === k ? 'selected' : ''}>${v}</option>`).join('')}</select>
       ${o.payment_method === 'invoice' && o.payment_status !== 'paid' ? `<button class="btn small" data-a="inv-paid" data-id="${o.id}">Счёт оплачен</button>` : ''}</div></div>`).join('') || '<div class="empty">Заказов нет.</div>'}</div>`;
  }
  const servicesHub = `<div class="services-hub">
   <div class="services-hub-title">Другие сервисы (единый сервер)</div>
   <div class="services-hub-list">
     <a class="btn ghost small" href="/studiokiss">Фотостудия «StudioKiss»</a>
     <a class="btn ghost small" href="/video">Видеохостинг</a>
     <a class="btn ghost small" href="/comfort">Турагентство «КомфортОтдых»</a>
   </div>
  </div>`;
  return `<div class="wrap page"><h1 style="font-size:clamp(26px,6vw,36px)">Менеджер-панель</h1>
   ${servicesHub}
   <div class="tabs" role="group" aria-label="Разделы админки">${tabs.map(([k, t]) => `<button data-a="admin-tab" data-t="${k}" aria-pressed="${S.adminTab === k}">${t}</button>`).join('')}</div>${inner}</div>`;
};
function productDialog(p) {
  const v = p || { name: '', category_id: S.cats[0]?.id, retail_price: '', wholesale_price: '', wholesale_min_qty: 10, unit: 'шт', weight_grams: '', tags: [], description: '', composition: '', in_stock: true, is_active: true, stock_quantity: 0 };
  $('#editDlg').innerHTML = `<form class="dlg" data-form="product" data-id="${p ? p.id : ''}" novalidate>
   <div class="dlg-head"><h2 id="editTitle" style="font-size:22px">${p ? 'Изменить товар' : 'Новый товар'}</h2><button class="icon-btn" type="button" data-a="dlg-close" aria-label="Закрыть">×</button></div>
   <label class="field"><span>Название</span><input type="text" name="name" value="${esc(v.name)}"></label>
   <label class="field"><span>Категория</span><select name="category_id">${S.cats.map(c => `<option value="${c.id}" ${c.id === v.category_id ? 'selected' : ''}>${esc(c.name)}</option>`).join('')}</select></label>
   <div class="form-grid"><label class="field"><span>Розница, ₽</span><input type="number" name="retail_price" step="0.01" min="0" value="${esc(v.retail_price)}"></label>
   <label class="field"><span>Опт, ₽</span><input type="number" name="wholesale_price" step="0.01" min="0" value="${esc(v.wholesale_price)}"></label>
   <label class="field"><span>Порог опта</span><input type="number" name="wholesale_min_qty" min="1" value="${esc(v.wholesale_min_qty)}"></label>
   <label class="field"><span>Единица</span><select name="unit">${['шт', 'кг', 'уп'].map(u => `<option ${u === v.unit ? 'selected' : ''}>${u}</option>`).join('')}</select></label>
   <label class="field"><span>Остаток на складе</span><input type="number" name="stock_quantity" min="0" step="1" value="${esc(v.stock_quantity ?? 0)}"></label>
   <label class="field"><span>Вес единицы, г</span><input type="number" name="weight_grams" min="1" value="${esc(v.weight_grams ?? '')}"></label>
   <label class="field"><span>Животное (через запятую)</span><input type="text" name="tags" value="${esc(v.tags.join(', '))}"></label></div>
   <label class="field"><span>Описание</span><textarea name="description">${esc(v.description || '')}</textarea></label>
   <label class="field"><span>Состав</span><input type="text" name="composition" value="${esc(v.composition || '')}"></label>
   <label class="field"><span>Фото (JPG, PNG, WEBP до 2 МБ)</span><input type="file" name="image" accept="image/jpeg,image/png,image/webp"></label>
   <label class="check"><input type="checkbox" name="in_stock" ${v.in_stock ? 'checked' : ''}><span>В наличии</span></label>
   <label class="check"><input type="checkbox" name="is_active" ${v.is_active ? 'checked' : ''}><span>Показывать в каталоге</span></label>
   <p class="error" data-err></p><button class="btn block" type="submit">Сохранить</button></form>`;
  $('#editDlg').showModal();
}

/* ---------- маршрутизатор ---------- */
function currentPage() { return (location.hash.replace(/^#\/?/, '').split('/')[0]) || ''; }
let routeToken = 0;
async function route() {
  const token = ++routeToken;
  const [name, arg] = location.hash.replace(/^#\/?/, '').split('/');
  const key = pages[name || ''] ? (name || '') : '';
  closeOverlays();
  chrome(key);
  document.body.classList.toggle('is-catalog', key === 'catalog');
  let html;
  try { html = await pages[key](arg); } catch (e) { html = `<div class="wrap page"><div class="empty">${esc(e.message)}</div></div>`; }
  if (token !== routeToken) return;
  $('#view').innerHTML = html;
  if (key === 'catalog') updateCatalog();
  window.scrollTo(0, 0);
  document.title = ({ catalog: 'Каталог', product: 'Товар', about: 'О нас', account: 'Кабинет', admin: 'Менеджер-панель', checkout: 'Заказ' }[key] || 'Сырьё животного происхождения') + ' — Рога и копыта';
}

/* ---------- действия ---------- */
async function guard(fn) { try { await fn(); } catch (e) { toast(e.message, true); } }
const actions = {
  'cart-open': () => openCart(),
  'cart-close': () => closeOverlays(),
  'auth-open': () => { closeOverlays(); $('#authDlg').innerHTML = `<div class="dlg"><div class="dlg-head"><h2 id="authTitle">Вход в магазин</h2><button class="icon-btn" data-a="dlg-close" aria-label="Закрыть">×</button></div>${authForm()}</div>`; $('#authDlg').showModal(); },
  'dlg-close': (el) => el.closest('dialog').close(),
  'auth-mode': (el) => { S.authMode = el.dataset.m; if (el.closest('dialog')) el.closest('form').outerHTML = authForm(); else route(); },
  'logout': () => guard(async () => { await api('/auth/logout', 'POST'); await loadUser(); location.hash = '#/'; route(); toast('Вы вышли'); }),
  'add': (el) => guard(async () => { if (!S.user) return actions['auth-open'](); const inp = el.closest('.buy-row')?.querySelector('input'); const q = Math.min(MAX_QTY, Math.max(1, Math.floor(+inp?.value) || 1)); S.cart = await api('/cart/items', 'POST', { product_id: +el.dataset.id, quantity: q }); refreshCart(); toast('Добавлено в корзину'); }),
  'add-qty': (el) => guard(async () => { if (!S.user) return actions['auth-open'](); const q = Math.min(MAX_QTY, Math.max(1, Math.floor(+$('#pq').value) || 1)); S.cart = await api('/cart/items', 'POST', { product_id: +el.dataset.id, quantity: q }); refreshCart(); toast('Добавлено в корзину'); }),
  'pq': (el) => { const i = $('#pq'); i.value = Math.min(MAX_QTY, Math.max(1, (+i.value || 1) + +el.dataset.d)); },
  'qty': (el) => guard(async () => { S.cart = await api('/cart/items/' + el.dataset.id, 'PATCH', { quantity: Math.min(MAX_QTY, Math.max(0, +el.dataset.q)) }); refreshCart(); }),
  'set-cat': (el) => { S.f.cat = +el.dataset.id; updateCatalog(); if (el.closest('#filters')) $('#filters').classList.add('open'); },
  'set-tag': (el) => { S.f.tag = S.f.tag === el.dataset.t ? '' : el.dataset.t; updateCatalog(); $('#filters').classList.add('open'); },
  'filter-open': () => { $('#filters').classList.add('open'); $('#scrim').hidden = false; },
  'filter-close': () => closeOverlays(),
  'filter-reset': () => { S.f = { ...S.f, cat: 0, tag: '', q: '', stock: false }; if ($('#q')) $('#q').value = ''; updateCatalog(); },
  'pay': (el) => guard(async () => { const id = el.dataset.id; await api(`/payments/${id}/init`, 'POST'); await api(`/payments/${id}/sandbox-confirm`, 'POST'); toast(`Заказ №${id} оплачен (тест)`); location.hash = '#/account'; route(); }),
  'admin-tab': (el) => { S.adminTab = el.dataset.t; route(); },
  'p-new': () => productDialog(null),
  'p-edit': (el) => productDialog(S.adminProducts.find(p => p.id === +el.dataset.id)),
  'p-toggle': (el) => guard(async () => { const p = S.adminProducts.find(x => x.id === +el.dataset.id); await api('/admin/products/' + p.id, 'PATCH', { is_active: !p.is_active }); await loadCatalog(); route(); }),
  'inv-paid': (el) => guard(async () => { await api(`/admin/orders/${el.dataset.id}/payment`, 'PATCH', { payment_status: 'paid' }); route(); }),
  'theme-toggle': () => applyTheme(currentTheme() === 'dark' ? 'light' : 'dark')
};
const changes = {
  'cart-qty': (el) => guard(async () => { const q = Math.min(MAX_QTY, Math.max(1, Math.floor(+el.value) || 1)); S.cart = await api('/cart/items/' + el.dataset.id, 'PATCH', { quantity: q }); refreshCart(); }),
  stock: (el) => { S.f.stock = el.checked; updateCatalog(); },
  sort: (el) => { S.f.sort = el.value; updateCatalog(); },
  cat: (el) => { S.f.cat = +el.value; updateCatalog(); },
  'order-filter': (el) => { S.adminOrderFilter = el.value; route(); },
  'order-status': (el) => guard(async () => { await api(`/admin/orders/${el.dataset.id}/status`, 'PATCH', { status: el.value }); toast('Статус обновлён'); }).then(() => route())
};

document.addEventListener('click', e => {
  if (e.target === $('#scrim')) return closeOverlays();
  const el = e.target.closest('[data-a]');
  if (!el) return;
  const fn = actions[el.dataset.a];
  if (fn) { if (el.tagName === 'BUTTON') e.preventDefault(); fn(el); }
});
document.addEventListener('change', e => { const el = e.target.closest('[data-change]'); if (el) changes[el.dataset.change](el); toggleCheckout(e.target); });
document.addEventListener('input', e => {
  if (e.target.dataset.input === 'q') { S.f.q = e.target.value; clearTimeout(S.qt); S.qt = setTimeout(updateCatalog, 150); }
});
document.addEventListener('keydown', e => { if (e.key === 'Escape') closeOverlays(); });
window.addEventListener('hashchange', route);

function toggleCheckout(t) {
  const form = t.closest && t.closest('[data-form=checkout]'); if (!form) return;
  const f = form.elements;
  const firm = f.order_type.value === 'wholesale' || f.payment_method.value === 'invoice';
  form.querySelectorAll('[data-show=addr]').forEach(x => x.hidden = f.delivery_type.value === 'pickup');
  form.querySelectorAll('[data-show=firm]').forEach(x => x.hidden = !firm);
}

document.addEventListener('submit', async e => {
  const form = e.target.closest('[data-form]'); if (!form) return;
  e.preventDefault();
  const err = $('[data-err]', form), f = form.elements, kind = form.dataset.form;
  const setErr = m => { if (err) err.textContent = m; };
  setErr('');
  try {
    if (kind === 'auth') {
      const b = { phone: f.phone.value, password: f.password.value };
      if (S.authMode === 'register') { b.name = f.name.value; await api('/auth/register', 'POST', b); }
      await api('/auth/login', 'POST', b);
      await loadUser();
      if ($('#authDlg').open) $('#authDlg').close();
      toast('Вы вошли'); route();
    } else if (kind === 'checkout') {
      const o = await api('/orders', 'POST', {
        order_type: f.order_type.value, delivery_type: f.delivery_type.value, delivery_address: f.delivery_address.value,
        customer_name: f.customer_name.value, customer_phone: f.customer_phone.value, company_name: f.company_name.value, inn: f.inn.value,
        comment: f.comment.value, payment_method: f.payment_method.value, consent_pd: f.consent_pd.checked
      });
      await loadUser(); refreshCart();
      if (f.payment_method.value === 'invoice') { toast(`Заказ №${o.order_id} оформлен, счёт выставит менеджер`); location.hash = '#/account'; route(); }
      else payStep(o, f.payment_method.value);
    } else if (kind === 'product') {
      const body = {
        name: f.name.value, category_id: +f.category_id.value, retail_price: f.retail_price.value, wholesale_price: f.wholesale_price.value,
        wholesale_min_qty: +f.wholesale_min_qty.value, stock_quantity: +f.stock_quantity.value || 0, unit: f.unit.value, weight_grams: f.weight_grams.value ? +f.weight_grams.value : null,
        tags: f.tags.value.split(',').map(s => s.trim()).filter(Boolean), description: f.description.value || null, composition: f.composition.value || null,
        in_stock: f.in_stock.checked, is_active: f.is_active.checked
      };
      const id = form.dataset.id;
      const saved = id ? await api('/admin/products/' + id, 'PATCH', body) : await api('/admin/products', 'POST', body);
      if (f.image.files[0]) { const fd = new FormData(); fd.append('file', f.image.files[0]); await api(`/admin/products/${saved.id}/image`, 'POST', fd); }
      $('#editDlg').close(); await loadCatalog(); toast('Товар сохранён'); route();
    }
  } catch (ex) { setErr(ex.message); }
});

(async function boot() {
  applyTheme(currentTheme());
  try { await loadCatalog(); } catch (e) { $('#view').innerHTML = `<div class="wrap page"><div class="empty">${esc(e.message)}</div></div>`; return; }
  await loadUser();
  route();
})();
