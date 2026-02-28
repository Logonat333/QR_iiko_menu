(() => {
  const $ = (sel) => document.querySelector(sel);
  const apiInput = $('#apiBase');
  const tokenInput = $('#adminToken');
  const statusEl = $('#status');
  const newsList = $('#newsList');
  const bannersList = $('#bannersList');
  const previewNews = $('#previewNews');
  const previewBanners = $('#previewBanners');
  const orgBrand = document.getElementById('orgBrand');

  let state = { news: [], banners: [] };
  let org = '';

  function setStatus(text, ok = true) {
    statusEl.textContent = text || '';
    statusEl.className = 'status ' + (ok ? 'ok' : 'err');
    if (text) setTimeout(() => setStatus(''), 3000);
  }

  function render() {
    // News
    newsList.innerHTML = '';
    state.news.forEach((n, idx) => {
      const row = document.createElement('div');
      row.className = 'row';
      row.innerHTML = `
        <input class="w20" placeholder="Дата (YYYY-MM-DD)" value="${n.date || ''}" />
        <input class="w30" placeholder="Заголовок" value="${n.title || ''}" />
        <input class="w40" placeholder="Текст" value="${n.text || ''}" />
        <button class="danger">Удалить</button>
      `;
      const [dateI, titleI, textI, delB] = row.children;
      dateI.oninput = () => (state.news[idx].date = dateI.value);
      titleI.oninput = () => (state.news[idx].title = titleI.value);
      textI.oninput = () => (state.news[idx].text = textI.value);
      delB.onclick = () => {
        state.news.splice(idx, 1);
        render();
      };
      newsList.appendChild(row);
    });

    // Banners
    bannersList.innerHTML = '';
    state.banners.forEach((b, idx) => {
      const row = document.createElement('div');
      row.className = 'row';
      row.innerHTML = `
        <input class="w35" placeholder="Картинка URL" value="${b.image || ''}" />
        <input class="w35" placeholder="Ссылка URL" value="${b.link || ''}" />
        <label class="w20 chk">
          <input type="checkbox" ${b.active ? 'checked' : ''}/> Активен
        </label>
        <button class="danger">Удалить</button>
      `;
      const [imgI, linkI, activeL, delB] = row.children;
      const activeI = activeL.querySelector('input');
      imgI.oninput = () => (state.banners[idx].image = imgI.value);
      linkI.oninput = () => (state.banners[idx].link = linkI.value);
      activeI.onchange = () => (state.banners[idx].active = !!activeI.checked);
      delB.onclick = () => {
        state.banners.splice(idx, 1);
        render();
      };
      bannersList.appendChild(row);
    });

    // Preview
    previewNews.innerHTML = '';
    (state.news || []).forEach((n) => {
      const li = document.createElement('li');
      li.textContent = `${n.date || ''} — ${n.title || ''}: ${n.text || ''}`;
      previewNews.appendChild(li);
    });
    previewBanners.innerHTML = '';
    (state.banners || []).filter((b) => b.active).forEach((b) => {
      const a = document.createElement('a');
      a.href = b.link || '#';
      a.target = '_blank';
      const img = document.createElement('img');
      img.src = b.image || '';
      img.alt = 'banner';
      a.appendChild(img);
      previewBanners.appendChild(a);
    });
  }

  async function load() {
    const base = apiInput.value || 'http://localhost:8000';
    const suffix = org ? `/api/content/${org}/main` : '/api/content/main';
    try {
      const r = await fetch(`${base}${suffix}`);
      const data = await r.json();
      state = {
        news: Array.isArray(data.news) ? data.news : [],
        banners: Array.isArray(data.banners) ? data.banners : [],
      };
      render();
      setStatus('Загружено', true);
    } catch (e) {
      console.error(e);
      setStatus('Ошибка загрузки', false);
    }
  }

  async function save() {
    const base = apiInput.value || 'http://localhost:8000';
    const token = tokenInput.value || '';
    try {
      const suffix = org ? `/api/content/${org}/main` : '/api/content/main';
      const r = await fetch(`${base}${suffix}`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-Admin-Token': token,
        },
        body: JSON.stringify({ news: state.news, banners: state.banners }),
      });
      const data = await r.json();
      if (!r.ok) throw new Error(data && data.error || 'Save error');
      setStatus('Сохранено', true);
    } catch (e) {
      console.error(e);
      setStatus('Ошибка сохранения', false);
    }
  }

  // Add item handlers
  $('#btnAddNews').onclick = () => {
    state.news.push({ date: new Date().toISOString().slice(0,10), title: '', text: '' });
    render();
  };
  $('#btnAddBanner').onclick = () => {
    state.banners.push({ image: '', link: '', active: true });
    render();
  };
  $('#btnLoad').onclick = load;
  $('#btnSave').onclick = save;

  // Defaults
  const params = new URLSearchParams(location.search);
  apiInput.value = params.get('api') || 'http://localhost:8100';
  tokenInput.value = params.get('token') || '';
  org = (params.get('org') || '').trim();
  const orgName = (params.get('name') || '').trim();
  if (orgBrand) {
    orgBrand.textContent = orgName ? `Админка клиента — ${orgName}` : (org ? `Админка клиента — ${org}` : 'Админка клиента');
    document.title = orgName ? `Админка клиента — ${orgName}` : document.title;
  }
  load();
})();
