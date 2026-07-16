/* =========================================================
   NAIRA COACH — frontend, talking to the Django REST API.
   ========================================================= */

const API_BASE = '/api/';
const TOKEN_KEY = 'naira-coach-token';
const USERNAME_KEY = 'naira-coach-username';

const token = localStorage.getItem(TOKEN_KEY);
if(!token){
  window.location.href = '/login/';
}

const CATEGORY_COLORS = {
  'Food':            '#E8A33D',
  'Transport':       '#3DDC97',
  'Data & Airtime':  '#5EA8E8',
  'Rent':            '#C77DFF',
  'Utilities':       '#F2C879',
  'Shopping':        '#E85D4E',
  'Health':          '#7FE7C4',
  'Entertainment':   '#F28FB2',
  'Family & Gifts':  '#F0A868',
  'Other':           '#8A93A3',
};

let charts = { trend: null, category: null };
let pendingContributeGoal = null; // {id, name, current}
let searchDebounceTimer = null;

/* ============ API HELPER ============ */

async function apiFetch(path, options = {}){
  const opts = {
    method: options.method || 'GET',
    headers: {
      'Authorization': 'Token ' + token,
      'Content-Type': 'application/json',
    },
  };
  if(options.body) opts.body = JSON.stringify(options.body);

  const res = await fetch(API_BASE + path, opts);

  if(res.status === 401){
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USERNAME_KEY);
    window.location.href = '/login/';
    return null;
  }
  if(res.status === 204) return null;

  const data = await res.json().catch(()=> null);
  if(!res.ok){
    throw new Error((data && (data.error || JSON.stringify(data))) || 'Request failed');
  }
  return data;
}

/* ============ UTIL ============ */

function formatNaira(n){
  const v = Math.round(n || 0);
  return '₦' + v.toLocaleString('en-NG');
}
function todayISO(){ return new Date().toISOString().slice(0,10); }
function daysBetween(a, b){ return Math.round((new Date(b) - new Date(a)) / 86400000); }
function formatDate(iso){
  const d = new Date(iso + 'T00:00:00');
  return d.toLocaleDateString('en-NG', { day:'numeric', month:'short', year:'numeric' });
}
function escapeHtml(s){
  const div = document.createElement('div'); div.textContent = s; return div.innerHTML;
}
function cssVar(name){
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

/* Toast with optional Undo action */
function toast(msg, undoFn){
  const t = document.getElementById('toast');
  const text = document.getElementById('toast-text');
  const undoBtn = document.getElementById('toast-undo-btn');
  text.textContent = msg;
  t.classList.add('show');

  undoBtn.style.display = undoFn ? 'inline' : 'none';
  undoBtn.onclick = null;
  if(undoFn){
    undoBtn.onclick = async ()=>{
      t.classList.remove('show');
      await undoFn();
    };
  }

  clearTimeout(toast._timer);
  toast._timer = setTimeout(()=> t.classList.remove('show'), undoFn ? 5000 : 2400);
}
function toastError(err){
  toast(typeof err === 'string' ? err : (err.message || 'Something went wrong.'));
}

/* ============ NAV / LOGOUT ============ */

document.getElementById('nav-username').textContent = localStorage.getItem(USERNAME_KEY) || 'You';

document.getElementById('logout-btn').addEventListener('click', async ()=>{
  try{ await apiFetch('auth/logout/', { method: 'POST' }); }catch(e){ /* ignore */ }
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USERNAME_KEY);
  window.location.href = '/login/';
});

function setView(name){
  document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
  document.getElementById('view-' + name).classList.add('active');
  document.querySelectorAll('.nav-item').forEach(b => b.classList.toggle('active', b.dataset.view === name));
  document.querySelectorAll('.mobile-nav-item').forEach(b => b.classList.toggle('active', b.dataset.view === name));
  if(name === 'dashboard') renderDashboard();
  if(name === 'expenses') renderExpenses();
  if(name === 'income') renderIncome();
  if(name === 'bills') renderBills();
  if(name === 'goals') renderGoals();
  if(name === 'budgets') renderBudgets();
  if(name === 'settings') renderSettings();
}
document.querySelectorAll('[data-view]').forEach(btn=>{
  btn.addEventListener('click', ()=> setView(btn.dataset.view));
});
document.querySelectorAll('[data-view-link]').forEach(btn=>{
  btn.addEventListener('click', ()=> setView(btn.dataset.viewLink));
});

