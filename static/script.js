// Aurora Meetings AI - Frontend Logic

document.addEventListener('DOMContentLoaded', function() {
    
    // 1. Dynamic Agenda Items in Create Meeting
    const addAgendaBtn = document.getElementById('addAgenda');
    const agendaContainer = document.getElementById('agendaContainer');

    if (addAgendaBtn) {
        addAgendaBtn.addEventListener('click', function() {
            const div = document.createElement('div');
            div.className = 'input-group mb-2';
            div.innerHTML = `
                <input type="text" name="agenda_title[]" class="form-control bg-aurora-input text-white" placeholder="Agenda item ${agendaContainer.children.length + 1}">
                <button type="button" class="btn btn-outline-danger remove-agenda"><i class="fas fa-trash"></i></button>
            `;
            agendaContainer.appendChild(div);
            
            // Show remove buttons if more than 1
            document.querySelectorAll('.remove-agenda').forEach(btn => btn.style.display = 'block');
            
            div.querySelector('.remove-agenda').addEventListener('click', function() {
                div.remove();
                if (agendaContainer.children.length <= 1) {
                    document.querySelectorAll('.remove-agenda').forEach(btn => btn.style.display = 'none');
                }
            });
        });
    }

    // 2. Action Item Status Update via AJAX
    document.querySelectorAll('.action-status').forEach(select => {
        select.addEventListener('change', function() {
            const itemId = this.dataset.id;
            const status = this.value;
            
            fetch(`/action-item/${itemId}/update`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/x-www-form-urlencoded',
                },
                body: `status=${status}`
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    // Visual feedback
                    this.classList.add('border-success');
                    setTimeout(() => this.classList.remove('border-success'), 1000);
                }
            })
            .catch(error => console.error('Error updating action item:', error));
        });
    });

    // 3. Form Validations
    const signupForm = document.getElementById('signupForm');
    if (signupForm) {
        signupForm.addEventListener('submit', function(e) {
            const password = this.querySelector('input[name="password"]').value;
            if (password.length < 6) {
                e.preventDefault();
                alert('Password must be at least 6 characters long.');
            }
        });
    }

    // 4. Tooltips initialization (Bootstrap)
    var tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'))
    var tooltipList = tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl)
    });
});