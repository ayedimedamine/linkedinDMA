// --- Constants ---
const API_BASE = "/api";
const WS_URL = `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}/ws/dashboard`;

// --- State ---
let socket = null;
let currentTraceId = null;
let historyData = [];
// Merge state
let mergeState = { status: 'pending', data: null, error: null };
let timelineEvents = []; // Global timeline of all events

// Domain list - source of truth
const DOMAINS = [
    "bio", "skills", "certifications", "educations",
    "occupations", "media", "email_addresses", "phone_numbers"
];

const EVENT_TYPES = [
    'collection.requested', 'collection.completed', 'collection.failed',
    'domain.fetch.requested', 'domain.fetched', 'domain.fetch.failed',
    'domain.transform.requested', 'domain.transformed', 'domain.transform.failed',
    'merge.requested', 'merge.completed', 'merge.failed',
    'archive.requested', 'archive.completed', 'archive.failed',
    'task.completed'
];

// Flat state for domains
let domainState = {};

function initDomainState() {
    DOMAINS.forEach(d => {
        domainState[d] = {
            fetch: { status: 'pending', data: null, error: null },
            transform: { status: 'pending', data: null, error: null }
        };
    });
    mergeState = { status: 'pending', data: null, error: null };
}
initDomainState();

// Global steps
const globalSteps = {
    auth: { status: 'pending', data: null },
    request: { status: 'pending', data: null }
};


// --- Event Handling ---
function handleMessage(msg) {
    const { event_type, payload, trace_id } = msg;

    // Auto-switch to new trace if we are live monitoring or if it's the first one
    if (trace_id && trace_id !== currentTraceId && event_type === 'collection.requested') {
        startNewTraceFlow(trace_id);
    }

    // Filter relevant logs only if we are viewing this trace or it's global
    if (trace_id === currentTraceId || !trace_id) {
        // Show full payload, pretty printed
        const msgStr = payload ? JSON.stringify(payload, null, 2) : "";
        log(event_type, msgStr);

        // Accumulate global timeline
        if (typeof timelineEvents !== 'undefined') {
            timelineEvents.push({
                status: event_type,
                timestamp: new Date().toISOString(),
                payload: payload
            });
            // If drawer is open on Timeline, refresh it
            const titleEl = document.getElementById('drawer-title');
            if (titleEl && titleEl.textContent === 'Full Event Timeline') {
                if (window.showTimeline) window.showTimeline();
            }
        }
    }

    if (trace_id !== currentTraceId) return; // Don't update visualization for background traces

    switch (event_type) {
        // Global Auth
        case 'user.authenticated':
            updateGlobal('auth', 'completed');
            break;

        // Global Request
        case 'collection.requested':
            updateGlobal('request', 'completed');
            resetDomains();
            break;

        case 'fetch.completed':
            break;

        case 'task.completed':
            log("SUCCESS", "Task Completed.");
            setTimeout(fetchHistory, 2000);
            break;

        // FETCH Events
        case 'domain.fetch.requested':
            updateDomain(payload.domain, 'fetch', 'running', null, null, null, 'domain.fetch.requested');
            break;
        case 'domain.fetched':
            updateDomain(payload.domain, 'fetch', 'completed', payload.data, null, null, 'domain.fetched');
            break;
        case 'domain.fetch.failed':
            let fMsg = 'domain.fetch.failed';
            let fStatus = 'failed';
            if (payload.code === "RATE_LIMIT_EXCEEDED" || (payload.error && payload.error.includes("Rate Limit"))) {
                fStatus = 'rate-limited';
                fMsg = 'domain.fetch.failed (Rate Limit)';
            }
            updateDomain(payload.domain, 'fetch', fStatus, null, payload.error, null, fMsg);
            break;

        // TRANSFORM Events 
        case 'domain.transform.requested':
            updateDomain(payload.domain, 'transform', 'running', null, null, null, 'domain.transform.requested');
            break;
        case 'domain.transformed':
            updateDomain(payload.domain, 'transform', 'completed', payload.data, null, null, 'domain.transformed');
            break;
        case 'domain.transform.failed':
            updateDomain(payload.domain, 'transform', 'failed', null, payload.error, null, 'domain.transform.failed');
            break;

        case 'task.retry.scheduled':
            // "step": "fetch_bio"
            const parts = payload.step.split('_');
            if (parts.length >= 2) {
                const stage = parts[0];
                const dom = parts.slice(1).join('_');
                const delay = payload.delay_seconds;
                const err = payload.error;

                updateDomain(dom, stage, 'retrying', null, `Retry #${payload.retry_count} in ${delay}s: ${err}`, null, 'task.retry.scheduled');
            }
            break;

        // MERGE Events
        case 'merge.requested':
            mergeState.status = 'running';
            renderWorkflowGraph();
            break;
        case 'merge.completed':
            mergeState.status = 'completed';
            // If payload contains merged_data (from worker or history), ensure it's wrapped or used directly
            if (payload.merged_data) mergeState.data = payload.merged_data;
            else if (payload.data) mergeState.data = payload.data;

            renderWorkflowGraph();
            break;
        case 'merge.failed':
            mergeState.status = 'failed';
            mergeState.error = payload.error;
            renderWorkflowGraph();
            break;

        case 'webhook.log':
            const whStream = document.getElementById('wh-logs-stream');
            if (whStream) {
                const ts = new Date(msg.timestamp || Date.now()).toLocaleTimeString();
                const cls = payload.status === 'success' ? 'log-success' : 'log-fail';

                const row = document.createElement('div');
                row.className = 'log-entry';
                row.innerHTML = `
                    <div style="display:flex; justify-content:space-between;">
                        <span class="log-ts">${ts}</span>
                        <span class="${cls}">${(payload.status || 'unknown').toUpperCase()}</span>
                    </div>
                    <div>Target: ${payload.target_url}</div>
                    <div style="font-size:0.75rem; color:#94a3b8;">Event: ${payload.original_event}</div>
                    ${payload.error ? `<div style="color:#ef4444">${payload.error}</div>` : ''}
                    ${payload.status_code ? `<div>Status: ${payload.status_code} (${(payload.duration || 0).toFixed(3)}s)</div>` : ''}
                 `;
                whStream.prepend(row);
            }
            break;
    }
}