/* ============ MODALS ============ */

const overlay = document.getElementById('modal-overlay');
function openModal(name){
  overlay.classList.add('open');
  document.querySelectorAll('.modal').forEach(m => m.classList.remove('open'));
  document.getElementById('modal-' + name).classList.add('open');
}
function closeModals(){
  overlay.classList.remove('open');
  document.querySelectorAll('.modal').forEach(m => m.classList.remove('open'));
}
overlay.addEventListener('click', (e)=>{ if(e.target === overlay) closeModals(); });
document.querySelectorAll('[data-close-modal]').forEach(b => b.addEventListener('click', closeModals));
document.querySelectorAll('[data-open-modal]').forEach(btn=>{
  btn.addEventListener('click', ()=>{
    const kind = btn.dataset.openModal;
    if(kind === 'expense') document.getElementById('exp-date').value = todayISO();
    if(kind === 'income') document.getElementById('inc-date').value = todayISO();
    if(kind === 'bill') document.getElementById('bill-date').value = todayISO();
    openModal(kind);
  });
});
document.getElementById('quick-add-btn').addEventListener('click', ()=>{
  document.getElementById('exp-date').value = todayISO();
  openModal('expense');
});

/* ============ EXPENSES ============ */

document.getElementById('modal-expense').addEventListener('submit', async (e)=>{
  e.preventDefault();
  const amount = parseFloat(document.getElementById('exp-amount').value);
  const category = document.getElementById('exp-category').value;
  const date = document.getElementById('exp-date').value;
  const note = document.getElementById('exp-note').value.trim();
  if(!amount || amount <= 0) return;

  try{
    await apiFetch('expenses/', { method: 'POST', body: { amount, category, date, note } });
    e.target.reset();
    closeModals();
    toast('Expense logged.');
    refreshCurrentView();
  }catch(err){ toastError(err); }
});

document.getElementById('filter-search').addEventListener('input', ()=>{
  clearTimeout(searchDebounceTimer);
  searchDebounceTimer = setTimeout(renderExpenses, 300);
});

async function renderExpenses(){
  const catFilter = document.getElementById('filter-category');
  if(catFilter.options.length <= 1){
    const cats = ['all', ...Object.keys(CATEGORY_COLORS)];
    catFilter.innerHTML = cats.map(c => `<option value="${c}">${c === 'all' ? 'All categories' : c}</option>`).join('');
  }

  const rangeVal = document.getElementById('filter-range').value;
  const catVal = catFilter.value || 'all';
  const searchVal = document.getElementById('filter-search').value.trim();

  let list;
  try{
    const params = new URLSearchParams();
    if(rangeVal !== 'all') params.set('days', rangeVal);
    if(catVal !== 'all') params.set('category', catVal);
    if(searchVal) params.set('search', searchVal);
    list = await apiFetch('expenses/?' + params.toString());
  }catch(err){ toastError(err); return; }

  const tbody = document.getElementById('expense-tbody');
  const empty = document.getElementById('expense-empty');
  tbody.innerHTML = '';

  if(!list || list.length === 0){
    empty.style.display = 'block';
  } else {
    empty.style.display = 'none';
    list.forEach(x=>{
      const tr = document.createElement('tr');
      tr.innerHTML = `
        <td>${formatDate(x.date)}</td>
        <td><span class="cat-pill" style="border-color:${CATEGORY_COLORS[x.category]}66">${x.category}</span></td>
        <td class="row-note">${x.note ? escapeHtml(x.note) : '—'}</td>
        <td class="right">${formatNaira(x.amount)}</td>
        <td><button class="row-del" title="Delete" data-id="${x.id}">✕</button></td>
      `;
      tbody.appendChild(tr);
    });
    tbody.querySelectorAll('.row-del').forEach(b=>{
      b.addEventListener('click', async ()=>{
        const id = b.dataset.id;
        const snapshot = list.find(x => String(x.id) === id);
        try{
          await apiFetch(`expenses/${id}/`, { method: 'DELETE' });
          toast('Expense removed.', async ()=>{
            try{
              await apiFetch('expenses/', { method: 'POST', body: {
                amount: snapshot.amount, category: snapshot.category,
                date: snapshot.date, note: snapshot.note,
              }});
              toast('Restored.');
              refreshCurrentView();
            }catch(err){ toastError(err); }
          });
          refreshCurrentView();
        }catch(err){ toastError(err); }
      });
    });
  }

  document.getElementById('filter-total').textContent =
    formatNaira((list || []).reduce((s,x)=>s+parseFloat(x.amount),0)) + ' total';
}

