/* Digital Library Management System - Interactive Frontend Logic */

document.addEventListener('DOMContentLoaded', () => {
  // Flash Alert Auto Close
  document.querySelectorAll('.alert-close').forEach(button => {
    button.addEventListener('click', function () {
      const alert = this.closest('.alert');
      alert.style.opacity = '0';
      setTimeout(() => alert.remove(), 250);
    });
  });

  // Client-side instant filter for search inputs with [data-table] or [data-grid]
  const searchInputs = document.querySelectorAll('.js-search-input');
  searchInputs.forEach(input => {
    input.addEventListener('keyup', function () {
      const query = this.value.toLowerCase().trim();
      const targetSelector = this.dataset.target;
      const items = document.querySelectorAll(targetSelector);

      items.forEach(item => {
        const text = item.textContent.toLowerCase();
        if (text.includes(query)) {
          item.style.display = '';
        } else {
          item.style.display = 'none';
        }
      });
    });
  });
});

// Modal Helpers
function openModal(modalId) {
  const modal = document.getElementById(modalId);
  if (modal) {
    modal.classList.add('active');
    document.body.style.overflow = 'hidden';
  }
}

function closeModal(modalId) {
  const modal = document.getElementById(modalId);
  if (modal) {
    modal.classList.remove('active');
    document.body.style.overflow = '';
  }
}

// Close modal when clicking background overlay
window.addEventListener('click', (e) => {
  if (e.target.classList.contains('modal-backdrop')) {
    e.target.classList.remove('active');
    document.body.style.overflow = '';
  }
});

// Dynamic Fine Calculation Preview for Returns
function calculateFinePreview(dueDateStr, returnDateStr) {
  if (!dueDateStr || !returnDateStr) return { daysOverdue: 0, fineAmount: 0 };
  const due = new Date(dueDateStr);
  const ret = new Date(returnDateStr);
  
  // Set to midnight for clean day calculation
  due.setHours(0,0,0,0);
  ret.setHours(0,0,0,0);

  const diffTime = ret - due;
  const diffDays = Math.ceil(diffTime / (1000 * 60 * 60 * 24));
  
  const daysOverdue = diffDays > 0 ? diffDays : 0;
  const fineAmount = daysOverdue * 10;

  return { daysOverdue, fineAmount };
}

function updateFineDisplay(dueDateStr, returnInputId, resultContainerId) {
  const returnDateStr = document.getElementById(returnInputId).value;
  const { daysOverdue, fineAmount } = calculateFinePreview(dueDateStr, returnDateStr);
  const display = document.getElementById(resultContainerId);
  if (display) {
    if (daysOverdue > 0) {
      display.innerHTML = `<span class="badge badge-danger"><i class="fa-solid me-1 fa-triangle-exclamation"></i> Overdue by ${daysOverdue} day(s) — Fine: ₹${fineAmount}</span>`;
    } else {
      display.innerHTML = `<span class="badge badge-success"><i class="fa-solid me-1 fa-circle-check"></i> On Time — No Fine</span>`;
    }
  }
}
