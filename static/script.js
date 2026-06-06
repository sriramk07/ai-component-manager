/* ===== TAB SWITCHING ===== */
function switchTab(tab, el) {
    event.preventDefault();

    // Update nav
    document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
    el.classList.add('active');

    // Update content
    document.querySelectorAll('.tab-content').forEach(t => t.classList.remove('active'));
    document.getElementById('tab-' + tab).classList.add('active');

    // Update header
    const titles = {
        search: ['AI Component Search', 'Search and discover electronic components with AI-powered alternatives'],
        browse: ['Browse Components', 'Filter, sort and explore the full component database'],
        stats:  ['Analytics', 'Visual breakdown of the component library'],
        about:  ['About', 'How the AI Component Manager works']
    };
    document.getElementById('pageTitle').textContent = titles[tab][0];
    document.getElementById('pageSub').textContent   = titles[tab][1];

    // Lazy load
    if (tab === 'browse') loadBrowse();
    if (tab === 'stats')  loadStats();

    // Close mobile sidebar
    document.getElementById('sidebar').classList.remove('open');
}

/* ===== MOBILE SIDEBAR ===== */
function toggleSidebar() {
    document.getElementById('sidebar').classList.toggle('open');
}

/* ===== LIFECYCLE BADGE ===== */
function badge(lifecycle) {
    const lc = (lifecycle || '').toLowerCase();
    const map = { active: 'active', nrnd: 'nrnd', eol: 'eol' };
    const cls = map[lc] || '';
    return `<span class="badge ${cls}">${lifecycle}</span>`;
}

/* ===== SEARCH ===== */
async function searchComponent() {
    const input = document.getElementById('componentInput');
    const component = input.value.trim();
    if (!component) return;

    const btn = document.querySelector('.btn-search');
    const resultDiv = document.getElementById('searchResult');

    btn.innerHTML = '<span style="opacity:0.7">Searching...</span>';
    btn.disabled = true;

    // Show a loading state
    resultDiv.innerHTML = `
    <div class="not-found" style="padding:32px">
        <div class="nf-icon" style="font-size:36px;animation:pulse 1s infinite">🔍</div>
        <h3 style="margin-top:12px">Looking up <em>${escHtml(component)}</em>…</h3>
        <p id="searchHint" style="margin-top:6px">Checking local database…</p>
    </div>`;

    // After 1.5 s hint that AI is being used
    const hintTimer = setTimeout(() => {
        const hint = document.getElementById('searchHint');
        if (hint) hint.textContent = 'Not found locally — asking Gemini AI…';
    }, 1500);

    try {
        const res = await fetch('/search', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ component })
        });
        const data = await res.json();
        clearTimeout(hintTimer);
        renderSearchResult(data);
    } catch (e) {
        clearTimeout(hintTimer);
        resultDiv.innerHTML =
            `<div class="not-found"><div class="nf-icon">⚠️</div><h3>Error</h3><p>Could not connect to server.</p></div>`;
    } finally {
        btn.innerHTML = '<span>Search</span>';
        btn.disabled = false;
    }
}

function quickSearch(name) {
    document.getElementById('componentInput').value = name;
    searchComponent();
}