document.getElementById('filter-category').addEventListener('change', renderExpenses);
document.getElementById('filter-range').addEventListener('change', renderExpenses);

document.getElementById('export-csv-btn').addEventListener('click', async ()=>{
  try{
    const res = await fetch(API_BASE + 'expenses/export/', {
      headers: { 'Authorization': 'Token ' + token },
    });
    if(!res.ok) throw new Error('Export failed.');
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'naira-coach-expenses.csv';
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }catch(err){ toastError(err); }
});

/* ============ INCOME ============ */

document.getElementById('modal-income').addEventListener('submit', async (e)=>{
  e.preventDefault();
  const amount = parseFloat(document.getElementById('inc-amount').value);
  const source = document.getElementById('inc-source').value;
  const date = document.getElementById('inc-date').value;
  const note = document.getElementById('inc-note').value.trim();
  if(!amount || amount <= 0) return;

  try{
    await apiFetch('incomes/', { method: 'POST', body: { amount, source, date, note } });
    e.target.reset();
    closeModals();
    toast('Income logged.');
    refreshCurrentView();
  }catch(err){ toastError(err); }
});

async function renderIncome(){
  let list;
  try{ list = await apiFetch('incomes/'); }catch(err){ toastError(err); return; }

  const tbody = document.getElementById('income-tbody');
  const empty = document.getElementById('income-empty');
  tbody.innerHTML = '';

  if(!list || list.length === 0){
    empty.style.display = 'block';
    return;
  }
  empty.style.display = 'none';

  list.forEach(x=>{
    const tr = document.createElement('tr');
    tr.innerHTML = `
      <td>${formatDate(x.date)}</td>
      <td><span class="cat-pill">${x.source}</span></td>
      <td class="row-note">${x.note ? escapeHtml(x.note) : '—'}</td>
      <td class="right">${formatNaira(x.amount)}</td>
      <td><button class="row-del" title="Delete" data-id="${x.id}">✕</button></td>
    `;
    tbody.appendChild(tr);
  });
  tbody.querySelectorAll('.row-del').forEach(b=>{
    b.addEventListener('click', async ()=>{
      try{
        await apiFetch(`incomes/${b.dataset.id}/`, { method: 'DELETE' });
        toast('Income entry removed.');
        refreshCurrentView();
      }catch(err){ toastError(err); }
    });
  });
}

/* ============ BILLS ============ */

document.getElementById('modal-bill').addEventListener('submit', async (e)=>{
  e.preventDefault();
  const name = document.getElementById('bill-name').value.trim();
  const amount = parseFloat(document.getElementById('bill-amount').value);
  const date = document.getElementById('bill-date').value;
  const repeat = document.getElementById('bill-repeat').value;
  if(!name || !amount || !date) return;

  try{
    await apiFetch('bills/', { method: 'POST', body: { name, amount, date, repeat } });
    e.target.reset();
    closeModals();
    toast('Bill added.');
    refreshCurrentView();
  }catch(err){ toastError(err); }
});

