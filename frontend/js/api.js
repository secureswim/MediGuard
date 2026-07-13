/**
 * API module for Medicine Interaction Checker
 */

const API_BASE = '/api';

// Token management
function getToken() {
    return localStorage.getItem('token');
}

function setToken(token) {
    localStorage.setItem('token', token);
}

function clearToken() {
    localStorage.removeItem('token');
}

function isAuthenticated() {
    return !!getToken();
}

// API request helper
async function apiRequest(endpoint, options = {}) {
    const url = `${API_BASE}${endpoint}`;

    const headers = {
        ...options.headers,
    };

    // Add auth token if available
    const token = getToken();
    if (token) {
        headers['Authorization'] = `Bearer ${token}`;
    }

    // Add content-type for JSON if not already set and not form data
    if (options.body && !(options.body instanceof FormData) && !headers['Content-Type']) {
        headers['Content-Type'] = 'application/json';
    }



    const response = await fetch(url, {
        ...options,
        headers,
    });

    // Handle 401 - redirect to login
    if (response.status === 401) {
        clearToken();
        if (!window.location.pathname.includes('index.html') && window.location.pathname !== '/') {
            window.location.href = '/';
        }
        throw new Error('Session expired. Please login again.');
    }

    if (!response.ok) {
        let errorMessage = 'An error occurred';
        try {
            const errorData = await response.json();
            if (typeof errorData.detail === 'string') {
                errorMessage = errorData.detail;
            } else if (typeof errorData.detail === 'object') {
                errorMessage = JSON.stringify(errorData.detail);
            } else if (errorData.message) {
                errorMessage = errorData.message;
            }
        } catch (e) {
            errorMessage = response.statusText || errorMessage;
        }
        throw new Error(errorMessage);
    }

    const data = await response.json();
    console.log('Response status:', response.status);
    console.log('Response data:', data);

    return data;
}

// Auth API
const authAPI = {
    async register(username, email, password) {
        return apiRequest('/auth/register', {
            method: 'POST',
            body: JSON.stringify({ username, email, password }),
        });
    },

    async login(email, password) {
        const response = await apiRequest('/auth/login', {
            method: 'POST',
            body: JSON.stringify({ email, password }),
        });

        if (response.access_token) {
            setToken(response.access_token);
        }

        return response;
    },

    async getMe() {
        return apiRequest('/auth/me');
    },

    logout() {
        clearToken();
        window.location.href = '/';
    },
};

// Medications API
const medicationsAPI = {
    async getAll() {
        return apiRequest('/medications');
    },

    async add(medication) {
        return apiRequest('/medications', {
            method: 'POST',
            body: JSON.stringify(medication),
        });
    },

    async remove(id) {
        return apiRequest(`/medications/${id}`, {
            method: 'DELETE',
        });
    },
};

// OCR API
const ocrAPI = {
    async extractFromImage(file) {
        const formData = new FormData();
        formData.append('file', file);

        return apiRequest('/ocr/extract', {
            method: 'POST',
            body: formData,
        });
    },
};

// Interactions API
const interactionsAPI = {
    async check(medicineName, drugbankIds = []) {
        return apiRequest('/interactions/check', {
            method: 'POST',
            body: JSON.stringify({
                medicine_name: medicineName,
                drugbank_ids: drugbankIds,
            }),
        });
    },
};

// Toast notification
function showToast(message, type = 'success') {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;

    const icon = type === 'success'
        ? '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 11.08V12a10 10 0 11-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>'
        : '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/></svg>';

    toast.innerHTML = `${icon}<span>${message}</span>`;
    container.appendChild(toast);

    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateX(100%)';
        setTimeout(() => toast.remove(), 300);
    }, 3000);
}

// Export for use in other scripts
window.API = {
    auth: authAPI,
    medications: medicationsAPI,
    ocr: ocrAPI,
    interactions: interactionsAPI,
    isAuthenticated,
    showToast,
};
