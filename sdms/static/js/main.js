function showToast(message, type = 'success') {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.textContent = message;
    container.appendChild(toast);
    
    setTimeout(() => {
        toast.style.opacity = '0';
        setTimeout(() => toast.remove(), 300);
    }, 3000);
}

document.getElementById('login-form')?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const btn = document.getElementById('login-btn');
    btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Authenticating...';
    
    const res = await fetch('/login', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({
            username: document.getElementById('username').value,
            password: document.getElementById('password').value
        })
    });
    
    const data = await res.json();
    if(data.success) {
        window.location.href = '/dashboard';
    } else {
        showToast(data.message || 'Login failed', 'error');
        btn.innerHTML = '<span>Login Securely</span> <i class="fas fa-lock"></i>';
    }
});

document.getElementById('register-form')?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const btn = document.getElementById('reg-btn');
    btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Generating RSA Keys...';
    
    const res = await fetch('/register', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({
            username: document.getElementById('reg-username').value,
            password: document.getElementById('reg-password').value
        })
    });
    
    const data = await res.json();
    if(data.success) {
        showToast('Keys generated! Registration successful.');
        setTimeout(() => window.location.href = '/', 1500);
    } else {
        showToast(data.message || 'Registration failed', 'error');
        btn.innerHTML = '<span>Generate Keys & Register</span> <i class="fas fa-key"></i>';
    }
});

if (window.location.pathname === '/dashboard') {
    loadFiles();
    
    document.querySelectorAll('.nav-menu a[data-tab]').forEach(tab => {
        tab.addEventListener('click', (e) => {
            e.preventDefault();
            document.querySelectorAll('.nav-menu a').forEach(t => t.classList.remove('active'));
            document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
            
            tab.classList.add('active');
            document.getElementById(tab.dataset.tab).classList.add('active');
        });
    });

    const dropZone = document.getElementById('drop-zone');
    const fileInput = document.getElementById('file-input');

    if (dropZone && fileInput) {
        dropZone.addEventListener('click', () => fileInput.click());
        
        dropZone.addEventListener('dragover', (e) => {
            e.preventDefault();
            dropZone.classList.add('dragover');
        });
        
        dropZone.addEventListener('dragleave', () => dropZone.classList.remove('dragover'));
        
        dropZone.addEventListener('drop', (e) => {
            e.preventDefault();
            dropZone.classList.remove('dragover');
            if(e.dataTransfer.files.length) {
                handleUpload(e.dataTransfer.files[0]);
            }
        });

        fileInput.addEventListener('change', () => {
            if(fileInput.files.length) handleUpload(fileInput.files[0]);
        });
    }
}

function openUploadModal() {
    document.getElementById('upload-modal').classList.add('show');
}

function closeModal(id) {
    document.getElementById(id).classList.remove('show');
}

async function handleUpload(file) {
    document.getElementById('drop-zone').classList.add('hidden');
    document.getElementById('upload-progress').classList.remove('hidden');
    
    const formData = new FormData();
    formData.append('file', file);
    
    try {
        const res = await fetch('/api/upload', {
            method: 'POST',
            body: formData
        });
        const data = await res.json();
        if(data.success) {
            showToast(data.message);
            closeModal('upload-modal');
            loadFiles();
        } else {
            showToast(data.error, 'error');
        }
    } catch (err) {
        showToast('Upload failed', 'error');
    }
    
    setTimeout(() => {
        document.getElementById('drop-zone').classList.remove('hidden');
        document.getElementById('upload-progress').classList.add('hidden');
        document.getElementById('file-input').value = '';
    }, 1000);
}

async function loadFiles() {
    const res = await fetch('/api/files');
    const data = await res.json();
    
    const myGrid = document.getElementById('my-files-grid');
    if (data.my_files.length === 0) {
        myGrid.innerHTML = '<p style="color:var(--text-muted);">No files uploaded yet.</p>';
    } else {
        myGrid.innerHTML = data.my_files.map(f => `
            <div class="file-card">
                <i class="fas fa-file-alt file-icon"></i>
                <div class="file-info">
                    <div class="fname" title="${f.filename}">${f.filename.length > 25 ? f.filename.substring(0,25)+'...' : f.filename}</div>
                    <div class="fmeta">Uploaded: ${f.date}</div>
                </div>
                <div class="file-actions">
                    <button class="btn btn-outline btn-small" onclick="downloadFile(${f.id}, '${f.filename}')">
                        <i class="fas fa-download"></i> Decrypt
                    </button>
                    <button class="btn btn-primary btn-small" onclick="openShareModal(${f.id})">
                        <i class="fas fa-share-alt"></i> Share
                    </button>
                </div>
            </div>
        `).join('');
    }

    const sharedGrid = document.getElementById('shared-files-grid');
    if (data.shared_files.length === 0) {
        sharedGrid.innerHTML = '<p style="color:var(--text-muted);">No files shared with you.</p>';
    } else {
        sharedGrid.innerHTML = data.shared_files.map(f => `
            <div class="file-card">
                <i class="fas fa-file-alt file-icon"></i>
                <div class="file-info">
                    <div class="fname" title="${f.filename}">${f.filename.length > 25 ? f.filename.substring(0,25)+'...' : f.filename}</div>
                    <div class="fmeta">Shared by: ${f.owner}</div>
                </div>
                <div class="file-actions">
                    <button class="btn btn-outline btn-small" onclick="downloadFile(${f.id}, '${f.filename}')">
                        <i class="fas fa-download"></i> Decrypt
                    </button>
                </div>
            </div>
        `).join('');
    }
}

function downloadFile(id, filename) {
    showToast('Decrypting and verifying integrity...', 'success');
    window.location.href = `/api/download/${id}`;
}

async function openShareModal(fileId) {
    document.getElementById('share-file-id').value = fileId;
    
    const res = await fetch('/api/users');
    const users = await res.json();
    
    const select = document.getElementById('share-user-select');
    select.innerHTML = '<option value="">Select a user...</option>' + 
        users.map(u => `<option value="${u.id}">${u.username}</option>`).join('');
        
    document.getElementById('share-modal').classList.add('show');
}

async function submitShare() {
    const fileId = document.getElementById('share-file-id').value;
    const userId = document.getElementById('share-user-select').value;
    
    if(!userId) return showToast('Select a user', 'error');
    
    const res = await fetch('/api/share', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ file_id: fileId, user_id: userId })
    });
    
    const data = await res.json();
    if(data.success) {
        showToast(data.message);
        closeModal('share-modal');
    } else {
        showToast(data.error, 'error');
    }
}