async function renderBills(){
  let bills;
  try{ bills = await apiFetch('bills/'); }catch(err){ toastError(err); return; }

  const upcoming = document.getElementById('bills-upcoming');
  const all = document.getElementById('bills-all');
  const empty = document.getElementById('bills-empty');
  upcoming.innerHTML = ''; all.innerHTML = '';

  if(!bills || bills.length === 0){
    empty.style.display = 'block';
    return;
  }
  empty.style.display = 'none';

  const sorted = [...bills].sort((a,b)=> a.date.localeCompare(b.date));
  const soon = sorted.filter(b => daysBetween(todayISO(), b.date) <= 7);

  const renderCard = (b, container)=>{
    const days = daysBetween(todayISO(), b.date);
    const urgent = days <= 3;
    let metaText;
    if(days < 0) metaText = `${Math.abs(days)} day${Math.abs(days)===1?'':'s'} overdue`;
    else if(days === 0) metaText = 'Due today';
    else metaText = `Due in ${days} day${days===1?'':'s'}`;

    const card = document.createElement('div');
    card.className = 'bill-card' + (urgent ? ' urgent' : '');
    card.innerHTML = `
      <div class="bill-info">
        <span class="bill-name">${escapeHtml(b.name)}</span>
        <span class="bill-meta ${urgent?'urgent':''}">${metaText} · ${b.repeat === 'none' ? 'one-off' : b.repeat}</span>
      </div>
      <div style="display:flex;align-items:center;gap:12px;">
        <span class="bill-amount">${formatNaira(b.amount)}</span>
        <div class="bill-actions">
          <button class="icon-btn" title="Mark paid" data-paid="${b.id}">✓</button>
          <button class="icon-btn" title="Delete" data-del="${b.id}">✕</button>
        </div>
      </div>
    `;
    container.appendChild(card);
  };

  if(soon.length === 0){
    upcoming.innerHTML = '<p class="empty-state" style="padding:20px 0;">Nothing due in the next 7 days.</p>';
  } else {
    soon.forEach(b => renderCard(b, upcoming));
  }
  sorted.forEach(b => renderCard(b, all));

  document.querySelectorAll('[data-paid]').forEach(btn=>{
    btn.addEventListener('click', async ()=>{
      try{
        const result = await apiFetch(`bills/${btn.dataset.paid}/mark_paid/`, { method: 'POST' });
        toast(result && result.date ? 'Marked paid — next due ' + formatDate(result.date) + '.' : 'Bill cleared.');
        refreshCurrentView();
      }catch(err){ toastError(err); }
    });
  });
  document.querySelectorAll('[data-del]').forEach(btn=>{
    btn.addEventListener('click', async ()=>{
      try{
        await apiFetch(`bills/${btn.dataset.del}/`, { method: 'DELETE' });
        toast('Bill removed.');
        refreshCurrentView();
      }catch(err){ toastError(err); }
    });
  });
}

/* ============ GOALS ============ */

document.getElementById('modal-goal').addEventListener('submit', async (e)=>{
  e.preventDefault();
  const name = document.getElementById('goal-name').value.trim();
  const target = parseFloat(document.getElementById('goal-target').value);
  const current = parseFloat(document.getElementById('goal-current').value) || 0;
  const date = document.getElementById('goal-date').value || null;
  if(!name || !target) return;

  try{
    await apiFetch('goals/', { method: 'POST', body: { name, target, current, date } });
    e.target.reset();
    closeModals();
    toast('Goal created.');
    refreshCurrentView();
  }catch(err){ toastError(err); }
});

document.getElementById('modal-contribute').addEventListener('submit', async (e)=>{
  e.preventDefault();
  const amount = parseFloat(document.getElementById('contribute-amount').value);
  if(!pendingContributeGoal || !amount) return;

  try{
    const newCurrent = parseFloat(pendingContributeGoal.current) + amount;
    await apiFetch(`goals/${pendingContributeGoal.id}/`, { method: 'PATCH', body: { current: newCurrent } });
    e.target.reset();
    closeModals();
    toast(`Added ${formatNaira(amount)} to "${pendingContributeGoal.name}".`);
    refreshCurrentView();
  }catch(err){ toastError(err); }
});