function renderWorkflowGraph() {
    if (!currentTraceId) return;

    let graphDefinition = 'graph TD\n';
    graphDefinition += '  Start((Start)) --> Auth[Authentication]\n';
    graphDefinition += `  Auth --> Request[Request Info]\n`;

    DOMAINS.forEach(domain => {
        const dState = domainState[domain] || {};
        const fStatus = dState.fetch?.status || 'pending';
        const tStatus = dState.transform?.status || 'pending';

        const fNode = `F_${domain}`;
        const tNode = `T_${domain}`;
        const label = formatName(domain);

        graphDefinition += `  ${fNode}["Fetch ${label}"]\n`;
        graphDefinition += `  ${tNode}["Transform"]\n`;

        // Edges
        graphDefinition += `  Request --> ${fNode}\n`;
        graphDefinition += `  ${fNode} --> ${tNode}\n`;

        // Styles
        if (fStatus === 'completed') graphDefinition += `  style ${fNode} fill:#dcfce7,stroke:#166534\n`;
        if (fStatus === 'failed') graphDefinition += `  style ${fNode} fill:#fee2e2,stroke:#991b1b\n`;
        if (fStatus === 'rate-limited' || fStatus === 'retrying') graphDefinition += `  style ${fNode} fill:#fef3c7,stroke:#f59e0b,stroke-dasharray: 5 5\n`;
        if (fStatus === 'running') graphDefinition += `  style ${fNode} fill:#dbeafe,stroke:#1e40af\n`;

        if (tStatus === 'completed') graphDefinition += `  style ${tNode} fill:#dcfce7,stroke:#166534\n`;
        if (tStatus === 'failed') graphDefinition += `  style ${tNode} fill:#fee2e2,stroke:#991b1b\n`;

        // Interactions
        graphDefinition += `  click ${fNode} handleGraphClick\n`;
        graphDefinition += `  click ${tNode} handleGraphClick\n`;

        // Connect to Merge
        graphDefinition += `  ${tNode} --> Merge[Data Merge]\n`;
    });

    // Merge Node Styling and Interaction
    if (mergeState.status === 'completed') graphDefinition += `  style Merge fill:#dcfce7,stroke:#166534\n`;
    if (mergeState.status === 'failed') graphDefinition += `  style Merge fill:#fee2e2,stroke:#991b1b\n`;
    if (mergeState.status === 'running') graphDefinition += `  style Merge fill:#dbeafe,stroke:#1e40af\n`;

    graphDefinition += `  click Merge handleGraphClick\n`;

    const container = document.getElementById('workflow-graph-container');
    if (container) {
        // Only render if visible to avoid Mermaid "getBoundingClientRect" errors
        if (container.offsetParent === null) return;

        // Generate a unique ID for the SVG
        const id = 'mermaid-graph-' + Date.now();

        // Ensure config is set
        const config = { startOnLoad: false, theme: 'neutral', securityLevel: 'loose' };
        mermaid.initialize(config);

        mermaid.render(id, graphDefinition).then(({ svg, bindFunctions }) => {
            container.innerHTML = svg;
            if (bindFunctions) bindFunctions(container);

            // Manual fallback for click listeners
            setTimeout(() => {
                const allNodes = Array.from(container.querySelectorAll('.node'));
                const mergeNode = allNodes.find(n => n.textContent.includes('Data Merge'));

                if (mergeNode) {
                    mergeNode.style.cursor = 'pointer';
                    mergeNode.onclick = (e) => {
                        e.stopPropagation();
                        window.handleGraphClick('Merge');
                    };
                }

                DOMAINS.forEach(domain => {
                    const fNode = container.querySelector(`[id*="flowchart-F_${domain}"]`);
                    const tNode = container.querySelector(`[id*="flowchart-T_${domain}"]`);

                    if (fNode) {
                        fNode.style.cursor = 'pointer';
                        fNode.onclick = (e) => { e.stopPropagation(); window.handleGraphClick(`F_${domain}`); };
                    }
                    if (tNode) {
                        tNode.style.cursor = 'pointer';
                        tNode.onclick = (e) => { e.stopPropagation(); window.handleGraphClick(`T_${domain}`); };
                    }
                });
            }, 500);
        }).catch(e => {
            console.error("Mermaid render failed:", e);
            container.innerHTML = `<div style="color:red; padding:1rem;">Error rendering graph: ${e.message}</div>`;
        });
    }
}

