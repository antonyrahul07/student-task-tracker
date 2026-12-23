
// Show or hide password

function togglePassword() {

    const password = document.getElementById("password");
    const button = document.querySelector(".show-password");

    if (!password || !button) return;

    if (password.type === "password") {
        password.type = "text";
        button.textContent = "Hide";
    } else {
        password.type = "password";
        button.textContent = "Show";
    }
}


// Animate progress bar

document.addEventListener("DOMContentLoaded", function () {

    const progressBar = document.querySelector(".progress-fill");

    if (progressBar) {
        const progress = progressBar.dataset.progress;

        setTimeout(function () {
            progressBar.style.width = progress + "%";
        }, 200);
    }

});


// Login button loading animation

document.querySelectorAll(".login-button").forEach(function(button) {

    button.addEventListener("click", function() {

        const form = button.closest("form");

        if (form && form.checkValidity()) {
            button.innerHTML = "Logging in...";
            button.style.opacity = "0.8";
            button.style.pointerEvents = "none";
        }

    });

});
