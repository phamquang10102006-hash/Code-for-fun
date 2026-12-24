/* Sudoku Studio Frontend — Phase 3 Creator (4×4, 9×9, 16×16) */

const APP_BASE = window.location.pathname.startsWith("/games/sudoku")
  ? "/games/sudoku"
  : "";

const SIZE_CONFIGS = {
  4: { size: 4, boxRows: 2, boxColumns: 2, symbols: ["1", "2", "3", "4"] },
  9: { size: 9, boxRows: 3, boxColumns: 3, symbols: ["1", "2", "3", "4", "5", "6", "7", "8", "9"] },
  16: {
    size: 16,
    boxRows: 4,
    boxColumns: 4,
    symbols: ["1", "2", "3", "4", "5", "6", "7", "8", "9", "A", "B", "C", "D", "E", "F", "G"],
  },
};

const creatorState = {
  editingId: null,
  size: 9,
  boxRows: 3,
  boxColumns: 3,
  symbols: [...SIZE_CONFIGS[9].symbols],
  grid: Array.from({ length: 9 }, () => Array(9).fill(null)),
  givens: Array.from({ length: 9 }, () => Array(9).fill(false)),
  solution: null,
  selectedCell: { r: 0, c: 0 },
  conflicts: new Set(),
  levels: [],
  allLevels: [],
};

const solverState = {
  size: 9,
  boxRows: 3,
  boxColumns: 3,
  symbols: [...SIZE_CONFIGS[9].symbols],
  grid: Array.from({ length: 9 }, () => Array(9).fill(null)),
  selectedCell: { r: 0, c: 0 },
  conflicts: new Set(),
  activeTab: "grid",
  result: null,
  selectedSolutionIdx: 0,
  previewStepIdx: null,
  loadingTicker: null,
  autoPlayTimer: null,
  abortController: null,
  activeView: "creator",
};

const playState = {
  levelId: null,
  name: "Classic 9×9",
  difficulty: "easy",
  size: 9,
  boxRows: 3,
  boxColumns: 3,
  symbols: [...SIZE_CONFIGS[9].symbols],
  puzzle: Array.from({ length: 9 }, () => Array(9).fill(null)),
  solution: null,
  hasUniqueSolution: true,
  scoreReward: { enabled: true, base: 100, noHintBonus: 20, noErrorBonus: 20, hintPenalty: 5, errorPenalty: 2 },
  playerGrid: Array.from({ length: 9 }, () => Array(9).fill(null)),
  givens: Array.from({ length: 9 }, () => Array(9).fill(false)),
  notes: Array.from({ length: 9 }, () => Array.from({ length: 9 }, () => [])),
  autoCandidates: Array.from({ length: 9 }, () => Array.from({ length: 9 }, () => [])),
  errorCells: new Set(),
  hintedCells: new Set(),
  lastHint: null,
  selectedCell: { r: 0, c: 0 },
  noteMode: false,
  showAutoCandidates: false,
  hintsUsed: 0,
  errors: 0,
  score: 0,
  completed: false,
  elapsedSeconds: 0,
  timerHandle: null,
};

function cancelSolverRequest() {
  if (solverState.abortController) {
    solverState.abortController.abort();
    solverState.abortController = null;
  }
}

function switchView(viewName) {
  if (viewName !== "solver") {
    stopSolverAutoPlay();
    cancelSolverRequest();
  }
  solverState.activeView = viewName;
  document.querySelectorAll(".view").forEach((el) => el.classList.remove("active"));
  document.getElementById(`view-${viewName}`).classList.add("active");
  document.querySelectorAll(".nav-btn[data-view]").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === viewName);
  });
  if (viewName === "play") {
    loadPlayHistory();
  }
}

function posKey(r, c) {
  return `${r},${c}`;
}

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

function showBanner(elId, message, type = "info") {
  const el = document.getElementById(elId);
  if (!el) return;
  el.textContent = message;
  el.className = `banner ${type}`;
  el.classList.remove("hidden");
}

function hideBanner(elId) {
  const el = document.getElementById(elId);
  if (el) el.classList.add("hidden");
}

function computeGridConflicts(size, boxRows, boxColumns, grid) {
  const bad = new Set();

  const checkCoords = (coords) => {
    const byVal = new Map();
    coords.forEach(([r, c]) => {
      const val = grid[r][c];
      if (!val) return;
      if (!byVal.has(val)) byVal.set(val, []);
      byVal.get(val).push([r, c]);
    });
    byVal.forEach((list) => {
      if (list.length > 1) {
        list.forEach(([r, c]) => bad.add(posKey(r, c)));
      }
    });
  };

  for (let r = 0; r < size; r += 1) checkCoords(Array.from({ length: size }, (_, c) => [r, c]));
  for (let c = 0; c < size; c += 1) checkCoords(Array.from({ length: size }, (_, r) => [r, c]));
  for (let br = 0; br < size / boxRows; br += 1) {
    for (let bc = 0; bc < size / boxColumns; bc += 1) {
      const coords = [];
      for (let dr = 0; dr < boxRows; dr += 1) {
        for (let dc = 0; dc < boxColumns; dc += 1) {
          coords.push([br * boxRows + dr, bc * boxColumns + dc]);
        }
      }
      checkCoords(coords);
    }
  }
  return bad;
}

function recomputeLocalConflicts() {
  creatorState.conflicts = computeGridConflicts(
    creatorState.size,
    creatorState.boxRows,
    creatorState.boxColumns,
    creatorState.grid
  );
}

function renderCreatorBoard() {
  recomputeLocalConflicts();
  const { size, boxRows, boxColumns, grid, givens, selectedCell, conflicts } = creatorState;

  document.querySelectorAll(".size-btn").forEach((btn) => {
    btn.classList.toggle("active", Number(btn.dataset.size) === size);
  });

  const cellPx = size === 16 ? 30 : size === 9 ? 42 : 54;
  const fontPx = size === 16 ? "0.82rem" : size === 9 ? "1.05rem" : "1.25rem";

  const wrap = document.getElementById("creator-grid-wrap");
  wrap.innerHTML = "";
  const board = document.createElement("div");
  board.className = "sudoku-board";
  board.style.gridTemplateColumns = `repeat(${size}, ${cellPx}px)`;
  board.style.setProperty("--cell-size", `${cellPx}px`);
  board.style.setProperty("--cell-font", fontPx);

  let filled = 0;
  let givenCnt = 0;

  for (let r = 0; r < size; r += 1) {
    for (let c = 0; c < size; c += 1) {
      const val = grid[r][c];
      if (val !== null) filled += 1;
      if (givens[r][c]) givenCnt += 1;

      const cell = document.createElement("div");
      cell.className = "sk-cell";
      if ((c + 1) % boxColumns === 0 && c < size - 1) cell.classList.add("box-right");
      if ((r + 1) % boxRows === 0 && r < size - 1) cell.classList.add("box-bottom");
      if (givens[r][c]) cell.classList.add("given");
      if (selectedCell && selectedCell.r === r && selectedCell.c === c) cell.classList.add("selected");
      if (conflicts.has(posKey(r, c))) cell.classList.add("conflict");
      cell.textContent = val === null ? "" : val;
      cell.addEventListener("click", () => {
        creatorState.selectedCell = { r, c };
        renderCreatorBoard();
      });
      board.appendChild(cell);
    }
  }
  wrap.appendChild(board);

  document.getElementById("cr-stat-size").textContent = `${size}×${size}`;
  document.getElementById("cr-stat-filled").textContent = filled;
  document.getElementById("cr-stat-empty").textContent = size * size - filled;
  document.getElementById("cr-stat-given").textContent = givenCnt;

  renderCreatorKeypad();
}