function renderSearchResult(data) {
    const div = document.getElementById('searchResult');

    if (!data.found) {
        let msg = 'Try a different name or check the spelling. You can also browse all components.';
        let extra = '';

        if (data.error_msg) {
            msg = data.error_msg;
        }

        if (data.ai_disabled) {
            extra = `<div style="margin-top:12px;padding:10px 14px;background:rgba(251,191,36,0.08);border:1px solid rgba(251,191,36,0.2);border-radius:8px;font-size:12px;color:#fbbf24">
                ⚠ AI lookup is disabled. Paste your Gemini API key into <code style="background:rgba(255,255,255,0.08);padding:1px 5px;border-radius:4px">app.py</code> line 12 to enable it.
            </div>`;
        }

        div.innerHTML = `
        <div class="not-found">
            <div class="nf-icon">🔎</div>
            <h3>Component Not Found</h3>
            <p>${escHtml(msg)}</p>
            ${extra}
        </div>`;
        return;
    }

    const isAI = data.source === 'ai' || data.source === 'local_ai';
    const sourceTag = data.source === 'database'
        ? `<span class="source-tag source-db">🗄 Database</span>`
        : `<span class="source-tag source-ai">🧠 Local AI</span>`;

    // Description (AI only)
    const descHtml = data.description
        ? `<div class="result-desc">${escHtml(data.description)}</div>`
        : '';

    // Alternatives
    let altsHtml = '';
    data.alternatives.forEach(alt => {
        if (alt.name === 'No alternatives found') {
            altsHtml += `<div class="alt-card" style="grid-column:1/-1;text-align:center;color:var(--text3)">No alternatives found</div>`;
            return;
        }
        const reasonHtml = alt.reason
            ? `<div class="alt-reason">${escHtml(alt.reason)}</div>`
            : '';
        altsHtml += `
        <div class="alt-card" onclick="openModal('${escHtml(alt.name)}','${escHtml(alt.voltage)}','—','${escHtml(alt.package)}','${escHtml(alt.lifecycle)}')">
            <div class="alt-name">${escHtml(alt.name)}</div>
            <div class="score-bar-wrap">
                <div class="score-label">Compatibility: ${alt.score}%</div>
                <div class="score-bar"><div class="score-fill" style="width:${alt.score}%"></div></div>
            </div>
            <div class="alt-meta">
                <span class="meta-tag">⚡ ${escHtml(alt.voltage)}</span>
                <span class="meta-tag">📦 ${escHtml(alt.package)}</span>
                ${badge(alt.lifecycle)}
            </div>
            ${reasonHtml}
        </div>`;
    });

    div.innerHTML = `
    <div class="result-card">
        <div class="result-header">
            <div class="result-name">${escHtml(data.name)}</div>
            <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
                ${sourceTag}
                ${badge(data.lifecycle)}
            </div>
        </div>
        ${descHtml}
        <div class="result-props">
            <div class="prop-item"><div class="prop-label">Voltage</div><div class="prop-val">⚡ ${escHtml(data.voltage)}</div></div>
            <div class="prop-item"><div class="prop-label">Function</div><div class="prop-val">🔧 ${escHtml(data.function)}</div></div>
            <div class="prop-item"><div class="prop-label">Package</div><div class="prop-val">📦 ${escHtml(data.package)}</div></div>
            <div class="prop-item"><div class="prop-label">Lifecycle</div><div class="prop-val">${badge(data.lifecycle)}</div></div>
        </div>
        <div class="section-title">${isAI ? '🧠 AI Inferred' : '🗄 Database'} Alternatives</div>
        <div class="alt-grid">${altsHtml}</div>
    </div>`;
}

/* ===== BROWSE ===== */
let allComponents = [];

async function loadBrowse() {
    const lifecycle = document.getElementById('filterLifecycle').value;
    const func      = document.getElementById('filterFunction').value;
    const sort      = document.getElementById('sortBy').value;

    const res = await fetch(`/browse?lifecycle=${lifecycle}&function=${encodeURIComponent(func)}&sort=${sort}`);
    const data = await res.json();

    allComponents = data.components;

    // Populate function filter (first load)
    const funcSel = document.getElementById('filterFunction');
    if (funcSel.options.length <= 1 && data.functions) {
        data.functions.forEach(f => {
            const opt = document.createElement('option');
            opt.value = f; opt.textContent = f;
            funcSel.appendChild(opt);
        });
    }

    filterTable();
}