function goalCardHTML(g){
  const pct = Math.min(100, Math.round((g.current / g.target) * 100));
  const done = pct >= 100;
  return `
    <div class="goal-card">
      <div class="goal-card-top">
        <div>
          <div class="goal-name">${escapeHtml(g.name)}</div>
          ${g.date ? `<div class="goal-date">Target: ${formatDate(g.date)}</div>` : ''}
        </div>
        <button class="row-del" data-goal-del="${g.id}" title="Delete goal">✕</button>
      </div>
      <div class="goal-amounts">
        <span class="current">${formatNaira(g.current)}</span>
        <span class="target">of ${formatNaira(g.target)}</span>
      </div>
      <div class="progress-track"><div class="progress-fill ${done?'done':''}" style="width:${pct}%"></div></div>
      <div class="goal-pct">${done ? '🎉 Goal reached' : pct + '% there'}</div>
      ${!done ? `<div class="goal-card-actions"><button class="btn btn-ghost btn-sm" data-goal-add="${g.id}" data-goal-name="${escapeHtml(g.name)}" data-goal-current="${g.current}">+ Add funds</button></div>` : ''}
    </div>
  `;
}

async function renderGoals(){
  let goals;
  try{ goals = await apiFetch('goals/'); }catch(err){ toastError(err); return; }

  const grid = document.getElementById('goals-grid');
  const empty = document.getElementById('goals-empty');
  if(!goals || goals.length === 0){
    grid.innerHTML = '';
    empty.style.display = 'block';
    return;
  }
  empty.style.display = 'none';
  grid.innerHTML = goals.map(goalCardHTML).join('');

  grid.querySelectorAll('[data-goal-add]').forEach(btn=>{
    btn.addEventListener('click', ()=>{
      pendingContributeGoal = { id: btn.dataset.goalAdd, name: btn.dataset.goalName, current: btn.dataset.goalCurrent };
      document.getElementById('contribute-goal-name').textContent = pendingContributeGoal.name;
      openModal('contribute');
    });
  });
  grid.querySelectorAll('[data-goal-del]').forEach(btn=>{
    btn.addEventListener('click', async ()=>{
      try{
        await apiFetch(`goals/${btn.dataset.goalDel}/`, { method: 'DELETE' });
        toast('Goal deleted.');
        refreshCurrentView();
      }catch(err){ toastError(err); }
    });
  });
}

/* ============ BUDGETS ============ */

document.getElementById('modal-budget').addEventListener('submit', async (e)=>{
  e.preventDefault();
  const category = document.getElementById('budget-category').value;
  const monthly_limit = parseFloat(document.getElementById('budget-limit').value);
  if(!monthly_limit) return;
  try{
    await apiFetch('budgets/', { method: 'POST', body: { category, monthly_limit } });
    e.target.reset();
    closeModals();
    toast('Budget set.');
    refreshCurrentView();
  }catch(err){ toastError(err); }
});