function renderCreatorKeypad() {
  const pad = document.getElementById("creator-keypad");
  pad.innerHTML = "";
  creatorState.symbols.forEach((sym) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "keypad-btn";
    btn.textContent = sym;
    btn.addEventListener("click", () => setCreatorCellValue(sym));
    pad.appendChild(btn);
  });
  const eraseBtn = document.createElement("button");
  eraseBtn.type = "button";
  eraseBtn.className = "keypad-btn";
  eraseBtn.style.gridColumn = "span 2";
  eraseBtn.textContent = "Xóa (null)";
  eraseBtn.addEventListener("click", () => setCreatorCellValue(null));
  pad.appendChild(eraseBtn);
}

function setCreatorCellValue(val) {
  const { r, c } = creatorState.selectedCell || { r: 0, c: 0 };
  creatorState.grid[r][c] = val;
  const autoGiven = document.getElementById("creator-auto-given").checked;
  if (val === null) {
    creatorState.givens[r][c] = false;
  } else if (autoGiven) {
    creatorState.givens[r][c] = true;
  }
  renderCreatorBoard();
}

function resetCreatorSize(newSize) {
  const cfg = SIZE_CONFIGS[newSize] || SIZE_CONFIGS[9];
  creatorState.size = cfg.size;
  creatorState.boxRows = cfg.boxRows;
  creatorState.boxColumns = cfg.boxColumns;
  creatorState.symbols = [...cfg.symbols];
  creatorState.grid = Array.from({ length: cfg.size }, () => Array(cfg.size).fill(null));
  creatorState.givens = Array.from({ length: cfg.size }, () => Array(cfg.size).fill(false));
  creatorState.solution = null;
  creatorState.selectedCell = { r: 0, c: 0 };
  hideBanner("creator-check-banner");
  renderCreatorBoard();
}

function readCreatorPayload() {
  return {
    id: document.getElementById("cfg-id").value.trim(),
    name: document.getElementById("cfg-name").value.trim(),
    description: document.getElementById("cfg-desc").value.trim(),
    size: creatorState.size,
    boxRows: creatorState.boxRows,
    boxColumns: creatorState.boxColumns,
    symbols: [...creatorState.symbols],
    puzzle: creatorState.grid.map((row) => [...row]),
    solution: creatorState.solution ? creatorState.solution.map((row) => [...row]) : null,
    difficulty: document.getElementById("cfg-difficulty").value,
    published: document.getElementById("cfg-published").value === "true",
    scoreReward: {
      enabled: document.getElementById("cfg-score-enabled").value === "true",
      base: Number(document.getElementById("cfg-score-base").value || 0),
      noHintBonus: Number(document.getElementById("cfg-score-nohint").value || 0),
      noErrorBonus: Number(document.getElementById("cfg-score-noerr").value || 0),
      hintPenalty: Number(document.getElementById("cfg-score-hintpen").value || 0),
      errorPenalty: Number(document.getElementById("cfg-score-errpen").value || 0),
    },
  };
}

async function loadLevels() {
  const query = document.getElementById("levels-search").value.trim();
  const size = document.getElementById("levels-size-filter").value;
  const difficulty = document.getElementById("levels-diff-filter").value;
  const favOnly = document.getElementById("levels-fav-only").checked;
  const params = new URLSearchParams();
  if (query) params.set("query", query);
  if (size && size !== "all") params.set("size", size);
  if (difficulty && difficulty !== "all") params.set("difficulty", difficulty);
  if (favOnly) params.set("favorite_only", "true");

  const data = await api(`/api/levels?${params.toString()}`);
  creatorState.levels = data.levels || [];
  if (!query && (size === "all" || !size) && (difficulty === "all" || !difficulty) && !favOnly) {
    creatorState.allLevels = creatorState.levels;
  } else if (!creatorState.allLevels.length) {
    const allData = await api("/api/levels");
    creatorState.allLevels = allData.levels || [];
  }
  renderLevelsList();
  populateSolverLevelSelect();
}

function populateSolverLevelSelect() {
  const sourceLevels = creatorState.allLevels.length ? creatorState.allLevels : creatorState.levels;
  const sel = document.getElementById("solver-load-level-select");
  if (sel) {
    const prev = sel.value;
    sel.innerHTML = `<option value="">-- Nạp từ màn đã lưu --</option>`;
    sourceLevels.forEach((lvl) => {
      const opt = document.createElement("option");
      opt.value = lvl.id;
      opt.textContent = `${lvl.name} (${lvl.size}×${lvl.size})`;
      sel.appendChild(opt);
    });
    if (prev && sourceLevels.some((l) => l.id === prev)) sel.value = prev;
  }

  const playSel = document.getElementById("play-level-select");
  if (playSel) {
    playSel.innerHTML = "";
    if (!sourceLevels.length) {
      const opt = document.createElement("option");
      opt.value = "";
      opt.textContent = "-- Chưa có màn chơi --";
      playSel.appendChild(opt);
    } else {
      if (playState.levelId === "__creator_custom__") {
        const opt = document.createElement("option");
        opt.value = "__creator_custom__";
        opt.textContent = `${playState.name} (Từ Creator)`;
        playSel.appendChild(opt);
      }
      sourceLevels.forEach((lvl) => {
        const opt = document.createElement("option");
        opt.value = lvl.id;
        opt.textContent = `${lvl.name} (${lvl.size}×${lvl.size})`;
        playSel.appendChild(opt);
      });
      if (playState.levelId && [...playSel.options].some((o) => o.value === playState.levelId)) {
        playSel.value = playState.levelId;
      } else {
        playSel.selectedIndex = 0;
      }
    }
  }
}

/* ==================== PLAY MODE (Phase 6) ==================== */

