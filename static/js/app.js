(function () {
    "use strict";

    function ensureChrome() {
        if (!document.getElementById("toast-stack")) {
            const stack = document.createElement("div");
            stack.id = "toast-stack";
            stack.setAttribute("aria-live", "polite");
            stack.setAttribute("aria-atomic", "true");
            document.body.appendChild(stack);
        }

        if (!document.getElementById("sidebar-backdrop")) {
            const backdrop = document.createElement("button");
            backdrop.id = "sidebar-backdrop";
            backdrop.type = "button";
            backdrop.setAttribute("aria-label", "Tutup menu");
            document.body.appendChild(backdrop);
        }

        if (!document.querySelector(".app-menu-toggle")) {
            const toggle = document.createElement("button");
            toggle.type = "button";
            toggle.className = "app-menu-toggle";
            toggle.setAttribute("aria-label", "Buka navigasi");
            toggle.setAttribute("aria-expanded", "false");
            toggle.innerHTML = "&#9776;";
            document.body.appendChild(toggle);
        }
    }

    function showToast(message, category) {
        ensureChrome();
        const toast = document.createElement("div");
        toast.className = "app-toast";
        toast.dataset.category = category || "success";

        const text = document.createElement("div");
        text.className = "app-toast-message";
        text.textContent = message || "Aksi berhasil.";

        const close = document.createElement("button");
        close.type = "button";
        close.className = "app-toast-close";
        close.setAttribute("aria-label", "Tutup notifikasi");
        close.innerHTML = "&times;";
        close.addEventListener("click", function () {
            toast.remove();
        });

        toast.append(text, close);
        document.getElementById("toast-stack").appendChild(toast);
        window.setTimeout(function () {
            toast.remove();
        }, 4500);
    }

    function closeOpenModal() {
        document.querySelectorAll(".modal.show").forEach(function (modal) {
            if (window.bootstrap && window.bootstrap.Modal) {
                const instance = window.bootstrap.Modal.getInstance(modal);
                if (instance) {
                    instance.hide();
                }
            }
        });
        document.querySelectorAll(".modal-backdrop").forEach(function (backdrop) {
            backdrop.remove();
        });
        document.body.classList.remove("modal-open");
        document.body.style.removeProperty("padding-right");
    }

    async function refreshPageContent() {
        const response = await fetch(window.location.href, {
            headers: { "Accept": "text/html" }
        });
        if (!response.ok) {
            throw new Error("Gagal memperbarui tampilan data.");
        }

        const html = await response.text();
        const nextPage = new DOMParser().parseFromString(html, "text/html");
        const currentContent = document.getElementById("page-content");
        const nextContent = nextPage.getElementById("page-content");
        if (!currentContent || !nextContent) {
            throw new Error("Konten halaman tidak ditemukan untuk diperbarui.");
        }

        const oldModals = Array.from(document.querySelectorAll(".modal"));
        const nextModals = Array.from(nextPage.querySelectorAll(".modal"));
        closeOpenModal();
        currentContent.replaceWith(nextContent);
        oldModals.forEach(function (modal) {
            modal.remove();
        });
        nextModals.forEach(function (modal) {
            if (!document.contains(modal)) {
                document.body.appendChild(modal);
            }
        });
        applyAllFilters();
    }

    function parseDate(value) {
        if (!value) {
            return null;
        }
        const parts = value.split("-").map(Number);
        if (parts.length !== 3 || parts.some(Number.isNaN)) {
            return null;
        }
        return Date.UTC(parts[0], parts[1] - 1, parts[2]);
    }

    function applyTableFilters(selector) {
        if (!selector) {
            return;
        }
        const table = document.querySelector(selector);
        if (!table) {
            return;
        }

        const controls = Array.from(
            document.querySelectorAll("[data-filter-table]")
        ).filter(function (control) {
            return control.dataset.filterTable === selector;
        });
        const filters = {};
        controls.forEach(function (control) {
            filters[control.dataset.filterType] = control.value.trim().toLowerCase();
        });

        let visibleRows = 0;
        table.querySelectorAll("tbody tr:not(.filter-empty-row)").forEach(function (row) {
            const text = row.textContent.toLowerCase();
            const matchesSearch = !filters.search || text.includes(filters.search);
            const matchesStatus = !filters.status
                || row.dataset.status === filters.status;
            const matchesAction = !filters.action
                || (row.dataset.action || "").toLowerCase().includes(filters.action);
            const rowDate = row.dataset.date || "";
            const matchesFrom = !filters.from || rowDate >= filters.from;
            const matchesTo = !filters.to || rowDate <= filters.to;
            const visible = matchesSearch && matchesStatus && matchesAction
                && matchesFrom && matchesTo;
            row.hidden = !visible;
            if (visible) {
                visibleRows += 1;
            }
        });

        let emptyMessage = table.querySelector(".filter-empty-row");
        if (!emptyMessage) {
            emptyMessage = document.createElement("tr");
            emptyMessage.className = "filter-empty-row";
            const cell = document.createElement("td");
            cell.colSpan = table.querySelectorAll("thead th").length || 1;
            cell.className = "text-center text-muted py-4";
            cell.textContent = "Tidak ada data yang cocok dengan filter.";
            emptyMessage.appendChild(cell);
            table.querySelector("tbody").appendChild(emptyMessage);
        }
        emptyMessage.hidden = visibleRows !== 0;
    }

    function applyAllFilters() {
        const selectors = new Set();
        document.querySelectorAll("[data-filter-table]").forEach(function (control) {
            selectors.add(control.dataset.filterTable);
        });
        selectors.forEach(applyTableFilters);
    }

    function validateForm(form) {
        const plate = form.querySelector("[data-plate-number]");
        if (plate && !/^[A-Z]{1,2}\s?\d{1,4}\s?[A-Z]{0,3}$/i.test(plate.value.trim())) {
            plate.setCustomValidity("Format plat nomor tidak valid, contoh: B 1234 CD.");
            plate.reportValidity();
            plate.setCustomValidity("");
            return false;
        }

        const nik = form.querySelector("[data-nik]");
        if (nik && !/^\d{16}$/.test(nik.value.trim())) {
            nik.setCustomValidity("NIK harus terdiri dari 16 angka.");
            nik.reportValidity();
            nik.setCustomValidity("");
            return false;
        }

        const start = form.querySelector("[data-date-start]");
        const end = form.querySelector("[data-date-end]");
        if (start && end && start.value && end.value && end.value <= start.value) {
            end.setCustomValidity("Tanggal kembali harus sesudah tanggal sewa.");
            end.reportValidity();
            end.setCustomValidity("");
            return false;
        }

        const actualDate = form.querySelector("[data-return-date]");
        const rentalSelect = form.querySelector("[data-return-rental]");
        if (actualDate && actualDate.value) {
            const selected = rentalSelect
                && rentalSelect.options[rentalSelect.selectedIndex];
            const startDate = (selected && selected.dataset.startDate)
                || form.dataset.startDate;
            if (startDate && actualDate.value < startDate) {
                actualDate.setCustomValidity(
                    "Tanggal pengembalian tidak boleh sebelum tanggal sewa."
                );
                actualDate.reportValidity();
                actualDate.setCustomValidity("");
                return false;
            }
        }

        return form.reportValidity();
    }

    function formatCurrency(amount) {
        return new Intl.NumberFormat("id-ID", {
            style: "currency",
            currency: "IDR",
            maximumFractionDigits: 0
        }).format(amount);
    }

    function calculateRental(form) {
        const vehicle = form.querySelector("[data-rental-vehicle]");
        const start = form.querySelector("[data-date-start]");
        const end = form.querySelector("[data-date-end]");
        const output = form.querySelector("[data-rental-total]");
        if (!vehicle || !start || !end || !output) {
            return;
        }

        const selected = vehicle.options[vehicle.selectedIndex];
        const rate = Number(selected && selected.dataset.rate);
        const startTime = parseDate(start.value);
        const endTime = parseDate(end.value);
        if (!startTime || !endTime || endTime <= startTime || !Number.isFinite(rate)) {
            output.textContent = "Pilih kendaraan dan tanggal sewa.";
            return;
        }

        const days = (endTime - startTime) / 86400000;
        output.textContent = days + " hari × " + formatCurrency(rate)
            + " = " + formatCurrency(days * rate);
    }

    function calculateReturn(form) {
        const actual = form.querySelector("[data-return-date]");
        const rental = form.querySelector("[data-return-rental]");
        const output = form.querySelector("[data-return-total]");
        if (!actual || !output) {
            return;
        }

        let dueDate = form.dataset.dueDate;
        if (rental) {
            const selected = rental.options[rental.selectedIndex];
            dueDate = (selected && selected.dataset.dueDate) || dueDate;
        }
        const actualTime = parseDate(actual.value);
        const dueTime = parseDate(dueDate);
        const dailyRate = Number(form.dataset.dailyFine || 0);
        if (!actualTime || !dueTime) {
            output.textContent = "Pilih tanggal pengembalian.";
            return;
        }

        const lateDays = Math.max(0, Math.floor((actualTime - dueTime) / 86400000));
        output.textContent = lateDays + " hari terlambat × "
            + formatCurrency(dailyRate) + " = "
            + formatCurrency(lateDays * dailyRate);
    }

    document.addEventListener("click", function (event) {
        const toggle = event.target.closest(".app-menu-toggle");
        if (toggle) {
            document.body.classList.toggle("sidebar-open");
            toggle.setAttribute(
                "aria-expanded",
                document.body.classList.contains("sidebar-open") ? "true" : "false"
            );
            return;
        }
        if (event.target.closest("#sidebar-backdrop, .sidebar a")) {
            document.body.classList.remove("sidebar-open");
            const menuToggle = document.querySelector(".app-menu-toggle");
            if (menuToggle) {
                menuToggle.setAttribute("aria-expanded", "false");
            }
        }
    });

    document.addEventListener("input", function (event) {
        const control = event.target.closest("[data-filter-table]");
        if (control) {
            applyTableFilters(control.dataset.filterTable);
        }
        const form = event.target.closest("form");
        if (form && form.matches("[data-rental-form]")) {
            calculateRental(form);
        }
        if (form && form.matches("[data-return-form]")) {
            calculateReturn(form);
        }
    });

    document.addEventListener("change", function (event) {
        const control = event.target.closest("[data-filter-table]");
        if (control) {
            applyTableFilters(control.dataset.filterTable);
        }
        const form = event.target.closest("form");
        if (form && form.matches("[data-rental-form]")) {
            calculateRental(form);
        }
        if (form && form.matches("[data-return-form]")) {
            calculateReturn(form);
        }
    });

    document.addEventListener("submit", async function (event) {
        const form = event.target;
        if (!(form instanceof HTMLFormElement)) {
            return;
        }
        if (!validateForm(form)) {
            event.preventDefault();
            return;
        }
        if (!form.matches("[data-ajax]")) {
            return;
        }

        event.preventDefault();
        const submitButton = form.querySelector('[type="submit"], button:not([type])');
        if (submitButton) {
            submitButton.disabled = true;
        }
       try {
            const response = await fetch(form.action, {
                method: form.method || "POST",
                body: new FormData(form),
                headers: {
                    "Accept": "application/json",
                    "X-Requested-With": "XMLHttpRequest"
                }
            });
            const contentType = response.headers.get("content-type") || "";
            if (!contentType.includes("application/json")) {
                throw new Error("Server mengirim respons non-JSON (Status " + response.status + "). Cek terminal VS Code.");
            }
            const result = await response.json();
            showToast(result.message, result.category);
            const changed = result.success
                || /tersimpan|diperbarui|dihapus|berhasil dicatat|berhasil ditambahkan/i
                    .test(result.message || "");
            if (changed) {
                await refreshPageContent();
            }
        } catch (error) {
            showToast(error.message || "Terjadi kesalahan saat menghubungi server.", "danger");
        } finally {
            if (submitButton && submitButton.isConnected) {
                submitButton.disabled = false;
            }
        }
    });

    document.addEventListener("DOMContentLoaded", function () {
        ensureChrome();
        applyAllFilters();
        document.querySelectorAll("[data-rental-form]").forEach(calculateRental);
        document.querySelectorAll("[data-return-form]").forEach(calculateReturn);
        document.querySelectorAll(".alert").forEach(function (alert) {
            const message = alert.textContent.trim();
            const alertClass = Array.from(alert.classList).find(function (name) {
                return name.indexOf("alert-") === 0;
            });
            const category = alertClass ? alertClass.replace("alert-", "") : "info";
            if (message) {
                showToast(message, category.replace("alert-", ""));
            }
            alert.remove();
        });
    });
})();
