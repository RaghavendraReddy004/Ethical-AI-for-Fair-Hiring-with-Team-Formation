document.addEventListener('DOMContentLoaded', () => {
    const form = document.getElementById('upload-form');
    const fileInput = document.getElementById('resumes');
    const fileNameDisplay = document.getElementById('file-name');
    const loadingUI = document.getElementById('loading');
    const submitBtn = document.getElementById('submit-btn');
    const errorBanner = document.getElementById('error-message');
    const resultsContainer = document.getElementById('results-container');
    const downloadCsvBtn = document.getElementById('download-csv');
    const fileUploadContainer = document.querySelector('.file-upload');
    
    let currentResults = [];

    // Drag and Drop styles
    ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
        fileUploadContainer.addEventListener(eventName, preventDefaults, false);
    });

    function preventDefaults (e) {
        e.preventDefault();
        e.stopPropagation();
    }

    ['dragenter', 'dragover'].forEach(eventName => {
        fileUploadContainer.addEventListener(eventName, () => {
            fileUploadContainer.classList.add('dragover');
        }, false);
    });

    ['dragleave', 'drop'].forEach(eventName => {
        fileUploadContainer.addEventListener(eventName, () => {
            fileUploadContainer.classList.remove('dragover');
        }, false);
    });
    
    // File input change handler
    fileInput.addEventListener('change', (e) => {
        handleFiles(e.target.files);
    });

    fileUploadContainer.addEventListener('drop', (e) => {
        const dt = e.dataTransfer;
        const files = dt.files;
        fileInput.files = files; // Assign to input
        handleFiles(files);
    });

    function handleFiles(files) {
        if(files.length > 0) {
            fileNameDisplay.textContent = files[0].name;
            fileNameDisplay.style.display = 'block';
        } else {
            fileNameDisplay.textContent = '';
            fileNameDisplay.style.display = 'none';
        }
    }

    // Form submit handler
    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        
        const formData = new FormData(form);
        
        // UI resetting
        errorBanner.classList.add('hidden');
        loadingUI.classList.remove('hidden');
        submitBtn.disabled = true;
        
        // Smooth transition out for old results
        resultsContainer.style.opacity = '0.5';

        try {
            const response = await fetch('/upload', {
                method: 'POST',
                body: formData
            });

            const data = await response.json();

            if(!response.ok) {
                throw new Error(data.error || 'Server error occurred');
            }

            currentResults = data;
            
            // Allow time for loading UI to show at least a bit
            setTimeout(() => {
                renderResults(data);
                if(data.length > 0) {
                    downloadCsvBtn.classList.remove('hidden');
                }
                loadingUI.classList.add('hidden');
                submitBtn.disabled = false;
            }, 500);

        } catch (error) {
            errorBanner.textContent = error.message;
            errorBanner.classList.remove('hidden');
            resultsContainer.innerHTML = `
                <div class="empty-state">
                    <i data-lucide="alert-triangle" style="color: var(--danger)"></i>
                    <p>Analysis failed. Please fix the config and try again.</p>
                </div>
            `;
            lucide.createIcons();
            loadingUI.classList.add('hidden');
            submitBtn.disabled = false;
        } finally {
            resultsContainer.style.opacity = '1';
        }
    });

    function renderResults(results) {
        resultsContainer.innerHTML = '';
        
        if (results.length === 0) {
            resultsContainer.innerHTML = `
                <div class="empty-state">
                    <i data-lucide="frown"></i>
                    <p>No valid resumes found to rank.</p>
                </div>
            `;
            lucide.createIcons();
            return;
        }

        results.forEach((res, idx) => {
            const delay = idx * 0.15; // Staggered animation
            
            // Generate tags HTML
            const matchedTagsHtml = (res.matched_skills && res.matched_skills.length > 0) 
                ? res.matched_skills.map(skill => `<span class="tag matched">${escapeHTML(skill)}</span>`).join('')
                : '<span class="tag missing" style="background:transparent;border:none">None matched</span>';
                
            const missingTagsHtml = (res.missing_skills && res.missing_skills.length > 0)
                ? res.missing_skills.map(skill => `<span class="tag missing">${escapeHTML(skill)}</span>`).join('')
                : '<span class="tag matched" style="background:transparent;border:none">Perfect match</span>';

            const card = document.createElement('div');
            card.className = `resume-card ${idx < 3 ? 'top-rank' : ''}`;
            card.style.animationDelay = `${delay}s`;
            
            card.innerHTML = `
                <div class="card-header">
                    <div class="candidate-name">
                        <div class="rank-badge">#${res.rank}</div>
                        <span>${escapeHTML(res.resume_name)}</span>
                        ${idx === 0 ? '<i data-lucide="award" style="color:var(--warning);width:20px;height:20px"></i>' : ''}
                    </div>
                    <div class="score-display">
                        <div class="score-value">${(res.score * 100).toFixed(1)}%</div>
                        <div class="score-label">Match Score</div>
                    </div>
                </div>
                <div class="card-body">
                    <div class="skills-section">
                        <h4>Matched Requirements</h4>
                        <div class="tags">
                            ${matchedTagsHtml}
                        </div>
                    </div>
                    <div class="skills-section">
                        <h4>Missing Requirements</h4>
                        <div class="tags">
                            ${missingTagsHtml}
                        </div>
                    </div>
                    <div class="explanation">
                        <strong>AI Analysis:</strong> ${escapeHTML(res.explanation)}
                    </div>
                </div>
            `;
            resultsContainer.appendChild(card);
        });
        
        lucide.createIcons();
    }

    // CSV Download
    downloadCsvBtn.addEventListener('click', () => {
        if(currentResults.length === 0) return;
        
        let csvContent = "data:text/csv;charset=utf-8,";
        // Header
        csvContent += "Rank,Resume Name,Score,Matched Skills,Missing Skills,Explanation\n";
        
        currentResults.forEach(res => {
            const row = [
                res.rank,
                `"${res.resume_name.replace(/"/g, '""')}"`,
                res.score,
                `"${(res.matched_skills || []).join(', ').replace(/"/g, '""')}"`,
                `"${(res.missing_skills || []).join(', ').replace(/"/g, '""')}"`,
                `"${res.explanation.replace(/"/g, '""')}"`
            ];
            csvContent += row.join(",") + "\n";
        });
        
        const encodedUri = encodeURI(csvContent);
        const link = document.createElement("a");
        link.setAttribute("href", encodedUri);
        link.setAttribute("download", "resume_rankings.csv");
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
    });

    // Helper for XSS prevention
    function escapeHTML(str) {
        if (!str) return '';
        return str.toString()
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }
});