function filterTable() {
    const query = (document.getElementById('browseSearch').value || '').toLowerCase();
    const filtered = allComponents.filter(c =>
        !query ||
        c.NAME.toLowerCase().includes(query) ||
        c.FUNCTION.toLowerCase().includes(query) ||
        c.PACKAGE.toLowerCase().includes(query)
    );

    document.getElementById('tableCount').textContent =
        `Showing ${filtered.length} component${filtered.length !== 1 ? 's' : ''}`;

    const tbody = document.getElementById('compTableBody');
    if (!filtered.length) {
        tbody.innerHTML = `<tr><td colspan="7" class="loading-row">No components match your filters.</td></tr>`;
        return;
    }

    tbody.innerHTML = filtered.map((c, i) => `
    <tr>
        <td style="color:var(--text3)">${i + 1}</td>
        <td style="font-weight:600">${escHtml(c.NAME)}</td>
        <td>${escHtml(c.VOLTAGE)}</td>
        <td>${escHtml(c.FUNCTION)}</td>
        <td>${escHtml(c.PACKAGE)}</td>
        <td>${badge(c.LIFECYCLE)}</td>
        <td>
            <button class="btn-detail"
                onclick="openModal('${escHtml(c.NAME)}','${escHtml(c.VOLTAGE)}','${escHtml(c.FUNCTION)}','${escHtml(c.PACKAGE)}','${escHtml(c.LIFECYCLE)}')">
                Details
            </button>
        </td>
    </tr>`).join('');
}

/* ===== EXPORT CSV ===== */
function exportCSV() {
    const query = (document.getElementById('browseSearch').value || '').toLowerCase();
    const filtered = allComponents.filter(c =>
        !query ||
        c.NAME.toLowerCase().includes(query) ||
        c.FUNCTION.toLowerCase().includes(query) ||
        c.PACKAGE.toLowerCase().includes(query)
    );

    const header = 'NAME,VOLTAGE,FUNCTION,PACKAGE,LIFECYCLE\n';
    const rows = filtered.map(c =>
        `${c.NAME},${c.VOLTAGE},${c.FUNCTION},${c.PACKAGE},${c.LIFECYCLE}`
    ).join('\n');

    const blob = new Blob([header + rows], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'components_export.csv';
    a.click();
    URL.revokeObjectURL(url);
}

/* ===== STATS ===== */
async function loadStats() {
    const res = await fetch('/stats');
    const data = await res.json();

    renderBarChart('lifecycleChart', data.lifecycle, [
        '#4ade80', '#fb923c', '#f87171', '#94a3b8'
    ]);

    renderBarChart('functionChart', data.functions, [
        '#60a5fa', '#34d399', '#a78bfa', '#f472b6',
        '#fb923c', '#22d3ee', '#facc15', '#f87171'
    ]);
}

function renderBarChart(containerId, dataObj, colors) {
    const container = document.getElementById(containerId);
    const entries = Object.entries(dataObj);
    const max = Math.max(...entries.map(e => e[1]));

    container.innerHTML = entries.map(([label, val], i) => `
    <div class="bar-row">
        <div class="bar-label" title="${escHtml(label)}">${escHtml(label)}</div>
        <div class="bar-track">
            <div class="bar-fill" style="width:${(val/max*100).toFixed(1)}%;background:${colors[i % colors.length]}"></div>
        </div>
        <div class="bar-val">${val}</div>
    </div>`).join('');
}

/* ===== MODAL ===== */
function openModal(name, voltage, func, pkg, lifecycle) {
    document.getElementById('modalTitle').textContent = name;
    document.getElementById('modalBody').innerHTML = `
    <div class="modal-props">
        <div class="modal-prop"><div class="modal-prop-label">Voltage</div><div class="modal-prop-val">⚡ ${escHtml(voltage)}</div></div>
        <div class="modal-prop"><div class="modal-prop-label">Function</div><div class="modal-prop-val">🔧 ${escHtml(func)}</div></div>
        <div class="modal-prop"><div class="modal-prop-label">Package</div><div class="modal-prop-val">📦 ${escHtml(pkg)}</div></div>
        <div class="modal-prop"><div class="modal-prop-label">Lifecycle</div><div class="modal-prop-val">${badge(lifecycle)}</div></div>
    </div>
    <button class="btn-search" style="width:100%;margin-top:4px"
        onclick="closeModal();document.getElementById('componentInput').value='${escHtml(name)}';switchTab('search',document.querySelector('[data-tab=search]'));searchComponent()">
        🔍 Find Alternatives
    </button>`;
    document.getElementById('modalOverlay').classList.add('open');
}

function closeModal() {
    document.getElementById('modalOverlay').classList.remove('open');
}

// Close modal on Escape
document.addEventListener('keydown', e => {
    if (e.key === 'Escape') closeModal();
});

/* ===== UTILS ===== */
function escHtml(str) {
    return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}