async function renderBudgets(){
  let budgets, dash;
  try{
    [budgets, dash] = await Promise.all([apiFetch('budgets/'), apiFetch('dashboard/')]);
  }catch(err){ toastError(err); return; }

  const grid = document.getElementById('budgets-grid');
  const empty = document.getElementById('budgets-empty');
  if(!budgets || budgets.length === 0){
    grid.innerHTML = '';
    empty.style.display = 'block';
    return;
  }
  empty.style.display = 'none';

  const statusByCategory = {};
  (dash.budgets || []).forEach(b => statusByCategory[b.category] = b);

  grid.innerHTML = budgets.map(b=>{
    const live = statusByCategory[b.category] || { spent: 0, projected: 0, status: 'ok' };
    const pct = Math.min(100, Math.round((live.spent / b.monthly_limit) * 100));
    const statusLabel = live.status === 'over' ? 'Over budget' : live.status === 'at_risk' ? 'On track to exceed' : 'On track';
    return `
      <div class="goal-card budget-card status-${live.status}">
        <div class="goal-card-top">
          <div>
            <div class="goal-name">${b.category}</div>
            <div class="goal-date">${formatNaira(b.monthly_limit)} / month</div>
          </div>
          <button class="row-del" data-budget-del="${b.id}" title="Delete budget">✕</button>
        </div>
        <div class="goal-amounts">
          <span class="current">${formatNaira(live.spent)}</span>
          <span class="target">of ${formatNaira(b.monthly_limit)}</span>
        </div>
        <div class="progress-track"><div class="progress-fill ${live.status==='over'?'done':''}" style="width:${pct}%;${live.status!=='ok'?'background:linear-gradient(90deg,var(--red),color-mix(in srgb, var(--red) 80%, black));':''}"></div></div>
        <span class="budget-status-tag ${live.status}">${statusLabel}</span>
      </div>
    `;
  }).join('');

  grid.querySelectorAll('[data-budget-del]').forEach(btn=>{
    btn.addEventListener('click', async ()=>{
      try{
        await apiFetch(`budgets/${btn.dataset.budgetDel}/`, { method: 'DELETE' });
        toast('Budget removed.');
        refreshCurrentView();
      }catch(err){ toastError(err); }
    });
  });
}

/* ============ SETTINGS ============ */

async function renderSettings(){
  try{
    const profile = await apiFetch('profile/');

    document.getElementById('settings-username').textContent = profile.username;
    document.getElementById('settings-email').textContent = profile.email || '(none on file)';
    const pill = document.getElementById('settings-verified-pill');
    pill.textContent = profile.email_verified ? 'verified' : 'unverified';
    pill.className = 'pill' + (profile.email_verified ? ' verified' : '');
    document.getElementById('settings-phone').value = profile.phone_number || '';
    document.getElementById('settings-whatsapp-toggle').checked = !!profile.whatsapp_reminders_enabled;

    updateVerifyBanner(profile);
  }catch(err){ toastError(err); }

  renderAppearanceSettings();
}

document.getElementById('profile-form').addEventListener('submit', async (e)=>{
  e.preventDefault();
  const phone_number = document.getElementById('settings-phone').value.trim();
  const whatsapp_reminders_enabled = document.getElementById('settings-whatsapp-toggle').checked;
  try{
    await apiFetch('profile/', { method: 'PATCH', body: { phone_number, whatsapp_reminders_enabled } });
    toast('Profile saved.');
  }catch(err){ toastError(err); }
});

document.getElementById('password-form').addEventListener('submit', async (e)=>{
  e.preventDefault();
  const old_password = document.getElementById('old-password').value;
  const new_password = document.getElementById('new-password').value;
  try{
    const result = await apiFetch('auth/change-password/', { method: 'POST', body: { old_password, new_password } });
    localStorage.setItem(TOKEN_KEY, result.token); // keep this session alive with the new token
    e.target.reset();
    toast('Password updated.');
  }catch(err){ toastError(err); }
});

function updateVerifyBanner(profile){
  const banner = document.getElementById('verify-banner');
  banner.style.display = (profile && profile.email && !profile.email_verified) ? 'flex' : 'none';
}

document.getElementById('resend-verify-btn').addEventListener('click', async ()=>{
  try{
    const result = await apiFetch('auth/resend-verification/', { method: 'POST' });
    toast(result.message || 'Verification email sent.');
  }catch(err){ toastError(err); }
});

/* ============ APPEARANCE (theme mode + accent) ============ */

