/* Number Match Studio frontend controller */

const state = {
  view: "home",
  levels: [],
  creator: {
    editingExistingId: null,
    grid: [
      [1, 2, 3, 4],
      [9, 8, 7, 6],
    ],
    selectedCell: null,
    highlightedCells: new Set(),
  },
  playtest: {
    active: false,
    grid: [],
    used: [],
    addsUsed: 0,
    maxAdds: 5,
    hintsUsed: 0,
    maxHints: null,
    appendOrder: "bottom_to_top",
    appendPlacement: "after_last_number",
    score: 0,
    scoring: {},
    selectedPos: null,
    hintedCells: new Set(),
  },
  solver: {
    grid: [
      [2, null, null, 3],
      [1, null, null, 4],
    ],
    selectedCell: null,
    highlightedPairCells: new Set(),
    scoring: {
      pair_base_score: 10,
      equal_pair_bonus: 0,
      ten_sum_bonus: 2,
      distance_bonus_per_cell: 1,
      wrap_bonus: 3,
      row_clear_bonus: 15,
      level_complete_bonus: 100,
      hint_penalty: 5,
      value_weight: 0,
      score_multiplier: 1.0,
      formula_mode: "standard",
    },
    result: null,
    playerIndex: 0,
    autoPlayTimer: null,
  },
};

function posKey(r, c) {
  return `${r},${c}`;
}

const APP_BASE = window.location.pathname.startsWith("/games/number-match")
  ? "/games/number-match"
  : "";

