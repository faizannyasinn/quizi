document.addEventListener("DOMContentLoaded", () => {
  const quizForm = document.getElementById("quiz-form");
  const countdown = document.getElementById("countdown");
  const cheatedInput = document.getElementById("cheated-flag");
  const timeLeftInput = document.getElementById("time-left-input");

  // Timer + Anti-cheat
  if (quizForm && countdown) {
    let seconds = parseInt(countdown.dataset.seconds || "180", 10);
    const tick = () => {
      const m = Math.floor(seconds / 60);
      const s = seconds % 60;
      countdown.textContent = `Time Left: ${m}:${s.toString().padStart(2, "0")}`;
      timeLeftInput.value = seconds;
      if (seconds <= 0) {
        quizForm.dataset.autosubmitting = "1";
        quizForm.submit();
      } else {
        seconds -= 1;
        setTimeout(tick, 1000);
      }
    };
    tick();

    // Anti-cheat: tab switch -> autosubmit with zero marks
    document.addEventListener("visibilitychange", () => {
      if (document.hidden) {
        cheatedInput.value = "1";
        quizForm.dataset.autosubmitting = "1";
        quizForm.submit();
      }
    });
  }

  // Result confetti for LEGEND
  const resultBox = document.getElementById("result-box");
  if (resultBox) {
    const status = resultBox.dataset.status;
    const popup = document.getElementById("result-popup");
    if (popup) {
      popup.classList.add("show");
    }
    if (status === "LEGEND") {
      startConfetti(200, 4500);
    }
  }

  // Per-question navigation + progress
  if (quizForm) {
    const questions = Array.from(document.querySelectorAll(".question"));
    const progressBar = document.getElementById("progress-bar");
    const prevBtn = document.getElementById("prev-btn");
    const nextBtn = document.getElementById("next-btn");
    const dots = Array.from(document.querySelectorAll(".qdot"));

    if (questions.length) {
      let current = 0;
      show(current);
      updateProgress();
      updateDots();

      function show(idx) {
        questions.forEach((q, i) => {
          if (i === idx) q.classList.add("active");
          else q.classList.remove("active");
        });
        updateControls();
      }

      function updateControls() {
        if (prevBtn) prevBtn.disabled = current === 0;
        if (nextBtn) nextBtn.disabled = current === questions.length - 1;
      }

      function countAnswered() {
        return quizForm.querySelectorAll('input[type="radio"]:checked').length;
      }

      function updateProgress() {
        const answered = countAnswered();
        const total = questions.length;
        const percent = Math.round((answered / total) * 100);
        if (progressBar) progressBar.style.width = percent + "%";
      }

      function updateDots() {
        dots.forEach((d, i) => {
          d.classList.toggle("active", i === current);
          const radios = questions[i].querySelectorAll('input[type="radio"]');
          const anyChecked = Array.from(radios).some(r => r.checked);
          d.classList.toggle("answered", anyChecked);
        });
      }

      quizForm.addEventListener("change", (e) => {
        if (e.target && e.target.name && e.target.name.startsWith("q_")) {
          updateProgress();
          updateDots();
        }
      });

      if (prevBtn) prevBtn.addEventListener("click", () => {
        if (current > 0) { current -= 1; show(current); updateDots(); }
      });

      if (nextBtn) nextBtn.addEventListener("click", () => {
        if (current < questions.length - 1) { current += 1; show(current); updateDots(); }
      });

      dots.forEach((d) => {
        d.addEventListener("click", () => {
          const idx = parseInt(d.dataset.index, 10);
          if (!isNaN(idx)) { current = idx; show(current); updateDots(); }
        });
      });
    }

    // Confirm before manual submit
    quizForm.addEventListener("submit", (e) => {
      if (quizForm.dataset.autosubmitting === "1") return; // autosubmit -> skip confirm
      const ok = confirm("Are you sure you want to submit the quiz?");
      if (!ok) e.preventDefault();
    });
  }
});

function startConfetti(count = 150, duration = 5000) {
  const container = document.createElement("div");
  container.id = "confetti-container";
  document.body.appendChild(container);

  for (let i = 0; i < count; i++) {
    const piece = document.createElement("div");
    piece.className = "confetti";
    const left = Math.random() * 100;
    const delay = Math.random() * 0.8;
    const hue = Math.floor(Math.random() * 360);
    const time = 2 + Math.random() * 3;

    piece.style.left = left + "vw";
    piece.style.animationDuration = time + "s";
    piece.style.animationDelay = delay + "s";
    piece.style.setProperty("--hue", hue.toString());

    container.appendChild(piece);
  }

  setTimeout(() => {
    container.remove();
  }, duration);
}