function formatDuration(sec) {
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

function startPlayTimer() {
  if (playState.timerHandle) clearInterval(playState.timerHandle);
  playState.timerHandle = setInterval(() => {
    if (playState.completed || solverState.activeView !== "play") return;
    playState.elapsedSeconds += 1;
    const el = document.getElementById("pl-timer");
    if (el) el.textContent = formatDuration(playState.elapsedSeconds);
  }, 1000);
}

function loadLevelIntoPlay(lvl) {
  playState.levelId = lvl.id || "__creator_custom__";
  playState.name = lvl.name || "Sudoku tùy chỉnh";
  playState.difficulty = lvl.difficulty || "custom";
  playState.size = lvl.size;
  playState.boxRows = lvl.boxRows;
  playState.boxColumns = lvl.boxColumns;
  playState.symbols = [...lvl.symbols];
  playState.puzzle = lvl.puzzle.map((r) => [...r]);
  playState.solution = lvl.solution ? lvl.solution.map((r) => [...r]) : null;
  playState.hasUniqueSolution = Boolean(lvl.hasUniqueSolution && playState.solution);
  playState.scoreReward = lvl.scoreReward || playState.scoreReward;
  populateSolverLevelSelect();
  resetPlayState();
}

function resetPlayState() {
  playState.playerGrid = playState.puzzle.map((r) => [...r]);
  playState.givens = playState.puzzle.map((r) => r.map((v) => v !== null));
  playState.notes = Array.from({ length: playState.size }, () =>
    Array.from({ length: playState.size }, () => [])
  );
  playState.errorCells = new Set();
  playState.hintedCells = new Set();
  playState.lastHint = null;
  playState.selectedCell = { r: 0, c: 0 };
  playState.hintsUsed = 0;
  playState.errors = 0;
  playState.score = 0;
  playState.completed = false;
  playState.elapsedSeconds = 0;
  document.getElementById("pl-timer").textContent = "00:00";
  document.getElementById("play-complete-actions")?.classList.add("hidden");
  document.getElementById("play-apply-hint-btn")?.classList.add("hidden");
  hideBanner("play-status-banner");
  hideBanner("play-hint-box");
  startPlayTimer();
  evaluatePlayMove(null);
}

async function requestPlayHint() {
  try {
    const res = await api("/api/play/hint", {
      method: "POST",
      body: JSON.stringify({
        size: playState.size,
        boxRows: playState.boxRows,
        boxColumns: playState.boxColumns,
        symbols: playState.symbols,
        puzzle: playState.puzzle,
        playerGrid: playState.playerGrid,
        scoreReward: playState.scoreReward,
        hintsUsed: playState.hintsUsed,
        errors: playState.errors,
      }),
    });
    playState.hintsUsed = res.hintsUsed;
    playState.lastHint = res;
    playState.hintedCells = new Set((res.affectedCells || []).map(({ r, c }) => posKey(r, c)));
    if (res.scoreBreakdown) {
      playState.score = res.scoreBreakdown.total;
      document.getElementById("pl-score").textContent = res.scoreBreakdown.total;
    }
    const kind = res.hintFound ? (res.isGuess ? "warning" : "info") : res.status === "CONTRADICTION" ? "error" : "warning";
    showBanner("play-hint-box", res.explanation, kind);
    const applyBtn = document.getElementById("play-apply-hint-btn");
    if (applyBtn) {
      applyBtn.classList.toggle("hidden", !(res.hintFound && res.value !== null && res.r !== null));
    }
    if (res.r !== null && res.c !== null) {
      playState.selectedCell = { r: res.r, c: res.c };
    }
    renderPlayBoard();
  } catch (err) {
    showBanner("play-hint-box", err.message, "error");
  }
}

async function savePlayProgress() {
  if (!playState.levelId || playState.levelId === "__creator_custom__") {
    showBanner("play-status-banner", "Hãy lưu màn chơi trước khi lưu tiến độ.", "warning");
    return;
  }
  try {
    await api(`/api/levels/${encodeURIComponent(playState.levelId)}/progress`, {
      method: "POST",
      body: JSON.stringify({
        playerGrid: playState.playerGrid,
        notes: playState.notes,
        elapsedSeconds: playState.elapsedSeconds,
        hintsUsed: playState.hintsUsed,
        errors: playState.errors,
        completed: playState.completed,
        score: playState.score,
      }),
    });
    showBanner("play-status-banner", `Đã lưu tiến độ màn '${playState.name}' riêng (không ghi đè đề gốc).`, "success");
  } catch (err) {
    showBanner("play-status-banner", err.message, "error");
  }
}

async function restorePlayProgress() {
  if (!playState.levelId || playState.levelId === "__creator_custom__") return;
  try {
    const res = await api(`/api/levels/${encodeURIComponent(playState.levelId)}/progress`);
    const prog = res.progress;
    if (!prog) {
      showBanner("play-status-banner", "Màn này chưa có tiến độ đã lưu.", "info");
      return;
    }
    if (!prog.compatible) {
      showBanner(
        "play-status-banner",
        "Cảnh báo: Đề gốc đã thay đổi kể từ lần lưu trước nên tiến độ cũ không còn tương thích!",
        "warning"
      );
      return;
    }
    playState.playerGrid = prog.playerGrid;
    playState.notes = prog.notes;
    playState.elapsedSeconds = prog.elapsedSeconds || 0;
    playState.hintsUsed = prog.hintsUsed || 0;
    playState.errors = prog.errors || 0;
    playState.completed = Boolean(prog.completed);
    document.getElementById("pl-timer").textContent = formatDuration(playState.elapsedSeconds);
    await evaluatePlayMove(null);
    showBanner("play-status-banner", "Đã khôi phục tiến độ đã lưu.", "success");
  } catch (err) {
    showBanner("play-status-banner", err.message, "error");
  }
}

async function loadPlayHistory() {
  const wrap = document.getElementById("play-history-list");
  if (!wrap) return;
  try {
    const data = await api("/api/history");
    const items = data.history || [];
    wrap.innerHTML = items.length
      ? items.slice(0, 12).map(
          (h) => `<div class="timeline-item" style="cursor:default;"><strong>${h.levelName}</strong> (${h.size}×${h.size}) • ${h.score}đ • ${formatDuration(h.elapsedSeconds)}</div>`
        ).join("")
      : `<p class="muted small-note">Chưa có lịch sử hoàn thành.</p>`;
  } catch (_) {}
}

async function playNextLevel() {
  const list = creatorState.allLevels;
  if (!list.length) return;
  const idx = list.findIndex((l) => l.id === playState.levelId);
  const target = list[idx >= 0 ? (idx + 1) % list.length : 0];
  const res = await api(`/api/levels/${encodeURIComponent(target.id)}`);
  loadLevelIntoPlay(res.level);
}

async function evaluatePlayMove(moveObj) {
  if (moveObj && playState.givens[moveObj.r]?.[moveObj.c]) {
    showBanner("play-status-banner", "Ô đề bài cố định không thể chỉnh sửa.", "warning");
    return;
  }
  const res = await api("/api/play/evaluate", {
    method: "POST",
    body: JSON.stringify({
      size: playState.size,
      boxRows: playState.boxRows,
      boxColumns: playState.boxColumns,
      symbols: playState.symbols,
      puzzle: playState.puzzle,
      solution: playState.solution,
      hasUniqueSolution: playState.hasUniqueSolution,
      scoreReward: playState.scoreReward,
      playerGrid: playState.playerGrid,
      notes: playState.notes,
      move: moveObj,
      hintsUsed: playState.hintsUsed,
      errors: playState.errors,
    }),
  });

  playState.playerGrid = res.playerGrid;
  playState.givens = res.givens;
  playState.notes = res.notes;
  playState.autoCandidates = res.autoCandidates;
  playState.errors = res.errors;
  playState.hintsUsed = res.hintsUsed;
  const wasCompleted = playState.completed;
  playState.completed = res.completed;
  playState.score = res.scoreBreakdown?.total ?? 0;
  playState.errorCells = new Set((res.errorCells || []).map(([r, c]) => posKey(r, c)));
  if (moveObj && !moveObj.is_note) {
    playState.hintedCells.clear();
    playState.lastHint = null;
    document.getElementById("play-apply-hint-btn")?.classList.add("hidden");
  }

  document.getElementById("play-level-title").textContent = `${playState.name} (${playState.size}×${playState.size})`;
  document.getElementById("pl-size").textContent = `${playState.size}×${playState.size}`;
  document.getElementById("pl-progress").textContent = `${res.progressPercent}% (${res.playerFilledCount}/${res.fillableTotal})`;
  document.getElementById("pl-errors").textContent = res.errors;
  document.getElementById("pl-score").textContent = playState.score;

  const modeNote = document.getElementById("play-validation-note");
  if (modeNote) {
    modeNote.textContent = res.hasUniqueSolution
      ? "Kiểm lỗi luôn bật (Nghiệm duy nhất): kiểm tra trùng hàng/cột/khối + khớp đáp án gốc."
      : "Kiểm lỗi luôn bật (Nhiều nghiệm / CSP): kiểm tra trùng hàng/cột/khối + khả năng giải tiếp (không ép theo 1 đáp án đơn).";
  }

  const pill = document.getElementById("play-status-pill");
  const completeBar = document.getElementById("play-complete-actions");
  if (res.completed) {
    pill.textContent = "Hoàn thành!";
    completeBar?.classList.remove("hidden");
    const sb = res.scoreBreakdown;
    const msg = sb.enabled
      ? `Điểm: ${sb.total} (Base ${sb.base} + Bonus ${sb.bonus} - Penalty ${sb.penalty}).`
      : "Chế độ không tính điểm.";
    showBanner("play-status-banner", `CHÚC MỪNG! Bạn đã hoàn thành màn '${playState.name}'! ${msg}`, "success");
    if (!wasCompleted && playState.levelId && playState.levelId !== "__creator_custom__") {
      api("/api/history", {
        method: "POST",
        body: JSON.stringify({
          levelId: playState.levelId,
          levelName: playState.name,
          size: playState.size,
          difficulty: playState.difficulty,
          elapsedSeconds: playState.elapsedSeconds,
          hintsUsed: playState.hintsUsed,
          errors: playState.errors,
          score: playState.score,
        }),
      }).then(loadPlayHistory).catch(() => {});
    }
  } else if (!res.valid) {
    pill.textContent = "Có lỗi";
    completeBar?.classList.add("hidden");
    showBanner("play-status-banner", "Phát hiện ô trùng luật Sudoku hoặc không khớp đáp án / làm đề vô nghiệm!", "error");
  } else {
    pill.textContent = "Đang chơi";
    completeBar?.classList.add("hidden");
    hideBanner("play-status-banner");
  }

  renderPlayBoard();
}

function sendPlayInputValue(val) {
  if (playState.completed) return;
  const { r, c } = playState.selectedCell || { r: 0, c: 0 };
  evaluatePlayMove({ r, c, value: val, is_note: playState.noteMode });
}

function renderPlayKeypad() {
  const pad = document.getElementById("play-keypad");
  if (!pad) return;
  pad.innerHTML = "";
  playState.symbols.forEach((sym) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "keypad-btn";
    btn.textContent = sym;
    btn.addEventListener("click", () => sendPlayInputValue(sym));
    pad.appendChild(btn);
  });
  const eraseBtn = document.createElement("button");
  eraseBtn.type = "button";
  eraseBtn.className = "keypad-btn";
  eraseBtn.style.gridColumn = "span 2";
  eraseBtn.textContent = "Xóa (null)";
  eraseBtn.addEventListener("click", () => sendPlayInputValue(null));
  pad.appendChild(eraseBtn);

  const noteBtn = document.getElementById("play-note-btn");
  if (noteBtn) {
    noteBtn.classList.toggle("note-active", playState.noteMode);
    noteBtn.textContent = playState.noteMode ? "✎ Ghi chú: BẬT" : "✎ Ghi chú: TẮT";
  }
}