async function api(url, options = {}) {
  const res = await fetch(`${APP_BASE}${url}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `HTTP ${res.status}`);
  }
  return data;
}

function showBanner(elementId, message, type = "info") {
  const el = document.getElementById(elementId);
  if (!el) return;
  el.textContent = message;
  el.className = `banner ${type}`;
  el.classList.remove("hidden");
}

function hideBanner(elementId) {
  const el = document.getElementById(elementId);
  if (el) el.classList.add("hidden");
}

function switchView(viewName) {
  state.view = viewName;
  document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
  document.getElementById(`view-${viewName}`).classList.add("active");
  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === viewName);
  });
  if (viewName !== "solver") {
    stopAutoPlay();
  }
}

function renderEditableBoard(containerId, grid, selectedCell, highlightSet, onSelect, usedGrid = null) {
  const container = document.getElementById(containerId);
  container.innerHTML = "";
  const cols = grid.length > 0 ? grid[0].length : 1;
  container.style.gridTemplateColumns = `repeat(${cols}, auto)`;

  grid.forEach((row, r) => {
    row.forEach((val, c) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "cell-btn";
      if (val === null) {
        if (usedGrid?.[r]?.[c]) {
          btn.classList.add("used");
          btn.textContent = "×";
          btn.title = "Ô đã xóa (vẫn giữ dấu vết đến khi xóa trọn hàng)";
        } else {
          btn.classList.add("empty");
          btn.textContent = "·";
        }
      } else {
        btn.textContent = String(val);
      }
      if (selectedCell && selectedCell[0] === r && selectedCell[1] === c) {
        btn.classList.add("selected");
      }
      if (highlightSet && highlightSet.has(posKey(r, c))) {
        btn.classList.add("hinted");
      }
      btn.addEventListener("click", () => onSelect(r, c));
      container.appendChild(btn);
    });
  });
}

/* ==================== LEVEL CREATOR ==================== */

async function loadLevels() {
  const data = await api("/api/levels");
  state.levels = data.levels || [];
  renderLevelsList();
  populateSolverLevelSelect();
}

function renderLevelsList() {
  const list = document.getElementById("levels-list");
  list.innerHTML = "";
  if (!state.levels.length) {
    list.innerHTML = `<p class="muted small-note">Chưa có màn chơi nào.</p>`;
    return;
  }
  state.levels.forEach((lvl) => {
    const item = document.createElement("div");
    item.className = "level-item" + (state.creator.editingExistingId === lvl.id ? " active" : "");
    item.innerHTML = `<strong>${lvl.name}</strong><small>${lvl.id} • ${lvl.rows}×${lvl.cols} • Thêm tối đa: ${lvl.max_adds}</small>`;
    item.addEventListener("click", () => loadLevelIntoCreator(lvl));
    list.appendChild(item);
  });
}

function loadLevelIntoCreator(lvl) {
  state.creator.editingExistingId = lvl.id;
  state.creator.grid = lvl.grid.map((row) => [...row]);
  state.creator.selectedCell = null;
  state.creator.highlightedCells.clear();

  document.getElementById("cfg-id").value = lvl.id;
  document.getElementById("cfg-name").value = lvl.name;
  document.getElementById("cfg-desc").value = lvl.description || "";
  document.getElementById("cfg-max-adds").value = lvl.max_adds;
  document.getElementById("cfg-max-hints").value = lvl.max_hints ?? "";
  document.getElementById("cfg-append-order").value = lvl.append_order || "bottom_to_top";
  document.getElementById("cfg-append-placement").value = lvl.append_placement || "after_last_number";

  const sc = lvl.scoring || {};
  document.getElementById("cfg-formula").value = sc.formula_mode || "standard";
  document.getElementById("cfg-multiplier").value = sc.score_multiplier ?? 1.0;
  document.getElementById("cfg-pair-base").value = sc.pair_base_score ?? 10;
  document.getElementById("cfg-ten-bonus").value = sc.ten_sum_bonus ?? 2;
  document.getElementById("cfg-eq-bonus").value = sc.equal_pair_bonus ?? 0;
  document.getElementById("cfg-dist-bonus").value = sc.distance_bonus_per_cell ?? 1;
  document.getElementById("cfg-wrap-bonus").value = sc.wrap_bonus ?? 3;
  document.getElementById("cfg-row-bonus").value = sc.row_clear_bonus ?? 15;
  document.getElementById("cfg-complete-bonus").value = sc.level_complete_bonus ?? 100;
  document.getElementById("cfg-hint-penalty").value = sc.hint_penalty ?? 5;
  document.getElementById("cfg-val-weight").value = sc.value_weight ?? 0;

  hideBanner("creator-status-banner");
  hideBanner("creator-solver-check");
  renderCreatorBoard();
  renderLevelsList();
}

function readCreatorPayload() {
  const maxHintsRaw = document.getElementById("cfg-max-hints").value.trim();
  return {
    id: document.getElementById("cfg-id").value.trim(),
    name: document.getElementById("cfg-name").value.trim(),
    description: document.getElementById("cfg-desc").value.trim(),
    grid: state.creator.grid,
    max_adds: Number(document.getElementById("cfg-max-adds").value || 0),
    max_hints: maxHintsRaw === "" ? null : Number(maxHintsRaw),
    append_order: document.getElementById("cfg-append-order").value,
    append_placement: document.getElementById("cfg-append-placement").value,
    scoring: {
      formula_mode: document.getElementById("cfg-formula").value,
      score_multiplier: Number(document.getElementById("cfg-multiplier").value || 1),
      pair_base_score: Number(document.getElementById("cfg-pair-base").value || 0),
      ten_sum_bonus: Number(document.getElementById("cfg-ten-bonus").value || 0),
      equal_pair_bonus: Number(document.getElementById("cfg-eq-bonus").value || 0),
      distance_bonus_per_cell: Number(document.getElementById("cfg-dist-bonus").value || 0),
      wrap_bonus: Number(document.getElementById("cfg-wrap-bonus").value || 0),
      row_clear_bonus: Number(document.getElementById("cfg-row-bonus").value || 0),
      level_complete_bonus: Number(document.getElementById("cfg-complete-bonus").value || 0),
      hint_penalty: Number(document.getElementById("cfg-hint-penalty").value || 0),
      value_weight: Number(document.getElementById("cfg-val-weight").value || 0),
    },
  };
}

function resizeGridData(grid, targetRows, targetCols) {
  const rows = Math.max(1, Math.min(30, Number(targetRows) || 1));
  const cols = Math.max(1, Math.min(20, Number(targetCols) || 1));
  const next = [];
  for (let r = 0; r < rows; r += 1) {
    const row = [];
    for (let c = 0; c < cols; c += 1) {
      row.push(grid[r] && grid[r][c] !== undefined ? grid[r][c] : null);
    }
    next.push(row);
  }
  return next;
}

function renderCreatorBoard() {
  const g = state.creator.grid;
  const rowsEl = document.getElementById("creator-rows-input");
  const colsEl = document.getElementById("creator-cols-input");
  if (rowsEl) rowsEl.value = g.length;
  if (colsEl) colsEl.value = g[0]?.length || 1;

  const sel = state.creator.selectedCell;
  document.getElementById("creator-selected-cell").textContent = sel
    ? `Hàng ${sel[0] + 1}, Cột ${sel[1] + 1}`
    : "Chưa chọn";
  renderEditableBoard(
    "creator-board",
    state.creator.grid,
    sel,
    state.creator.highlightedCells,
    (r, c) => {
      state.creator.selectedCell = [r, c];
      renderCreatorBoard();
    }
  );
}

function mutateCreatorGrid(action) {
  const g = state.creator.grid;
  const cols = g[0]?.length || 4;
  state.creator.highlightedCells.clear();
  if (action === "add_row") {
    g.push(Array(cols).fill(null));
  } else if (action === "del_row" && g.length > 1) {
    g.pop();
    state.creator.selectedCell = null;
  } else if (action === "add_col") {
    g.forEach((row) => row.push(null));
  } else if (action === "del_col" && cols > 1) {
    g.forEach((row) => row.pop());
    state.creator.selectedCell = null;
  }
  renderCreatorBoard();
}

async function highlightCreatorPairs() {
  try {
    const payload = readCreatorPayload();
    const res = await api("/api/engine/analyze", {
      method: "POST",
      body: JSON.stringify({ grid: payload.grid, max_adds: payload.max_adds }),
    });
    state.creator.highlightedCells.clear();
    res.valid_pairs.forEach((p) => {
      state.creator.highlightedCells.add(posKey(p.pos1[0], p.pos1[1]));
      state.creator.highlightedCells.add(posKey(p.pos2[0], p.pos2[1]));
    });
    renderCreatorBoard();
    document.getElementById("creator-pairs-preview").textContent =
      `Tìm thấy ${res.valid_pair_count} cặp hợp lệ | ${res.remaining_numbers} số còn lại | ${res.empty_cells} ô trống.`;
  } catch (err) {
    showBanner("creator-status-banner", err.message, "error");
  }
}

async function saveCreatorLevel() {
  try {
    const payload = readCreatorPayload();
    let res;
    if (state.creator.editingExistingId) {
      res = await api(`/api/levels/${encodeURIComponent(state.creator.editingExistingId)}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
    } else {
      res = await api("/api/levels", {
        method: "POST",
        body: JSON.stringify(payload),
      });
    }
    await loadLevels();
    loadLevelIntoCreator(res.level);
    showBanner("creator-status-banner", `Đã lưu màn chơi '${res.level.id}' thành công!`, "success");
  } catch (err) {
    showBanner("creator-status-banner", err.message, "error");
  }
}

/* ==================== PLAYTEST SANDBOX ==================== */

