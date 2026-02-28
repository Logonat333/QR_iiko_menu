(() => {
  const $ = (s) => document.querySelector(s);
  const apiInput = $('#apiBase');
  const statusEl = $('#status');
  const orgsList = $('#orgsList');
  const orgNameInput = document.getElementById('orgName');

  function setStatus(t, ok=true){
    statusEl.textContent = t || '';
    statusEl.className = 'status ' + (ok ? 'ok' : 'err');
    if (t) setTimeout(()=>setStatus(''), 2500);
  }

  function renderOrgs(orgs){
    orgsList.innerHTML = '';
    if (!Array.isArray(orgs) || orgs.length === 0){
      orgsList.innerHTML = '<div class="muted">Нет данных</div>';
      return;
    }
    const head = document.createElement('div');
    head.className = 'row head';
    head.innerHTML = '<div class="c2">ID</div><div class="c3">Название</div><div class="c2">Ссылка</div><div class="c1">Действия</div>';
    orgsList.appendChild(head);
    orgs.forEach(o => {
      const row = document.createElement('div');
      row.className = 'row';
      const base = (apiInput.value || 'http://localhost:8000').replace(/\/+$/,'');
      const link = `${base}/admin-client?org=${encodeURIComponent(o.slug||'')}&name=${encodeURIComponent(o.name||'')}`;
      row.innerHTML = `
        <div class="c2">${o.id || ''}</div>
        <div class="c3">${o.name || ''}</div>
        <div class="c2"><a href="${link}" target="_blank">админка клиента</a></div>
        <div class="c1"><button class="danger">Удалить</button></div>`;
      const del = row.querySelector('button.danger');
      del.onclick = async () => {
        const secret = prompt('Введите секрет для удаления:');
        if (!secret) return;
        try{
          const r = await fetch(`${apiInput.value || 'http://localhost:8000'}/api/admin/organizations/${o.id}`, {
            method: 'DELETE',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ secret }),
          });
          const data = await r.json();
          if (!r.ok) throw new Error(data && data.error || 'Удаление не удалось');
          setStatus('Удалено');
          loadOrgs();
        }catch(e){ console.error(e); setStatus('Ошибка удаления', false); }
      };
      orgsList.appendChild(row);
    });
  }

  async function loadOrgs(){
    const base = apiInput.value || 'http://localhost:8000';
    try{
      const r = await fetch(`${base}/api/admin/organizations`);
      const data = await r.json();
      renderOrgs(data.organizations || []);
      setStatus('Готово');
    }catch(e){
      console.error(e);
      setStatus('Ошибка загрузки', false);
    }
  }

  // Sidebar navigation (for future pages)
  document.querySelectorAll('.sidebar .item').forEach(btn => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.sidebar .item').forEach(x=>x.classList.remove('active'));
      btn.classList.add('active');
      const page = btn.dataset.page;
      document.querySelectorAll('.page').forEach(p=>p.classList.remove('visible'));
      const el = document.querySelector(`#page-${page}`);
      if (el) el.classList.add('visible');
    });
  });

  $('#btnReload').onclick = loadOrgs;
  const params = new URLSearchParams(location.search);
  apiInput.value = params.get('api') || 'http://localhost:8100';

  // Create organization
  const btnCreate = document.getElementById('btnCreate');
  async function createOrg(){
    const base = apiInput.value || 'http://localhost:8000';
    const name = (orgNameInput?.value || '').trim();
    if (!name){ setStatus('Введите название', false); return; }
    try{
      const r = await fetch(`${base}/api/admin/organizations`,{
        method:'POST', headers:{'Content-Type':'application/json'},
        body: JSON.stringify({ name })
      });
      const data = await r.json();
      if (!r.ok) throw new Error((data && data.error) || 'Ошибка создания');
      setStatus('Создано');
      if (orgNameInput) orgNameInput.value = '';
      loadOrgs();
    }catch(e){ console.error(e); setStatus(String(e), false); }
  }
  if (btnCreate) btnCreate.onclick = createOrg;
  if (orgNameInput) orgNameInput.addEventListener('keydown', (e)=>{ if (e.key==='Enter') createOrg(); });
  loadOrgs();
})();
