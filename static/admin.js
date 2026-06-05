// static/admin.js

document.addEventListener('DOMContentLoaded', () => {

    // ========== Custom Confirm Modal ==========
    const modalOverlay = document.getElementById('confirm-modal');
    const confirmMessage = document.getElementById('confirm-message');
    const confirmOk = document.getElementById('confirm-ok');
    const confirmCancel = document.getElementById('confirm-cancel');
    const sourceContainer = document.getElementById('source-select-container');
    const sourceSelect = document.getElementById('move-source');

    let modalCallback = null;

    function showConfirm(message, onConfirm, type = 'delete') {
        confirmMessage.textContent = message;
        if (type === 'move') {
            sourceContainer.style.display = 'block';
            confirmOk.textContent = 'Move';
        } else {
            sourceContainer.style.display = 'none';
            confirmOk.textContent = 'Delete';
        }
        modalCallback = onConfirm;
        modalOverlay.style.display = 'flex';
    }

    function hideModal() {
        modalOverlay.style.display = 'none';
        modalCallback = null;
    }

    confirmOk.addEventListener('click', () => {
        if (modalCallback) {
            if (sourceContainer.style.display === 'block') {
                const selectedSource = sourceSelect.value;
                modalCallback(selectedSource);
            } else {
                modalCallback();
            }
        }
        hideModal();
    });

    confirmCancel.addEventListener('click', hideModal);
    modalOverlay.addEventListener('click', (e) => {
        if (e.target === modalOverlay) hideModal();
    });

    // ========== Multi‑column filtering ==========
    function activateTableFiltering(tableId, countSpanId) {
        const table = document.getElementById(tableId);
        if (!table) return;
        table.dataset.countId = countSpanId;

        const activeFilters = new Map();

        function restoreHeader(header, input) {
            if (input && input.parentNode === header) {
                input.remove();
            }
            if (header.dataset.originalText) {
                header.childNodes.forEach(node => {
                    if (node.nodeType === Node.TEXT_NODE) {
                        node.textContent = header.dataset.originalText;
                    }
                });
                delete header.dataset.originalText;
            }
        }

        function updateCount() {
            const countSpan = document.getElementById(countSpanId);
            if (!countSpan) return;
            const visibleRows = table.querySelectorAll('tbody tr:not([style*="display: none"])').length;
            countSpan.textContent = visibleRows;
        }

        function applyFilters() {
            const rows = table.querySelectorAll('tbody tr');
            rows.forEach(row => {
                let show = true;
                for (const [header, input] of activeFilters) {
                    const colIndex = header.cellIndex;
                    const filterVal = input.value.trim().toLowerCase();
                    if (!filterVal) continue;
                    const cell = row.cells[colIndex];
                    if (!cell) continue;
                    if (cell.classList.contains('delete-cell') || cell.querySelector('input[type="checkbox"]') || cell.classList.contains('move-cell')) continue;
                    const cellText = cell.textContent.trim().toLowerCase();
                    if (!cellText.includes(filterVal)) {
                        show = false;
                        break;
                    }
                }
                row.style.display = show ? '' : 'none';
            });
            updateCount();
            updateSelectAllState(table);
        }

        function activateFilter(header) {
            if (activeFilters.has(header)) {
                activeFilters.get(header).focus();
                return;
            }

            const originalText = header.textContent.trim();
            header.dataset.originalText = originalText;
            header.childNodes.forEach(node => {
                if (node.nodeType === Node.TEXT_NODE) {
                    node.textContent = '';
                }
            });

            const input = document.createElement('input');
            input.type = 'text';
            input.className = 'header-filter-input';
            input.placeholder = 'Filter…';

            input.addEventListener('click', (e) => e.stopPropagation());
            input.addEventListener('input', () => applyFilters());
            input.addEventListener('blur', () => {
                setTimeout(() => {
                    if (input.value.trim() === '') {
                        activeFilters.delete(header);
                        restoreHeader(header, input);
                        applyFilters();
                    }
                }, 150);
            });

            header.appendChild(input);
            input.focus();
            activeFilters.set(header, input);
        }

        const headers = table.querySelectorAll('th[data-column]');
        headers.forEach(th => {
            th.classList.add('filterable');
            th.addEventListener('click', function(e) {
                activateFilter(this);
            });
        });
    }

    activateTableFiltering('catalog-table', 'catalog-count');
    activateTableFiltering('cache-table', 'cache-count');

    // ========== Select‑all & bulk actions ==========
    function updateSelectAllState(table) {
        const selectAll = table.querySelector('thead input[type="checkbox"]');
        if (!selectAll) return;
        const visibleCheckboxes = Array.from(table.querySelectorAll('.row-checkbox'))
            .filter(cb => cb.closest('tr')?.style.display !== 'none');
        if (visibleCheckboxes.length === 0) {
            selectAll.checked = false;
            selectAll.indeterminate = false;
        } else {
            const allChecked = visibleCheckboxes.every(cb => cb.checked);
            const someChecked = visibleCheckboxes.some(cb => cb.checked);
            selectAll.checked = allChecked;
            selectAll.indeterminate = !allChecked && someChecked;
        }
        // update bulk buttons
        const bulkDeleteBtn = document.getElementById(table.dataset.bulkDeleteId);
        const bulkMoveBtn = document.getElementById(table.dataset.bulkMoveId || '');
        const anyChecked = visibleCheckboxes.some(cb => cb.checked);
        if (bulkDeleteBtn) bulkDeleteBtn.style.display = anyChecked ? '' : 'none';
        if (bulkMoveBtn) bulkMoveBtn.style.display = anyChecked ? '' : 'none';
    }

    function setupBulkActions(tableId, selectAllId, bulkDeleteBtnId, bulkMoveBtnId = null) {
        const table = document.getElementById(tableId);
        if (!table) return;
        const selectAll = document.getElementById(selectAllId);
        const bulkDeleteBtn = document.getElementById(bulkDeleteBtnId);
        const bulkMoveBtn = bulkMoveBtnId ? document.getElementById(bulkMoveBtnId) : null;

        if (!selectAll || !bulkDeleteBtn) return;

        table.dataset.bulkDeleteId = bulkDeleteBtnId;
        if (bulkMoveBtn) table.dataset.bulkMoveId = bulkMoveBtnId;

        const getVisibleCheckboxes = () => {
            return Array.from(table.querySelectorAll('.row-checkbox'))
                .filter(cb => cb.closest('tr')?.style.display !== 'none');
        };

        selectAll.addEventListener('change', () => {
            const visibleCheckboxes = getVisibleCheckboxes();
            visibleCheckboxes.forEach(cb => cb.checked = selectAll.checked);
            updateSelectAllState(table);
        });

        table.querySelectorAll('.row-checkbox').forEach(cb => {
            cb.addEventListener('change', () => {
                updateSelectAllState(table);
            });
        });

        // Bulk delete
        bulkDeleteBtn.addEventListener('click', (e) => {
            e.preventDefault();
            const form = bulkDeleteBtn.closest('form');
            showConfirm('Delete all selected movies?', () => {
                form.submit();
            }, 'delete');
        });

        // Bulk move (only for cache table)
        if (bulkMoveBtn) {
            bulkMoveBtn.addEventListener('click', (e) => {
                e.preventDefault();
                const checkedBoxes = getVisibleCheckboxes().filter(cb => cb.checked);
                if (checkedBoxes.length === 0) return;
                const titles = checkedBoxes.map(cb => cb.value);
                showConfirm(`Move ${titles.length} selected movie(s) to catalog?`, (source) => {
                    const form = document.createElement('form');
                    form.method = 'POST';
                    form.action = '/admin/cache/bulk-move';
                    form.style.display = 'none';
                    const redirectInput = document.createElement('input');
                    redirectInput.type = 'hidden';
                    redirectInput.name = 'redirect';
                    redirectInput.value = window.location.href;
                    form.appendChild(redirectInput);
                    const sourceInput = document.createElement('input');
                    sourceInput.type = 'hidden';
                    sourceInput.name = 'source';
                    sourceInput.value = source;
                    form.appendChild(sourceInput);
                    titles.forEach(title => {
                        const input = document.createElement('input');
                        input.type = 'hidden';
                        input.name = 'titles';
                        input.value = title;
                        form.appendChild(input);
                    });
                    document.body.appendChild(form);
                    form.submit();
                }, 'move');
            });
        }

        updateSelectAllState(table);
    }

    setupBulkActions('catalog-table', 'catalog-select-all', 'catalog-bulk-delete-btn');
    setupBulkActions('cache-table', 'cache-select-all', 'cache-bulk-delete-btn', 'cache-bulk-move-btn');

    // ========== Single row actions ==========
    // Single delete
    document.querySelectorAll('.delete-btn').forEach(btn => {
        btn.addEventListener('click', (e) => {
            e.preventDefault();
            const href = btn.getAttribute('href');
            let movieTitle = '';
            const row = btn.closest('tr');
            if (row) {
                const titleLink = row.querySelector('.movie-link');
                if (titleLink) movieTitle = titleLink.textContent.trim();
            }
            const message = movieTitle ? `Delete ${movieTitle}?` : 'Delete this movie?';
            showConfirm(message, () => {
                window.location.href = href;
            }, 'delete');
        });
    });

    // Single move (cache)
    document.querySelectorAll('.move-btn').forEach(btn => {
        btn.addEventListener('click', (e) => {
            e.preventDefault();
            const title = btn.getAttribute('data-title');
            if (!title) return;
            showConfirm(`Move "${title}" to catalog?`, (source) => {
                const url = `/admin/cache/move?title=${encodeURIComponent(title)}&source=${encodeURIComponent(source)}&redirect=${encodeURIComponent(window.location.href)}`;
                window.location.href = url;
            }, 'move');
        });
    });
});