function renderAppearanceSettings(){
  if(!window.NairaTheme) return;
  const { PRESETS, getMode, getAccent, setMode, setAccent } = window.NairaTheme;

  const modeRow = document.getElementById('theme-mode-row');
  const currentMode = getMode();
  modeRow.querySelectorAll('.theme-mode-btn').forEach(btn=>{
    btn.classList.toggle('active', btn.dataset.mode === currentMode);
    btn.onclick = ()=>{
      setMode(btn.dataset.mode);
      modeRow.querySelectorAll('.theme-mode-btn').forEach(b => b.classList.toggle('active', b === btn));
      refreshChartsForTheme();
    };
  });

  const swatchRow = document.getElementById('accent-swatch-row');
  const currentAccent = getAccent();
  swatchRow.innerHTML = Object.keys(PRESETS).map(id => `
    <button type="button" class="accent-swatch ${id === currentAccent ? 'active' : ''}"
      data-accent="${id}" title="${PRESETS[id].name}"
      style="background:${PRESETS[id].accent};"></button>
  `).join('');
  swatchRow.querySelectorAll('.accent-swatch').forEach(btn=>{
    btn.addEventListener('click', ()=>{
      setAccent(btn.dataset.accent);
      swatchRow.querySelectorAll('.accent-swatch').forEach(b => b.classList.toggle('active', b === btn));
      refreshChartsForTheme();
    });
  });
}

function refreshChartsForTheme(){
  // Chart.js bakes tick/grid colors in at render time, so redraw if the dashboard is visible.
  if(document.getElementById('view-dashboard').classList.contains('active')){
    setTimeout(renderDashboard, 50); // small delay lets CSS variables settle first
  }
}

/* ============ DASHBOARD ============ */

async function renderDashboard(){
  const now = new Date();
  document.getElementById('today-date').textContent =
    now.toLocaleDateString('en-NG', { weekday:'long', day:'numeric', month:'long' });
  document.getElementById('receipt-time').textContent =
    now.toLocaleTimeString('en-NG', { hour:'2-digit', minute:'2-digit' });

  let insight, dash, profile;
  try{
    [insight, dash, profile] = await Promise.all([
      apiFetch('coach/'),
      apiFetch('dashboard/'),
      apiFetch('profile/'),
    ]);
  }catch(err){ toastError(err); return; }

  updateVerifyBanner(profile);

  // Coach
  document.getElementById('coach-headline').textContent = insight.headline;
  document.getElementById('coach-sub').textContent = insight.sub;
  document.getElementById('coach-stats').innerHTML = insight.stats.map(s => `
    <div class="receipt-stat ${s.tone}">
      <b>${s.value}</b>
      <span>${s.label.toUpperCase()}</span>
    </div>
  `).join('');

  const streakBadge = document.getElementById('streak-badge');
  if(dash.no_spend_streak >= 2){
    streakBadge.style.display = 'inline-flex';
    streakBadge.textContent = `🔥 ${dash.no_spend_streak}-day no-spend streak`;
  } else {
    streakBadge.style.display = 'none';
  }

  // Month stats
  document.getElementById('stat-month-spend').textContent = formatNaira(dash.month_total);
  document.getElementById('stat-month-delta').textContent = `${dash.month_entries} entries this month`;
  document.getElementById('stat-month-projection').textContent = formatNaira(dash.projection);
  document.getElementById('stat-projection-note').textContent = `Day ${dash.days_elapsed} of ${dash.days_in_month}`;

  const netEl = document.getElementById('stat-net');
  netEl.textContent = formatNaira(dash.net_cashflow);
  netEl.style.color = dash.net_cashflow < 0 ? 'var(--red)' : 'var(--text)';
  document.getElementById('stat-savings-rate').textContent =
    dash.savings_rate !== null ? `${dash.savings_rate}% savings rate this month` : 'Log income to see your savings rate';

  document.getElementById('stat-upcoming-bills').textContent = formatNaira(dash.upcoming_bills_total);
  document.getElementById('stat-bills-note').textContent = dash.upcoming_bills_count
    ? dash.upcoming_bills_count + ' bill' + (dash.upcoming_bills_count===1?'':'s') + ' due'
    : 'Nothing due this week';

  renderTrendChart(dash.trend);
  renderCategoryChart(dash.category_breakdown);
  renderDashboardGoals(dash.goals);
}

