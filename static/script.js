// Hamburger Menu Toggle
const hamburgerBtn = document.getElementById("hamburger-btn");
const navMenu = document.getElementById("nav-menu");

if (hamburgerBtn && navMenu) {
  hamburgerBtn.addEventListener("click", () => {
    navMenu.classList.toggle("active");
  });

  // Tutup menu saat klik link (opsional, untuk UX mobile)
  const navLinks = document.querySelectorAll(".nav-menu a");
  navLinks.forEach((link) => {
    link.addEventListener("click", () => {
      navMenu.classList.remove("active");
    });
  });
}

// SocketIO untuk Chat
const socket = io();
let room;
let typingTimer; // Untuk debounce typing

document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("chat-form");
  const messageInput = document.getElementById("message-input");
  const typingIndicator = document.getElementById("typing-indicator");
  const messages = document.getElementById("messages");
  const currentUsername = '{{ current_user.username if current_user else "" }}'; // Safe fallback

  if (form) {
    room = document.getElementById("room").value;
    socket.emit("join", { room: room });

    // 🔽 Auto-scroll ke pesan terakhir saat halaman dimuat
    if (messages) {
      messages.scrollTop = messages.scrollHeight;
    }

    // Kirim pesan
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      const input = document.getElementById("message-input");
      const receiverId = document.getElementById("receiver_id").value;
      const content = input.value.trim();

      if (content) {
        fetch("/send_message", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ receiver_id: receiverId, content: content, room: room }),
        }).then(() => {
          input.value = "";
          // Stop typing saat kirim
          socket.emit("typing", { room: room, username: "", isTyping: false });
        });
      }
    });

    // Typing indicator
    if (messageInput) {
      messageInput.addEventListener("input", () => {
        clearTimeout(typingTimer);
        socket.emit("typing", { room: room, username: currentUsername, isTyping: true });

        typingTimer = setTimeout(() => {
          socket.emit("typing", { room: room, username: "", isTyping: false });
        }, 3000); // Hilang setelah 3 detik idle
      });
    }

    // Terima new message
    socket.on("new_message", (data) => {
      const msgDiv = document.createElement("div");
      msgDiv.className = `message ${data.sender === currentUsername ? "sent" : "received"}`;
      msgDiv.innerHTML = `<strong>${data.sender}:</strong> ${data.content} <small>${new Date(data.timestamp).toLocaleTimeString()}</small>`;
      messages.appendChild(msgDiv);

      // 🔽 Auto-scroll ke bawah setiap pesan baru datang
      messages.scrollTop = messages.scrollHeight;
    });

    // Terima typing event
    socket.on("typing", (data) => {
      if (data.username && data.username !== currentUsername) {
        typingIndicator.textContent = `${data.username} sedang mengetik...`;
        typingIndicator.style.display = "block";
      } else {
        typingIndicator.style.display = "none";
      }
    });
  }

  // Emoji picker
  const emojiBtn = document.getElementById("emoji-btn");
  const emojiPicker = document.getElementById("emoji-picker");
  if (emojiBtn) {
    emojiBtn.addEventListener("click", () => {
      emojiPicker.style.display = emojiPicker.style.display === "none" ? "block" : "none";
    });
  }

  // Preview foto upload (tetap sama)
  const photoInput = document.getElementById("photo-input");
  const photoPreview = document.getElementById("photo-preview");
  if (photoInput && photoPreview) {
    photoInput.addEventListener("change", (e) => {
      const file = e.target.files[0];
      if (file) {
        const reader = new FileReader();
        reader.onload = (e) => {
          photoPreview.src = e.target.result;
        };
        reader.readAsDataURL(file);
      }
    });
  }

  // Swipe Event Listeners (tetap sama)
  const swipeButtons = document.querySelectorAll(".swipe-btn");
  swipeButtons.forEach((btn) => {
    btn.addEventListener("click", (e) => {
      const direction = e.currentTarget.dataset.direction;
      const userId = e.currentTarget.dataset.userId;
      swipe(direction, userId);
    });
  });
});

// Function insert emoji
function insertEmoji(emoji) {
  const input = document.getElementById("message-input");
  if (input) {
    input.value += emoji;
    input.focus();
    document.getElementById("emoji-picker").style.display = "none";
  }
}

// Swipe Function (update: redirect ke chat saat match)
function swipe(direction, userId) {
  const card = event.target.closest(".card");
  card.style.transition = "transform 0.5s";
  if (direction === "left") {
    card.style.transform = "translateX(-100%)";
    setTimeout(() => card.remove(), 500);
  } else {
    card.style.transform = "translateX(100%)";
    // Animasi hati
    const heart = document.createElement("div");
    heart.innerHTML = "❤️";
    heart.style.position = "fixed";
    heart.style.fontSize = "50px";
    heart.style.left = "50%";
    heart.style.top = "50%";
    heart.style.animation = "explode 1s forwards";
    document.body.appendChild(heart);
    setTimeout(() => heart.remove(), 1000);

    fetch(`/like/${userId}`, { method: "POST" })
      .then((res) => res.json())
      .then((data) => {
        if (data.status === "match") {
          // Auto-redirect ke chat
          window.location.href = `/chat/${data.match_id}`;
        } else if (data.status === "already_matched") {
          alert("Sudah match sebelumnya!");
        }
        setTimeout(() => card.remove(), 500);
      });
  }
}

// Dark Mode Toggle (tetap sama)
function toggleDarkMode() {
  document.body.classList.toggle("dark");
  localStorage.setItem("darkMode", document.body.classList.contains("dark"));
}

if (localStorage.getItem("darkMode") === "true") {
  document.body.classList.add("dark");
}

// CSS Keyframes (tetap sama)
const style = document.createElement("style");
style.textContent = `
    @keyframes explode {
        0% { transform: scale(0) rotate(0deg); opacity: 1; }
        100% { transform: scale(2) rotate(180deg); opacity: 0; }
    }
`;
document.head.appendChild(style);