function renderPlayBoard() {
  const { size, boxRows, boxColumns, playerGrid, givens, notes, autoCandidates, errorCells, selectedCell } = playState;
  const wrap = document.getElementById("play-grid-wrap");
  if (!wrap) return;
  wrap.innerHTML = "";

  const cellPx = size === 16 ? 32 : size === 9 ? 44 : 56;
  const fontPx = size === 16 ? "0.84rem" : size === 9 ? "1.08rem" : "1.28rem";
  const noteFontPx = size === 16 ? "0.42rem" : size === 9 ? "0.55rem" : "0.72rem";

  const board = document.createElement("div");
  board.className = "sudoku-board";
  board.style.gridTemplateColumns = `repeat(${size}, ${cellPx}px)`;
  board.style.setProperty("--cell-size", `${cellPx}px`);
  board.style.setProperty("--cell-font", fontPx);
  board.style.setProperty("--note-font", noteFontPx);

  const selR = selectedCell?.r ?? -1;
  const selC = selectedCell?.c ?? -1;
  const selVal = selR >= 0 && selC >= 0 ? playerGrid[selR]?.[selC] : null;
  const selBr = selR >= 0 ? Math.floor(selR / boxRows) : -1;
  const selBc = selC >= 0 ? Math.floor(selC / boxColumns) : -1;

  for (let r = 0; r < size; r += 1) {
    for (let c = 0; c < size; c += 1) {
      const val = playerGrid[r][c];
      const cell = document.createElement("div");
      cell.className = "sk-cell";
      if ((c + 1) % boxColumns === 0 && c < size - 1) cell.classList.add("box-right");
      if ((r + 1) % boxRows === 0 && r < size - 1) cell.classList.add("box-bottom");

      const inPeer =
        r === selR ||
        c === selC ||
        (Math.floor(r / boxRows) === selBr && Math.floor(c / boxColumns) === selBc);
      if (inPeer) cell.classList.add("peer-highlight");
      if (selVal !== null && val === selVal) cell.classList.add("same-symbol");
      if (givens[r][c]) cell.classList.add("given");
      if (r === selR && c === selC) cell.classList.add("selected");
      if (playState.hintedCells.has(posKey(r, c))) cell.classList.add("hint-highlight");
      if (errorCells.has(posKey(r, c))) cell.classList.add("conflict");

      if (val !== null) {
        cell.textContent = val;
      } else {
        const userNotes = notes[r]?.[c] || [];
        const autoCands = playState.showAutoCandidates ? (autoCandidates[r]?.[c] || []) : [];
        if (userNotes.length || autoCands.length) {
          cell.classList.add("notes-cell");
          const ng = document.createElement("div");
          ng.className = "sk-notes-grid";
          ng.style.gridTemplateColumns = `repeat(${boxColumns}, 1fr)`;
          const userSet = new Set(userNotes);
          const autoSet = new Set(autoCands);
          playState.symbols.forEach((sym) => {
            const sp = document.createElement("span");
            if (userSet.has(sym)) {
              sp.textContent = sym;
            } else if (autoSet.has(sym)) {
              sp.textContent = sym;
              sp.className = "cand-auto";
            }
            ng.appendChild(sp);
          });
          cell.appendChild(ng);
        }
      }

      cell.addEventListener("click", () => {
        playState.selectedCell = { r, c };
        renderPlayBoard();
      });
      board.appendChild(cell);
    }
  }
  wrap.appendChild(board);
  renderPlayKeypad();
}

/* ==================== SOLVER UI (Phase 5) ==================== */

function resetSolverSize(newSize) {
  const cfg = SIZE_CONFIGS[newSize] || SIZE_CONFIGS[9];
  solverState.size = cfg.size;
  solverState.boxRows = cfg.boxRows;
  solverState.boxColumns = cfg.boxColumns;
  solverState.symbols = [...cfg.symbols];
  solverState.grid = Array.from({ length: cfg.size }, () => Array(cfg.size).fill(null));
  solverState.selectedCell = { r: 0, c: 0 };
  solverState.result = null;
  solverState.previewStepIdx = null;
  hideBanner("solver-status-banner");
  syncSolverTextAndJsonFromGrid();
  renderSolverBoards();
}

function syncSolverTextAndJsonFromGrid() {
  const textLines = solverState.grid.map((row) =>
    row.map((v) => (v === null ? "0" : v)).join(solverState.size === 16 ? " " : "")
  );
  const txtEl = document.getElementById("solver-text-input");
  if (txtEl) txtEl.value = textLines.join("\n");

  const jsonEl = document.getElementById("solver-json-input");
  if (jsonEl) {
    jsonEl.value = JSON.stringify(
      {
        size: solverState.size,
        boxRows: solverState.boxRows,
        boxColumns: solverState.boxColumns,
        symbols: solverState.symbols,
        grid: solverState.grid,
      },
      null,
      2
    );
  }
}

function setSolverCellValue(val) {
  const { r, c } = solverState.selectedCell || { r: 0, c: 0 };
  solverState.grid[r][c] = val;
  solverState.result = null;
  solverState.previewStepIdx = null;
  syncSolverTextAndJsonFromGrid();
  renderSolverBoards();
}

function renderSolverKeypad() {
  const pad = document.getElementById("solver-keypad");
  if (!pad) return;
  pad.innerHTML = "";
  solverState.symbols.forEach((sym) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "keypad-btn";
    btn.textContent = sym;
    btn.addEventListener("click", () => setSolverCellValue(sym));
    pad.appendChild(btn);
  });
  const eraseBtn = document.createElement("button");
  eraseBtn.type = "button";
  eraseBtn.className = "keypad-btn";
  eraseBtn.style.gridColumn = "span 2";
  eraseBtn.textContent = "Xóa (null)";
  eraseBtn.addEventListener("click", () => setSolverCellValue(null));
  pad.appendChild(eraseBtn);
}