// --- Interactions (Graph) ---
window.handleGraphClick = function (nodeId) {
    if (!nodeId) return;

    // Handle Merge Click
    if (nodeId.includes('Merge')) {
        showMergeDetails();
        return;
    }

    const parts = nodeId.split('_');
    if (parts.length < 2) return;

    const type = parts[0]; // F or T
    const domain = parts.slice(1).join('_');

    showDomainDetails(domain);

    // Auto-switch data view based on node type
    if (type === 'F') toggleDataView('fetch');
    if (type === 'T') toggleDataView('transform');
};

function showMergeDetails() {
    const titleEl = document.getElementById('drawer-title');
    if (titleEl) titleEl.textContent = "Data Merge Verification";

    const html = `
        <div style="margin-bottom: 2rem;">
            <div id="drawer-section-data">
                <h4 class="text-xs text-muted" style="text-transform:uppercase; margin-bottom:0.5rem; border-bottom:1px solid #e2e8f0; padding-bottom:0.5rem;">Merged Data Preview</h4>
                
                <div id="data-view-merge" style="display:block;">
                     <div class="code-block">${mergeState.data ? syntaxHighlight(JSON.stringify(mergeState.data, null, 2)) : '// No Merged Data Available'}</div>
                </div>
            </div>
        </div>
    `;

    const contentEl = document.getElementById('drawer-content');
    if (contentEl) contentEl.innerHTML = html;
    openDrawer();
}

window.showTimeline = function () {
    const titleEl = document.getElementById('drawer-title');
    if (titleEl) titleEl.textContent = "Full Event Timeline";

    // Sort events
    const sorted = [...timelineEvents].sort((a, b) => new Date(a.timestamp) - new Date(b.timestamp));

    const html = `
        <div style="margin-bottom: 2rem;">
            <div id="drawer-section-timeline">
                <div class="timeline">
                    ${buildTimelineHTML(sorted)}
                </div>
            </div>
        </div>
    `;
    const contentEl = document.getElementById('drawer-content');
    if (contentEl) contentEl.innerHTML = html;
    openDrawer();
};

// --- DOM Elements ---
const els = {
    wsStatus: document.getElementById('ws-status'),
    logList: document.getElementById('console-logs'),
    currentTraceId: document.getElementById('current-trace-id'),
    domainGrid: document.getElementById('grid-container'),
};

// Check if log list exists, if not create a dummy to prevent errors
if (!els.logList) els.logList = { prepend: () => { } };

// --- WebSocket ---
function connect() {
    socket = new WebSocket(WS_URL);
    socket.onopen = () => updateStatus('connected');
    socket.onclose = () => {
        updateStatus('disconnected');
        setTimeout(connect, 3000);
    };
    socket.onmessage = (e) => {
        try {
            const msg = JSON.parse(e.data);
            handleMessage(msg);
        } catch (err) {
            console.error(err);
        }
    };
}

function updateStatus(status) {
    if (status === 'connected') {
        els.wsStatus.innerHTML = '<i class="fa-solid fa-circle-check"></i> Connected';
        els.wsStatus.classList.add('connected');
    } else {
        els.wsStatus.innerHTML = '<i class="fa-solid fa-circle-xmark"></i> Disconnected';
        els.wsStatus.classList.remove('connected');
    }
}

// --- History Logic ---

async function fetchHistory() {
    if (!window.currentUserId) return;

    try {
        const res = await fetch(`${API_BASE}/dashboard/history?user_id=${window.currentUserId}`);
        const data = await res.json();
        historyData = data.history || [];
        renderHistoryList();
    } catch (e) {
        console.error("Failed to fetch history", e);
    }
}

function renderHistoryList() {
    const containers = [
        document.getElementById('history-list-sidebar'),
        document.getElementById('history-list-full')
    ];

    containers.forEach(container => {
        if (!container) return;
        container.innerHTML = '';

        if (historyData.length === 0) {
            container.innerHTML = '<div style="padding:1rem; color:#94a3b8; text-align:center;">No history yet</div>';
            return;
        }

        historyData.forEach(item => {
            const div = document.createElement('div');
            div.className = `history-item ${item.trace_id === currentTraceId ? 'active' : ''}`;
            // Add data attribute for efficient selection
            div.dataset.traceId = item.trace_id;

            div.onclick = () => {
                loadTrace(item);
                // Switch to history tab if we are in another view (e.g. overview)
                // We are now consolidating views, but keeping this check is safe
                if (!document.getElementById('tab-history').classList.contains('active')) {
                    switchTab('history');
                }
            };

            const time = new Date(item.last_updated).toLocaleString();
            div.innerHTML = `
                <div class="history-meta">
                     <span class="history-time">${time}</span>
                     ${item.trace_id === currentTraceId ? '<span class="status-completed">Active</span>' : ''}
                </div>
                <div class="history-id">${item.trace_id}</div>
            `;
            container.appendChild(div);
        });
    });
}

