// Email Validation
function validateEmail(email) {
    const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    return emailPattern.test(email);
}

// Login Form Validation
document.addEventListener("DOMContentLoaded", function () {

    const loginForm = document.querySelector("form");

    loginForm.addEventListener("submit", function (event) {

        const email = document.querySelector('input[name="email"]').value.trim();
        const password = document.querySelector('input[name="password"]').value.trim();

        if (email === "" || password === "") {
            alert("Please fill all fields.");
            event.preventDefault();
            return;
        }

        if (!validateEmail(email)) {
            alert("Please enter a valid email address.");
            event.preventDefault();
            return;
        }

        if (password.length < 8) {
            alert("Password must contain at least 8 characters.");
            event.preventDefault();
            return;
        }

    });

});

// ================= REGISTER OTP =================

const sendOtpBtn = document.getElementById("sendOtpBtn");

if (sendOtpBtn) {

    sendOtpBtn.addEventListener("click", function () {

        const email = document.getElementById("email").value.trim();

        if (email == "") {
            alert("Please enter your email.");
            return;
        }

        if (!validateEmail(email)) {
            alert("Please enter a valid email.");
            return;
        }

        fetch("/send-register-otp", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({
                email: email
            })

        })

        .then(response => response.json())

        .then(data => {

            document.getElementById("otpMessage").innerHTML = data.message;

            if (data.status == "success") {

                document.getElementById("otpSection").style.display = "block";

            }

        });

    });

}

const verifyOtpBtn = document.getElementById("verifyOtpBtn");

if (verifyOtpBtn) {

    verifyOtpBtn.addEventListener("click", function () {

        const email = document.getElementById("email").value.trim();

        const otp = document.getElementById("otp").value.trim();

        fetch("/verify-register-otp", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({

                email: email,

                otp: otp

            })

        })

        .then(response => response.json())

        .then(data => {

            document.getElementById("otpMessage").innerHTML = data.message;

            if (data.status == "success") {

                document.getElementById("phone").disabled = false;

                document.getElementById("registerBtn").disabled = false;

                document.getElementById("email").readOnly = true;

                document.getElementById("sendOtpBtn").disabled = true;

                document.getElementById("verifyOtpBtn").disabled = true;

            }

        });

    });

}