function renderTrendChart(trend){
  const labels = trend.map(t => new Date(t.date + 'T00:00:00').toLocaleDateString('en-NG', { day:'numeric', month:'short' }));
  const totals = trend.map(t => t.total);
  const accent = cssVar('--accent') || '#E8A33D';
  const muted = cssVar('--muted') || '#8A93A3';
  const gridColor = cssVar('--border') || 'rgba(242,240,234,0.06)';

  const ctx = document.getElementById('chart-trend');
  if(charts.trend) charts.trend.destroy();
  charts.trend = new Chart(ctx, {
    type: 'bar',
    data: { labels, datasets: [{ data: totals, backgroundColor: accent, borderRadius: 4, maxBarThickness: 18 }] },
    options: {
      responsive: true,
      plugins: { legend: { display: false }, tooltip: { callbacks: { label: (c)=> formatNaira(c.parsed.y) } } },
      scales: {
        x: { grid: { display:false }, ticks: { color:muted, font:{ family:'IBM Plex Mono', size:10 }, maxRotation:0, autoSkip:true, maxTicksLimit:7 } },
        y: { grid: { color:gridColor }, ticks: { color:muted, font:{ family:'IBM Plex Mono', size:10 }, callback:(v)=> '₦'+ (v>=1000? (v/1000)+'k' : v) } }
      }
    }
  });
}

function renderCategoryChart(breakdown){
  const ctx = document.getElementById('chart-category');
  const legendEl = document.getElementById('category-legend');
  const muted = cssVar('--muted') || '#8A93A3';
  const surface = cssVar('--surface') || '#1B2028';
  const surface2 = cssVar('--surface-2') || '#212733';
  if(charts.category) charts.category.destroy();

  if(!breakdown || breakdown.length === 0){
    legendEl.innerHTML = `<span style="color:${muted};font-size:12px;">No spending logged this month yet.</span>`;
    charts.category = new Chart(ctx, { type:'doughnut', data:{ labels:['No data'], datasets:[{ data:[1], backgroundColor:[surface2] }] }, options:{ plugins:{ legend:{display:false}, tooltip:{enabled:false} }, cutout:'68%' }});
    return;
  }

  charts.category = new Chart(ctx, {
    type: 'doughnut',
    data: {
      labels: breakdown.map(e=>e.category),
      datasets: [{
        data: breakdown.map(e=>e.total),
        backgroundColor: breakdown.map(e=> CATEGORY_COLORS[e.category] || '#8A93A3'),
        borderColor: surface,
        borderWidth: 2,
      }]
    },
    options: {
      responsive: true,
      cutout: '68%',
      plugins: { legend: { display: false }, tooltip: { callbacks: { label: (c)=> `${c.label}: ${formatNaira(c.parsed)}` } } }
    }
  });

  legendEl.innerHTML = breakdown.map(e=>`
    <div class="legend-item">
      <span class="legend-dot" style="background:${CATEGORY_COLORS[e.category]||'#8A93A3'}"></span>
      ${e.category} · ${formatNaira(e.total)}
    </div>
  `).join('');
}

function renderDashboardGoals(goals){
  const el = document.getElementById('dashboard-goals');
  if(!goals || goals.length === 0){
    el.innerHTML = '<p class="empty-state" style="padding:12px 0;">No goals yet — set one from the Goals tab.</p>';
    return;
  }
  el.innerHTML = goals.slice(0,4).map(g=>{
    const pct = Math.min(100, Math.round((g.current/g.target)*100));
    return `
      <div class="goal-card" style="min-width:220px;">
        <div class="goal-name">${escapeHtml(g.name)}</div>
        <div class="goal-amounts"><span class="current">${formatNaira(g.current)}</span><span class="target">of ${formatNaira(g.target)}</span></div>
        <div class="progress-track"><div class="progress-fill ${pct>=100?'done':''}" style="width:${pct}%"></div></div>
        <div class="goal-pct">${pct}%</div>
      </div>
    `;
  }).join('');
}

/* ============ INIT ============ */

function refreshCurrentView(){
  const active = document.querySelector('.view.active');
  if(!active) return;
  const name = active.id.replace('view-', '');
  setView(name);
}

setView('dashboard');