function startPlaytest() {
  const payload = readCreatorPayload();
  state.playtest = {
    active: true,
    grid: payload.grid.map((r) => [...r]),
    used: payload.grid.map((r) => r.map(() => false)),
    addsUsed: 0,
    maxAdds: payload.max_adds,
    hintsUsed: 0,
    maxHints: payload.max_hints,
    appendOrder: payload.append_order || "bottom_to_top",
    appendPlacement: payload.append_placement || "after_last_number",
    score: 0,
    scoring: payload.scoring,
    selectedPos: null,
    hintedCells: new Set(),
  };
  document.getElementById("playtest-container").classList.remove("hidden");
  document.getElementById("pt-message").textContent = "Đã bắt đầu chạy thử! Hãy chọn 2 ô hợp lệ để ghép.";
  refreshPlaytestAnalysis();
}

async function refreshPlaytestAnalysis() {
  const pt = state.playtest;
  try {
    const res = await api("/api/engine/analyze", {
      method: "POST",
      body: JSON.stringify({ grid: pt.grid, adds_used: pt.addsUsed, max_adds: pt.maxAdds }),
    });
    updatePlaytestHud(res.remaining_numbers, res.valid_pair_count);
    renderPlaytestBoard();
  } catch (err) {
    document.getElementById("pt-message").textContent = err.message;
  }
}

function updatePlaytestHud(remainingCount, pairsCount) {
  const pt = state.playtest;
  document.getElementById("pt-score").textContent = pt.score;
  document.getElementById("pt-adds").textContent = `${pt.addsUsed} / ${pt.maxAdds}`;
  document.getElementById("pt-hints").textContent =
    pt.maxHints === null ? `${pt.hintsUsed}` : `${pt.hintsUsed} / ${pt.maxHints}`;
  document.getElementById("pt-remaining").textContent = remainingCount;
  document.getElementById("pt-pairs-count").textContent = pairsCount;
}

function renderPlaytestBoard() {
  const pt = state.playtest;
  renderEditableBoard(
    "pt-board",
    pt.grid,
    pt.selectedPos,
    pt.hintedCells,
    async (r, c) => {
      if (pt.grid[r][c] === null) return;
      if (!pt.selectedPos) {
        pt.selectedPos = [r, c];
        renderPlaytestBoard();
        return;
      }
      if (pt.selectedPos[0] === r && pt.selectedPos[1] === c) {
        pt.selectedPos = null;
        renderPlaytestBoard();
        return;
      }
      const p1 = pt.selectedPos;
      const p2 = [r, c];
      pt.selectedPos = null;
      pt.hintedCells.clear();
      try {
        const res = await api("/api/engine/match", {
          method: "POST",
          body: JSON.stringify({
            grid: pt.grid,
            used: pt.used,
            pos1: p1,
            pos2: p2,
            adds_used: pt.addsUsed,
            max_adds: pt.maxAdds,
            current_score: pt.score,
            scoring: pt.scoring,
          }),
        });
        pt.grid = res.grid;
        pt.used = res.used;
        pt.score = res.score;
        updatePlaytestHud(res.remaining_numbers, res.valid_pair_count);
        renderPlaytestBoard();
        if (res.board_cleared) {
          document.getElementById("pt-message").textContent =
            `CHÚC MỪNG! Đã xóa toàn bộ bảng! Điểm cuối: ${pt.score}.`;
        } else {
          document.getElementById("pt-message").textContent =
            `Ghép thành công (${res.matched_reason}, ${res.matched_directions.join(", ")}) +${res.score_info.total_delta} điểm` +
            (res.rows_cleared ? ` (xóa ${res.rows_cleared} hàng trống!)` : ".");
        }
      } catch (err) {
        renderPlaytestBoard();
        document.getElementById("pt-message").textContent = err.message;
      }
    },
    pt.used
  );
}

/* ==================== PUZZLE SOLVER & SOLUTION PLAYER ==================== */

function populateSolverLevelSelect() {
  const select = document.getElementById("solver-load-level-select");
  select.innerHTML = `<option value="">-- Nạp từ màn đã lưu --</option>`;
  state.levels.forEach((lvl) => {
    const opt = document.createElement("option");
    opt.value = lvl.id;
    opt.textContent = `${lvl.name} (${lvl.rows}×${lvl.cols})`;
    select.appendChild(opt);
  });
}

function renderSolverInputBoard() {
  const g = state.solver.grid;
  const rowsEl = document.getElementById("solver-rows-input");
  const colsEl = document.getElementById("solver-cols-input");
  if (rowsEl) rowsEl.value = g.length;
  if (colsEl) colsEl.value = g[0]?.length || 1;

  const sel = state.solver.selectedCell;
  document.getElementById("solver-selected-cell").textContent = sel
    ? `Hàng ${sel[0] + 1}, Cột ${sel[1] + 1}`
    : "Chưa chọn";
  renderEditableBoard(
    "solver-input-board",
    state.solver.grid,
    sel,
    state.solver.highlightedPairCells,
    (r, c) => {
      state.solver.selectedCell = [r, c];
      renderSolverInputBoard();
    }
  );
}

function syncSolverTextFromGrid() {
  document.getElementById("solver-text-input").value = state.solver.grid
    .map((r) => r.map((v) => (v === null ? "." : String(v))).join(""))
    .join("\n");
}

function mutateSolverGrid(action) {
  const g = state.solver.grid;
  const cols = g[0]?.length || 4;
  state.solver.highlightedPairCells.clear();
  if (action === "add_row") g.push(Array(cols).fill(null));
  else if (action === "del_row" && g.length > 1) {
    g.pop();
    state.solver.selectedCell = null;
  } else if (action === "add_col") g.forEach((row) => row.push(null));
  else if (action === "del_col" && cols > 1) {
    g.forEach((row) => row.pop());
    state.solver.selectedCell = null;
  }
  renderSolverInputBoard();
  syncSolverTextFromGrid();
}