function renderSolverBoards() {
  const { size, boxRows, boxColumns, grid, selectedCell, result, selectedSolutionIdx, previewStepIdx } = solverState;
  solverState.conflicts = computeGridConflicts(size, boxRows, boxColumns, grid);
  document.getElementById("sv-size").textContent = `${size}×${size}`;

  document.querySelectorAll(".solver-size-btn").forEach((btn) => {
    btn.classList.toggle("active", Number(btn.dataset.solverSize) === size);
  });

  // 1. Input editable grid
  const inCellPx = size === 16 ? 24 : size === 9 ? 34 : 46;
  const inFontPx = size === 16 ? "0.72rem" : size === 9 ? "0.92rem" : "1.12rem";
  const inWrap = document.getElementById("solver-input-grid-wrap");
  if (inWrap) {
    inWrap.innerHTML = "";
    const board = document.createElement("div");
    board.className = "sudoku-board";
    board.style.gridTemplateColumns = `repeat(${size}, ${inCellPx}px)`;
    board.style.setProperty("--cell-size", `${inCellPx}px`);
    board.style.setProperty("--cell-font", inFontPx);

    for (let r = 0; r < size; r += 1) {
      for (let c = 0; c < size; c += 1) {
        const val = grid[r][c];
        const cell = document.createElement("div");
        cell.className = "sk-cell";
        if (val !== null) cell.classList.add("given");
        if ((c + 1) % boxColumns === 0 && c < size - 1) cell.classList.add("box-right");
        if ((r + 1) % boxRows === 0 && r < size - 1) cell.classList.add("box-bottom");
        if (selectedCell && selectedCell.r === r && selectedCell.c === c) cell.classList.add("selected");
        if (solverState.conflicts.has(posKey(r, c))) cell.classList.add("conflict");
        cell.textContent = val === null ? "" : val;
        cell.addEventListener("click", () => {
          solverState.selectedCell = { r, c };
          renderSolverBoards();
        });
        board.appendChild(cell);
      }
    }
    inWrap.appendChild(board);
  }
  renderSolverKeypad();

  // 2. Result display grid (solution or step preview or current input)
  const outWrap = document.getElementById("solver-result-grid-wrap");
  if (!outWrap) return;
  outWrap.innerHTML = "";
  const outCellPx = size === 16 ? 26 : size === 9 ? 38 : 50;
  const outFontPx = size === 16 ? "0.78rem" : size === 9 ? "1rem" : "1.18rem";

  const displayGrid =
    previewStepIdx !== null && result?.steps?.[previewStepIdx]
      ? result.steps[previewStepIdx].boardStateAfterStep
      : result?.solutions?.[selectedSolutionIdx] || grid;

  const outBoard = document.createElement("div");
  outBoard.className = "sudoku-board";
  outBoard.style.gridTemplateColumns = `repeat(${size}, ${outCellPx}px)`;
  outBoard.style.setProperty("--cell-size", `${outCellPx}px`);
  outBoard.style.setProperty("--cell-font", outFontPx);

  const highlightSet = new Set();
  if (previewStepIdx !== null && result?.steps?.[previewStepIdx]) {
    (result.steps[previewStepIdx].affectedCells || []).forEach(({ r, c }) => highlightSet.add(posKey(r, c)));
  }

  for (let r = 0; r < size; r += 1) {
    for (let c = 0; c < size; c += 1) {
      const orig = grid[r][c];
      const val = displayGrid[r]?.[c] ?? null;
      const cell = document.createElement("div");
      cell.className = "sk-cell";
      if ((c + 1) % boxColumns === 0 && c < size - 1) cell.classList.add("box-right");
      if ((r + 1) % boxRows === 0 && r < size - 1) cell.classList.add("box-bottom");
      if (orig !== null) cell.classList.add("given");
      else if (val !== null) cell.classList.add("solved-fill");
      if (highlightSet.has(posKey(r, c))) cell.classList.add("selected");
      cell.textContent = val === null ? "" : val;
      outBoard.appendChild(cell);
    }
  }
  outWrap.appendChild(outBoard);
}

function setSolverLoading(isLoading) {
  const btn = document.getElementById("solver-run-btn");
  const box = document.getElementById("solver-loading-box");
  const badge = document.getElementById("solver-status-badge");
  if (solverState.loadingTicker) {
    clearInterval(solverState.loadingTicker);
    solverState.loadingTicker = null;
  }
  if (isLoading) {
    btn.disabled = true;
    box.classList.remove("hidden");
    badge.textContent = "Đang giải...";
    const t0 = performance.now();
    const txt = document.getElementById("solver-loading-text");
    txt.textContent = "Đang giải Sudoku... (0.0s)";
    solverState.loadingTicker = setInterval(() => {
      txt.textContent = `Đang giải Sudoku... (${((performance.now() - t0) / 1000).toFixed(1)}s)`;
    }, 100);
  } else {
    btn.disabled = false;
    box.classList.add("hidden");
  }
}

function stopSolverAutoPlay() {
  if (solverState.autoPlayTimer) {
    clearInterval(solverState.autoPlayTimer);
    solverState.autoPlayTimer = null;
  }
}

function updateSolutionPlayerUI() {
  const steps = solverState.result?.steps || [];
  const summary = document.getElementById("solver-steps-summary");
  const candBox = document.getElementById("sp-candidate-changes");
  const stepsWrap = document.getElementById("solver-steps-list");

  if (!steps.length) {
    if (candBox) candBox.classList.add("hidden");
    return;
  }

  const idx = solverState.previewStepIdx;
  if (stepsWrap) {
    stepsWrap.querySelectorAll("button").forEach((b, j) => b.classList.toggle("active", j === idx));
  }

  if (idx === null || idx < 0 || idx >= steps.length) {
    summary.textContent = `Tổng ${steps.length} bước (${solverState.result.usedBacktracking ? "Có dùng Backtracking MRV" : "Thuần suy luận logic"}). Kỹ thuật: ${(solverState.result.requiredTechniques || []).join(", ") || "-"}`;
    if (candBox) candBox.classList.add("hidden");
    return;
  }

  const st = steps[idx];
  const tag = st.isContradiction ? "Mâu thuẫn quay lui" : st.isGuess ? "Giả thiết Backtracking" : "Suy luận chắc chắn";
  summary.textContent = `Bước ${idx + 1}/${steps.length} [${tag} • ${st.technique}]: ${st.explanation}`;

  if (candBox) {
    const ch = st.candidateChanges || [];
    if (ch.length) {
      candBox.classList.remove("hidden");
      const preview = ch.slice(0, 6).map(
        (item) => `(${item.r + 1},${item.c + 1}): {${item.before.join(",")}} → {${item.after.join(",")}}`
      ).join(" • ");
      candBox.textContent = `Thay đổi ứng viên: ${preview}${ch.length > 6 ? ` (+${ch.length - 6} ô)` : ""}`;
    } else {
      candBox.classList.add("hidden");
    }
  }
}

function startSolverAutoPlay() {
  stopSolverAutoPlay();
  const steps = solverState.result?.steps || [];
  if (!steps.length) return;
  if (solverState.previewStepIdx === null || solverState.previewStepIdx >= steps.length - 1) {
    solverState.previewStepIdx = 0;
    updateSolutionPlayerUI();
    renderSolverBoards();
  }
  const speed = Number(document.getElementById("sp-speed")?.value || 700);
  solverState.autoPlayTimer = setInterval(() => {
    const total = solverState.result?.steps?.length || 0;
    if (!total || solverState.previewStepIdx >= total - 1) {
      stopSolverAutoPlay();
      return;
    }
    solverState.previewStepIdx += 1;
    updateSolutionPlayerUI();
    renderSolverBoards();
  }, speed);
}

