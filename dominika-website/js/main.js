/* ============================================================
   Dominika Soltani — site interactions
   ============================================================ */
(function () {
  "use strict";

  /* ---- Current year in footer ---- */
  var yearEl = document.getElementById("year");
  if (yearEl) yearEl.textContent = new Date().getFullYear();

  /* ---- Sticky nav state + mobile menu ---- */
  var nav = document.getElementById("nav");
  var navToggle = document.getElementById("navToggle");
  var navLinks = document.getElementById("navLinks");

  function onScroll() {
    if (window.scrollY > 24) nav.classList.add("is-scrolled");
    else nav.classList.remove("is-scrolled");
  }
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  function closeMenu() {
    nav.classList.remove("is-open");
    navToggle.setAttribute("aria-expanded", "false");
  }
  navToggle.addEventListener("click", function () {
    var open = nav.classList.toggle("is-open");
    navToggle.setAttribute("aria-expanded", String(open));
  });
  navLinks.addEventListener("click", function (e) {
    if (e.target.tagName === "A") closeMenu();
  });

  /* ---- Reveal-on-scroll ---- */
  var revealEls = document.querySelectorAll(".reveal");
  if ("IntersectionObserver" in window) {
    var io = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            io.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.12, rootMargin: "0px 0px -40px 0px" }
    );
    revealEls.forEach(function (el) { io.observe(el); });
  } else {
    revealEls.forEach(function (el) { el.classList.add("is-visible"); });
  }

  /* ---- Contact form (front-end only demo) ---- */
  var form = document.getElementById("contactForm");
  var note = document.getElementById("formNote");
  if (form) {
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      if (!form.checkValidity()) {
        note.textContent = "Please fill in every field so I can get back to you.";
        return;
      }
      var name = document.getElementById("name").value.trim();
      note.textContent = "Thank you, " + name + "! Your message is ready — connect a form service to deliver it.";
      form.reset();
    });
  }

  /* ============================================================
     Dynamic feed — consumes the output of the Instagram extractor
     (tools/extract_instagram.py writes assets/feed.json).
     Gracefully falls back to the static placeholder tiles.
     ============================================================ */
  function loadFeed() {
    var grid = document.querySelector(".feed__grid");
    if (!grid) return;

    fetch("assets/feed.json", { cache: "no-store" })
      .then(function (r) {
        if (!r.ok) throw new Error("no feed");
        return r.json();
      })
      .then(function (data) {
        var posts = (data && data.posts) || [];
        if (!posts.length) return; // keep placeholders

        grid.innerHTML = "";
        posts.slice(0, 9).forEach(function (post, i) {
          var a = document.createElement("a");
          a.className = "feed__tile reveal is-visible";
          a.href = post.url || "https://www.instagram.com/dominikasoltani";
          a.target = "_blank";
          a.rel = "noopener";
          a.style.setProperty("--i", i);

          var overlay = document.createElement("span");
          overlay.className = "feed__overlay";
          overlay.textContent = post.caption
            ? post.caption.slice(0, 60) + (post.caption.length > 60 ? "…" : "")
            : "View post →";

          var img = document.createElement("div");
          img.className = "feed__img";
          if (post.image) {
            img.style.backgroundImage = "url('" + post.image + "')";
          } else {
            img.setAttribute("data-label", String(i + 1).padStart(2, "0"));
          }

          a.appendChild(overlay);
          a.appendChild(img);
          grid.appendChild(a);
        });
      })
      .catch(function () {
        /* feed.json not generated yet — placeholders stay in place */
      });
  }
  loadFeed();
})();