async function analyzeSolverBoard() {
  try {
    hideBanner("solver-status-banner");
    const maxAdds = Number(document.getElementById("solver-max-adds").value || 0);
    const res = await api("/api/engine/analyze", {
      method: "POST",
      body: JSON.stringify({ grid: state.solver.grid, adds_used: 0, max_adds: maxAdds }),
    });
    document.getElementById("analysis-badge").textContent = "Đã phân tích";
    document.getElementById("st-rem").textContent = res.remaining_numbers;
    document.getElementById("st-empty").textContent = res.empty_cells;
    document.getElementById("st-pairs").textContent = res.valid_pair_count;
    document.getElementById("st-adds").textContent = res.remaining_adds;

    const dirWrap = document.getElementById("analysis-directions");
    dirWrap.innerHTML = "";
    Object.entries(res.direction_counts || {}).forEach(([dir, cnt]) => {
      const chip = document.createElement("span");
      chip.className = "pill";
      chip.textContent = `${dir}: ${cnt}`;
      dirWrap.appendChild(chip);
    });

    const pairsList = document.getElementById("analysis-pairs-list");
    pairsList.innerHTML = "";
    if (!res.valid_pairs.length) {
      pairsList.innerHTML = `<p class="muted small-note">Không có cặp hợp lệ nào. ${res.can_add_numbers ? "Có thể nhấn Thêm số." : "Không thể thêm số."}</p>`;
    } else {
      res.valid_pairs.forEach((p) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "pair-chip";
        btn.textContent = `(${p.pos1[0] + 1},${p.pos1[1] + 1}) [${p.val1}] ↔ (${p.pos2[0] + 1},${p.pos2[1] + 1}) [${p.val2}] • ${p.directions.join(", ")}`;
        btn.addEventListener("click", () => {
          state.solver.highlightedPairCells = new Set([
            posKey(p.pos1[0], p.pos1[1]),
            posKey(p.pos2[0], p.pos2[1]),
          ]);
          renderSolverInputBoard();
        });
        pairsList.appendChild(btn);
      });
    }
  } catch (err) {
    showBanner("solver-status-banner", err.message, "error");
  }
}

function setSolverLoading(isLoading) {
  const runBtn = document.getElementById("solver-run-btn");
  const analyzeBtn = document.getElementById("solver-analyze-btn");
  const loadingBox = document.getElementById("solver-loading-box");
  const badge = document.getElementById("solver-result-badge");

  if (state.solver.loadingTicker) {
    clearInterval(state.solver.loadingTicker);
    state.solver.loadingTicker = null;
  }

  if (isLoading) {
    runBtn.disabled = true;
    analyzeBtn.disabled = true;
    runBtn.innerHTML = `<span class="spinner spinner-sm" aria-hidden="true"></span>Đang tìm lời giải...`;
    badge.textContent = "Đang tìm kiếm...";
    loadingBox.classList.remove("hidden");

    const startedAt = performance.now();
    const loadingText = document.getElementById("solver-loading-text");
    loadingText.textContent = "Đang tìm lời giải... (0.0s)";
    state.solver.loadingTicker = setInterval(() => {
      const sec = ((performance.now() - startedAt) / 1000).toFixed(1);
      loadingText.textContent = `Đang tìm lời giải... (${sec}s)`;
    }, 100);
  } else {
    runBtn.disabled = false;
    analyzeBtn.disabled = false;
    runBtn.textContent = "B3. Tìm lời giải (Solve)";
    loadingBox.classList.add("hidden");
  }
}

async function runSolver(overrideGrid = null, overrideMaxAdds = null, overrideScoring = null) {
  stopAutoPlay();
  setSolverLoading(true);
  try {
    hideBanner("solver-status-banner");
    const body = {
      grid: overrideGrid || state.solver.grid,
      max_adds: overrideMaxAdds ?? Number(document.getElementById("solver-max-adds").value || 0),
      optimization_target: document.getElementById("solver-target").value,
      max_states: Number(document.getElementById("solver-max-states").value || 50000),
      timeout_seconds: Number(document.getElementById("solver-timeout").value || 5),
      append_order: document.getElementById("solver-append-order").value,
      append_placement: document.getElementById("solver-append-placement").value,
      scoring: overrideScoring || state.solver.scoring,
    };
    const result = await api("/api/solver/solve", {
      method: "POST",
      body: JSON.stringify(body),
    });
    loadSolverResultIntoPlayer(result);
    return result;
  } catch (err) {
    document.getElementById("solver-result-badge").textContent = "Lỗi tìm kiếm";
    showBanner("solver-status-banner", err.message, "error");
    return null;
  } finally {
    setSolverLoading(false);
  }
}

function loadSolverResultIntoPlayer(result) {
  state.solver.result = result;
  state.solver.playerIndex = 0;

  document.getElementById("rs-states").textContent = result.states_explored;
  document.getElementById("rs-time").textContent = `${result.elapsed_ms} ms`;
  document.getElementById("rs-steps").textContent = result.total_steps;
  document.getElementById("rs-adds").textContent = result.adds_used;
  document.getElementById("rs-score").textContent = result.final_score;
  document.getElementById("solver-result-msg").textContent = result.message;

  const badge = document.getElementById("solver-result-badge");
  badge.textContent =
    result.status === "solved"
      ? "Tìm thấy lời giải"
      : result.status === "unsolvable"
        ? "Chứng minh vô nghiệm"
        : "Đạt giới hạn tìm kiếm";

  renderTimeline();
  renderPlayerState();
}

