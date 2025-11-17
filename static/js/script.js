// Split PDF Tool - Frontend JavaScript

let currentFile = null;
let pdfPageCount = 0;
let selectedPages = new Set();

// File upload handling
document.getElementById('pdfInput').addEventListener('change', handleFileSelect);

// Drag and drop functionality
const uploadArea = document.getElementById('uploadArea');
uploadArea.addEventListener('dragover', handleDragOver);
uploadArea.addEventListener('drop', handleDrop);
uploadArea.addEventListener('dragleave', handleDragLeave);

// Split mode toggle
document.querySelectorAll('input[name="splitMode"]').forEach(radio => {
    radio.addEventListener('change', function() {
        if (this.value === 'pages') {
            document.getElementById('pagesMode').classList.remove('d-none');
            document.getElementById('everyNMode').classList.add('d-none');
        } else {
            document.getElementById('pagesMode').classList.add('d-none');
            document.getElementById('everyNMode').classList.remove('d-none');
        }
    });
});

// Select all pages button
document.getElementById('selectAllBtn').addEventListener('click', function() {
    if (selectedPages.size === pdfPageCount) {
        // Deselect all
        selectedPages.clear();
        updatePageSelector();
        updatePageRangesInput();
    } else {
        // Select all
        for (let i = 0; i < pdfPageCount; i++) {
            selectedPages.add(i);
        }
        updatePageSelector();
        updatePageRangesInput();
    }
});

// Page range input change
document.getElementById('pageRanges').addEventListener('input', function() {
    parsePageRanges(this.value);
    updatePageSelector();
});

function handleDragOver(e) {
    e.preventDefault();
    e.stopPropagation();
    uploadArea.style.borderColor = '#667eea';
    uploadArea.style.background = 'linear-gradient(135deg, #d4edda 0%, #c3e6cb 100%)';
}

function handleDragLeave(e) {
    e.preventDefault();
    e.stopPropagation();
    uploadArea.style.borderColor = '#dee2e6';
    uploadArea.style.background = 'linear-gradient(135deg, #f8f9fa 0%, #e9ecef 100%)';
}

function handleDrop(e) {
    e.preventDefault();
    e.stopPropagation();
    uploadArea.style.borderColor = '#dee2e6';
    uploadArea.style.background = 'linear-gradient(135deg, #f8f9fa 0%, #e9ecef 100%)';
    
    const files = e.dataTransfer.files;
    if (files.length > 0) {
        handleFile(files[0]);
    }
}

function handleFileSelect(e) {
    const file = e.target.files[0];
    if (file) {
        handleFile(file);
    }
}

function handleFile(file) {
    if (!file.type.includes('pdf') && !file.name.toLowerCase().endsWith('.pdf')) {
        showError('Please select a valid PDF file.');
        return;
    }

    if (file.size > 50 * 1024 * 1024) {
        showError('File size exceeds 50MB limit.');
        return;
    }

    currentFile = file;
    
    // Show loading
    document.getElementById('pdfInfo').classList.add('d-none');
    document.getElementById('splitOptions').classList.add('d-none');
    document.getElementById('resultSection').classList.add('d-none');
    document.getElementById('errorSection').classList.add('d-none');
    
    // Get page count
    getPageCount(file);
}

function getPageCount(file) {
    const formData = new FormData();
    formData.append('file', file);
    
    fetch('/get_pages', {
        method: 'POST',
        body: formData
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            pdfPageCount = data.page_count;
            displayPDFInfo(data);
            generatePageSelector();
            document.getElementById('pdfInfo').classList.remove('d-none');
            document.getElementById('splitOptions').classList.remove('d-none');
        } else {
            showError(data.error || 'Failed to read PDF file.');
        }
    })
    .catch(error => {
        console.error('Error:', error);
        showError('Failed to read PDF file. Please try again.');
    });
}

function displayPDFInfo(data) {
    const fileSizeKB = (currentFile.size / 1024).toFixed(2);
    document.getElementById('pdfInfoText').textContent = 
        `${data.filename} • ${data.page_count} pages • ${fileSizeKB} KB`;
}

