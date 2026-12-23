
// PASSWORD VISIBILITY

function togglePassword() {

    const password = document.getElementById("password");

    const button = document.querySelector(".show-password");

    if (!password || !button) return;

    const showing = password.type === "password";

    password.type = showing ? "text" : "password";

    button.textContent = showing ? "Hide" : "Show";
}


// DASHBOARD ANIMATIONS

document.addEventListener("DOMContentLoaded", function () {

    // Animated statistics

    document.querySelectorAll(".count-up").forEach(function (element) {

        const target = Number(element.dataset.count || 0);

        const duration = 850;

        const start = performance.now();

        function update(now) {

            const progress = Math.min(
                (now - start) / duration,
                1
            );

            const eased = 1 - Math.pow(1 - progress, 3);

            element.textContent = Math.round(target * eased);

            if (progress < 1) {
                requestAnimationFrame(update);
            }
        }

        requestAnimationFrame(update);

    });


    // Progress bar animation

    const progressBar = document.querySelector(".progress-fill");

    if (progressBar) {

        const progress = Math.max(
            0,
            Math.min(100, Number(progressBar.dataset.progress || 0))
        );

        setTimeout(function () {

            progressBar.style.width = progress + "%";

        }, 180);

    }


    // TASK SEARCH AND FILTER

    const search = document.getElementById("taskSearch");

    const filter = document.getElementById("taskFilter");

    const taskItems = Array.from(
        document.querySelectorAll(".task-item")
    );

    const emptyFilter = document.getElementById("emptyFilter");


    function filterTasks() {

        if (!search || !filter) return;

        const query = search.value.trim().toLowerCase();

        const selected = filter.value;

        let visible = 0;

        taskItems.forEach(function (item) {

            const title = item.dataset.title || "";

            const status = item.dataset.status || "";

            const priority = item.dataset.priority || "";

            const matchesSearch = title.includes(query);

            const matchesFilter =
                selected === "all" ||
                (selected === "pending" && status === "pending") ||
                (selected === "completed" && status === "completed") ||
                (selected === "high" &&
                 priority === "high" &&
                 status === "pending");

            const show = matchesSearch && matchesFilter;

            item.hidden = !show;

            if (show) visible++;

        });

        if (emptyFilter) {
            emptyFilter.hidden = visible !== 0;
        }

    }


    if (search) {
        search.addEventListener("input", filterTasks);
    }

    if (filter) {
        filter.addEventListener("change", filterTasks);
    }


    // SET MINIMUM DEADLINE

    const deadline = document.getElementById("due_at");

    if (deadline) {

        const now = new Date();

        now.setMinutes(
            now.getMinutes() - now.getTimezoneOffset()
        );

        deadline.min = now.toISOString().slice(0, 16);

    }

});