function renderTimeline() {
  const tl = document.getElementById("pl-timeline");
  tl.innerHTML = "";
  const res = state.solver.result;
  if (!res) return;

  const startBtn = document.createElement("button");
  startBtn.type = "button";
  startBtn.className = "timeline-item" + (state.solver.playerIndex === 0 ? " active" : "");
  startBtn.textContent = "0. Trạng thái ban đầu";
  startBtn.addEventListener("click", () => {
    stopAutoPlay();
    state.solver.playerIndex = 0;
    renderPlayerState();
    renderTimeline();
  });
  tl.appendChild(startBtn);

  res.steps.forEach((step) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "timeline-item" + (state.solver.playerIndex === step.step_index ? " active" : "");
    btn.textContent =
      step.action === "match_pair"
        ? `${step.step_index}. Ghép (${step.pos1[0] + 1},${step.pos1[1] + 1})[${step.val1}] ↔ (${step.pos2[0] + 1},${step.pos2[1] + 1})[${step.val2}] (+${step.score_delta})`
        : `${step.step_index}. Thêm số [${step.appended_sequence.join("")}]`;
    btn.addEventListener("click", () => {
      stopAutoPlay();
      state.solver.playerIndex = step.step_index;
      renderPlayerState();
      renderTimeline();
    });
    tl.appendChild(btn);
  });
}

function renderPlayerState() {
  const res = state.solver.result;
  const idx = state.solver.playerIndex;
  const container = document.getElementById("pl-board");
  const summaryEl = document.getElementById("pl-step-summary");

  if (!res) {
    container.innerHTML = "";
    summaryEl.textContent = "Chưa có lời giải được nạp.";
    return;
  }

  let boardToDraw;
  let usedToDraw = null;
  const focusCells = new Set();
  if (idx === 0) {
    boardToDraw = res.initial_board;
    if (res.steps.length > 0 && res.steps[0].action === "match_pair") {
      summaryEl.textContent = `Bước 0 / ${res.total_steps}: Bảng ban đầu. Bước kế tiếp sẽ chọn (${res.steps[0].pos1[0] + 1},${res.steps[0].pos1[1] + 1}) và (${res.steps[0].pos2[0] + 1},${res.steps[0].pos2[1] + 1}).`;
      focusCells.add(posKey(res.steps[0].pos1[0], res.steps[0].pos1[1]));
      focusCells.add(posKey(res.steps[0].pos2[0], res.steps[0].pos2[1]));
    } else {
      summaryEl.textContent = `Bước 0 / ${res.total_steps}: Trạng thái ban đầu.`;
    }
  } else {
    const step = res.steps[idx - 1];
    boardToDraw = step.board_after;
    usedToDraw = step.used_after || null;
    if (step.action === "match_pair") {
      summaryEl.textContent =
        `Bước ${idx}/${res.total_steps}: Đã ghép (${step.pos1[0] + 1},${step.pos1[1] + 1}) [${step.val1}] ↔ ` +
        `(${step.pos2[0] + 1},${step.pos2[1] + 1}) [${step.val2}] | ${step.reason} (${step.directions.join(", ")}) | ` +
        `+${step.score_delta} điểm (Tổng: ${step.cumulative_score}).`;
    } else {
      let orderText = "từ dưới lên trên, nối tiếp hàng trên cùng";
      if (res.append_order === "top_to_bottom") {
        orderText = "từ trên xuống dưới, nối tiếp hàng dưới cùng";
      } else if (res.append_order === "bottom_to_top_downward") {
        orderText = "từ dưới lên trên, nối xuống cuối bảng";
      }
      summaryEl.textContent =
        `Bước ${idx}/${res.total_steps}: Đã thêm dãy [${step.appended_sequence.join(", ")}] (${orderText}).`;
    }
    if (idx < res.total_steps && res.steps[idx].action === "match_pair") {
      const nxt = res.steps[idx];
      focusCells.add(posKey(nxt.pos1[0], nxt.pos1[1]));
      focusCells.add(posKey(nxt.pos2[0], nxt.pos2[1]));
    }
  }

  container.innerHTML = "";
  if (!boardToDraw || boardToDraw.length === 0) {
    container.style.gridTemplateColumns = "1fr";
    container.innerHTML = `<div class="mini-info" style="margin:0;">Bảng đã được xóa sạch hoàn toàn! Tổng điểm: ${res.final_score}.</div>`;
    return;
  }

  const cols = boardToDraw[0].length;
  container.style.gridTemplateColumns = `repeat(${cols}, auto)`;
  boardToDraw.forEach((row, r) => {
    row.forEach((val, c) => {
      const cell = document.createElement("div");
      if (val === null) {
        if (usedToDraw?.[r]?.[c]) {
          cell.className = "cell-btn used";
          cell.textContent = "×";
        } else {
          cell.className = "cell-btn empty";
          cell.textContent = "·";
        }
      } else {
        cell.className = "cell-btn";
        cell.textContent = String(val);
      }
      if (focusCells.has(posKey(r, c))) cell.classList.add("match-focus");
      container.appendChild(cell);
    });
  });
}

function stopAutoPlay() {
  if (state.solver.autoPlayTimer) {
    clearInterval(state.solver.autoPlayTimer);
    state.solver.autoPlayTimer = null;
  }
}

function startAutoPlay() {
  stopAutoPlay();
  if (!state.solver.result || state.solver.result.total_steps === 0) return;
  const speed = Number(document.getElementById("pl-speed").value || 750);
  state.solver.autoPlayTimer = setInterval(() => {
    if (state.solver.playerIndex < state.solver.result.total_steps) {
      state.solver.playerIndex += 1;
      renderPlayerState();
      renderTimeline();
    } else {
      stopAutoPlay();
    }
  }, speed);
}

