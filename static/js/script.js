/*
 * script.js
 * ---------
 * Small client-side interactions: mobile sidebar toggle,
 * notification dropdown, and auto-dismissing flash messages.
 */

document.addEventListener("DOMContentLoaded", function () {
    // ---- Mobile sidebar toggle ----
    const menuToggle = document.getElementById("menuToggle");
    const sidebar = document.getElementById("sidebar");

    if (menuToggle && sidebar) {
        menuToggle.addEventListener("click", function () {
            sidebar.classList.toggle("open");
        });

        // Close sidebar when clicking outside of it (mobile only)
        document.addEventListener("click", function (event) {
            const isClickInsideSidebar = sidebar.contains(event.target);
            const isClickOnToggle = menuToggle.contains(event.target);
            if (!isClickInsideSidebar && !isClickOnToggle && sidebar.classList.contains("open")) {
                sidebar.classList.remove("open");
            }
        });
    }

    // ---- Notification dropdown ----
    const notifToggle = document.getElementById("notifToggle");
    const notifDropdown = document.getElementById("notifDropdown");

    if (notifToggle && notifDropdown) {
        notifToggle.addEventListener("click", function (event) {
            event.stopPropagation();
            notifDropdown.classList.toggle("open");
        });

        document.addEventListener("click", function (event) {
            if (!notifDropdown.contains(event.target) && !notifToggle.contains(event.target)) {
                notifDropdown.classList.remove("open");
            }
        });
    }

    // ---- Auto-dismiss flash messages after 5 seconds ----
    document.querySelectorAll(".flash").forEach(function (flash) {
        setTimeout(function () {
            flash.style.transition = "opacity 0.4s ease";
            flash.style.opacity = "0";
            setTimeout(function () { flash.remove(); }, 400);
        }, 5000);
    });
});