function loadTrace(traceItem) {
    currentTraceId = traceItem.trace_id;
    if (els.currentTraceId) els.currentTraceId.textContent = currentTraceId;

    const viz = document.getElementById('viz-container');
    const grid = document.getElementById('grid-container');
    const empty = document.getElementById('empty-state');

    if (viz) viz.classList.remove('hidden');
    if (grid) grid.classList.remove('hidden');
    if (empty) empty.classList.add('hidden');

    // Highlight list item
    // Highlight list item efficiently without re-rendering everything
    document.querySelectorAll('.history-item').forEach(el => {
        el.classList.remove('active');

        // Remove old 'Active' badges
        const oldBadge = el.querySelector('.status-completed');
        if (oldBadge && oldBadge.textContent === 'Active') oldBadge.remove();

        if (el.dataset.traceId === currentTraceId) {
            el.classList.add('active');
            // Add 'Active' badge to meta container
            const meta = el.querySelector('.history-meta');
            if (meta) {
                const span = document.createElement('span');
                span.className = 'status-completed';
                span.textContent = 'Active';
                meta.appendChild(span);
            }
        }
    });

    // Reset UI first
    resetDomains();

    // Populate from 'steps' data
    if (traceItem.steps) {
        // Global
        updateGlobal('request', 'completed');

        // Populate Global Timeline from backend events
        if (traceItem.events) {
            timelineEvents = traceItem.events.map(e => ({
                status: e.event_type,
                timestamp: e.timestamp,
                error: null, // Basic mapping
                payload: e.payload_summary
            }));
        } else {
            timelineEvents = [];
        }

        // Parse Steps
        Object.entries(traceItem.steps).forEach(([key, val]) => {
            if (key === 'merge') {
                mergeState.status = val.status;
                // Backend output_data={"data": merged_data}
                if (val.output && val.output.data) mergeState.data = val.output.data;
                else mergeState.data = val.output; // Fallback
                return;
            }

            const parts = key.split('_');
            const type = parts[0];
            const domain = parts.slice(1).join('_');

            if (['fetch', 'transform'].includes(type) && DOMAINS.includes(domain)) {
                // Backend stores data wrapped in "data" key for history consistency
                let data = val.output || val.input;
                if (val.output && val.output.data) data = val.output.data;

                // Pass skipRender=true to avoid thrashing DOM in loop
                updateDomain(domain, type, val.status, data, val.error, val.timeline, null, true);
            }
        });
    }

    renderGrid();
}

// --- Tabs & Webhooks ---

window.switchTab = function (tabId) {
    document.querySelectorAll('.tab-pane').forEach(el => el.classList.remove('active'));
    document.querySelectorAll('.tab-btn').forEach(el => el.classList.remove('active'));

    // Attempt multiple selectors if needed, but onclick is usually sufficient for button styling if passed 'this'
    // Here we find button by text or onclick attr
    const btn = document.querySelector(`.tab-btn[onclick="switchTab('${tabId}')"]`);
    if (btn) btn.classList.add('active');

    document.getElementById(`tab-${tabId}`).classList.add('active');

    if (tabId === 'webhooks') renderWebhooksTab();
    if (tabId === 'history') fetchHistory();
};

function renderWebhooksTab() {
    const container = document.getElementById('wh-events-options');
    // Check if we already rendered checkboxes (inputs)
    if (container && !container.querySelector('input')) {
        container.innerHTML = EVENT_TYPES.map(evt => `
            <label style="display:flex; align-items:center; gap:0.5rem; cursor:pointer;">
                <input type="checkbox" value="${evt}" checked> ${evt}
            </label>
        `).join('');
    }

    fetch(`${API_BASE}/webhooks/subscriptions`)
        .then(res => res.json())
        .then(data => {
            const listFn = document.getElementById('wh-subs-list');
            if (!listFn) return;
            if (data.subscriptions.length === 0) {
                listFn.innerHTML = '<div style="color:#64748b;">No active subscriptions.</div>';
                return;
            }
            listFn.innerHTML = data.subscriptions.map(sub => `
                <div style="background:#1e293b; padding:0.75rem; border-radius:0.375rem; margin-bottom:0.5rem; border:1px solid #334155;">
                    <div style="display:flex; justify-content:space-between; margin-bottom:0.25rem;">
                        <span style="color:#e2e8f0; font-weight:500;">${sub.target_url}</span>
                        <button onclick="deleteSubscription('${sub.target_url}')" style="background:none; border:none; color:#ef4444; cursor:pointer;"><i class="fa-solid fa-trash"></i></button>
                    </div>
                    <div style="font-size:0.75rem; color:#94a3b8;">${sub.events.length} events subscribed</div>
                </div>
            `).join('');
        })
        .catch(err => console.error("Failed to load subs", err));
}

