const API_BASE = "/api";
const WS_URL = `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}/ws/dashboard`;

// State
let socket = null;
let currentUserId = null;
let currentToken = null;
let domainsFetched = 0;

// DOM Elements
const els = {
    wsStatus: document.getElementById('ws-status'),
    authSection: document.getElementById('auth-section'),
    dashboardSection: document.getElementById('dashboard-section'),
    accessToken: document.getElementById('access-token'),
    tokenDisplay: document.getElementById('token-display'),
    console: document.getElementById('console-logs'),
    steps: {
        auth: document.getElementById('step-auth'),
        request: document.getElementById('step-request'),
        fetching: document.getElementById('step-fetching'),
        transform: document.getElementById('step-transform'),
        complete: document.getElementById('step-complete'),
    },
    fetchingCount: document.getElementById('fetching-count')
};

// --- WebSocket Logic ---
function connectWebSocket() {
    socket = new WebSocket(WS_URL);

    socket.onopen = () => {
        log('System', 'WebSocket connected.', 'success');
        els.wsStatus.innerHTML = '<i class="fa-solid fa-circle-check"></i> Connected';
        els.wsStatus.classList.add('connected');
    };

    socket.onmessage = (event) => {
        try {
            const msg = JSON.parse(event.data);
            handleServerMessage(msg);
        } catch (e) {
            log('Error', 'Failed to parse WS message: ' + event.data, 'error');
        }
    };

    socket.onclose = () => {
        log('System', 'WebSocket disconnected. Reconnecting in 3s...', 'warning');
        els.wsStatus.innerHTML = '<i class="fa-solid fa-circle-xmark"></i> Disconnected';
        els.wsStatus.classList.remove('connected');
        setTimeout(connectWebSocket, 3000);
    };

    socket.onerror = (error) => {
        console.error('WS Error:', error);
    };
}

function handleServerMessage(msg) {
    // Log everything for debugging
    // log('Event', JSON.stringify(msg, null, 2));

    const { type, payload, trace_id } = msg;
    const shortTrace = trace_id ? trace_id.substring(0, 8) : 'sys';

    // Update UI based on event type
    switch (type) {
        case 'user.authenticated':
            log(shortTrace, `User ${payload.user_id} authenticated`, 'info');
            break;
        
        case 'collection.requested':
            log(shortTrace, 'Collection started.', 'info');
            activateStep('request');
            resetSteps();
            activateStep('request');
            break;

        case 'domain.fetch.started':
             log(shortTrace, `Fetching domain: ${payload.domain}`, 'info');
             activateStep('fetching');
             break;
             
        case 'domain.fetched':
            log(shortTrace, `Fetched ${payload.domain} successfully.`, 'success');
            domainsFetched++;
            els.fetchingCount.textContent = `${domainsFetched}/6 Domains`;
            break;

        case 'domain.fetch.failed':
            log(shortTrace, `Failed to fetch ${payload.domain}: ${payload.error}`, 'error');
            break;

        case 'transformation.complete':
            log(shortTrace, 'Data transformation complete.', 'success');
            activateStep('transform');
            break;

        case 'collection.completed':
            log(shortTrace, 'Full collection workflow finished!', 'success');
            activateStep('complete');
            break;
            
        default:
            log(shortTrace, `${type}: ${JSON.stringify(payload)}`, 'info');
    }
}

// --- UI Helpers ---
function log(source, message, type = 'info') {
    const entry = document.createElement('div');
    entry.className = 'log-entry';
    entry.innerHTML = `
        <span class="log-time">[${new Date().toLocaleTimeString()}] ${source}</span>
        <span class="log-msg ${type}">${message}</span>
    `;
    els.console.appendChild(entry);
    els.console.scrollTop = els.console.scrollHeight; // Auto-scroll
}

function clearLogs() {
    els.console.innerHTML = '';
}

function activateStep(stepName) {
    // Reset or advance logic could be more complex, but simple "active" for now
    if (els.steps[stepName]) {
        els.steps[stepName].classList.add('active');
        if (stepName === 'complete') {
            els.steps[stepName].classList.add('completed');
        }
    }
}

function resetSteps() {
    domainsFetched = 0;
    els.fetchingCount.textContent = '0/6 Domains';
    Object.values(els.steps).forEach(el => {
        el.className = 'step-card'; // Reset classes
        if (el.id === 'step-auth') el.classList.add('completed'); // Auth is always done if we see dashboard
    });
}

// --- Actions ---

async function handleLogin() {
    const userIdInput = document.getElementById('user-id-input').value.trim();
    if (!userIdInput) return alert('Please enter a User ID');

    // Simulate Login (in real app, this would redirect or call auth EP)
    // For this demo, we'll hit the /login endpoint if available or just mock it to get a token
    // The previous frontend used /api/auth/linkedin/login which returned a URL.
    // Here we might just want to use a "dev" token or similar if we are testing locally without real LinkedIn OAuth??
    // The user said "simulating interaction...".
    
    // Check if we can just "Login" with a known credential or user ID.
    // The previous code had `performLogin` which did a fetch to `/api/auth/linkedin/login`.
    // Let's assume we want that flow.
    
    log('Auth', `Initiating login for ${userIdInput}...`, 'info');
    
    try {
        const res = await fetch(`${API_BASE}/auth/linkedin/login?user_id=${encodeURIComponent(userIdInput)}`);
        const data = await res.json();
        
        if (data.auth_url) {
            // In a real scenario, we'd redirect. But maybe for this "Refine" we want to see the dashboard without redirecting?
            // If the user wants to test FULL flow, they need redirect.
            // But if they want to test dashboard, maybe we can mock?
            // Let's assume standard behavior: Redirect.
            window.location.href = data.auth_url; 
        } else {
            // Fallback: Maybe we already have a token or it's a mock mode?
            log('Auth', 'No auth_url returned. ' + JSON.stringify(data), 'warning');
        }
    } catch (e) {
        log('Auth', 'Login error: ' + e.message, 'error');
    }
}

function checkUrlForToken() {
    const params = new URLSearchParams(window.location.search);
    const token = params.get('access_token');
    const userId = params.get('user_id');

    if (token && userId) {
        currentUserId = userId;
        currentToken = token;
        
        // Update UI
        els.accessToken.textContent = token;
        els.tokenDisplay.classList.remove('hidden');
        els.dashboardSection.classList.remove('hidden'); // Show dashboard
        
        // Clean URL
        window.history.replaceState({}, document.title, "/");
        
        log('Auth', 'Token received. Session active.', 'success');
        
        // Auto-connect WS if not connected
        if (!socket || socket.readyState !== WebSocket.OPEN) {
             connectWebSocket();
        }
    }
}

async function startCollection() {
    if (!currentUserId || !currentToken) return alert('Not authenticated');
    
    log('Action', 'Triggering data collection...', 'info');
    
    try {
        const res = await fetch(`${API_BASE}/data/collect?user_id=${currentUserId}&access_token=${currentToken}`, {
            method: 'POST'
        });
        
        if (res.ok) {
            log('Action', 'Collection request accepted.', 'success');
        } else {
            const err = await res.json();
            log('Action', 'Failed to start collection: ' + JSON.stringify(err), 'error');
        }
    } catch (e) {
        log('Action', 'Error: ' + e.message, 'error');
    }
}

// Init
window.addEventListener('load', () => {
    connectWebSocket();
    checkUrlForToken();
});
