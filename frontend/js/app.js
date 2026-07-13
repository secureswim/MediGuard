/**
 * Dashboard application logic
 */

// State
let currentMedicine = null;
let currentResult = null;
let medications = [];

document.addEventListener('DOMContentLoaded', async () => {
    // Check authentication
    if (!API.isAuthenticated()) {
        window.location.href = '/';
        return;
    }

    // Initialize app
    await initializeApp();

    // Setup event listeners
    setupInputTabs();
    setupFileUpload();
    setupManualInput();
    setupLogout();
    setupResultActions();
});

async function initializeApp() {
    try {
        // Load user info
        const user = await API.auth.getMe();
        document.getElementById('user-name').textContent = user.username;

        // Load medications
        await loadMedications();
    } catch (error) {
        console.error('Init error:', error);
        API.showToast(error.message, 'error');
    }
}

async function loadMedications() {
    try {
        medications = await API.medications.getAll();
        renderMedications();
    } catch (error) {
        console.error('Load medications error:', error);
    }
}

function renderMedications() {
    const list = document.getElementById('medications-list');
    const emptyState = document.getElementById('empty-meds');

    if (medications.length === 0) {
        emptyState.style.display = 'block';
        return;
    }

    emptyState.style.display = 'none';

    // Clear existing items (except empty state)
    const items = list.querySelectorAll('.medication-item');
    items.forEach(item => item.remove());

    medications.forEach(med => {
        const item = document.createElement('div');
        item.className = 'medication-item';
        item.innerHTML = `
      <div class="medication-info">
        <div class="medication-icon">
          <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M19.428 15.428a2 2 0 00-1.022-.547l-2.387-.477a6 6 0 00-3.86.517l-.318.158a6 6 0 01-3.86.517L6.05 15.21a2 2 0 00-1.806.547M8 4h8l-1 1v5.172a2 2 0 00.586 1.414l5 5c1.26 1.26.367 3.414-1.415 3.414H4.828c-1.782 0-2.674-2.154-1.414-3.414l5-5A2 2 0 009 10.172V5L8 4z"/>
          </svg>
        </div>
        <div>
          <div class="medication-name">${med.name}</div>
          ${med.ingredients.length > 0 ? `<div class="medication-ingredients">${med.ingredients.join(', ')}</div>` : ''}
        </div>
      </div>
      <button class="btn-remove" data-id="${med.id}" title="Remove medication">
        <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M3 6h18M19 6v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6m3 0V4a2 2 0 012-2h4a2 2 0 012 2v2"/>
        </svg>
      </button>
    `;

        // Add remove handler
        item.querySelector('.btn-remove').addEventListener('click', async (e) => {
            const id = e.currentTarget.dataset.id;
            await removeMedication(id);
        });

        list.appendChild(item);
    });
}

async function removeMedication(id) {
    try {
        await API.medications.remove(id);
        medications = medications.filter(m => m.id !== id);
        renderMedications();
        API.showToast('Medication removed');
    } catch (error) {
        API.showToast(error.message, 'error');
    }
}

function setupInputTabs() {
    const tabs = document.querySelectorAll('.input-tab');
    const uploadContainer = document.getElementById('upload-container');
    const manualContainer = document.getElementById('manual-container');

    tabs.forEach(tab => {
        tab.addEventListener('click', () => {
            const method = tab.dataset.method;

            tabs.forEach(t => t.classList.remove('active'));
            tab.classList.add('active');

            if (method === 'photo') {
                uploadContainer.style.display = 'block';
                manualContainer.classList.remove('active');
            } else {
                uploadContainer.style.display = 'none';
                manualContainer.classList.add('active');
            }

            // Clear errors
            document.getElementById('check-error').classList.remove('active');
        });
    });
}

function setupFileUpload() {
    const zone = document.getElementById('upload-zone');
    const input = document.getElementById('file-input');
    const previewContainer = document.getElementById('preview-container');
    const previewImage = document.getElementById('preview-image');

    // Click to upload
    zone.addEventListener('click', () => input.click());

    // Drag and drop
    zone.addEventListener('dragover', (e) => {
        e.preventDefault();
        zone.classList.add('dragover');
    });

    zone.addEventListener('dragleave', () => {
        zone.classList.remove('dragover');
    });

    zone.addEventListener('drop', (e) => {
        e.preventDefault();
        zone.classList.remove('dragover');

        const files = e.dataTransfer.files;
        if (files.length > 0) {
            handleFile(files[0]);
        }
    });

    // File input change
    input.addEventListener('change', () => {
        if (input.files.length > 0) {
            handleFile(input.files[0]);
        }
    });

    function handleFile(file) {
        if (!file.type.startsWith('image/')) {
            API.showToast('Please upload an image file', 'error');
            return;
        }

        // Show preview
        const reader = new FileReader();
        reader.onload = (e) => {
            previewImage.src = e.target.result;
            previewContainer.classList.add('active');
        };
        reader.readAsDataURL(file);

        // Process with OCR
        processImage(file);
    }
}

async function processImage(file) {
    const loading = document.getElementById('loading');
    const errorEl = document.getElementById('check-error');

    try {
        loading.classList.add('active');
        errorEl.classList.remove('active');

        // Extract medicine name from image
        const ocrResult = await API.ocr.extractFromImage(file);

        if (!ocrResult.medicine_name) {
            throw new Error('Could not extract medicine name from image');
        }

        currentMedicine = ocrResult.medicine_name;

        // Check interactions
        await checkInteractions(currentMedicine);

    } catch (error) {
        errorEl.textContent = error.message;
        errorEl.classList.add('active');
        API.showToast(error.message, 'error');
    } finally {
        loading.classList.remove('active');
    }
}