window.selectAllEvents = function () {
    document.querySelectorAll('#wh-events-options input').forEach(c => c.checked = true);
};

window.createSubscription = async function () {
    const url = document.getElementById('wh-url').value;
    if (!url) return showNotification("Please enter a Target URL", "error");

    const events = Array.from(document.querySelectorAll('#wh-events-options input:checked')).map(c => c.value);
    if (events.length === 0) return showNotification("Please select at least one event", "error");

    try {
        const res = await fetch(`${API_BASE}/webhooks/subscribe`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ target_url: url, events: events })
        });
        if (res.ok) {
            showNotification("Webhook subscribed!");
            renderWebhooksTab(); // refresh list
            document.getElementById('wh-url').value = '';
        } else {
            showNotification("Failed to subscribe", "error");
        }
    } catch (e) {
        showNotification("Error: " + e.message, "error");
    }
};

window.deleteSubscription = async function (url) {
    if (!confirm("Unsubscribe " + url + "?")) return;
    try {
        const res = await fetch(`${API_BASE}/webhooks/subscribe`, {
            method: 'DELETE',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ target_url: url })
        });
        if (res.ok) {
            showNotification("Unsubscribed.");
            renderWebhooksTab();
        } else {
            showNotification("Failed to unsubscribe", "error");
        }
    } catch (e) {
        showNotification("Error: " + e.message, "error");
    }
};

function startNewTraceFlow(traceId) {
    currentTraceId = traceId;
    if (els.currentTraceId) els.currentTraceId.textContent = traceId;

    const viz = document.getElementById('viz-container');
    const grid = document.getElementById('grid-container');
    const empty = document.getElementById('empty-state');

    if (viz) viz.classList.remove('hidden');
    if (grid) grid.classList.remove('hidden');
    if (empty) empty.classList.add('hidden');

    resetDomains();
    updateGlobal('request', 'completed');
}

function updateDomain(domain, stage, status, data = null, error = null, timeline = null, eventLabel = null, skipRender = false) {
    if (!domainState[domain]) return;

    const state = domainState[domain][stage];

    // Timeline Management
    if (!state.timeline) state.timeline = [];

    // If full timeline passed (from history), replace it
    if (timeline) {
        state.timeline = timeline;
    } else {
        // Appending real-time event
        state.timeline.push({
            status: eventLabel || status, // Use specific label if provided
            timestamp: new Date().toISOString(),
            error
        });
    }

    state.status = status;
    if (data) state.data = data;
    if (error) state.error = error;

    if (!skipRender) renderGrid();

    // Real-time Drawer Update
    const drawerTitle = document.getElementById('drawer-title');
    if (drawerTitle && drawerTitle.textContent === formatName(domain)) {
        const fT = domainState[domain].fetch.timeline || [];
        const tT = domainState[domain].transform.timeline || [];
        const combined = [...fT, ...tT].sort((a, b) => new Date(a.timestamp) - new Date(b.timestamp));

        const timelineContainer = document.querySelector('#drawer-section-lifecycle .timeline');
        if (timelineContainer) timelineContainer.innerHTML = buildTimelineHTML(combined);

        // Also update data previews if data arrived
        if (data) {
            const fDataBlock = document.querySelector('#data-view-fetch .code-block');
            const tDataBlock = document.querySelector('#data-view-transform .code-block');

            if (stage === 'fetch' && fDataBlock) fDataBlock.innerHTML = syntaxHighlight(JSON.stringify(data, null, 2));
            if (stage === 'transform' && tDataBlock) tDataBlock.innerHTML = syntaxHighlight(JSON.stringify(data, null, 2));
        }
    }
}

