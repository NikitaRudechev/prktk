const $ = (s, r = document) => r.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m]));
const isStaff = () => S.user && ['manager', 'admin'].includes(S.user.role);
const fmtSize = b => b >= 1024 * 1024 ? (b / (1024 * 1024)).toFixed(1) + ' МБ' : Math.max(1, Math.round(b / 1024)) + ' КБ';
const fmtDate = iso => { try { return new Date(iso).toLocaleString('ru-RU', { dateStyle: 'short', timeStyle: 'short' }); } catch { return iso; } };


const ICON_UP = '<svg viewBox="0 0 20 20" aria-hidden="true"><path fill="currentColor" d="M10 2.5L2.8 11h4.4v6.5h5.6V11h4.4L10 2.5z"/></svg>';
const ICON_DOWN = '<svg viewBox="0 0 20 20" aria-hidden="true"><path fill="currentColor" d="M10 17.5L17.2 9h-4.4V2.5H7.2V9H2.8L10 17.5z"/></svg>';
const ICON_CMT = '<svg viewBox="0 0 20 20" aria-hidden="true"><path fill="currentColor" d="M3 4.5A1.5 1.5 0 0 1 4.5 3h11A1.5 1.5 0 0 1 17 4.5v8A1.5 1.5 0 0 1 15.5 14H8l-4 3v-3h-.5A1.5 1.5 0 0 1 2 12.5v-8z"/></svg>';
const statsHTML = v => `<span class="vstats"><span class="vstat up" title="Нравится">${ICON_UP}${v.likes}</span><span class="vstat down" title="Не нравится">${ICON_DOWN}${v.dislikes}</span><span class="vstat" title="Комментарии">${ICON_CMT}${v.comments_count}</span></span>`;

const RESTR_LABEL = {
  none: 'Без ограничений',
  warning: 'Предупреждение (18+ / контент)',
  blocked: 'Заблокировано'
};
const RESTR_CLASS = { none: 'ok', warning: 'warn', blocked: 'bad' };
const ROLE_LABEL = { customer: 'Пользователь', manager: 'Администратор', admin: 'Администратор' };

