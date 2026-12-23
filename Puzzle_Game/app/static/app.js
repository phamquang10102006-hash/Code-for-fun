/* Puzzle_Game Hub Portal Frontend */

const portalState = {
  games: [],
  filter: "all",
  query: "",
};

function renderGames() {
  const container = document.getElementById("games-grid");
  container.innerHTML = "";

  const q = portalState.query.trim().toLowerCase();
  const filtered = portalState.games.filter((g) => {
    const matchStatus = portalState.filter === "all" || g.status === portalState.filter;
    const matchQuery =
      !q ||
      g.display_name.toLowerCase().includes(q) ||
      g.name.toLowerCase().includes(q) ||
      g.tagline.toLowerCase().includes(q);
    return matchStatus && matchQuery;
  });

  if (filtered.length === 0) {
    container.innerHTML = `<p style="color:#94a3b8;">Không tìm thấy trò chơi phù hợp.</p>`;
    return;
  }

  filtered.forEach((game) => {
    const card = document.createElement("article");
    card.className = "game-card";
    card.style.setProperty("--card-accent", game.accent_color || "#38bdf8");

    const badgeClass = game.status === "available" ? "status-available" : "status-progress";
    const ctaText = game.status === "available" ? "Mở trò chơi →" : "Xem chi tiết →";
    const ctaClass = game.status === "available" ? "btn btn-primary" : "btn btn-outline";

    const featuresHtml = (game.features || []).map((f) => `<li>${f}</li>`).join("");

    card.innerHTML = `
      <a class="thumb-link" href="${game.launch_url}" aria-label="Mở ${game.display_name}">
        <img class="game-thumb" src="${game.thumbnail}" alt="${game.display_name}" loading="lazy" />
        <span class="status-badge ${badgeClass}">${game.status_label}</span>
      </a>
      <div class="card-body">
        <span class="card-category">${game.category}</span>
        <a class="title-link" href="${game.launch_url}">
          <h3>${game.display_name} <span class="code-name">(${game.name})</span></h3>
        </a>
        <p class="card-tagline">${game.tagline}</p>
        <ul class="card-features">${featuresHtml}</ul>
        <div class="card-footer">
          <a class="${ctaClass}" href="${game.launch_url}">${ctaText}</a>
        </div>
      </div>
    `;
    container.appendChild(card);
  });
}

async function initPortal() {
  const res = await fetch("/api/games");
  const data = await res.json();
  portalState.games = data.games || [];
  renderGames();
}

document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".filter-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".filter-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      portalState.filter = btn.dataset.filter;
      renderGames();
    });
  });

  document.getElementById("game-search").addEventListener("input", (e) => {
    portalState.query = e.target.value;
    renderGames();
  });

  initPortal().catch((err) => {
    document.getElementById("games-grid").innerHTML = `<p style="color:#ef4444;">Lỗi tải danh sách game: ${err.message}</p>`;
  });
});