function setupManualInput() {
    const input = document.getElementById('medicine-input');
    const checkBtn = document.getElementById('check-btn');

    checkBtn.addEventListener('click', async () => {
        const name = input.value.trim();
        if (!name) {
            API.showToast('Please enter a medicine name', 'error');
            return;
        }

        currentMedicine = name;
        await checkInteractions(name);
    });

    // Enter key
    input.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') {
            checkBtn.click();
        }
    });
}

async function checkInteractions(medicineName) {
    const loading = document.getElementById('loading');
    const errorEl = document.getElementById('check-error');
    const resultsSection = document.getElementById('results-section');

    try {
        loading.classList.add('active');
        errorEl.classList.remove('active');

        const result = await API.interactions.check(medicineName);
        currentResult = result;

        displayResults(result);
        resultsSection.classList.add('active');

        // Scroll to results
        resultsSection.scrollIntoView({ behavior: 'smooth' });

    } catch (error) {
        errorEl.textContent = error.message;
        errorEl.classList.add('active');
        API.showToast(error.message, 'error');
    } finally {
        loading.classList.remove('active');
    }
}

function displayResults(result) {
    const medicineName = document.getElementById('result-medicine-name');
    const ingredients = document.getElementById('result-ingredients');
    const grid = document.getElementById('interactions-grid');
    const addBtn = document.getElementById('add-medicine-btn');

    medicineName.textContent = result.medicine_name;

    if (result.ingredients.length > 0) {
        ingredients.textContent = `Active ingredients: ${result.ingredients.join(', ')}`;
    } else {
        ingredients.textContent = '';
    }

    // Clear grid
    grid.innerHTML = '';

    if (result.interactions.length === 0) {
        // No interactions found
        grid.innerHTML = `
      <div class="no-interactions">
        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M22 11.08V12a10 10 0 11-5.93-9.14"/>
          <polyline points="22 4 12 14.01 9 11.01"/>
        </svg>
        <h3>No Interactions Found</h3>
        <p>This medicine appears safe to use with your current medications.</p>
      </div>
    `;
    } else {
        // Show interactions
        result.interactions.forEach(interaction => {
            const card = document.createElement('div');
            card.className = `interaction-card ${interaction.confidence_level}`;

            card.innerHTML = `
        <div class="interaction-header">
          <div class="interaction-drugs">
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M10.29 3.86L1.82 18a2 2 0 001.71 3h16.94a2 2 0 001.71-3L13.71 3.86a2 2 0 00-3.42 0z"/>
              <line x1="12" y1="9" x2="12" y2="13"/>
              <line x1="12" y1="17" x2="12.01" y2="17"/>
            </svg>
            <span>${interaction.drug_a_name} ↔ ${interaction.drug_b_name}</span>
          </div>
          <span class="confidence-badge ${interaction.confidence_level}">${interaction.confidence_level}</span>
        </div>
        ${interaction.description ? `<p class="interaction-description">${interaction.description}</p>` : ''}
        <p class="interaction-probability">Interaction probability: ${(interaction.probability * 100).toFixed(1)}%</p>
      `;

            grid.appendChild(card);
        });
    }

    // Update add button state
    if (result.can_add) {
        addBtn.disabled = false;
        addBtn.className = 'btn btn-primary';
    } else {
        addBtn.disabled = true;
        addBtn.className = 'btn btn-danger';
        addBtn.innerHTML = `
      <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <circle cx="12" cy="12" r="10"/>
        <line x1="15" y1="9" x2="9" y2="15"/>
        <line x1="9" y1="9" x2="15" y2="15"/>
      </svg>
      Serious Interaction - Cannot Add
    `;
    }
}

function setupResultActions() {
    const cancelBtn = document.getElementById('cancel-btn');
    const addBtn = document.getElementById('add-medicine-btn');
    const resultsSection = document.getElementById('results-section');

    cancelBtn.addEventListener('click', () => {
        resultsSection.classList.remove('active');
        currentMedicine = null;
        currentResult = null;

        // Clear inputs
        document.getElementById('medicine-input').value = '';
        document.getElementById('preview-container').classList.remove('active');
        document.getElementById('file-input').value = '';
    });

    addBtn.addEventListener('click', async () => {
        if (!currentResult || !currentResult.can_add) return;

        try {
            addBtn.disabled = true;
            addBtn.innerHTML = '<div class="spinner" style="width:20px;height:20px;border-width:2px;"></div> Adding...';

            await API.medications.add({
                name: currentResult.medicine_name,
                ingredients: currentResult.ingredients,
                drugbank_ids: currentResult.drugbank_ids,
            });

            API.showToast(`${currentResult.medicine_name} added to your medications`);

            // Reload medications
            await loadMedications();

            // Clear results
            resultsSection.classList.remove('active');
            currentMedicine = null;
            currentResult = null;
            document.getElementById('medicine-input').value = '';
            document.getElementById('preview-container').classList.remove('active');

        } catch (error) {
            API.showToast(error.message, 'error');
        } finally {
            addBtn.disabled = false;
            addBtn.innerHTML = `
        <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <line x1="12" y1="5" x2="12" y2="19"/>
          <line x1="5" y1="12" x2="19" y2="12"/>
        </svg>
        Add to My Medications
      `;
        }
    });
}

function setupLogout() {
    document.getElementById('logout-btn').addEventListener('click', () => {
        API.auth.logout();
    });
}