const S = {
  user: null,
  tab: 'feed',
  search: '',
  adminFilter: '',
  videos: [],
  adminVideos: [],
  authMode: 'login',
  watchingId: null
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
  if (body instanceof FormData) {
    opts.body = body;
  } else if (body !== undefined) {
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

async function loadUser() {
  try { S.user = (await api('/api/auth/me')).user; }
  catch { S.user = null; }
  renderAuthSlot();
}

function renderAuthSlot() {
  const slot = $('#authSlot');
  if (S.user) {
    slot.innerHTML = `<button class="btn ghost small" type="button" data-a="logout" title="${esc(S.user.name)} (${ROLE_LABEL[S.user.role] || S.user.role})">Выйти</button>`;
  } else {
    slot.innerHTML = `<button class="btn small" type="button" data-a="auth-open">Войти</button>`;
  }
}

async function loadVideos() {
  const q = S.search ? '?search=' + encodeURIComponent(S.search) : '';
  S.videos = await api('/api/video/videos' + q);
  if (isStaff()) {
    const af = S.adminFilter ? '?restriction_status=' + S.adminFilter : '';
    S.adminVideos = await api('/api/video/admin/videos' + af);
  } else {
    S.adminVideos = [];
    if (S.tab === 'admin') S.tab = 'feed';
  }
}

function render() {
  const tabs = [['feed', `Все видео (${S.videos.length})`], ['upload', 'Загрузить видео']];
  if (isStaff()) tabs.push(['admin', `Модерация (${S.adminVideos.length})`]);

  const roleBadge = S.user
    ? `<span class="pill ${isStaff() ? 'ok' : ''}">${esc(S.user.name)} · ${ROLE_LABEL[S.user.role] || S.user.role}</span>`
    : `<span class="pill">Гость (только просмотр)</span>`;

  let controls = '';
  let body = '';

  if (S.tab === 'feed') {
    controls = `
      <div class="bar-controls">
        <label class="field">
          <span>Поиск по видео</span>
          <input type="search" id="videoSearch" placeholder="Название, описание или автор..." value="${esc(S.search)}">
        </label>
        <button class="btn ghost" type="button" data-a="search-run">Найти</button>
      </div>
    `;
    body = S.videos.length ? `<div class="video-grid">${S.videos.map(v => `
      <article class="vcard">
        <div class="vthumb" data-a="watch" data-id="${v.id}">
          <video src="${esc(v.video_url)}" preload="metadata" muted></video>
          ${v.restriction_status === 'warning' ? `<span class="pill warn vthumb-badge">Ограничение</span>` : ''}
        </div>
        <div class="vcard-body">
          <div class="vcard-title" data-a="watch" data-id="${v.id}">${esc(v.title)}</div>
          <div class="meta">${esc(v.author_name)} · ${fmtDate(v.created_at)} · ${fmtSize(v.file_size)}</div>
          ${v.description ? `<p class="meta">${esc(v.description.slice(0, 120))}${v.description.length > 120 ? '…' : ''}</p>` : ''}
        </div>
        <div class="vcard-foot">
          ${statsHTML(v)}
          <button class="btn ghost small" type="button" data-a="watch" data-id="${v.id}">Смотреть</button>
        </div>
      </article>
    `).join('')}</div>` : `<div class="empty">Видеороликов пока нет. ${S.user ? 'Загрузите первый ролик во вкладке «Загрузить видео».' : 'Войдите, чтобы загрузить первый ролик.'}</div>`;
  } else if (S.tab === 'upload') {
    if (!S.user) {
      body = `<div class="panel" style="max-width:520px"><h2>Требуется вход</h2><p class="mut" style="margin:8px 0 14px">Загружать видеоролики могут только авторизованные пользователи.</p><button class="btn" type="button" data-a="auth-open">Войти или зарегистрироваться</button></div>`;
    } else {
      body = `
        <form class="panel" style="max-width:600px" data-form="upload">
          <h2 style="margin-bottom:12px">Загрузка нового видеоролика</h2>
          <label class="field"><span>Название</span><input type="text" name="title" required maxlength="200" placeholder="Например: Обзор производства"></label>
          <label class="field"><span>Описание</span><textarea name="description" maxlength="2000" placeholder="О чём этот ролик"></textarea></label>
          <label class="field"><span>Видеофайл (MP4, WebM, OGG, MOV — до 50 МБ)</span><input type="file" name="file" accept="video/mp4,video/webm,video/ogg,.mp4,.webm,.ogg,.mov" required></label>
          <div class="error" id="upErr"></div>
          <button class="btn" type="submit" id="upBtn">Загрузить видео</button>
        </form>
      `;
    }
  } else if (S.tab === 'admin' && isStaff()) {
    controls = `
      <div class="bar-controls">
        <label class="field">
          <span>Фильтр по ограничениям</span>
          <select id="adminFilterSel">
            <option value="">Все видео</option>
            ${Object.entries(RESTR_LABEL).map(([k, v]) => `<option value="${k}" ${S.adminFilter === k ? 'selected' : ''}>${v}</option>`).join('')}
          </select>
        </label>
      </div>
    `;
    body = `<div class="orders">${S.adminVideos.map(v => `
      <div class="arow">
        <div class="arow-main">
          <b>#${v.id} · ${esc(v.title)}</b>
          <span class="meta">Автор: ${esc(v.author_name)} · ${fmtDate(v.created_at)} · ${fmtSize(v.file_size)}</span>
          <div style="margin-top:4px">${statsHTML(v)}</div>
        </div>
        <div>
          <span class="pill ${RESTR_CLASS[v.restriction_status] || ''}">${RESTR_LABEL[v.restriction_status] || v.restriction_status}</span>
          ${v.restriction_reason ? `<div class="meta" style="margin-top:4px">Причина: ${esc(v.restriction_reason)}</div>` : ''}
        </div>
        <div class="arow-act">
          <button class="btn ghost small" type="button" data-a="watch" data-id="${v.id}">Открыть</button>
          <button class="btn small" type="button" data-a="restrict-open" data-id="${v.id}">Ограничения</button>
          <button class="btn ghost small" type="button" data-a="video-del" data-id="${v.id}">Удалить</button>
        </div>
      </div>
    `).join('') || '<div class="empty">Видеороликов не найдено.</div>'}</div>`;
  }

  $('#app').innerHTML = `<div class="wrap page scroll-page">
    <div class="scroll-head">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
        <h1>Видеохостинг</h1>
        ${roleBadge}
      </div>
      <div class="tabs" role="group" aria-label="Разделы">${tabs.map(([k, t]) => `<button data-a="tab" data-t="${k}" aria-pressed="${S.tab === k}">${t}</button>`).join('')}</div>
      ${controls}
    </div>
    <div class="scroll-body">${body}</div>
  </div>`;

  const sInp = $('#videoSearch');
  if (sInp) {
    sInp.addEventListener('keydown', e => {
      if (e.key === 'Enter') { S.search = sInp.value.trim(); refresh(); }
    });
  }
  const aSel = $('#adminFilterSel');
  if (aSel) {
    aSel.addEventListener('change', () => { S.adminFilter = aSel.value; refresh(); });
  }
}

function openAuthDialog() {
  const isReg = S.authMode === 'register';
  $('#dlg').innerHTML = `
    <form class="dlg" data-form="auth">
      <div class="dlg-head"><h2 id="dlgTitle">${isReg ? 'Регистрация' : 'Вход'}</h2><button class="icon-btn" type="button" data-a="dlg-close">×</button></div>
      <div class="seg">
        <button type="button" data-a="auth-mode" data-m="login" aria-pressed="${!isReg}">Вход</button>
        <button type="button" data-a="auth-mode" data-m="register" aria-pressed="${isReg}">Регистрация</button>
      </div>
      <label class="field"><span>Телефон</span><input type="tel" name="phone" required placeholder="+7 900 123-45-67"></label>
      ${isReg ? `<label class="field"><span>Имя</span><input type="text" name="name" required maxlength="100" placeholder="Иван"></label>` : ''}
      <label class="field"><span>Пароль</span><input type="password" name="password" required minlength="6" maxlength="72"></label>
      <div class="error" id="dlgErr"></div>
      <button class="btn block" type="submit">${isReg ? 'Зарегистрироваться' : 'Войти'}</button>
    </form>
  `;
  if (!$('#dlg').open) $('#dlg').showModal();
}

function openRestrictDialog(v) {
  $('#dlg').innerHTML = `
    <form class="dlg" data-form="restrict" data-id="${v.id}">
      <div class="dlg-head"><h2 id="dlgTitle">Ограничения: ${esc(v.title)}</h2><button class="icon-btn" type="button" data-a="dlg-close">×</button></div>
      <label class="field"><span>Статус ограничения</span>
        <select name="restriction_status">
          ${Object.entries(RESTR_LABEL).map(([k, lbl]) => `<option value="${k}" ${v.restriction_status === k ? 'selected' : ''}>${lbl}</option>`).join('')}
        </select>
      </label>
      <label class="field"><span>Причина (для предупреждения или блокировки)</span>
        <textarea name="restriction_reason" maxlength="500" placeholder="Например: возрастное ограничение 18+ или нарушение правил">${esc(v.restriction_reason || '')}</textarea>
      </label>
      <div class="error" id="dlgErr"></div>
      <button class="btn block" type="submit">Сохранить ограничение</button>
    </form>
  `;
  $('#dlg').showModal();
}

async function openWatchDialog(videoId) {
  S.watchingId = videoId;
  const [v, comments] = await Promise.all([
    api(`/api/video/videos/${videoId}`),
    api(`/api/video/videos/${videoId}/comments`)
  ]);
  const canDeleteVideo = S.user && (S.user.id === v.author_id || isStaff());

  const notice = v.restriction_status === 'blocked'
    ? `<div class="note"><span class="pill bad">Заблокировано</span> ${esc(v.restriction_reason || 'Скрыто от пользователей')}</div>`
    : (v.restriction_status === 'warning'
      ? `<div class="note"><span class="pill warn">Ограничение</span> ${esc(v.restriction_reason || 'Контент с предупреждением')}</div>`
      : '');

  $('#watchDlg').innerHTML = `
    <div class="dlg wide">
      <div class="dlg-head">
        <h2 id="watchTitle">${esc(v.title)}</h2>
        <button class="icon-btn" type="button" data-a="watch-close" aria-label="Закрыть">×</button>
      </div>
      ${notice}
      <video class="vplayer" src="${esc(v.video_url)}" controls playsinline></video>
      <div class="vbar">
        <div class="vote-group" role="group" aria-label="Оценка видео">
          <button class="vote-btn up${v.my_reaction === 'like' ? ' active' : ''}" type="button" data-a="react" data-id="${v.id}" data-r="like" aria-pressed="${v.my_reaction === 'like'}" aria-label="Нравится">${ICON_UP}<span>${v.likes}</span></button>
          <span class="vote-sep" aria-hidden="true"></span>
          <button class="vote-btn down${v.my_reaction === 'dislike' ? ' active' : ''}" type="button" data-a="react" data-id="${v.id}" data-r="dislike" aria-pressed="${v.my_reaction === 'dislike'}" aria-label="Не нравится">${ICON_DOWN}<span>${v.dislikes}</span></button>
        </div>
        ${isStaff() ? `<button class="btn ghost small" type="button" data-a="restrict-open" data-id="${v.id}">Ограничения</button>` : ''}
        ${canDeleteVideo ? `<button class="btn ghost small" type="button" data-a="video-del" data-id="${v.id}">Удалить видео</button>` : ''}
      </div>
      <div class="meta">Автор: <b>${esc(v.author_name)}</b> · ${fmtDate(v.created_at)} · ${fmtSize(v.file_size)}</div>
      ${v.description ? `<p style="margin-top:8px">${esc(v.description)}</p>` : ''}

      <h3 style="margin-top:18px">Комментарии (${comments.length})</h3>
      ${S.user ? `
        <form data-form="comment" data-id="${v.id}" style="margin-top:10px">
          <label class="field" style="margin-bottom:8px"><textarea name="text" required maxlength="1000" placeholder="Написать комментарий..."></textarea></label>
          <div class="error" id="cmtErr"></div>
          <button class="btn small" type="submit">Отправить</button>
        </form>
      ` : `<p class="mut" style="margin-top:8px">Чтобы оставлять комментарии и оценки, <button class="btn ghost small" type="button" data-a="auth-open">войдите</button></p>`}

      <div class="comment-list">
        ${comments.map(c => {
          const canDelCmt = S.user && (S.user.id === c.user_id || isStaff());
          return `<div class="comment-item">
            <div class="comment-head">
              <span><b>${esc(c.author_name)}</b> ${['manager', 'admin'].includes(c.author_role) ? '<span class="pill ok">Админ</span>' : ''} · <span class="mut">${fmtDate(c.created_at)}</span></span>
              ${canDelCmt ? `<button class="btn ghost small" type="button" data-a="comment-del" data-id="${c.id}">Удалить</button>` : ''}
            </div>
            <div>${esc(c.text)}</div>
          </div>`;
        }).join('') || '<div class="empty">Комментариев пока нет.</div>'}
      </div>
    </div>
  `;
  if (!$('#watchDlg').open) $('#watchDlg').showModal();
}

async function refresh() {
  await loadVideos();
  render();
}

document.addEventListener('click', async e => {
  const el = e.target.closest('[data-a]');
  if (!el) return;
  const act = el.dataset.a;
  const id = Number(el.dataset.id);
  try {
    if (act === 'tab') { S.tab = el.dataset.t; render(); }
    else if (act === 'search-run') { S.search = ($('#videoSearch')?.value || '').trim(); await refresh(); }
    else if (act === 'auth-open') { S.authMode = 'login'; openAuthDialog(); }
    else if (act === 'auth-mode') { S.authMode = el.dataset.m; openAuthDialog(); }
    else if (act === 'dlg-close') $('#dlg').close();
    else if (act === 'watch-close') {
      const vidEl = $('#watchDlg video');
      if (vidEl) vidEl.pause();
      S.watchingId = null;
      $('#watchDlg').close();
    }
    else if (act === 'logout') {
      await api('/api/auth/logout', 'POST');
      await loadUser();
      await refresh();
      toast('Вы вышли');
    }
    else if (act === 'watch') {
      await openWatchDialog(id);
    }
    else if (act === 'react') {
      if (!S.user) return openAuthDialog();
      await api(`/api/video/videos/${id}/reaction`, 'POST', { reaction: el.dataset.r });
      await openWatchDialog(id);
      await refresh();
    }
    else if (act === 'restrict-open') {
      const v = S.adminVideos.find(x => x.id === id) || S.videos.find(x => x.id === id);
      if (v) openRestrictDialog(v);
    }
    else if (act === 'video-del') {
      await api(`/api/video/videos/${id}`, 'DELETE');
      if ($('#watchDlg').open) $('#watchDlg').close();
      toast('Видео удалено');
      await refresh();
    }
    else if (act === 'comment-del') {
      await api(`/api/video/comments/${id}`, 'DELETE');
      toast('Комментарий удалён');
      if (S.watchingId) await openWatchDialog(S.watchingId);
      await refresh();
    }
  } catch (err) {
    toast(err.message, true);
  }
});

document.addEventListener('submit', async e => {
  const f = e.target.closest('[data-form]');
  if (!f) return;
  e.preventDefault();
  const kind = f.dataset.form;
  try {
    if (kind === 'auth') {
      const errEl = $('#dlgErr');
      if (errEl) errEl.textContent = '';
      if (S.authMode === 'register') {
        await api('/api/auth/register', 'POST', { phone: f.phone.value, name: f.name.value, password: f.password.value });
      }
      await api('/api/auth/login', 'POST', { phone: f.phone.value, password: f.password.value });
      $('#dlg').close();
      await loadUser();
      await refresh();
      if (S.watchingId && $('#watchDlg').open) await openWatchDialog(S.watchingId);
      toast('Вход выполнен');
    } else if (kind === 'upload') {
      const errEl = $('#upErr');
      const btn = $('#upBtn');
      if (errEl) errEl.textContent = '';
      if (btn) btn.disabled = true;
      try {
        const fd = new FormData();
        fd.append('title', f.title.value);
        fd.append('description', f.description.value);
        fd.append('file', f.file.files[0]);
        await api('/api/video/videos', 'POST', fd);
        toast('Видео загружено');
        S.tab = 'feed';
        await refresh();
      } catch (err) {
        if (errEl) errEl.textContent = err.message;
      } finally {
        if (btn) btn.disabled = false;
      }
    } else if (kind === 'comment') {
      const errEl = $('#cmtErr');
      if (errEl) errEl.textContent = '';
      try {
        await api(`/api/video/videos/${f.dataset.id}/comments`, 'POST', { text: f.text.value });
        await openWatchDialog(Number(f.dataset.id));
        await refresh();
      } catch (err) {
        if (errEl) errEl.textContent = err.message;
      }
    } else if (kind === 'restrict') {
      const errEl = $('#dlgErr');
      if (errEl) errEl.textContent = '';
      try {
        await api(`/api/video/admin/videos/${f.dataset.id}/restriction`, 'PATCH', {
          restriction_status: f.restriction_status.value,
          restriction_reason: f.restriction_reason.value
        });
        $('#dlg').close();
        toast('Ограничение обновлено');
        await refresh();
        if (S.watchingId && $('#watchDlg').open) await openWatchDialog(S.watchingId);
      } catch (err) {
        if (errEl) errEl.textContent = err.message;
      }
    }
  } catch (err) {
    const errEl = $('#dlgErr');
    if (errEl) errEl.textContent = err.message;
    else toast(err.message, true);
  }
});

(async function boot() {
  await loadUser();
  await refresh();
})();