// Extracted for reuse in showDomainDetails and updateDomain
function buildTimelineHTML(history) {
    if (!history || history.length === 0) return '<div class="text-xs text-muted" style="padding:1rem;">No history events.</div>';

    return history.map(entry => {
        const time = new Date(entry.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
        let statusClass = 'neutral';

        // Status mapping for colors based on the TEXT content of status
        const s = entry.status;
        if (['completed', 'domain.fetched', 'domain.transformed'].includes(s)) statusClass = 'completed';
        if (['failed', 'domain.fetch.failed', 'domain.transform.failed', 'dlq_rate_limit'].includes(s)) statusClass = 'failed';
        if (['running', 'domain.fetch.requested', 'domain.transform.requested'].includes(s)) statusClass = 'running';
        if (['retrying', 'task.retry.scheduled'].includes(s)) statusClass = 'warning';
        if (entry.error && entry.error.includes("Retrying")) statusClass = 'warning';

        return `
            <div class="t-item ${statusClass}">
                <div class="t-dot"></div>
                <div class="t-time">${time}</div>
                <div class="t-msg">${entry.status}</div>
                ${entry.error ? `<div class="t-err">${entry.error}</div>` : ''}
            </div>
        `;
    }).join('');
}

function resetDomains() {
    initDomainState();
    renderGrid();
}

// --- Styles injected dynamically for syntax highlight (or could go in CSS file) ---
const style = document.createElement('style');
style.innerHTML = `
      .code-block { background:#0f172a; color:#e2e8f0; padding:1rem; border-radius:0.5rem; font-family:'JetBrains Mono', monospace; font-size:0.75rem; overflow:auto; max-height:300px; white-space:pre; }
      .string { color: #a5d6ff; }
      .number { color: #f9f2af; }
      .boolean { color: #ff7b72; }
      .null { color: #79c0ff; }
      .key { color: #7ee787; }
      
      .nav-btn-sm {
          padding: 0.25rem 0.75rem;
          font-size: 0.75rem;
          border-radius: 9999px;
          border: 1px solid #e2e8f0;
          background: white;
          cursor: pointer;
          transition: all 0.2s;
      }
      .nav-btn-sm:hover { background: #f8fafc; }
      
      .notification-container { position: fixed; top: 1rem; right: 1rem; z-index: 9999; display: flex; flex-direction: column; gap: 0.5rem; }
      .notification { padding: 0.75rem 1rem; border-radius: 0.5rem; color: white; background: #1e293b; border: 1px solid #334155; box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1); animation: slideIn 0.3s ease-out; font-size: 0.85rem; display:flex; align-items:center; gap:0.5rem;}
      .notification.error { border-left: 4px solid #ef4444; }
      .notification.success { border-left: 4px solid #22c55e; }
      @keyframes slideIn { from { transform: translateX(100%); opacity: 0; } to { transform: translateX(0); opacity: 1; } }
    `;

function showNotification(msg, type = 'success') {
    let container = document.querySelector('.notification-container');
    if (!container) {
        container = document.createElement('div');
        container.className = 'notification-container';
        document.body.appendChild(container);
    }

    const el = document.createElement('div');
    el.className = `notification ${type}`;
    // Icon based on type
    const icon = type === 'error' ? '<i class="fa-solid fa-circle-exclamation" style="color:#ef4444"></i>' : '<i class="fa-solid fa-circle-check" style="color:#22c55e"></i>';

    el.innerHTML = `${icon} <span>${msg}</span>`;
    container.appendChild(el);

    setTimeout(() => {
        el.style.opacity = '0';
        el.style.transform = 'translateX(100%)';
        el.style.transition = 'all 0.3s';
        setTimeout(() => el.remove(), 300);
    }, 3000);
}
document.head.appendChild(style);

// --- Rendering ---
function renderGrid() {
    renderWorkflowGraph(); // Auto-update graph on every grid change
    els.domainGrid.innerHTML = '';

    DOMAINS.forEach(domain => {
        const state = domainState[domain];
        const card = document.createElement('div');
        card.className = `domain-card`;
        card.onclick = () => showDomainDetails(domain);

        // Status indicators
        const fStatus = state.fetch.status;
        const tStatus = state.transform.status;

        // Dynamic icons
        let fIcon = '<i class="fa-solid fa-download"></i>';
        let tIcon = '<i class="fa-solid fa-gears"></i>';

        if (fStatus === 'completed') fIcon = '<i class="fa-solid fa-check"></i>';
        if (fStatus === 'failed') fIcon = '<i class="fa-solid fa-xmark"></i>';
        if (fStatus === 'rate-limited') fIcon = '<i class="fa-solid fa-triangle-exclamation" style="color:#f59e0b"></i>';

        if (tStatus === 'completed') tIcon = '<i class="fa-solid fa-check"></i>';
        if (tStatus === 'failed') tIcon = '<i class="fa-solid fa-xmark"></i>';

        card.innerHTML = `
            <div class="domain-header">
                <span>${formatName(domain)}</span>
                ${(fStatus === 'failed' || tStatus === 'failed') ?
                '<i class="fa-solid fa-triangle-exclamation" style="color:#ef4444"></i>' : ''}
                ${(fStatus === 'rate-limited') ?
                '<i class="fa-solid fa-clock" style="color:#f59e0b" title="Rate Limited - Moved to DLQ"></i>' : ''}
            </div>
            
            <div class="status-row">
                <div style="display:flex; align-items:center;">
                    <span class="status-indicator ${fStatus}"></span> Fetch
                </div>
                <div>${fIcon}</div>
            </div>
            
            <div class="status-row">
                <div style="display:flex; align-items:center;">
                    <span class="status-indicator ${tStatus}"></span> Transform
                </div>
                <div>${tIcon}</div>
            </div>
        `;

        els.domainGrid.appendChild(card);
    });

    // Append Merge Card
    const mStatus = mergeState.status;
    const mCard = document.createElement('div');
    mCard.className = `domain-card`;
    mCard.onclick = () => showMergeDetails();

    let mIcon = '<i class="fa-solid fa-code-merge"></i>';
    if (mStatus === 'completed') mIcon = '<i class="fa-solid fa-check"></i>';
    if (mStatus === 'failed') mIcon = '<i class="fa-solid fa-xmark"></i>';
    if (mStatus === 'running') mIcon = '<i class="fa-solid fa-spinner fa-spin"></i>';

    mCard.innerHTML = `
        <div class="domain-header">
            <span>Data Merge</span>
        </div>
        <div class="status-row">
            <div style="display:flex; align-items:center;">
                <span class="status-indicator ${mStatus}"></span> Consolidation
            </div>
            <div>${mIcon}</div>
        </div>
    `;
    els.domainGrid.appendChild(mCard);
}

function formatName(str) {
    return str.replace('_', ' ').replace(/\b\w/g, l => l.toUpperCase());
}


// --- Interactions (Drawer) ---
function showDomainDetails(domain) {
    const state = domainState[domain];
    const titleEl = document.getElementById('drawer-title');
    if (titleEl) titleEl.textContent = formatName(domain);

    const fState = state.fetch || {};
    const tState = state.transform || {};

    // Merge Timelines
    const combinedTimeline = [
        ...(fState.timeline || []),
        ...(tState.timeline || [])
    ].sort((a, b) => new Date(a.timestamp) - new Date(b.timestamp));

    const html = `
        <div style="margin-bottom: 2rem;">
            
            <!-- Unified Lifecycle -->
            <div id="drawer-section-lifecycle" style="margin-bottom: 2rem;">
                <h4 class="text-xs text-muted" style="text-transform:uppercase; margin-bottom:1rem; border-bottom:1px solid #e2e8f0; padding-bottom:0.5rem;">
                    Full Lifecycle
                   ${(fState.status === 'failed' || fState.status === 'rate-limited') ?
            `<button class="btn-danger text-xs" style="float:right;" onclick="retryDomain('${domain}', 'fetch')">Retry Fetch</button>` : ''}
                </h4>
                <div class="timeline">
                    ${buildTimelineHTML(combinedTimeline)}
                </div>
            </div>

            <!-- Data Preview -->
            <div id="drawer-section-data">
                <h4 class="text-xs text-muted" style="text-transform:uppercase; margin-bottom:0.5rem; border-bottom:1px solid #e2e8f0; padding-bottom:0.5rem;">Data Preview</h4>
                
                <div style="display:flex; gap:1rem; margin-bottom:0.5rem;">
                     <button class="nav-btn-sm" onclick="toggleDataView('fetch')">Fetch Output</button>
                     <button class="nav-btn-sm" onclick="toggleDataView('transform')">Transform Output</button>
                </div>
                
                <div id="data-view-fetch" style="display:block;">
                     <div class="code-block">${fState.data ? syntaxHighlight(JSON.stringify(fState.data, null, 2)) : '// No Fetch Data'}</div>
                </div>
                <div id="data-view-transform" style="display:none;">
                     <div class="code-block">${tState.data ? syntaxHighlight(JSON.stringify(tState.data, null, 2)) : '// No Transform Data'}</div>
                </div>
            </div>
        </div>
    `;

    const contentEl = document.getElementById('drawer-content');
    if (contentEl) contentEl.innerHTML = html;
    openDrawer();
}

window.toggleDataView = function (view) {
    if (view === 'fetch') {
        document.getElementById('data-view-fetch').style.display = 'block';
        document.getElementById('data-view-transform').style.display = 'none';
    } else {
        document.getElementById('data-view-fetch').style.display = 'none';
        document.getElementById('data-view-transform').style.display = 'block';
    }
};

function syntaxHighlight(json) {
    if (!json) return '';
    json = json.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    return json.replace(/("(\\u[a-zA-Z0-9]{4}|\\[^u]|[^\\"])*"(\s*:)?|\b(true|false|null)\b|-?\d+(?:\.\d*)?(?:[eE][+\-]?\d+)?)/g, function (match) {
        var cls = 'number';
        if (/^"/.test(match)) {
            if (/:$/.test(match)) {
                cls = 'key';
            } else {
                cls = 'string';
            }
        } else if (/true|false/.test(match)) {
            cls = 'boolean';
        } else if (/null/.test(match)) {
            cls = 'null';
        }
        return '<span class="' + cls + '">' + match + '</span>';
    });
}