function renderSolverResult(res) {
  stopSolverAutoPlay();
  solverState.result = res;
  solverState.selectedSolutionIdx = 0;
  solverState.previewStepIdx = null;

  document.getElementById("sv-status").textContent = res.status;
  document.getElementById("sv-sol-count").textContent = res.solutionsCount;
  document.getElementById("sv-states").textContent = res.statesExplored;
  document.getElementById("sv-time").textContent = `${res.elapsedMs} ms`;
  document.getElementById("solver-status-badge").textContent = res.status;

  const kind =
    res.status === "UNIQUE_SOLUTION"
      ? "success"
      : res.status === "MULTIPLE_SOLUTIONS" || res.status === "SEARCH_LIMIT_REACHED"
        ? "warning"
        : "error";
  showBanner("solver-status-banner", `[${res.status}] ${res.message}`, kind);

  const tabs = document.getElementById("solver-solution-tabs");
  tabs.innerHTML = "";
  if (res.solutions?.length > 1) {
    tabs.classList.remove("hidden");
    res.solutions.forEach((_, idx) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "btn btn-sm " + (idx === 0 ? "btn-primary" : "");
      b.textContent = `Nghiệm ${idx + 1}`;
      b.addEventListener("click", () => {
        stopSolverAutoPlay();
        solverState.selectedSolutionIdx = idx;
        solverState.previewStepIdx = null;
        tabs.querySelectorAll("button").forEach((x, j) => {
          x.className = "btn btn-sm " + (j === idx ? "btn-primary" : "");
        });
        updateSolutionPlayerUI();
        renderSolverBoards();
      });
      tabs.appendChild(b);
    });
  } else {
    tabs.classList.add("hidden");
  }

  const stepsWrap = document.getElementById("solver-steps-list");
  const summary = document.getElementById("solver-steps-summary");
  stepsWrap.innerHTML = "";
  const steps = res.steps || [];
  if (!steps.length) {
    summary.textContent = "Không có lịch sử bước suy luận thực tế từ Solver cho kết quả này.";
    document.getElementById("sp-candidate-changes")?.classList.add("hidden");
  } else {
    steps.forEach((st, idx) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "timeline-item";
      const tag = st.isContradiction ? "Mâu thuẫn" : st.isGuess ? "Giả thiết" : "Chắc chắn";
      b.textContent = `#${st.stepNumber} [${tag} • ${st.technique}] ${st.explanation}`;
      b.addEventListener("click", () => {
        stopSolverAutoPlay();
        solverState.previewStepIdx = idx;
        updateSolutionPlayerUI();
        renderSolverBoards();
      });
      stepsWrap.appendChild(b);
    });
    updateSolutionPlayerUI();
  }
  renderSolverBoards();
}

function renderLevelsList() {
  const wrap = document.getElementById("levels-list");
  wrap.innerHTML = "";
  if (!creatorState.levels.length) {
    wrap.innerHTML = `<p class="muted small-note">Chưa có màn phù hợp.</p>`;
    return;
  }
  creatorState.levels.forEach((lvl) => {
    const item = document.createElement("div");
    item.className = "level-item" + (creatorState.editingId === lvl.id ? " active" : "");

    const row = document.createElement("div");
    row.style.cssText = "display:flex;justify-content:space-between;align-items:center;gap:6px;";
    const strong = document.createElement("strong");
    strong.textContent = lvl.name;
    const fav = document.createElement("button");
    fav.type = "button";
    fav.className = "btn btn-sm";
    fav.style.cssText = "padding:2px 7px;";
    fav.textContent = lvl.isFavorite ? "★" : "☆";
    fav.addEventListener("click", async (ev) => {
      ev.stopPropagation();
      await api(`/api/levels/${encodeURIComponent(lvl.id)}/favorite`, { method: "POST" });
      await loadLevels();
    });
    row.appendChild(strong);
    row.appendChild(fav);

    const meta = document.createElement("small");
    meta.textContent = `${lvl.id} • ${lvl.size}×${lvl.size} • ${lvl.difficulty} • trống ${lvl.emptyCellCount}`;
    item.appendChild(row);
    item.appendChild(meta);
    item.addEventListener("click", () => loadLevelIntoCreator(lvl));
    wrap.appendChild(item);
  });
}

function loadLevelIntoCreator(lvl) {
  creatorState.editingId = lvl.id;
  creatorState.size = lvl.size;
  creatorState.boxRows = lvl.boxRows;
  creatorState.boxColumns = lvl.boxColumns;
  creatorState.symbols = [...lvl.symbols];
  creatorState.grid = lvl.puzzle.map((row) => [...row]);
  creatorState.givens = lvl.puzzle.map((row) => row.map((v) => v !== null));
  creatorState.solution = lvl.solution ? lvl.solution.map((row) => [...row]) : null;
  creatorState.selectedCell = { r: 0, c: 0 };

  document.getElementById("cfg-id").value = lvl.id;
  document.getElementById("cfg-name").value = lvl.name;
  document.getElementById("cfg-desc").value = lvl.description || "";
  document.getElementById("cfg-difficulty").value = lvl.difficulty || "easy";
  document.getElementById("cfg-published").value = String(lvl.published !== false);

  const sc = lvl.scoreReward || {};
  document.getElementById("cfg-score-enabled").value = String(sc.enabled ?? true);
  document.getElementById("cfg-score-base").value = sc.base ?? 100;
  document.getElementById("cfg-score-nohint").value = sc.noHintBonus ?? 20;
  document.getElementById("cfg-score-noerr").value = sc.noErrorBonus ?? 20;
  document.getElementById("cfg-score-hintpen").value = sc.hintPenalty ?? 5;
  document.getElementById("cfg-score-errpen").value = sc.errorPenalty ?? 2;

  hideBanner("creator-status-banner");
  hideBanner("creator-check-banner");
  renderCreatorBoard();
  renderLevelsList();
}

