// Poll the detector status once a second and update the banner.
(function () {
  const banner = document.getElementById("banner");
  const title = document.getElementById("banner-title");
  const meta = document.getElementById("banner-meta");
  const link = document.getElementById("banner-link");
  const baseMeta = meta.textContent;
  const titles = {
    theft: "THEFT ALERT · Product went into a pocket",
    normal: "NORMAL · Product placed in the basket",
    camera_offline: "Camera offline — check the cable",
    starting: "Starting camera…",
    watching: "Watching",
  };

  async function tick() {
    try {
      const res = await fetch("/api/status", { headers: { Accept: "application/json" } });
      if (res.redirected || res.status === 401) { window.location = "/login"; return; }
      const s = await res.json();
      banner.className = "banner banner-" + (titles[s.state] ? s.state : "error");
      title.textContent = titles[s.state] || s.message;
      meta.textContent = s.at ? baseMeta + " · " + s.at : baseMeta;
      link.hidden = !(s.state === "theft" && s.event_id);
      if (s.event_id) link.href = "/events/" + s.event_id;
      document.getElementById("st-state").textContent = s.state.replace("_", " ");
      document.getElementById("st-people").textContent = s.people ?? "—";
      document.getElementById("st-fps").textContent = s.fps ? s.fps + " FPS" : "—";
    } catch (e) {
      banner.className = "banner banner-error";
      title.textContent = "Lost connection to DokanEye";
    }
  }
  tick();
  setInterval(tick, 1000);
})();