async function retryDomain(domain, stage) {
    if (!currentTraceId) return showNotification("No active trace.", "error");

    // Construct step name for backend (e.g., fetch_bio or transform_bio)
    const stepName = `${stage}_${domain}`;

    try {
        const res = await fetch(`${API_BASE}/dashboard/tasks/${currentTraceId}/retry`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ step: stepName })
        });

        if (res.ok) {
            alert(`Retry initiated for ${stepName}`);
            els.modal.classList.add('hidden');
            // Update UI to running immediately
            updateDomain(domain, stage, 'running');
        } else {
            alert("Retry failed");
        }
    } catch (e) {
        showNotification("Error: " + e.message, "error");
    }
}

// --- Drawer Logic ---
function openDrawer() {
    const drawer = document.getElementById('details-drawer');
    const backdrop = document.getElementById('drawer-backdrop');
    if (drawer) drawer.classList.add('open');
    if (backdrop) backdrop.classList.add('active');
}

function closeDrawer() {
    const drawer = document.getElementById('details-drawer');
    const backdrop = document.getElementById('drawer-backdrop');
    if (drawer) drawer.classList.remove('open');
    if (backdrop) backdrop.classList.remove('active');
}

// Ensure close button works
document.addEventListener('DOMContentLoaded', () => {
    const closeBtn = document.getElementById('btn-close-drawer');
    if (closeBtn) closeBtn.onclick = closeDrawer;

    const backdrop = document.getElementById('drawer-backdrop');
    if (backdrop) backdrop.onclick = closeDrawer;
});