function generatePageSelector() {
    const container = document.getElementById('pageSelector');
    container.innerHTML = '';
    
    // Create grid layout
    const rows = Math.ceil(pdfPageCount / 10);
    
    for (let i = 0; i < pdfPageCount; i++) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'btn btn-sm m-1 page-btn';
        btn.style.cssText = 'width: 40px; height: 40px; border-radius: 8px;';
        btn.textContent = i + 1;
        btn.dataset.page = i;
        
        if (selectedPages.has(i)) {
            btn.classList.add('btn-primary');
        } else {
            btn.classList.add('btn-outline-primary');
        }
        
        btn.addEventListener('click', function() {
            const pageNum = parseInt(this.dataset.page);
            if (selectedPages.has(pageNum)) {
                selectedPages.delete(pageNum);
                this.classList.remove('btn-primary');
                this.classList.add('btn-outline-primary');
            } else {
                selectedPages.add(pageNum);
                this.classList.remove('btn-outline-primary');
                this.classList.add('btn-primary');
            }
            updatePageRangesInput();
        });
        
        container.appendChild(btn);
    }
}

function updatePageSelector() {
    const buttons = document.querySelectorAll('.page-btn');
    buttons.forEach(btn => {
        const pageNum = parseInt(btn.dataset.page);
        if (selectedPages.has(pageNum)) {
            btn.classList.remove('btn-outline-primary');
            btn.classList.add('btn-primary');
        } else {
            btn.classList.remove('btn-primary');
            btn.classList.add('btn-outline-primary');
        }
    });
    
    // Update select all button text
    const selectAllBtn = document.getElementById('selectAllBtn');
    if (selectedPages.size === pdfPageCount) {
        selectAllBtn.innerHTML = '<i class="fas fa-square me-1"></i>Deselect All';
    } else {
        selectAllBtn.innerHTML = '<i class="fas fa-check-square me-1"></i>Select All';
    }
}

function updatePageRangesInput() {
    if (selectedPages.size === 0) {
        document.getElementById('pageRanges').value = '';
        return;
    }
    
    const sortedPages = Array.from(selectedPages).sort((a, b) => a - b);
    const ranges = [];
    let start = sortedPages[0];
    let end = sortedPages[0];
    
    for (let i = 1; i < sortedPages.length; i++) {
        if (sortedPages[i] === end + 1) {
            end = sortedPages[i];
        } else {
            if (start === end) {
                ranges.push(start + 1); // Convert to 1-based
            } else {
                ranges.push((start + 1) + '-' + (end + 1));
            }
            start = sortedPages[i];
            end = sortedPages[i];
        }
    }
    
    // Add last range
    if (start === end) {
        ranges.push(start + 1);
    } else {
        ranges.push((start + 1) + '-' + (end + 1));
    }
    
    document.getElementById('pageRanges').value = ranges.join(',');
}

function parsePageRanges(rangeStr) {
    selectedPages.clear();
    
    if (!rangeStr || !rangeStr.trim()) {
        return;
    }
    
    const parts = rangeStr.replace(/\s/g, '').split(',');
    
    parts.forEach(part => {
        if (part.includes('-')) {
            const [start, end] = part.split('-').map(x => parseInt(x) - 1); // Convert to 0-based
            if (!isNaN(start) && !isNaN(end) && start >= 0 && end < pdfPageCount && start <= end) {
                for (let i = start; i <= end; i++) {
                    selectedPages.add(i);
                }
            }
        } else {
            const page = parseInt(part) - 1; // Convert to 0-based
            if (!isNaN(page) && page >= 0 && page < pdfPageCount) {
                selectedPages.add(page);
            }
        }
    });
}