document.addEventListener("DOMContentLoaded", async () => {
  if (APP_BASE !== "") {
    document.getElementById("hub-back-link")?.classList.remove("hidden");
  }

  document.querySelectorAll(".size-btn").forEach((btn) => {
    btn.addEventListener("click", () => resetCreatorSize(Number(btn.dataset.size)));
  });

  document.getElementById("creator-toggle-given-btn").addEventListener("click", () => {
    const { r, c } = creatorState.selectedCell || { r: 0, c: 0 };
    if (creatorState.grid[r][c] === null) return;
    creatorState.givens[r][c] = !creatorState.givens[r][c];
    renderCreatorBoard();
  });

  document.getElementById("creator-clear-cell-btn").addEventListener("click", () => setCreatorCellValue(null));

  document.getElementById("creator-clear-board-btn").addEventListener("click", () => {
    resetCreatorSize(creatorState.size);
  });

  document.getElementById("creator-gen-sol-btn").addEventListener("click", async () => {
    try {
      const res = await api("/api/creator/generate-solution", {
        method: "POST",
        body: JSON.stringify({
          size: creatorState.size,
          boxRows: creatorState.boxRows,
          boxColumns: creatorState.boxColumns,
          symbols: creatorState.symbols,
        }),
      });
      creatorState.solution = res.solution;
      creatorState.grid = res.solution.map((row) => [...row]);
      creatorState.givens = res.solution.map((row) => row.map(() => false));
      renderCreatorBoard();
      showBanner("creator-status-banner", `Đã sinh lời giải hợp lệ ${creatorState.size}×${creatorState.size}.`, "success");
    } catch (err) {
      showBanner("creator-status-banner", err.message, "error");
    }
  });

  document.getElementById("creator-gen-puzzle-btn").addEventListener("click", async () => {
    showBanner("creator-status-banner", "Đang tạo đề và kiểm tra tính duy nhất của nghiệm...", "info");
    try {
      const filledComplete = creatorState.grid.every((row) => row.every((v) => v !== null)) && creatorState.conflicts.size === 0;
      const diff = document.getElementById("creator-target-difficulty").value;
      const res = await api("/api/creator/generate-puzzle", {
        method: "POST",
        body: JSON.stringify({
          size: creatorState.size,
          boxRows: creatorState.boxRows,
          boxColumns: creatorState.boxColumns,
          symbols: creatorState.symbols,
          difficulty: diff,
          source_solution: filledComplete ? creatorState.grid : null,
          require_unique: true,
        }),
      });
      creatorState.grid = res.puzzle.map((row) => [...row]);
      creatorState.givens = res.puzzle.map((row) => row.map((v) => v !== null));
      creatorState.solution = res.solution;
      document.getElementById("cfg-difficulty").value = res.difficulty;
      renderCreatorBoard();
      showBanner(
        "creator-status-banner",
        `Đã tạo đề ${res.size}×${res.size} (trống ${res.emptyCellCount} ô, độ khó: ${res.difficulty}, kỹ thuật: ${res.requiredTechniques.join(", ") || "N/A"}, ${res.elapsedMs} ms).`,
        "success"
      );
    } catch (err) {
      showBanner("creator-status-banner", err.message, "error");
    }
  });

  document.getElementById("creator-check-btn").addEventListener("click", async () => {
    showBanner("creator-check-banner", "Đang kiểm tra hợp lệ, số nghiệm và phân tích độ khó...", "info");
    try {
      const res = await api("/api/creator/validate-and-analyze", {
        method: "POST",
        body: JSON.stringify({
          size: creatorState.size,
          boxRows: creatorState.boxRows,
          boxColumns: creatorState.boxColumns,
          symbols: creatorState.symbols,
          grid: creatorState.grid,
        }),
      });
      document.getElementById("ca-status").textContent = res.solverStatus || res.status;
      document.getElementById("ca-solutions").textContent = res.solutionsCount ?? "-";
      document.getElementById("ca-difficulty").textContent = res.difficulty || "-";
      document.getElementById("ca-techniques").textContent = (res.requiredTechniques || []).join(", ") || "-";

      if (res.hasUniqueSolution && res.solutions?.length === 1) {
        creatorState.solution = res.solutions[0];
      }
      const kind = res.valid && res.hasUniqueSolution ? "success" : res.valid ? "warning" : "error";
      showBanner("creator-check-banner", `[${res.solverStatus || res.status}] ${res.message}`, kind);
    } catch (err) {
      showBanner("creator-check-banner", err.message, "error");
    }
  });

  document.getElementById("creator-new-btn").addEventListener("click", () => {
    creatorState.editingId = null;
    resetCreatorSize(creatorState.size);
    document.getElementById("cfg-id").value = `sudoku-${creatorState.size}x${creatorState.size}-${Date.now().toString().slice(-4)}`;
    document.getElementById("cfg-name").value = `Sudoku ${creatorState.size}×${creatorState.size} mới`;
    document.getElementById("cfg-desc").value = "";
    renderLevelsList();
  });

  document.getElementById("creator-save-btn").addEventListener("click", async () => {
    try {
      const payload = readCreatorPayload();
      const res = creatorState.editingId
        ? await api(`/api/levels/${encodeURIComponent(creatorState.editingId)}`, {
            method: "PUT",
            body: JSON.stringify(payload),
          })
        : await api("/api/levels", {
            method: "POST",
            body: JSON.stringify(payload),
          });
      await loadLevels();
      loadLevelIntoCreator(res.level);
      showBanner("creator-status-banner", `Đã lưu màn '${res.level.id}'.`, "success");
    } catch (err) {
      showBanner("creator-status-banner", err.message, "error");
    }
  });

  document.getElementById("creator-copy-btn").addEventListener("click", async () => {
    if (!creatorState.editingId) return;
    try {
      const res = await api(`/api/levels/${encodeURIComponent(creatorState.editingId)}/copy`, {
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
    if (!creatorState.editingId) return;
    if (!confirm(`Xác nhận xóa màn '${creatorState.editingId}'?`)) return;
    try {
      await api(`/api/levels/${encodeURIComponent(creatorState.editingId)}`, { method: "DELETE" });
      creatorState.editingId = null;
      await loadLevels();
      if (creatorState.levels.length) loadLevelIntoCreator(creatorState.levels[0]);
      showBanner("creator-status-banner", "Đã xóa màn chơi.", "success");
    } catch (err) {
      showBanner("creator-status-banner", err.message, "error");
    }
  });

  document.getElementById("creator-export-btn").addEventListener("click", () => {
    document.getElementById("creator-json-box").value = JSON.stringify(readCreatorPayload(), null, 2);
  });

  document.getElementById("creator-export-all-btn").addEventListener("click", async () => {
    const res = await fetch(`${APP_BASE}/api/levels/export-all`);
    document.getElementById("creator-json-box").value = await res.text();
  });

  document.getElementById("creator-import-btn").addEventListener("click", async () => {
    try {
      const raw = document.getElementById("creator-json-box").value;
      const overwrite = document.getElementById("creator-import-overwrite").checked;
      const res = await api("/api/levels/import", {
        method: "POST",
        body: JSON.stringify({ raw_json: raw, overwrite }),
      });
      await loadLevels();
      if (res.levels?.length) loadLevelIntoCreator(res.levels[0]);
      showBanner("creator-status-banner", `Đã nhập ${res.imported_count} màn chơi.`, "success");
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

  // Top navigation switching
  document.querySelectorAll(".nav-btn[data-view]").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (!btn.disabled) switchView(btn.dataset.view);
    });
  });

  // Solver UI Tabs & Actions (Phase 5)
  document.querySelectorAll(".solver-size-btn").forEach((btn) => {
    btn.addEventListener("click", () => resetSolverSize(Number(btn.dataset.solverSize)));
  });

  document.getElementById("solver-clear-btn").addEventListener("click", () => resetSolverSize(solverState.size));

  document.querySelectorAll("[data-solver-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      solverState.activeTab = btn.dataset.solverTab;
      document.querySelectorAll("[data-solver-tab]").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll("#view-solver .tab-panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      document.getElementById(`solver-tab-${solverState.activeTab}`).classList.add("active");
      if (solverState.activeTab !== "grid") syncSolverTextAndJsonFromGrid();
    });
  });

  document.getElementById("solver-from-creator-btn").addEventListener("click", () => {
    solverState.size = creatorState.size;
    solverState.boxRows = creatorState.boxRows;
    solverState.boxColumns = creatorState.boxColumns;
    solverState.symbols = [...creatorState.symbols];
    solverState.grid = creatorState.grid.map((row) => [...row]);
    solverState.result = null;
    solverState.previewStepIdx = null;
    syncSolverTextAndJsonFromGrid();
    renderSolverBoards();
    showBanner("solver-status-banner", `Đã nạp bảng ${solverState.size}×${solverState.size} từ Creator.`, "info");
  });

  document.getElementById("solver-load-level-select").addEventListener("change", async (e) => {
    const id = e.target.value;
    if (!id) return;
    const res = await api(`/api/levels/${encodeURIComponent(id)}`);
    const lvl = res.level;
    solverState.size = lvl.size;
    solverState.boxRows = lvl.boxRows;
    solverState.boxColumns = lvl.boxColumns;
    solverState.symbols = [...lvl.symbols];
    solverState.grid = lvl.puzzle.map((row) => [...row]);
    solverState.result = null;
    solverState.previewStepIdx = null;
    syncSolverTextAndJsonFromGrid();
    renderSolverBoards();
    showBanner("solver-status-banner", `Đã nạp màn '${lvl.name}'.`, "info");
  });

  document.getElementById("solver-parse-text-btn").addEventListener("click", async () => {
    try {
      const parsed = await api("/api/solver/parse-text", {
        method: "POST",
        body: JSON.stringify({ text: document.getElementById("solver-text-input").value, compat: true }),
      });
      solverState.size = parsed.size;
      solverState.boxRows = parsed.boxRows;
      solverState.boxColumns = parsed.boxColumns;
      solverState.symbols = parsed.symbols;
      solverState.grid = parsed.grid;
      solverState.result = null;
      solverState.previewStepIdx = null;
      syncSolverTextAndJsonFromGrid();
      renderSolverBoards();
      showBanner("solver-status-banner", `Nạp Text ${parsed.size}×${parsed.size} thành công.`, "success");
    } catch (err) {
      showBanner("solver-status-banner", err.message, "error");
    }
  });

  document.getElementById("solver-parse-json-btn").addEventListener("click", async () => {
    try {
      const parsed = await api("/api/solver/parse-json", {
        method: "POST",
        body: JSON.stringify({ raw_json: document.getElementById("solver-json-input").value, compat: true }),
      });
      solverState.size = parsed.size;
      solverState.boxRows = parsed.boxRows;
      solverState.boxColumns = parsed.boxColumns;
      solverState.symbols = parsed.symbols;
      solverState.grid = parsed.grid;
      solverState.result = null;
      solverState.previewStepIdx = null;
      syncSolverTextAndJsonFromGrid();
      renderSolverBoards();
      showBanner("solver-status-banner", `Nạp JSON ${parsed.size}×${parsed.size} thành công.`, "success");
    } catch (err) {
      showBanner("solver-status-banner", err.message, "error");
    }
  });

  document.getElementById("solver-sync-json-btn").addEventListener("click", syncSolverTextAndJsonFromGrid);

  document.getElementById("solver-edit-mode-btn").addEventListener("click", () => {
    cancelSolverRequest();
    solverState.result = null;
    solverState.previewStepIdx = null;
    document.getElementById("solver-solution-tabs").classList.add("hidden");
    document.getElementById("solver-steps-list").innerHTML = "";
    document.getElementById("solver-steps-summary").textContent = "Chỉnh sửa đề ở bảng bên trái rồi bấm Giải Sudoku.";
    hideBanner("solver-status-banner");
    renderSolverBoards();
  });

  window.addEventListener("pagehide", cancelSolverRequest);

  document.getElementById("solver-run-btn").addEventListener("click", async () => {
    cancelSolverRequest();
    solverState.abortController = new AbortController();
    setSolverLoading(true);
    try {
      const payload = {
        max_states: Number(document.getElementById("solver-max-states").value || 50000),
        timeout_seconds: Number(document.getElementById("solver-timeout").value || 5),
        max_solutions: Number(document.getElementById("solver-max-solutions").value || 2),
        record_steps: true,
        compat: true,
      };
      if (solverState.activeTab === "text") {
        payload.board_text = document.getElementById("solver-text-input").value;
      } else if (solverState.activeTab === "json") {
        payload.raw_json = document.getElementById("solver-json-input").value;
      } else {
        payload.size = solverState.size;
        payload.boxRows = solverState.boxRows;
        payload.boxColumns = solverState.boxColumns;
        payload.symbols = solverState.symbols;
        payload.grid = solverState.grid;
      }
      const res = await api("/api/solver/solve", {
        method: "POST",
        body: JSON.stringify(payload),
        signal: solverState.abortController.signal,
      });
      renderSolverResult(res);
    } catch (err) {
      if (err?.name === "AbortError") {
        document.getElementById("solver-status-badge").textContent = "Đã hủy";
        return;
      }
      document.getElementById("solver-status-badge").textContent = "INVALID_INPUT";
      showBanner("solver-status-banner", err.message, "error");
    } finally {
      solverState.abortController = null;
      setSolverLoading(false);
    }
  });

  syncSolverTextAndJsonFromGrid();
  renderSolverBoards();

  // Play UI Controls (Phase 6)
  document.getElementById("play-level-select").addEventListener("change", async (e) => {
    const id = e.target.value;
    if (!id || id === "__creator_custom__") return;
    const res = await api(`/api/levels/${encodeURIComponent(id)}`);
    loadLevelIntoPlay(res.level);
  });

  document.getElementById("play-from-creator-btn").addEventListener("click", () => {
    const payload = readCreatorPayload();
    loadLevelIntoPlay({
      ...payload,
      id: "__creator_custom__",
      name: payload.name || `Creator ${payload.size}×${payload.size}`,
      hasUniqueSolution: Boolean(payload.solution),
    });
  });

  document.getElementById("play-note-mode-toggle").addEventListener("change", (e) => {
    playState.noteMode = e.target.checked;
    renderPlayKeypad();
  });
  document.getElementById("play-note-btn").addEventListener("click", () => {
    playState.noteMode = !playState.noteMode;
    document.getElementById("play-note-mode-toggle").checked = playState.noteMode;
    renderPlayKeypad();
  });
  document.getElementById("play-show-candidates-toggle").addEventListener("change", (e) => {
    playState.showAutoCandidates = e.target.checked;
    renderPlayBoard();
  });
  document.getElementById("play-restart-btn").addEventListener("click", resetPlayState);
  document.getElementById("play-next-level-btn").addEventListener("click", playNextLevel);
  document.getElementById("play-banner-next-btn").addEventListener("click", playNextLevel);
  document.getElementById("play-banner-replay-btn").addEventListener("click", resetPlayState);
  document.getElementById("play-hint-btn").addEventListener("click", requestPlayHint);
  document.getElementById("play-apply-hint-btn").addEventListener("click", () => {
    const h = playState.lastHint;
    if (h && h.hintFound && h.value !== null && h.r !== null && h.c !== null) {
      evaluatePlayMove({ r: h.r, c: h.c, value: h.value, is_note: false });
    }
  });
  document.getElementById("play-save-progress-btn").addEventListener("click", savePlayProgress);
  document.getElementById("play-load-progress-btn").addEventListener("click", restorePlayProgress);

  // Solution Player buttons (Phase 7)
  document.getElementById("sp-reset-btn").addEventListener("click", () => {
    stopSolverAutoPlay();
    if (!solverState.result?.steps?.length) return;
    solverState.previewStepIdx = null;
    updateSolutionPlayerUI();
    renderSolverBoards();
  });
  document.getElementById("sp-prev-btn").addEventListener("click", () => {
    stopSolverAutoPlay();
    const steps = solverState.result?.steps || [];
    if (!steps.length) return;
    if (solverState.previewStepIdx === null) solverState.previewStepIdx = steps.length - 1;
    else if (solverState.previewStepIdx > 0) solverState.previewStepIdx -= 1;
    else solverState.previewStepIdx = null;
    updateSolutionPlayerUI();
    renderSolverBoards();
  });
  document.getElementById("sp-next-btn").addEventListener("click", () => {
    stopSolverAutoPlay();
    const steps = solverState.result?.steps || [];
    if (!steps.length) return;
    if (solverState.previewStepIdx === null) solverState.previewStepIdx = 0;
    else if (solverState.previewStepIdx < steps.length - 1) solverState.previewStepIdx += 1;
    updateSolutionPlayerUI();
    renderSolverBoards();
  });
  document.getElementById("sp-play-btn").addEventListener("click", startSolverAutoPlay);
  document.getElementById("sp-pause-btn").addEventListener("click", stopSolverAutoPlay);

  // Keyboard symbol entry routed to active view (creator, solver, play)
  window.addEventListener("keydown", (e) => {
    const tag = document.activeElement?.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
    const isClear = e.key === "Backspace" || e.key === "Delete" || e.key === "0" || e.key === ".";
    const upper = e.key.toUpperCase();
    if (solverState.activeView === "play") {
      if (isClear) sendPlayInputValue(null);
      else if (playState.symbols.includes(upper)) sendPlayInputValue(upper);
      return;
    }
    if (solverState.activeView === "solver" && solverState.activeTab === "grid") {
      if (isClear) setSolverCellValue(null);
      else if (solverState.symbols.includes(upper)) setSolverCellValue(upper);
      return;
    }
    if (solverState.activeView === "creator") {
      if (isClear) setCreatorCellValue(null);
      else if (creatorState.symbols.includes(upper)) setCreatorCellValue(upper);
    }
  });

  document.getElementById("levels-search").addEventListener("input", loadLevels);
  document.getElementById("levels-size-filter").addEventListener("change", loadLevels);
  document.getElementById("levels-diff-filter").addEventListener("change", loadLevels);
  document.getElementById("levels-fav-only").addEventListener("change", loadLevels);

  await loadLevels();
  await loadPlayHistory();
  if (creatorState.levels.length > 0) {
    loadLevelIntoCreator(creatorState.levels[0]);
    loadLevelIntoPlay(creatorState.levels[0]);
  } else {
    renderCreatorBoard();
    resetPlayState();
  }
});