/* ==================== WIRING & INIT ==================== */

function handleCellValueInput(targetObj, renderFn, rawVal) {
  if (!targetObj.selectedCell) return;
  const [r, c] = targetObj.selectedCell;
  targetObj.grid[r][c] = rawVal === "null" || rawVal === null ? null : Number(rawVal);
  renderFn();
}

document.addEventListener("DOMContentLoaded", async () => {
  // Navigation
  document.querySelectorAll(".nav-btn").forEach((btn) =>
    btn.addEventListener("click", () => switchView(btn.dataset.view))
  );
  document.getElementById("nav-home").addEventListener("click", () => switchView("home"));
  document.getElementById("go-creator-btn").addEventListener("click", () => switchView("creator"));
  document.getElementById("go-solver-btn").addEventListener("click", () => switchView("solver"));

  // Creator controls
  const applyCreatorSize = () => {
    const r = Number(document.getElementById("creator-rows-input").value || state.creator.grid.length);
    const c = Number(document.getElementById("creator-cols-input").value || state.creator.grid[0]?.length || 4);
    state.creator.grid = resizeGridData(state.creator.grid, r, c);
    state.creator.selectedCell = null;
    state.creator.highlightedCells.clear();
    renderCreatorBoard();
  };
  document.getElementById("creator-resize-btn").addEventListener("click", applyCreatorSize);
  document.getElementById("creator-rows-input").addEventListener("change", applyCreatorSize);
  document.getElementById("creator-cols-input").addEventListener("change", applyCreatorSize);

  document.getElementById("creator-add-row").addEventListener("click", () => mutateCreatorGrid("add_row"));
  document.getElementById("creator-del-row").addEventListener("click", () => mutateCreatorGrid("del_row"));
  document.getElementById("creator-add-col").addEventListener("click", () => mutateCreatorGrid("add_col"));
  document.getElementById("creator-del-col").addEventListener("click", () => mutateCreatorGrid("del_col"));
  document.getElementById("creator-highlight-pairs-btn").addEventListener("click", highlightCreatorPairs);
  document.getElementById("creator-save-btn").addEventListener("click", saveCreatorLevel);

  document.querySelectorAll("#creator-keypad .key-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.creator.highlightedCells.clear();
      handleCellValueInput(state.creator, renderCreatorBoard, btn.dataset.val);
    });
  });

  document.getElementById("creator-new-btn").addEventListener("click", () => {
    const rows = Math.max(1, Math.min(30, Number(document.getElementById("creator-rows-input").value || 3)));
    const cols = Math.max(1, Math.min(20, Number(document.getElementById("creator-cols-input").value || 9)));
    state.creator.editingExistingId = null;
    state.creator.grid = Array.from({ length: rows }, () => Array(cols).fill(null));
    state.creator.selectedCell = [0, 0];
    state.creator.highlightedCells.clear();
    document.getElementById("cfg-id").value = `level-${Date.now().toString().slice(-4)}`;
    document.getElementById("cfg-name").value = "Màn chơi mới";
    document.getElementById("cfg-desc").value = "";
    document.getElementById("cfg-max-adds").value = 5;
    document.getElementById("cfg-max-hints").value = "";
    document.getElementById("cfg-append-order").value = "bottom_to_top";
    document.getElementById("cfg-append-placement").value = "after_last_number";
    renderCreatorBoard();
    renderLevelsList();
    hideBanner("creator-status-banner");
  });

  document.getElementById("creator-copy-btn").addEventListener("click", async () => {
    if (!state.creator.editingExistingId) {
      showBanner("creator-status-banner", "Hãy chọn và lưu màn chơi trước khi sao chép.", "warning");
      return;
    }
    try {
      const res = await api(`/api/levels/${encodeURIComponent(state.creator.editingExistingId)}/copy`, {
        method: "POST",
        body: JSON.stringify({}),
      });
      await loadLevels();
      loadLevelIntoCreator(res.level);
      showBanner("creator-status-banner", `Đã sao chép thành '${res.level.id}'.`, "success");
    } catch (err) {
      showBanner("creator-status-banner", err.message, "error");
    }
  });

  document.getElementById("creator-delete-btn").addEventListener("click", async () => {
    if (!state.creator.editingExistingId) return;
    if (!confirm(`Xác nhận xóa màn '${state.creator.editingExistingId}'?`)) return;
    try {
      await api(`/api/levels/${encodeURIComponent(state.creator.editingExistingId)}`, { method: "DELETE" });
      state.creator.editingExistingId = null;
      await loadLevels();
      if (state.levels.length) loadLevelIntoCreator(state.levels[0]);
      showBanner("creator-status-banner", "Đã xóa màn chơi.", "success");
    } catch (err) {
      showBanner("creator-status-banner", err.message, "error");
    }
  });

  document.getElementById("creator-export-btn").addEventListener("click", async () => {
    if (!state.creator.editingExistingId) {
      document.getElementById("creator-json-box").value = JSON.stringify(readCreatorPayload(), null, 2);
      return;
    }
    const res = await api(`/api/levels/${encodeURIComponent(state.creator.editingExistingId)}`);
    document.getElementById("creator-json-box").value = JSON.stringify(res.level, null, 2);
  });

  document.getElementById("creator-import-text-btn").addEventListener("click", async () => {
    try {
      const raw = document.getElementById("creator-json-box").value;
      const overwrite = document.getElementById("creator-import-overwrite").checked;
      const res = await api("/api/levels/import", {
        method: "POST",
        body: JSON.stringify({ raw_json: raw, overwrite }),
      });
      await loadLevels();
      loadLevelIntoCreator(res.level);
      showBanner("creator-status-banner", `Đã nhập màn '${res.level.id}' từ JSON.`, "success");
    } catch (err) {
      showBanner("creator-status-banner", err.message, "error");
    }
  });

  document.getElementById("creator-import-file").addEventListener("change", async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    document.getElementById("creator-json-box").value = await file.text();
    e.target.value = "";
  });

  // Playtest
  document.getElementById("creator-playtest-start-btn").addEventListener("click", startPlaytest);
  document.getElementById("pt-restart-btn").addEventListener("click", startPlaytest);
  document.getElementById("pt-append-btn").addEventListener("click", async () => {
    const pt = state.playtest;
    try {
      const res = await api("/api/engine/append", {
        method: "POST",
        body: JSON.stringify({
          grid: pt.grid,
          used: pt.used,
          adds_used: pt.addsUsed,
          max_adds: pt.maxAdds,
          current_score: pt.score,
          append_order: pt.appendOrder,
          append_placement: pt.appendPlacement,
        }),
      });
      pt.grid = res.grid;
      pt.used = res.used;
      pt.addsUsed = res.adds_used;
      pt.selectedPos = null;
      pt.hintedCells.clear();
      updatePlaytestHud(res.remaining_numbers, res.valid_pair_count);
      renderPlaytestBoard();
      let orderNote = "dưới lên trên, nối tiếp hàng trên cùng";
      if (pt.appendOrder === "top_to_bottom") orderNote = "trên xuống dưới, nối tiếp hàng dưới cùng";
      else if (pt.appendOrder === "bottom_to_top_downward") orderNote = "dưới lên trên, nối xuống cuối bảng";
      document.getElementById("pt-message").textContent =
        `Đã thêm số [${res.appended_sequence.join("")}] (${orderNote}).`;
    } catch (err) {
      document.getElementById("pt-message").textContent = err.message;
    }
  });

  document.getElementById("pt-hint-btn").addEventListener("click", async () => {
    const pt = state.playtest;
    try {
      const res = await api("/api/engine/hint", {
        method: "POST",
        body: JSON.stringify({
          grid: pt.grid,
          hints_used: pt.hintsUsed,
          max_hints: pt.maxHints,
          adds_used: pt.addsUsed,
          max_adds: pt.maxAdds,
          current_score: pt.score,
          scoring: pt.scoring,
        }),
      });
      pt.hintsUsed = res.hints_used;
      pt.score = res.score;
      pt.hintedCells.clear();
      if (res.pair) {
        pt.hintedCells.add(posKey(res.pair.pos1[0], res.pair.pos1[1]));
        pt.hintedCells.add(posKey(res.pair.pos2[0], res.pair.pos2[1]));
      }
      renderPlaytestBoard();
      updatePlaytestHud(
        pt.grid.flat().filter((x) => x !== null).length,
        document.getElementById("pt-pairs-count").textContent
      );
      document.getElementById("pt-message").textContent = res.message;
    } catch (err) {
      document.getElementById("pt-message").textContent = err.message;
    }
  });

  document.getElementById("creator-verify-solver-btn").addEventListener("click", async () => {
    const verifyBtn = document.getElementById("creator-verify-solver-btn");
    const payload = readCreatorPayload();
    verifyBtn.disabled = true;
    verifyBtn.innerHTML = `<span class="spinner spinner-sm" aria-hidden="true"></span>Đang kiểm tra...`;
    showBanner("creator-solver-check", "Đang kiểm tra khả năng giải bằng Solver...", "info");
    try {
      const res = await api("/api/solver/solve", {
        method: "POST",
        body: JSON.stringify({
          grid: payload.grid,
          max_adds: payload.max_adds,
          optimization_target: "fewest_adds",
          append_order: payload.append_order,
          append_placement: payload.append_placement,
          scoring: payload.scoring,
        }),
      });
      const kind = res.status === "solved" ? "success" : res.status === "unsolvable" ? "error" : "warning";
      showBanner(
        "creator-solver-check",
        `${res.message} (Duyệt ${res.states_explored} trạng thái trong ${res.elapsed_ms} ms).`,
        kind
      );
      if (res.status === "solved") {
        state.solver.grid = payload.grid.map((r) => [...r]);
        state.solver.scoring = payload.scoring;
        document.getElementById("solver-max-adds").value = payload.max_adds;
        document.getElementById("solver-append-order").value = payload.append_order;
        document.getElementById("solver-append-placement").value = payload.append_placement;
        renderSolverInputBoard();
        syncSolverTextFromGrid();
        loadSolverResultIntoPlayer(res);
      }
    } catch (err) {
      showBanner("creator-solver-check", err.message, "error");
    } finally {
      verifyBtn.disabled = false;
      verifyBtn.textContent = "Kiểm tra lời giải (Solver)";
    }
  });

  // Solver input tabs
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      document.getElementById(`solver-tab-${btn.dataset.inputTab}`).classList.add("active");
    });
  });

  const applySolverSize = () => {
    const r = Number(document.getElementById("solver-rows-input").value || state.solver.grid.length);
    const c = Number(document.getElementById("solver-cols-input").value || state.solver.grid[0]?.length || 4);
    state.solver.grid = resizeGridData(state.solver.grid, r, c);
    state.solver.selectedCell = null;
    state.solver.highlightedPairCells.clear();
    renderSolverInputBoard();
    syncSolverTextFromGrid();
  };
  document.getElementById("solver-resize-btn").addEventListener("click", applySolverSize);
  document.getElementById("solver-rows-input").addEventListener("change", applySolverSize);
  document.getElementById("solver-cols-input").addEventListener("change", applySolverSize);

  document.getElementById("solver-add-row").addEventListener("click", () => mutateSolverGrid("add_row"));
  document.getElementById("solver-del-row").addEventListener("click", () => mutateSolverGrid("del_row"));
  document.getElementById("solver-add-col").addEventListener("click", () => mutateSolverGrid("add_col"));
  document.getElementById("solver-del-col").addEventListener("click", () => mutateSolverGrid("del_col"));

  document.querySelectorAll("#solver-keypad .key-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.solver.highlightedPairCells.clear();
      handleCellValueInput(state.solver, renderSolverInputBoard, btn.dataset.val);
      syncSolverTextFromGrid();
    });
  });

  document.getElementById("solver-load-example-btn").addEventListener("click", () => {
    state.solver.grid = [
      [2, null, null, 3],
      [1, null, null, 4],
    ];
    document.getElementById("solver-max-adds").value = 3;
    renderSolverInputBoard();
    syncSolverTextFromGrid();
    analyzeSolverBoard();
  });

  document.getElementById("solver-load-level-select").addEventListener("change", async (e) => {
    const id = e.target.value;
    if (!id) return;
    const res = await api(`/api/levels/${encodeURIComponent(id)}`);
    const lvl = res.level;
    state.solver.grid = lvl.grid.map((r) => [...r]);
    state.solver.scoring = lvl.scoring || state.solver.scoring;
    document.getElementById("solver-max-adds").value = lvl.max_adds;
    document.getElementById("solver-append-order").value = lvl.append_order || "bottom_to_top";
    document.getElementById("solver-append-placement").value = lvl.append_placement || "after_last_number";
    renderSolverInputBoard();
    syncSolverTextFromGrid();
    analyzeSolverBoard();
  });

  document.getElementById("solver-parse-text-btn").addEventListener("click", async () => {
    try {
      const text = document.getElementById("solver-text-input").value;
      const res = await api("/api/engine/analyze", {
        method: "POST",
        body: JSON.stringify({ board_text: text }),
      });
      state.solver.grid = res.grid;
      state.solver.selectedCell = null;
      renderSolverInputBoard();
      analyzeSolverBoard();
      showBanner("solver-status-banner", "Đã nạp dữ liệu văn bản vào bảng.", "success");
    } catch (err) {
      showBanner("solver-status-banner", err.message, "error");
    }
  });

  document.getElementById("solver-parse-json-btn").addEventListener("click", async () => {
    try {
      const raw = document.getElementById("solver-json-input").value;
      const res = await api("/api/solver/parse-json", {
        method: "POST",
        body: JSON.stringify({ raw_json: raw }),
      });
      state.solver.grid = res.grid;
      state.solver.scoring = res.scoring;
      document.getElementById("solver-max-adds").value = res.max_adds;
      document.getElementById("solver-append-order").value = res.append_order || "bottom_to_top";
      document.getElementById("solver-append-placement").value = res.append_placement || "after_last_number";
      state.solver.selectedCell = null;
      renderSolverInputBoard();
      syncSolverTextFromGrid();
      analyzeSolverBoard();
      showBanner("solver-status-banner", "Đã nạp dữ liệu JSON thành công.", "success");
    } catch (err) {
      showBanner("solver-status-banner", err.message, "error");
    }
  });

  document.getElementById("solver-analyze-btn").addEventListener("click", analyzeSolverBoard);
  document.getElementById("solver-run-btn").addEventListener("click", async () => {
    await analyzeSolverBoard();
    await runSolver();
  });

  // Solution Player controls
  document.getElementById("pl-reset-btn").addEventListener("click", () => {
    stopAutoPlay();
    state.solver.playerIndex = 0;
    renderPlayerState();
    renderTimeline();
  });
  document.getElementById("pl-prev-btn").addEventListener("click", () => {
    stopAutoPlay();
    if (state.solver.playerIndex > 0) state.solver.playerIndex -= 1;
    renderPlayerState();
    renderTimeline();
  });
  document.getElementById("pl-next-btn").addEventListener("click", () => {
    stopAutoPlay();
    if (state.solver.result && state.solver.playerIndex < state.solver.result.total_steps) {
      state.solver.playerIndex += 1;
    }
    renderPlayerState();
    renderTimeline();
  });
  document.getElementById("pl-play-btn").addEventListener("click", startAutoPlay);
  document.getElementById("pl-pause-btn").addEventListener("click", stopAutoPlay);

  // Keyboard digit typing for active grid editor
  document.addEventListener("keydown", (e) => {
    if (e.target && ["INPUT", "TEXTAREA", "SELECT"].includes(e.target.tagName)) return;
    if (state.view === "creator" && state.creator.selectedCell) {
      if (e.key >= "1" && e.key <= "9") {
        handleCellValueInput(state.creator, renderCreatorBoard, e.key);
      } else if (e.key === "." || e.key === "Backspace" || e.key === "Delete") {
        handleCellValueInput(state.creator, renderCreatorBoard, "null");
      }
    } else if (state.view === "solver" && state.solver.selectedCell) {
      if (e.key >= "1" && e.key <= "9") {
        handleCellValueInput(state.solver, renderSolverInputBoard, e.key);
        syncSolverTextFromGrid();
      } else if (e.key === "." || e.key === "Backspace" || e.key === "Delete") {
        handleCellValueInput(state.solver, renderSolverInputBoard, "null");
        syncSolverTextFromGrid();
      }
    }
  });

  if (APP_BASE !== "") {
    const backLink = document.getElementById("hub-back-link");
    if (backLink) backLink.classList.remove("hidden");
  }

  // Initial load
  await loadLevels();
  if (state.levels.length > 0) {
    loadLevelIntoCreator(state.levels[0]);
  } else {
    renderCreatorBoard();
  }
  renderSolverInputBoard();
  syncSolverTextFromGrid();
  await analyzeSolverBoard();
});