function log(type, msg) {
    if (!msg) return;
    const d = document.createElement('div');
    d.className = 'log-entry';
    d.innerHTML = `<span class="log-time">${new Date().toLocaleTimeString()}</span> <span class="log-type">[${type}]</span> ${msg}`;
    els.logList.prepend(d);
}


// --- Auth & Init (Kept similar) ---

async function handleLogin() {
    const userIdInput = document.getElementById('user-id-input').value.trim();
    if (!userIdInput) return alert('Please enter a User ID');
    log('Auth', `Initiating login...`);

    try {
        const res = await fetch(`${API_BASE}/auth/linkedin/login?user_id=${encodeURIComponent(userIdInput)}`);
        const data = await res.json();
        if (data.auth_url) window.location.href = data.auth_url;
    } catch (e) {
        log('Auth', 'Login error: ' + e.message);
    }
}

function checkUrlForToken() {
    const params = new URLSearchParams(window.location.search);
    const token = params.get('access_token');
    const userId = params.get('user_id');

    if (token && userId) {
        saveSession(userId, token);
        window.history.replaceState({}, document.title, "/");
        log('Auth', 'Session active.');
    } else {
        const storedToken = localStorage.getItem('access_token');
        const storedUser = localStorage.getItem('user_id');
        if (storedToken && storedUser) {
            saveSession(storedUser, storedToken);
        } else {
            // No session, ensure overlay is visible
            const overlay = document.getElementById('login-overlay');
            if (overlay) overlay.classList.remove('hidden');
        }
    }
}

function saveSession(userId, token) {
    localStorage.setItem('access_token', token);
    localStorage.setItem('user_id', userId);
    window.currentToken = token;
    window.currentUserId = userId;

    // Auth UI Updates
    const authForm = document.getElementById('auth-form');
    const userInfo = document.getElementById('user-info');
    const displayUser = document.getElementById('display-user-id');
    const actionsPanel = document.getElementById('actions-panel');

    if (authForm) authForm.classList.add('hidden');
    if (userInfo) userInfo.classList.remove('hidden');
    if (displayUser) displayUser.textContent = userId;
    if (actionsPanel) actionsPanel.classList.remove('hidden');

    // Hide Login Overlay
    const overlay = document.getElementById('login-overlay');
    if (overlay) overlay.classList.add('hidden');

    // Dashboard View Updates
    // Initially show empty state until a trace is selected or started
    const viz = document.getElementById('viz-container');
    const grid = document.getElementById('grid-container');
    const empty = document.getElementById('empty-state');

    if (viz) viz.classList.add('hidden');
    // if (grid) grid.classList.add('hidden'); // Keep grid hidden or visible? 
    // Usually hide until trace loaded.
    if (grid) grid.classList.add('hidden');
    if (empty) empty.classList.remove('hidden');

    updateGlobal('auth', 'completed');
    fetchHistory();
}

async function startCollection() {
    if (!window.currentUserId) return showNotification('Please sign in first', 'error');
    log('Action', 'Triggering collection...');

    try {
        const res = await fetch(`${API_BASE}/data/collect?user_id=${window.currentUserId}&access_token=${window.currentToken}`, { method: 'POST' });
        if (res.ok) {
            log('Action', 'Collection request accepted.');
            setTimeout(fetchHistory, 1000); // Trigger refresh of history
        }
        else log('Action', 'Failed to start.');
    } catch (e) {
        log('Action', 'Error: ' + e.message);
    }
}

function updateGlobal(step, status) {
    globalSteps[step].status = status;
}

// Init
connect();
checkUrlForToken();
renderGrid();

window.handleMainLogin = function () {
    const mainInput = document.getElementById('login-uid-main');
    if (mainInput && mainInput.value) {
        document.getElementById('user-id-input').value = mainInput.value;
        window.handleLogin();
    } else {
        showNotification("Please enter a User ID", "error");
    }
}

window.handleLogin = async function () {
    const input = document.getElementById('user-id-input');
    // Also check main input if header is empty (fallback)
    const mainInput = document.getElementById('login-uid-main');

    let userId = input ? input.value : "";
    if (!userId && mainInput) userId = mainInput.value;

    if (!userId) {
        showNotification("Please enter a User ID to continue", "error");
        return;
    }

    try {
        showNotification("Redirecting to LinkedIn...", "success");
        const res = await fetch(`${API_BASE}/auth/linkedin/login?user_id=${userId}`);
        const data = await res.json();

        if (data.auth_url) {
            window.location.href = data.auth_url;
        } else {
            showNotification("Failed to get auth URL", "error");
        }
    } catch (e) {
        showNotification("Login Error: " + e.message, "error");
    }
};

window.logout = function () {
    localStorage.removeItem('access_token');
    localStorage.removeItem('user_id');
    window.location.reload();
};
