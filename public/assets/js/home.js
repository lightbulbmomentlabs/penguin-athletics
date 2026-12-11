// Home page only: the talking hero, the screen-time reel, pop-ins and lazy clips.
// Without it the page still works: every section shows its finished state.
(() => {
  const root = document.documentElement;
  root.classList.add("js");
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const tone = () => (document.querySelector('input[name="tone"]:checked') || {}).value || "chill";

  // The hero penguin talks, in whichever tone is picked.
  const lines = {
    chill: ["5,480 steps. respectable. barely.", "the couch called. it misses you.", "we walking or we vibing?", "your friends are 2k ahead. just saying."],
    unfiltered: ["3 steps since lunch? iconic. not in a good way.", "your screen time is outwalking you.", "touch grass. i'll wait.", "maya's at 124%. you're at... vibes."],
    spicy: ["get your ass off the couch.", "3 steps since lunch? hell no.", "your screen time has better cardio than you.", "maya's lapping you. do something."],
  };
  const bubble = document.querySelector(".bubble");
  const btext = bubble && bubble.querySelector(".bubble-text");
  let li = 0, typing;
  const say = () => {
    const set = lines[tone()], line = set[li++ % set.length];
    clearInterval(typing);
    bubble.classList.remove("say"); void bubble.offsetWidth; bubble.classList.add("say");
    if (reduce) { btext.textContent = line; return; }
    let n = 0;
    btext.textContent = "";
    typing = setInterval(() => { btext.textContent = line.slice(0, ++n); if (n >= line.length) clearInterval(typing); }, 28);
  };
  if (bubble) {
    li = 1; // the first line is already in the page
    setInterval(say, 3600);
    document.querySelectorAll('input[name="tone"]').forEach((r) => r.addEventListener("change", () => { li = 0; say(); }));
  }
  if (reduce) document.querySelectorAll(".h-hero video").forEach((v) => v.pause());

  // Split-flap tiles shuffle, then land on the real characters.
  const chars = "0123456789HM";
  const tiles = (el, fill) => { el.innerHTML = [...el.dataset.flap].map((c) => (c === " " ? '<b class="sp"></b>' : `<b>${fill || c}</b>`)).join(""); };
  const flap = (el) => {
    const target = el.dataset.flap;
    tiles(el, "?");
    let t = 0;
    const iv = setInterval(() => {
      t += 1;
      [...el.children].forEach((tile, i) => { if (target[i] !== " ") tile.textContent = t > 6 + i ? target[i] : chars[Math.floor(Math.random() * chars.length)]; });
      if (t > 7 + target.length) clearInterval(iv);
    }, 45);
  };
  document.querySelectorAll("[data-flap]").forEach((el) => tiles(el));

  // The reel: hard cuts between scenes, each with timed beats. Plays once when it scrolls in.
  const reel = document.querySelector(".reel");
  if (reel) {
    const scenes = [...reel.querySelectorAll(".scene")];
    let timers = [];
    const clear = () => { timers.forEach((t) => { clearTimeout(t); clearInterval(t); }); timers = []; };
    const later = (fn, ms) => timers.push(setTimeout(fn, ms));
    const show = (scene, instant) => {
      scenes.forEach((s) => s.classList.toggle("on", s === scene));
      scene.querySelectorAll("[data-at]").forEach((el) => {
        el.classList.remove("on");
        el.style.display = "";
        const go = () => { el.classList.add("on"); if (el.dataset.flap && !instant) flap(el); };
        instant ? go() : later(go, +el.dataset.at);
        if (el.dataset.off && !instant) later(() => { el.style.display = "none"; }, +el.dataset.off);
      });
      const pct = scene.querySelector(".pct");
      if (pct && !instant) {
        let p = 8;
        const iv = setInterval(() => { p = Math.min(100, p + 7); pct.textContent = p + "%"; if (p >= 100) clearInterval(iv); }, 85);
        timers.push(iv);
      }
    };
    const finish = () => { clear(); reel.classList.add("done"); show(scenes[scenes.length - 1], reduce); };
    const play = () => {
      clear();
      reel.classList.remove("done");
      let at = 0;
      scenes.forEach((s, i) => {
        if (i === scenes.length - 1) { later(finish, at); return; }
        later(() => show(s), at);
        at += +s.dataset.ms;
      });
    };
    reel.querySelector(".skip").addEventListener("click", finish);
    reel.querySelector(".replay").addEventListener("click", play);
    new IntersectionObserver((es, o) => es.forEach((e) => { if (e.isIntersecting) { o.disconnect(); reduce ? finish() : play(); } }), { threshold: 0.55 }).observe(reel);
  }

  // Numbers count up as they slam in.
  const countUp = (el) => {
    const end = +el.dataset.count, t0 = performance.now();
    const step = (now) => {
      const k = Math.min(1, (now - t0) / 900);
      el.textContent = Math.round(end * (1 - Math.pow(1 - k, 3))).toLocaleString("en-US");
      if (k < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  };
  const io = new IntersectionObserver((es) => es.forEach((e) => {
    if (!e.isIntersecting) return;
    e.target.classList.add("in");
    if (!reduce) e.target.querySelectorAll("[data-count]").forEach(countUp);
    io.unobserve(e.target);
  }), { threshold: 0.3 });
  document.querySelectorAll(".rv").forEach((s) => io.observe(s));

  // Clips below the fold load only when they get close (and not at all with reduced motion: posters stay).
  if (!reduce) {
    const vio = new IntersectionObserver((es) => es.forEach((e) => {
      if (!e.isIntersecting) return;
      const v = e.target;
      v.querySelectorAll("source[data-src]").forEach((s) => { s.src = s.dataset.src; });
      v.load();
      v.play().catch(() => {});
      vio.unobserve(v);
    }), { rootMargin: "300px 0px" });
    document.querySelectorAll("video[data-lazy]").forEach((v) => vio.observe(v));
  }
})();