function splitPDF() {
    if (!currentFile) {
        showError('Please upload a PDF file first.');
        return;
    }
    
    const splitMode = document.querySelector('input[name="splitMode"]:checked').value;
    let pageRanges = '';
    let everyNPages = '';
    
    if (splitMode === 'pages') {
        pageRanges = document.getElementById('pageRanges').value;
        if (!pageRanges || !pageRanges.trim()) {
            showError('Please specify page ranges or select pages.');
            return;
        }
    } else {
        everyNPages = document.getElementById('everyNPages').value;
        if (!everyNPages || parseInt(everyNPages) < 1) {
            showError('Please enter a valid number of pages (at least 1).');
            return;
        }
    }
    
    // Show loading
    document.getElementById('loadingSection').classList.remove('d-none');
    document.getElementById('resultSection').classList.add('d-none');
    document.getElementById('errorSection').classList.add('d-none');
    document.getElementById('splitBtn').disabled = true;
    
    const formData = new FormData();
    formData.append('file', currentFile);
    formData.append('split_mode', splitMode);
    formData.append('page_ranges', pageRanges);
    formData.append('every_n_pages', everyNPages);
    
    fetch('/split', {
        method: 'POST',
        body: formData
    })
    .then(async response => {
        const contentType = response.headers.get('content-type') || '';
        
        // Check if it's JSON response (multiple files)
        if (contentType.includes('application/json')) {
            const data = await response.json();
            if (data.success) {
                return { type: 'multiple', data: data };
            } else {
                throw new Error(data.error || 'Split failed');
            }
        } else if (response.ok && contentType.includes('application/pdf')) {
            // Single file - PDF blob response
            const blob = await response.blob();
            // Verify blob is not empty
            if (blob.size === 0) {
                throw new Error('Downloaded file is empty');
            }
            return { type: 'single', blob: blob };
        } else if (response.ok) {
            // Try to handle as blob anyway (fallback)
            const blob = await response.blob();
            if (blob.size === 0) {
                throw new Error('Downloaded file is empty');
            }
            return { type: 'single', blob: blob };
        } else {
            const data = await response.json();
            throw new Error(data.error || 'Split failed');
        }
    })
    .then(result => {
        if (result.type === 'single') {
            // Verify blob is a PDF
            if (result.blob.type && !result.blob.type.includes('pdf')) {
                console.warn('Blob type is not PDF:', result.blob.type);
            }
            
            // Ensure blob has correct MIME type
            const pdfBlob = new Blob([result.blob], { type: 'application/pdf' });
            
            // Download single PDF file directly
            const url = window.URL.createObjectURL(pdfBlob);
            const a = document.createElement('a');
            a.href = url;
            a.download = currentFile.name.replace('.pdf', '') + '_split.pdf';
            a.style.display = 'none';
            document.body.appendChild(a);
            a.click();
            
            // Clean up after a short delay
            setTimeout(() => {
                window.URL.revokeObjectURL(url);
                document.body.removeChild(a);
            }, 100);
            
            // Show success
            document.getElementById('loadingSection').classList.add('d-none');
            document.getElementById('resultSection').classList.remove('d-none');
            document.getElementById('resultInfo').textContent = 
                `PDF split successfully! File downloaded.`;
            document.getElementById('downloadBtn').classList.add('d-none');
            document.getElementById('splitBtn').disabled = false;
        } else {
            // Multiple files - download them sequentially
            const files = result.data.files;
            document.getElementById('loadingSection').classList.add('d-none');
            document.getElementById('resultSection').classList.remove('d-none');
            document.getElementById('resultInfo').textContent = 
                `PDF split successfully! ${files.length} file(s) created. Downloading...`;
            document.getElementById('downloadBtn').classList.add('d-none');
            
            // Download files sequentially with a small delay between each
            downloadFilesSequentially(files, 0);
        }
    })
    .catch(error => {
        console.error('Error:', error);
        showError(error.message || 'Failed to split PDF. Please try again.');
        document.getElementById('loadingSection').classList.add('d-none');
        document.getElementById('splitBtn').disabled = false;
    });
}

function downloadFilesSequentially(files, index) {
    if (index >= files.length) {
        // All files downloaded
        document.getElementById('resultInfo').textContent = 
            `PDF split successfully! ${files.length} file(s) downloaded.`;
        document.getElementById('splitBtn').disabled = false;
        return;
    }
    
    const file = files[index];
    const a = document.createElement('a');
    a.href = file.download_url;
    a.download = file.filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    
    // Update progress
    document.getElementById('resultInfo').textContent = 
        `Downloading file ${index + 1} of ${files.length}...`;
    
    // Download next file after a short delay (to avoid browser blocking)
    setTimeout(() => {
        downloadFilesSequentially(files, index + 1);
    }, 500);
}

function resetSplitter() {
    currentFile = null;
    pdfPageCount = 0;
    selectedPages.clear();
    
    // Hide sections
    document.getElementById('pdfInfo').classList.add('d-none');
    document.getElementById('splitOptions').classList.add('d-none');
    document.getElementById('resultSection').classList.add('d-none');
    document.getElementById('errorSection').classList.add('d-none');
    document.getElementById('loadingSection').classList.add('d-none');
    
    // Reset form
    document.getElementById('pdfInput').value = '';
    document.getElementById('pageRanges').value = '';
    document.getElementById('everyNPages').value = '';
    document.getElementById('pageSelector').innerHTML = '';
    document.getElementById('selectAllBtn').innerHTML = '<i class="fas fa-check-square me-1"></i>Select All';
    
    // Reset split mode
    document.getElementById('modePages').checked = true;
    document.getElementById('pagesMode').classList.remove('d-none');
    document.getElementById('everyNMode').classList.add('d-none');
    
    document.getElementById('splitBtn').disabled = false;
}

function showError(message) {
    document.getElementById('errorText').textContent = message;
    document.getElementById('errorSection').classList.remove('d-none');
    document.getElementById('resultSection').classList.add('d-none');
    document.getElementById('loadingSection').classList.add('d-none');
}

