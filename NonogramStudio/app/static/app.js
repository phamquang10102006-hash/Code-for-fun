/* Nonogram Studio Frontend — Phase 3 Creator */

const APP_BASE = window.location.pathname.startsWith("/games/nonogram")
  ? "/games/nonogram"
  : "";

const creatorState = {
  editingId: null,
  width: 5,
  height: 5,
  grid: Array.from({ length: 5 }, () => Array(5).fill("UNKNOWN")),
  rows: [[], [], [], [], []],
  columns: [[], [], [], [], []],
  undoStack: [],
  redoStack: [],
  tool: "FILLED",
  previewMode: false,
  painting: false,
  activeStrokeState: null,
  strokeVisited: new Set(),
  levels: [],
  allLevels: [],
  hiddenCluesEnabled: false,
  hiddenThreshold: 3,
  hiddenRows: new Set(),
  hiddenColumns: new Set(),
};

const solverState = {
  width: 5,
  height: 5,
  rows: [[1, 1], [5], [5], [3], [1]],
  columns: [[2], [4], [4], [4], [2]],
  activeTab: "manual",
  result: null,
  selectedSolutionIdx: 0,
  playerActive: false,
  playerIndex: 0,
  autoPlayTimer: null,
  loadingTicker: null,
  hiddenCluesEnabled: false,
  hiddenThreshold: 3,
  hiddenRows: new Set(),
  hiddenColumns: new Set(),
};

const playState = {
  levelId: null,
  name: "Heart 5x5",
  width: 5,
  height: 5,
  rows: [[1, 1], [5], [5], [3], [1]],
  columns: [[2], [4], [4], [4], [2]],
  originalAnswer: null,
  scoring: { enabled: true, base_completion: 100, no_hint_bonus: 20, no_error_bonus: 20, hint_penalty: 5, error_penalty: 2 },
  board: Array.from({ length: 5 }, () => Array(5).fill("UNKNOWN")),
  tool: "FILLED",
  hintsUsed: 0,
  errorCount: 0,
  rowsSatisfied: [],
  columnsSatisfied: [],
  contradictingSet: new Set(),
  hintedSet: new Set(),
  completed: false,
  painting: false,
  strokeTarget: null,
  strokeVisited: new Set(),
  strokeMoves: [],
  hiddenCluesEnabled: false,
  hiddenThreshold: 3,
  hiddenRows: new Set(),
  hiddenColumns: new Set(),
};

function switchView(viewName) {
  document.querySelectorAll(".view").forEach((el) => el.classList.remove("active"));
  document.getElementById(`view-${viewName}`).classList.add("active");
  document.querySelectorAll(".nav-btn[data-view]").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === viewName);
  });
  if (viewName !== "solver") {
    stopSolverAutoPlay();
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

function cloneGrid(grid) {
  return grid.map((row) => [...row]);
}

function pushUndoSnapshot() {
  creatorState.undoStack.push({
    width: creatorState.width,
    height: creatorState.height,
    grid: cloneGrid(creatorState.grid),
  });
  if (creatorState.undoStack.length > 60) {
    creatorState.undoStack.shift();
  }
  creatorState.redoStack = [];
  updateUndoRedoButtons();
}

function updateUndoRedoButtons() {
  document.getElementById("creator-undo-btn").disabled = creatorState.undoStack.length === 0;
  document.getElementById("creator-redo-btn").disabled = creatorState.redoStack.length === 0;
}

function nextCycleState(current) {
  if (current === "UNKNOWN") return "FILLED";
  if (current === "FILLED") return "EMPTY";
  return "UNKNOWN";
}

function computeLocalClues() {
  const { width, height, grid } = creatorState;
  const rows = [];
  for (let r = 0; r < height; r += 1) {
    const groups = [];
    let run = 0;
    for (let c = 0; c < width; c += 1) {
      if (grid[r][c] === "FILLED") {
        run += 1;
      } else if (run > 0) {
        groups.push(run);
        run = 0;
      }
    }
    if (run > 0) groups.push(run);
    rows.push(groups);
  }

  const columns = [];
  for (let c = 0; c < width; c += 1) {
    const groups = [];
    let run = 0;
    for (let r = 0; r < height; r += 1) {
      if (grid[r][c] === "FILLED") {
        run += 1;
      } else if (run > 0) {
        groups.push(run);
        run = 0;
      }
    }
    if (run > 0) groups.push(run);
    columns.push(groups);
  }

  creatorState.rows = rows;
  creatorState.columns = columns;
}

function cellSizeForDimensions(w, h) {
  const m = Math.max(w, h);
  if (m >= 22) return 22;
  if (m >= 16) return 26;
  if (m >= 11) return 30;
  return 36;
}

function countRowMarked(boardGrid, r, width) {
  let count = 0;
  for (let c = 0; c < width; c += 1) {
    const val = boardGrid[r]?.[c];
    if (val === "FILLED" || val === "EMPTY" || val === 1 || val === 0) count += 1;
  }
  return count;
}

function countColMarked(boardGrid, c, height) {
  let count = 0;
  for (let r = 0; r < height; r += 1) {
    const val = boardGrid[r]?.[c];
    if (val === "FILLED" || val === "EMPTY" || val === 1 || val === 0) count += 1;
  }
  return count;
}

function renderClueBoxContent(boxEl, clue, { isHiddenLine, markedCount, lineLen, threshold, vertical }) {
  const req = Math.max(1, Math.min(threshold || 3, lineLen || 1));
  if (isHiddenLine && markedCount < req) {
    boxEl.classList.add("clue-hidden");
    const badge = document.createElement("span");
    badge.className = "clue-hidden-badge";
    badge.textContent = vertical ? `? ${markedCount}/${req}` : `? (${markedCount}/${req})`;
    badge.title = `Gợi ý ẩn: cần đánh dấu ${req} ô (${markedCount}/${req})`;
    boxEl.appendChild(badge);
    return;
  }
  if (isHiddenLine && markedCount >= req) {
    boxEl.classList.add("clue-revealed");
    boxEl.title = `Đã mở gợi ý (${markedCount}/${req} ô đã đánh dấu)`;
  }
  if (!clue.length) {
    boxEl.innerHTML = `<span class="clue-empty">0</span>`;
  } else {
    clue.forEach((n) => {
      const span = document.createElement("span");
      span.textContent = String(n);
      boxEl.appendChild(span);
    });
  }
}

function setAllHiddenLines(stateObj, height, width) {
  stateObj.hiddenCluesEnabled = true;
  stateObj.hiddenRows = new Set(Array.from({ length: height }, (_, i) => i));
  stateObj.hiddenColumns = new Set(Array.from({ length: width }, (_, i) => i));
}

function clearAllHiddenLines(stateObj) {
  stateObj.hiddenCluesEnabled = false;
  stateObj.hiddenRows = new Set();
  stateObj.hiddenColumns = new Set();
}

function renderCreatorBoard() {
  computeLocalClues();
  document.getElementById("creator-width").value = creatorState.width;
  document.getElementById("creator-height").value = creatorState.height;
  const creatorToggle = document.getElementById("creator-hidden-clues-toggle");
  if (creatorToggle) creatorToggle.checked = Boolean(creatorState.hiddenCluesEnabled);

  const filledCount = creatorState.grid
    .flat()
    .filter((st) => st === "FILLED").length;
  document.getElementById("creator-filled-count").textContent = filledCount;

  const frame = document.getElementById("creator-puzzle-frame");
  frame.innerHTML = "";
  const cellPx = cellSizeForDimensions(creatorState.width, creatorState.height);
  frame.style.setProperty("--cell-size", `${cellPx}px`);

  // Top-left spacer
  const corner = document.createElement("div");
  corner.className = "corner-spacer";
  corner.textContent = `${creatorState.height}×${creatorState.width}`;
  frame.appendChild(corner);

  // Top column clues
  const colCluesWrap = document.createElement("div");
  colCluesWrap.className = "col-clues-wrap";
  colCluesWrap.style.gridTemplateColumns = `repeat(${creatorState.width}, ${cellPx}px)`;
  creatorState.columns.forEach((clue, cIdx) => {
    const colBox = document.createElement("div");
    colBox.className = "col-clue-cell clue-toggleable";
    const markedCount = countColMarked(creatorState.grid, cIdx, creatorState.height);
    const isHiddenLine = creatorState.hiddenCluesEnabled && creatorState.hiddenColumns.has(cIdx);
    renderClueBoxContent(colBox, clue, {
      isHiddenLine,
      markedCount,
      lineLen: creatorState.height,
      threshold: creatorState.hiddenThreshold,
      vertical: true,
    });
    colBox.addEventListener("click", () => {
      creatorState.hiddenCluesEnabled = true;
      if (creatorState.hiddenColumns.has(cIdx)) {
        creatorState.hiddenColumns.delete(cIdx);
        if (!creatorState.hiddenRows.size && !creatorState.hiddenColumns.size) {
          creatorState.hiddenCluesEnabled = false;
        }
      } else {
        creatorState.hiddenColumns.add(cIdx);
      }
      renderCreatorBoard();
    });
    colCluesWrap.appendChild(colBox);
  });
  frame.appendChild(colCluesWrap);

  // Left row clues
  const rowCluesWrap = document.createElement("div");
  rowCluesWrap.className = "row-clues-wrap";
  rowCluesWrap.style.gridTemplateRows = `repeat(${creatorState.height}, ${cellPx}px)`;
  creatorState.rows.forEach((clue, rIdx) => {
    const rowBox = document.createElement("div");
    rowBox.className = "row-clue-cell clue-toggleable";
    const markedCount = countRowMarked(creatorState.grid, rIdx, creatorState.width);
    const isHiddenLine = creatorState.hiddenCluesEnabled && creatorState.hiddenRows.has(rIdx);
    renderClueBoxContent(rowBox, clue, {
      isHiddenLine,
      markedCount,
      lineLen: creatorState.width,
      threshold: creatorState.hiddenThreshold,
      vertical: false,
    });
    rowBox.addEventListener("click", () => {
      creatorState.hiddenCluesEnabled = true;
      if (creatorState.hiddenRows.has(rIdx)) {
        creatorState.hiddenRows.delete(rIdx);
        if (!creatorState.hiddenRows.size && !creatorState.hiddenColumns.size) {
          creatorState.hiddenCluesEnabled = false;
        }
      } else {
        creatorState.hiddenRows.add(rIdx);
      }
      renderCreatorBoard();
    });
    rowCluesWrap.appendChild(rowBox);
  });
  frame.appendChild(rowCluesWrap);

  // Main cells grid
  const cellsWrap = document.createElement("div");
  cellsWrap.className = "board-cells-wrap";
  cellsWrap.style.gridTemplateColumns = `repeat(${creatorState.width}, ${cellPx}px)`;

  for (let r = 0; r < creatorState.height; r += 1) {
    for (let c = 0; c < creatorState.width; c += 1) {
      const st = creatorState.grid[r][c];
      const cell = document.createElement("div");
      cell.className = "ng-cell";
      if ((c + 1) % 5 === 0 && c < creatorState.width - 1) cell.classList.add("thick-right");
      if ((r + 1) % 5 === 0 && r < creatorState.height - 1) cell.classList.add("thick-bottom");
      if (creatorState.previewMode) cell.classList.add("preview-mode");

      if (st === "FILLED") {
        cell.classList.add("filled");
      } else if (st === "EMPTY" && !creatorState.previewMode) {
        cell.classList.add("empty");
        cell.textContent = "×";
      } else {
        cell.classList.add("unknown");
      }

      cell.dataset.r = String(r);
      cell.dataset.c = String(c);
      cellsWrap.appendChild(cell);
    }
  }

  // Multi-cell click & drag / touch & swipe (single-visit-per-stroke)
  cellsWrap.addEventListener("pointerdown", (e) => {
    if (creatorState.previewMode) return;
    const cell = e.target.closest(".ng-cell");
    if (!cell) return;
    e.preventDefault();

    const r = Number(cell.dataset.r);
    const c = Number(cell.dataset.c);
    pushUndoSnapshot();

    const targetState =
      creatorState.tool === "CYCLE"
        ? nextCycleState(creatorState.grid[r][c])
        : creatorState.tool;

    creatorState.painting = true;
    creatorState.activeStrokeState = targetState;
    creatorState.strokeVisited = new Set([posKey(r, c)]);
    creatorState.grid[r][c] = targetState;
    renderCreatorBoard();
  });

  cellsWrap.addEventListener("pointermove", (e) => {
    if (!creatorState.painting || creatorState.previewMode) return;
    const el = document.elementFromPoint(e.clientX, e.clientY);
    const cell = el?.closest?.(".ng-cell");
    if (!cell || !cellsWrap.contains(cell)) return;

    const r = Number(cell.dataset.r);
    const c = Number(cell.dataset.c);
    const key = posKey(r, c);
    if (creatorState.strokeVisited.has(key)) return;
    creatorState.strokeVisited.add(key);

    if (creatorState.grid[r][c] !== creatorState.activeStrokeState) {
      creatorState.grid[r][c] = creatorState.activeStrokeState;
      renderCreatorBoard();
    }
  });

  frame.appendChild(cellsWrap);
}

function endPaintStroke() {
  creatorState.painting = false;
  creatorState.activeStrokeState = null;
  creatorState.strokeVisited.clear();
}

function resizeCreatorBoard(newW, newH) {
  const w = Math.max(1, Math.min(30, Number(newW) || 5));
  const h = Math.max(1, Math.min(30, Number(newH) || 5));
  pushUndoSnapshot();
  const nextGrid = Array.from({ length: h }, (_, r) =>
    Array.from({ length: w }, (_, c) =>
      r < creatorState.height && c < creatorState.width ? creatorState.grid[r][c] : "UNKNOWN"
    )
  );
  creatorState.width = w;
  creatorState.height = h;
  creatorState.grid = nextGrid;
  hideBanner("creator-check-banner");
  renderCreatorBoard();
}

function toCompactBinaryAnswer(grid) {
  return grid.map((row) => row.map((st) => (st === "FILLED" ? 1 : 0)));
}

function readLevelPayload() {
  computeLocalClues();
  return {
    id: document.getElementById("cfg-id").value.trim(),
    name: document.getElementById("cfg-name").value.trim(),
    description: document.getElementById("cfg-desc").value.trim(),
    width: creatorState.width,
    height: creatorState.height,
    rows: creatorState.rows,
    columns: creatorState.columns,
    answer: toCompactBinaryAnswer(creatorState.grid),
    difficulty: document.getElementById("cfg-difficulty").value,
    pack: document.getElementById("cfg-pack").value.trim() || "Custom",
    is_favorite: document.getElementById("cfg-favorite").checked,
    published: document.getElementById("cfg-published").checked,
    scoring: {
      enabled: document.getElementById("cfg-score-enabled").value === "true",
      base_completion: Number(document.getElementById("cfg-score-base").value || 0),
      no_hint_bonus: Number(document.getElementById("cfg-score-nohint").value || 0),
      no_error_bonus: Number(document.getElementById("cfg-score-noerr").value || 0),
      hint_penalty: Number(document.getElementById("cfg-score-hintpen").value || 0),
      error_penalty: Number(document.getElementById("cfg-score-errpen").value || 0),
    },
    hidden_clues_enabled: Boolean(creatorState.hiddenCluesEnabled),
    hidden_reveal_threshold: creatorState.hiddenThreshold || 3,
    hidden_rows: Array.from(creatorState.hiddenRows).filter((r) => r >= 0 && r < creatorState.height).sort((a, b) => a - b),
    hidden_columns: Array.from(creatorState.hiddenColumns).filter((c) => c >= 0 && c < creatorState.width).sort((a, b) => a - b),
  };
}

async function loadLevels() {
  const query = document.getElementById("levels-search").value.trim();
  const difficulty = document.getElementById("levels-diff-filter").value;
  const pack = document.getElementById("levels-pack-filter")?.value || "all";
  const favOnly = document.getElementById("levels-fav-only")?.checked || false;
  const params = new URLSearchParams();
  if (query) params.set("query", query);
  if (difficulty && difficulty !== "all") params.set("difficulty", difficulty);
  if (pack && pack !== "all") params.set("pack", pack);
  if (favOnly) params.set("favorite_only", "true");

  const hasFilter = Boolean(query || (difficulty && difficulty !== "all") || (pack && pack !== "all") || favOnly);
  const requests = [
    api(`/api/levels?${params.toString()}`),
    api("/api/levels/packs"),
  ];
  if (hasFilter) {
    requests.push(api("/api/levels"));
  }

  const [data, packData, allData] = await Promise.all(requests);
  creatorState.levels = data.levels || [];
  creatorState.allLevels = allData ? (allData.levels || []) : creatorState.levels;

  const packSel = document.getElementById("levels-pack-filter");
  if (packSel) {
    const prevPack = packSel.value;
    packSel.innerHTML = `<option value="all">Tất cả bộ màn (Pack)</option>`;
    (packData.packs || []).forEach((p) => {
      const opt = document.createElement("option");
      opt.value = p;
      opt.textContent = `Pack: ${p}`;
      packSel.appendChild(opt);
    });
    if ([...packSel.options].some((o) => o.value === prevPack)) packSel.value = prevPack;
  }

  renderLevelsList();
  populateSolverLevelSelect();
}

function populateSolverLevelSelect() {
  const sourceLevels = creatorState.allLevels.length ? creatorState.allLevels : creatorState.levels;
  const select = document.getElementById("solver-load-level-select");
  if (select) {
    select.innerHTML = `<option value="">-- Nạp từ màn đã lưu --</option>`;
    sourceLevels.forEach((lvl) => {
      const opt = document.createElement("option");
      opt.value = lvl.id;
      opt.textContent = `${lvl.name} (${lvl.height}×${lvl.width})`;
      select.appendChild(opt);
    });
  }
  const playSelect = document.getElementById("play-level-select");
  if (playSelect) {
    playSelect.innerHTML = "";
    if (!sourceLevels.length) {
      const opt = document.createElement("option");
      opt.value = "";
      opt.textContent = "-- Chưa có màn chơi nào --";
      playSelect.appendChild(opt);
    } else {
      if (playState.levelId === "__creator_custom__") {
        const customOpt = document.createElement("option");
        customOpt.value = "__creator_custom__";
        customOpt.textContent = `${playState.name} (Từ Creator)`;
        playSelect.appendChild(customOpt);
      }
      sourceLevels.forEach((lvl) => {
        const opt = document.createElement("option");
        opt.value = lvl.id;
        opt.textContent = `${lvl.name} (${lvl.height}×${lvl.width})`;
        playSelect.appendChild(opt);
      });
      if (playState.levelId && [...playSelect.options].some((o) => o.value === playState.levelId)) {
        playSelect.value = playState.levelId;
      } else {
        playSelect.selectedIndex = 0;
      }
    }
  }
}

/* ==================== PLAY MODE (Phase 6) ==================== */

function nextPlayCycleState(current) {
  if (current === "UNKNOWN") return "FILLED";
  if (current === "FILLED") return "EMPTY";
  return "UNKNOWN";
}

function loadLevelIntoPlay(lvl) {
  playState.levelId = lvl.id || "__creator_custom__";
  playState.name = lvl.name || "Màn chơi tùy chỉnh";
  playState.width = lvl.width;
  playState.height = lvl.height;
  playState.rows = lvl.rows.map((r) => [...r]);
  playState.columns = lvl.columns.map((c) => [...c]);
  playState.originalAnswer = lvl.answer || null;
  playState.scoring = lvl.scoring || playState.scoring;
  playState.hiddenCluesEnabled = Boolean(lvl.hidden_clues_enabled);
  playState.hiddenThreshold = Number(lvl.hidden_reveal_threshold || 3);
  playState.hiddenRows = new Set(lvl.hidden_rows || []);
  playState.hiddenColumns = new Set(lvl.hidden_columns || []);
  if (playState.hiddenCluesEnabled && !playState.hiddenRows.size && !playState.hiddenColumns.size) {
    setAllHiddenLines(playState, playState.height, playState.width);
  }
  const playHiddenToggle = document.getElementById("play-hidden-clues-toggle");
  if (playHiddenToggle) playHiddenToggle.checked = playState.hiddenCluesEnabled;
  populateSolverLevelSelect();
  resetPlayBoardState();
}

async function playNextLevel() {
  if (!creatorState.allLevels.length) {
    await loadLevels();
  }
  const list = creatorState.allLevels;
  if (!list.length) {
    showBanner("play-status-banner", "Chưa có màn chơi nào được lưu. Hãy tạo màn mới ở Creator!", "warning");
    return;
  }
  const currentIdx = list.findIndex((lvl) => lvl.id === playState.levelId);
  const nextIdx = currentIdx >= 0 ? (currentIdx + 1) % list.length : 0;
  const target = list[nextIdx];
  const res = await api(`/api/levels/${encodeURIComponent(target.id)}`);
  loadLevelIntoPlay(res.level);
}

function resetPlayBoardState() {
  playState.board = Array.from({ length: playState.height }, () =>
    Array(playState.width).fill("UNKNOWN")
  );
  playState.hintsUsed = 0;
  playState.errorCount = 0;
  playState.contradictingSet = new Set();
  playState.hintedSet = new Set();
  playState.completed = false;
  hideBanner("play-status-banner");
  hideBanner("play-hint-box");
  document.getElementById("play-complete-actions")?.classList.add("hidden");
  evaluatePlayMoves([]);
}

async function requestPlayHint(hintMode) {
  try {
    const res = await api("/api/play/hint", {
      method: "POST",
      body: JSON.stringify({
        width: playState.width,
        height: playState.height,
        rows: playState.rows,
        columns: playState.columns,
        board: playState.board,
        hint_mode: hintMode,
        hints_used: playState.hintsUsed,
        error_count: playState.errorCount,
        scoring: playState.scoring,
      }),
    });
    playState.hintsUsed = res.hints_used;
    playState.hintedSet = new Set((res.affectedCells || []).map(([r, c]) => posKey(r, c)));
    if (res.score_breakdown) {
      document.getElementById("pl-score").textContent = res.score_breakdown.total;
    }
    const kind = res.hint_found ? "warning" : res.status === "CONTRADICTION" ? "error" : "info";
    const techTag = res.technique ? `[${res.technique}] ` : "";
    showBanner("play-hint-box", `${techTag}${res.explanation}`, kind);
    renderPlayBoard();
  } catch (err) {
    showBanner("play-hint-box", err.message, "error");
  }
}

async function evaluatePlayMoves(moves) {
  const modeSelect = document.getElementById("play-validation-mode");
  if (modeSelect.value === "answer" && !playState.originalAnswer) {
    modeSelect.value = "puzzle";
    showBanner("play-status-banner", "Màn này chưa có đáp án gốc nên hệ thống dùng Puzzle Validation.", "warning");
  }
  const res = await api("/api/play/evaluate", {
    method: "POST",
    body: JSON.stringify({
      width: playState.width,
      height: playState.height,
      rows: playState.rows,
      columns: playState.columns,
      original_answer: playState.originalAnswer,
      scoring: playState.scoring,
      board: playState.board,
      moves: moves.map(([r, c, state]) => ({ r, c, state })),
      validation_mode: modeSelect.value,
      check_errors_immediately: document.getElementById("play-check-immediate").checked,
      hints_used: playState.hintsUsed,
      error_count: playState.errorCount,
      contradicting_cells: Array.from(playState.contradictingSet).map((k) => k.split(",").map(Number)),
      hidden_clues_enabled: playState.hiddenCluesEnabled,
      hidden_reveal_threshold: playState.hiddenThreshold,
      hidden_rows: Array.from(playState.hiddenRows),
      hidden_columns: Array.from(playState.hiddenColumns),
    }),
  });

  playState.board = res.board;
  playState.errorCount = res.error_count;
  playState.hintsUsed = res.hints_used;
  playState.rowsSatisfied = res.rows_satisfied || [];
  playState.columnsSatisfied = res.columns_satisfied || [];
  playState.completed = res.completed;
  if (moves.length > 0) {
    playState.hintedSet.clear();
  }
  playState.contradictingSet = new Set(
    (res.contradicting_cells || []).map(([r, c]) => posKey(r, c))
  );

  document.getElementById("play-level-title").textContent = `${playState.name} (${playState.height}×${playState.width})`;
  document.getElementById("pl-progress").textContent =
    `${res.progress_percent}% (${res.determined_cells}/${res.total_cells})`;
  document.getElementById("pl-rows-done").textContent =
    `${playState.rowsSatisfied.filter(Boolean).length}/${playState.height}`;
  document.getElementById("pl-cols-done").textContent =
    `${playState.columnsSatisfied.filter(Boolean).length}/${playState.width}`;
  document.getElementById("pl-errors").textContent = res.error_count;
  document.getElementById("pl-score").textContent = res.score_breakdown?.total ?? 0;

  const pill = document.getElementById("play-status-pill");
  const completeActions = document.getElementById("play-complete-actions");
  if (res.completed) {
    pill.textContent = "Hoàn thành!";
    completeActions?.classList.remove("hidden");
    const sb = res.score_breakdown;
    const scoreMsg = sb.enabled
      ? `Điểm: ${sb.total} (Base ${sb.base} + Bonus ${sb.bonus} - Penalty ${sb.penalty}).`
      : "Chế độ không tính điểm.";
    showBanner("play-status-banner", `CHÚC MỪNG! Bạn đã giải xong màn '${playState.name}'! ${scoreMsg}`, "success");
  } else if (res.has_active_contradiction) {
    pill.textContent = "Có mâu thuẫn";
    completeActions?.classList.add("hidden");
    showBanner("play-status-banner", "Cảnh báo: Nước đi hiện tại tạo ra mâu thuẫn với gợi ý!", "error");
  } else {
    pill.textContent = "Đang chơi";
    completeActions?.classList.add("hidden");
    hideBanner("play-status-banner");
  }

  renderPlayBoard();
}

function renderPlayBoard() {
  const frame = document.getElementById("play-board-frame");
  frame.innerHTML = "";
  const cellPx = cellSizeForDimensions(playState.width, playState.height);
  frame.style.setProperty("--cell-size", `${cellPx}px`);

  const corner = document.createElement("div");
  corner.className = "corner-spacer";
  corner.textContent = `${playState.height}×${playState.width}`;
  frame.appendChild(corner);

  const colWrap = document.createElement("div");
  colWrap.className = "col-clues-wrap";
  colWrap.style.gridTemplateColumns = `repeat(${playState.width}, ${cellPx}px)`;
  playState.columns.forEach((clue, cIdx) => {
    const colBox = document.createElement("div");
    colBox.className = "col-clue-cell" + (playState.columnsSatisfied[cIdx] ? " clue-done" : "");
    const markedCount = countColMarked(playState.board, cIdx, playState.height);
    const isHiddenLine = playState.hiddenCluesEnabled && playState.hiddenColumns.has(cIdx);
    renderClueBoxContent(colBox, clue, {
      isHiddenLine,
      markedCount,
      lineLen: playState.height,
      threshold: playState.hiddenThreshold,
      vertical: true,
    });
    colWrap.appendChild(colBox);
  });
  frame.appendChild(colWrap);

  const rowWrap = document.createElement("div");
  rowWrap.className = "row-clues-wrap";
  rowWrap.style.gridTemplateRows = `repeat(${playState.height}, ${cellPx}px)`;
  playState.rows.forEach((clue, rIdx) => {
    const rowBox = document.createElement("div");
    rowBox.className = "row-clue-cell" + (playState.rowsSatisfied[rIdx] ? " clue-done" : "");
    const markedCount = countRowMarked(playState.board, rIdx, playState.width);
    const isHiddenLine = playState.hiddenCluesEnabled && playState.hiddenRows.has(rIdx);
    renderClueBoxContent(rowBox, clue, {
      isHiddenLine,
      markedCount,
      lineLen: playState.width,
      threshold: playState.hiddenThreshold,
      vertical: false,
    });
    rowWrap.appendChild(rowBox);
  });
  frame.appendChild(rowWrap);

  const cellsWrap = document.createElement("div");
  cellsWrap.className = "board-cells-wrap";
  cellsWrap.style.gridTemplateColumns = `repeat(${playState.width}, ${cellPx}px)`;

  for (let r = 0; r < playState.height; r += 1) {
    for (let c = 0; c < playState.width; c += 1) {
      const st = playState.board[r][c];
      const cell = document.createElement("div");
      cell.className = "ng-cell";
      if ((c + 1) % 5 === 0 && c < playState.width - 1) cell.classList.add("thick-right");
      if ((r + 1) % 5 === 0 && r < playState.height - 1) cell.classList.add("thick-bottom");
      if (playState.contradictingSet.has(posKey(r, c))) cell.classList.add("contradiction");
      if (playState.hintedSet.has(posKey(r, c))) cell.classList.add("hint-highlight");

      if (st === "FILLED") cell.classList.add("filled");
      else if (st === "EMPTY") {
        cell.classList.add("empty");
        cell.textContent = "×";
      } else cell.classList.add("unknown");

      cell.dataset.r = String(r);
      cell.dataset.c = String(c);
      cellsWrap.appendChild(cell);
    }
  }

  cellsWrap.addEventListener("pointerdown", (e) => {
    if (playState.completed) return;
    const cell = e.target.closest(".ng-cell");
    if (!cell) return;
    e.preventDefault();
    const r = Number(cell.dataset.r);
    const c = Number(cell.dataset.c);
    const target = playState.tool === "CYCLE" ? nextPlayCycleState(playState.board[r][c]) : playState.tool;
    playState.painting = true;
    playState.strokeTarget = target;
    playState.strokeVisited = new Set([posKey(r, c)]);
    playState.strokeMoves = [[r, c, target]];
    // Optimistic single-cell paint while dragging; backend evaluates full stroke cleanly
    cell.className = "ng-cell " + (target === "FILLED" ? "filled" : target === "EMPTY" ? "empty" : "unknown");
    cell.textContent = target === "EMPTY" ? "×" : "";
  });

  cellsWrap.addEventListener("pointermove", (e) => {
    if (!playState.painting || playState.completed) return;
    const el = document.elementFromPoint(e.clientX, e.clientY);
    const cell = el?.closest?.(".ng-cell");
    if (!cell || !cellsWrap.contains(cell)) return;
    const r = Number(cell.dataset.r);
    const c = Number(cell.dataset.c);
    const key = posKey(r, c);
    if (playState.strokeVisited.has(key)) return;
    playState.strokeVisited.add(key);
    playState.strokeMoves.push([r, c, playState.strokeTarget]);
    cell.className = "ng-cell " + (playState.strokeTarget === "FILLED" ? "filled" : playState.strokeTarget === "EMPTY" ? "empty" : "unknown");
    cell.textContent = playState.strokeTarget === "EMPTY" ? "×" : "";
  });

  frame.appendChild(cellsWrap);
}

function parseClueLineText(raw) {
  const trimmed = raw.trim();
  if (!trimmed || trimmed === "." || trimmed === "0" || trimmed === "[]") {
    return [];
  }
  const tokens = trimmed.split(/[\s,]+/).filter(Boolean);
  if (tokens.length === 1 && tokens[0] === "0") return [];
  return tokens.map((tok) => {
    if (!/^\d+$/.test(tok)) {
      throw new Error(`Giá trị gợi ý không hợp lệ: '${tok}'`);
    }
    const val = Number(tok);
    if (val <= 0) throw new Error(`Độ dài nhóm phải >= 1 (nhận được '${tok}')`);
    return val;
  });
}

function clueLineToInputString(clue) {
  return clue && clue.length ? clue.join(" ") : "";
}

function syncSolverTextFromManual() {
  const rowsBlock = solverState.rows.map((r) => (r.length ? r.join(" ") : "0")).join("\n");
  const colsBlock = solverState.columns.map((c) => (c.length ? c.join(" ") : "0")).join("\n");
  document.getElementById("solver-text-input").value = `Rows:\n${rowsBlock}\n\nColumns:\n${colsBlock}`;
  const jsonPayload = {
    width: solverState.width,
    height: solverState.height,
    rows: solverState.rows,
    columns: solverState.columns,
  };
  if (solverState.hiddenCluesEnabled) {
    jsonPayload.hidden_clues_enabled = true;
    jsonPayload.hidden_reveal_threshold = solverState.hiddenThreshold || 3;
    jsonPayload.hidden_rows = Array.from(solverState.hiddenRows).sort((a, b) => a - b);
    jsonPayload.hidden_columns = Array.from(solverState.hiddenColumns).sort((a, b) => a - b);
  }
  document.getElementById("solver-json-input").value = JSON.stringify(jsonPayload, null, 2);
}

function renderSolverManualClues() {
  document.getElementById("solver-width").value = solverState.width;
  document.getElementById("solver-height").value = solverState.height;

  const rowsWrap = document.getElementById("solver-row-clues-inputs");
  rowsWrap.innerHTML = "";
  for (let r = 0; r < solverState.height; r += 1) {
    const item = document.createElement("div");
    item.className = "clue-line-item";
    item.innerHTML = `<span>Hàng ${r + 1}</span>`;
    const inp = document.createElement("input");
    inp.type = "text";
    inp.placeholder = "trống = []";
    inp.value = clueLineToInputString(solverState.rows[r] || []);
    inp.addEventListener("change", () => {
      try {
        solverState.rows[r] = parseClueLineText(inp.value);
        hideBanner("solver-status-banner");
        renderSolverBoard();
      } catch (err) {
        showBanner("solver-status-banner", `Hàng ${r + 1}: ${err.message}`, "error");
      }
    });
    item.appendChild(inp);
    rowsWrap.appendChild(item);
  }

  const colsWrap = document.getElementById("solver-col-clues-inputs");
  colsWrap.innerHTML = "";
  for (let c = 0; c < solverState.width; c += 1) {
    const item = document.createElement("div");
    item.className = "clue-line-item";
    item.innerHTML = `<span>Cột ${c + 1}</span>`;
    const inp = document.createElement("input");
    inp.type = "text";
    inp.placeholder = "trống = []";
    inp.value = clueLineToInputString(solverState.columns[c] || []);
    inp.addEventListener("change", () => {
      try {
        solverState.columns[c] = parseClueLineText(inp.value);
        hideBanner("solver-status-banner");
        renderSolverBoard();
      } catch (err) {
        showBanner("solver-status-banner", `Cột ${c + 1}: ${err.message}`, "error");
      }
    });
    item.appendChild(inp);
    colsWrap.appendChild(item);
  }
}

function resizeSolverDimensions(newW, newH) {
  const w = Math.max(1, Math.min(30, Number(newW) || 5));
  const h = Math.max(1, Math.min(30, Number(newH) || 5));
  solverState.rows = Array.from({ length: h }, (_, r) => solverState.rows[r] || []);
  solverState.columns = Array.from({ length: w }, (_, c) => solverState.columns[c] || []);
  solverState.width = w;
  solverState.height = h;
  solverState.result = null;
  renderSolverManualClues();
  renderSolverBoard();
}

function getSolverDisplayedGrid() {
  const activeSolution = solverState.result?.solutions?.[solverState.selectedSolutionIdx] || null;
  const activeSteps = solverState.result?.steps || [];
  const activeStep =
    solverState.playerActive && solverState.playerIndex > 0
      ? activeSteps[solverState.playerIndex - 1]
      : null;

  if (solverState.playerActive && activeSteps.length > 0) {
    if (solverState.playerIndex === 0) {
      return Array.from({ length: solverState.height }, () =>
        Array(solverState.width).fill("UNKNOWN")
      );
    }
    return activeStep.boardStateAfterStep;
  }
  if (activeSolution) {
    return activeSolution.map((row) => row.map((v) => (v === 1 ? "FILLED" : "EMPTY")));
  }
  return Array.from({ length: solverState.height }, () =>
    Array(solverState.width).fill("UNKNOWN")
  );
}

function renderSolverBoard() {
  const frame = document.getElementById("solver-board-frame");
  frame.innerHTML = "";
  const solverToggle = document.getElementById("solver-hidden-clues-toggle");
  if (solverToggle) solverToggle.checked = Boolean(solverState.hiddenCluesEnabled);

  const zoomChoice = document.getElementById("solver-zoom").value;
  const cellPx =
    zoomChoice === "auto"
      ? cellSizeForDimensions(solverState.width, solverState.height)
      : Number(zoomChoice);
  frame.style.setProperty("--cell-size", `${cellPx}px`);

  const displayedGrid = getSolverDisplayedGrid();

  const corner = document.createElement("div");
  corner.className = "corner-spacer";
  corner.textContent = `${solverState.height}×${solverState.width}`;
  frame.appendChild(corner);

  const colWrap = document.createElement("div");
  colWrap.className = "col-clues-wrap";
  colWrap.style.gridTemplateColumns = `repeat(${solverState.width}, ${cellPx}px)`;
  solverState.columns.forEach((clue, cIdx) => {
    const colBox = document.createElement("div");
    colBox.className = "col-clue-cell clue-toggleable";
    const markedCount = countColMarked(displayedGrid, cIdx, solverState.height);
    const isHiddenLine = solverState.hiddenCluesEnabled && solverState.hiddenColumns.has(cIdx);
    renderClueBoxContent(colBox, clue, {
      isHiddenLine,
      markedCount,
      lineLen: solverState.height,
      threshold: solverState.hiddenThreshold,
      vertical: true,
    });
    colBox.addEventListener("click", () => {
      solverState.hiddenCluesEnabled = true;
      if (solverState.hiddenColumns.has(cIdx)) {
        solverState.hiddenColumns.delete(cIdx);
        if (!solverState.hiddenRows.size && !solverState.hiddenColumns.size) {
          solverState.hiddenCluesEnabled = false;
        }
      } else {
        solverState.hiddenColumns.add(cIdx);
      }
      renderSolverBoard();
    });
    colWrap.appendChild(colBox);
  });
  frame.appendChild(colWrap);

  const rowWrap = document.createElement("div");
  rowWrap.className = "row-clues-wrap";
  rowWrap.style.gridTemplateRows = `repeat(${solverState.height}, ${cellPx}px)`;
  solverState.rows.forEach((clue, rIdx) => {
    const rowBox = document.createElement("div");
    rowBox.className = "row-clue-cell clue-toggleable";
    const markedCount = countRowMarked(displayedGrid, rIdx, solverState.width);
    const isHiddenLine = solverState.hiddenCluesEnabled && solverState.hiddenRows.has(rIdx);
    renderClueBoxContent(rowBox, clue, {
      isHiddenLine,
      markedCount,
      lineLen: solverState.width,
      threshold: solverState.hiddenThreshold,
      vertical: false,
    });
    rowBox.addEventListener("click", () => {
      solverState.hiddenCluesEnabled = true;
      if (solverState.hiddenRows.has(rIdx)) {
        solverState.hiddenRows.delete(rIdx);
        if (!solverState.hiddenRows.size && !solverState.hiddenColumns.size) {
          solverState.hiddenCluesEnabled = false;
        }
      } else {
        solverState.hiddenRows.add(rIdx);
      }
      renderSolverBoard();
    });
    rowWrap.appendChild(rowBox);
  });
  frame.appendChild(rowWrap);

  const cellsWrap = document.createElement("div");
  cellsWrap.className = "board-cells-wrap";
  cellsWrap.style.gridTemplateColumns = `repeat(${solverState.width}, ${cellPx}px)`;

  const activeSteps = solverState.result?.steps || [];
  const activeStep =
    solverState.playerActive && solverState.playerIndex > 0
      ? activeSteps[solverState.playerIndex - 1]
      : null;
  const stepFocusSet = new Set((activeStep?.affectedCells || []).map(([r, c]) => posKey(r, c)));

  for (let r = 0; r < solverState.height; r += 1) {
    for (let c = 0; c < solverState.width; c += 1) {
      const cell = document.createElement("div");
      cell.className = "ng-cell preview-mode";
      if ((c + 1) % 5 === 0 && c < solverState.width - 1) cell.classList.add("thick-right");
      if ((r + 1) % 5 === 0 && r < solverState.height - 1) cell.classList.add("thick-bottom");
      if (stepFocusSet.has(posKey(r, c))) cell.classList.add("step-focus");

      const st = displayedGrid[r]?.[c] || "UNKNOWN";
      if (st === "FILLED") {
        cell.classList.add("filled");
      } else if (st === "EMPTY") {
        cell.classList.add("empty");
        cell.textContent = "×";
      } else {
        cell.classList.add("unknown");
      }
      cellsWrap.appendChild(cell);
    }
  }
  frame.appendChild(cellsWrap);
}

function stopSolverAutoPlay() {
  if (solverState.autoPlayTimer) {
    clearInterval(solverState.autoPlayTimer);
    solverState.autoPlayTimer = null;
  }
}

function renderSolutionPlayerUI() {
  const info = document.getElementById("sp-step-info");
  const tl = document.getElementById("sp-timeline");
  const res = solverState.result;
  if (!res || !res.steps || res.steps.length === 0) {
    info.textContent = res
      ? "Không có lịch sử suy luận để phát lại cho kết quả này."
      : "Chạy Solver để tải lịch sử các bước suy luận (DP & Backtracking).";
    tl.innerHTML = "";
    return;
  }

  const total = res.steps.length;
  if (solverState.playerIndex === 0) {
    info.textContent = `Bước 0/${total}: Bảng ban đầu (tất cả ô UNKNOWN).`;
  } else {
    const st = res.steps[solverState.playerIndex - 1];
    const tag = st.isGuess ? "[Giả thiết Backtracking]" : "[Suy luận chắc chắn]";
    info.textContent = `Bước ${solverState.playerIndex}/${total} ${tag} [${st.technique}]: ${st.explanation}`;
  }

  tl.innerHTML = "";
  const b0 = document.createElement("button");
  b0.type = "button";
  b0.className = "timeline-item" + (solverState.playerActive && solverState.playerIndex === 0 ? " active" : "");
  b0.textContent = "0. Trạng thái ban đầu (UNKNOWN)";
  b0.addEventListener("click", () => {
    stopSolverAutoPlay();
    solverState.playerActive = true;
    solverState.playerIndex = 0;
    renderSolutionPlayerUI();
    renderSolverBoard();
  });
  tl.appendChild(b0);

  res.steps.forEach((st) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "timeline-item" + (solverState.playerActive && solverState.playerIndex === st.stepNumber ? " active" : "");
    const tag = st.isGuess ? "Giả thiết" : "Chắc chắn";
    b.textContent = `${st.stepNumber}. [${tag} • ${st.technique}] ${st.explanation}`;
    b.addEventListener("click", () => {
      stopSolverAutoPlay();
      solverState.playerActive = true;
      solverState.playerIndex = st.stepNumber;
      renderSolutionPlayerUI();
      renderSolverBoard();
    });
    tl.appendChild(b);
  });
}

function startSolverAutoPlay() {
  stopSolverAutoPlay();
  const steps = solverState.result?.steps || [];
  if (!steps.length) return;
  solverState.playerActive = true;
  if (solverState.playerIndex >= steps.length) {
    solverState.playerIndex = 0;
  }
  renderSolutionPlayerUI();
  renderSolverBoard();
  const speed = Number(document.getElementById("sp-speed").value || 700);
  solverState.autoPlayTimer = setInterval(() => {
    if (solverState.playerIndex < steps.length) {
      solverState.playerIndex += 1;
      renderSolutionPlayerUI();
      renderSolverBoard();
    } else {
      stopSolverAutoPlay();
    }
  }, speed);
}

function setSolverLoading(isLoading) {
  const btn = document.getElementById("solver-run-btn");
  const loadingBox = document.getElementById("solver-loading-box");
  const badge = document.getElementById("solver-status-badge");
  if (solverState.loadingTicker) {
    clearInterval(solverState.loadingTicker);
    solverState.loadingTicker = null;
  }
  if (isLoading) {
    btn.disabled = true;
    btn.innerHTML = `<span class="spinner spinner-sm" aria-hidden="true"></span>Đang tìm lời giải...`;
    badge.textContent = "Đang giải...";
    loadingBox.classList.remove("hidden");
    const started = performance.now();
    const txt = document.getElementById("solver-loading-text");
    txt.textContent = "Đang giải Nonogram... (0.0s)";
    solverState.loadingTicker = setInterval(() => {
      txt.textContent = `Đang giải Nonogram... (${((performance.now() - started) / 1000).toFixed(1)}s)`;
    }, 100);
  } else {
    btn.disabled = false;
    btn.textContent = "Tìm lời giải (Solve)";
    loadingBox.classList.add("hidden");
  }
}

function renderSolverResult(result) {
  stopSolverAutoPlay();
  solverState.result = result;
  solverState.selectedSolutionIdx = 0;
  solverState.playerActive = false;
  solverState.playerIndex = result.steps?.length || 0;

  document.getElementById("sv-status").textContent = result.status;
  document.getElementById("sv-sol-count").textContent = result.solutions_count;
  document.getElementById("sv-states").textContent = result.states_explored;
  document.getElementById("sv-time").textContent = `${result.elapsed_ms} ms`;
  document.getElementById("solver-status-badge").textContent = result.status;

  const bannerType =
    result.status === "UNIQUE_SOLUTION"
      ? "success"
      : result.status === "MULTIPLE_SOLUTIONS" || result.status === "SEARCH_LIMIT_REACHED"
        ? "warning"
        : "error";
  showBanner("solver-status-banner", `[${result.status}] ${result.message}`, bannerType);

  const solTabs = document.getElementById("solver-solution-tabs");
  solTabs.innerHTML = "";
  if (result.solutions && result.solutions.length > 1) {
    solTabs.classList.remove("hidden");
    result.solutions.forEach((_, idx) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "btn btn-sm " + (idx === 0 ? "btn-primary" : "");
      b.textContent = `Nghiệm ${idx + 1}`;
      b.addEventListener("click", () => {
        solverState.selectedSolutionIdx = idx;
        solTabs.querySelectorAll("button").forEach((x, j) => {
          x.className = "btn btn-sm " + (j === idx ? "btn-primary" : "");
        });
        solverState.playerActive = false;
        renderSolverBoard();
      });
      solTabs.appendChild(b);
    });
  } else {
    solTabs.classList.add("hidden");
  }

  renderSolutionPlayerUI();
  renderSolverBoard();
}

function renderLevelsList() {
  const wrap = document.getElementById("levels-list");
  wrap.innerHTML = "";
  if (!creatorState.levels.length) {
    wrap.innerHTML = `<p class="muted small-note">Không tìm thấy màn chơi phù hợp.</p>`;
    return;
  }
  creatorState.levels.forEach((lvl) => {
    const item = document.createElement("div");
    item.className = "level-item" + (creatorState.editingId === lvl.id ? " active" : "");
    const row = document.createElement("div");
    row.style.cssText = "display:flex;justify-content:space-between;align-items:center;gap:6px;";
    const titleEl = document.createElement("strong");
    titleEl.textContent = lvl.name;
    const favBtn = document.createElement("button");
    favBtn.type = "button";
    favBtn.className = "btn btn-sm";
    favBtn.style.cssText = "padding:2px 7px;line-height:1.1;";
    favBtn.title = "Đánh dấu yêu thích";
    favBtn.textContent = lvl.is_favorite ? "★" : "☆";
    favBtn.addEventListener("click", async (ev) => {
      ev.stopPropagation();
      const res = await api(`/api/levels/${encodeURIComponent(lvl.id)}/favorite`, { method: "POST" });
      if (creatorState.editingId === lvl.id) {
        document.getElementById("cfg-favorite").checked = res.level.is_favorite;
      }
      await loadLevels();
    });
    row.appendChild(titleEl);
    row.appendChild(favBtn);

    const meta = document.createElement("small");
    meta.textContent = `${lvl.id} • ${lvl.height}×${lvl.width} • ${lvl.difficulty} • ${lvl.pack || "Custom"}`;
    item.appendChild(row);
    item.appendChild(meta);
    item.addEventListener("click", () => loadLevelIntoCreator(lvl));
    wrap.appendChild(item);
  });
}

function loadLevelIntoCreator(lvl) {
  creatorState.editingId = lvl.id;
  creatorState.width = lvl.width;
  creatorState.height = lvl.height;
  creatorState.undoStack = [];
  creatorState.redoStack = [];
  updateUndoRedoButtons();

  if (lvl.answer) {
    creatorState.grid = lvl.answer.map((row) =>
      row.map((val) => (val === 1 ? "FILLED" : "UNKNOWN"))
    );
  } else {
    creatorState.grid = Array.from({ length: lvl.height }, () =>
      Array(lvl.width).fill("UNKNOWN")
    );
  }

  document.getElementById("cfg-id").value = lvl.id;
  document.getElementById("cfg-name").value = lvl.name;
  document.getElementById("cfg-desc").value = lvl.description || "";
  document.getElementById("cfg-difficulty").value = lvl.difficulty || "easy";
  document.getElementById("cfg-pack").value = lvl.pack || "Custom";
  document.getElementById("cfg-favorite").checked = Boolean(lvl.is_favorite);
  document.getElementById("cfg-published").checked = lvl.published !== false;

  const sc = lvl.scoring || {};
  document.getElementById("cfg-score-enabled").value = String(sc.enabled ?? true);
  document.getElementById("cfg-score-base").value = sc.base_completion ?? 100;
  document.getElementById("cfg-score-nohint").value = sc.no_hint_bonus ?? 20;
  document.getElementById("cfg-score-noerr").value = sc.no_error_bonus ?? 20;
  document.getElementById("cfg-score-hintpen").value = sc.hint_penalty ?? 5;
  document.getElementById("cfg-score-errpen").value = sc.error_penalty ?? 2;

  creatorState.hiddenCluesEnabled = Boolean(lvl.hidden_clues_enabled);
  creatorState.hiddenThreshold = Number(lvl.hidden_reveal_threshold || 3);
  creatorState.hiddenRows = new Set(lvl.hidden_rows || []);
  creatorState.hiddenColumns = new Set(lvl.hidden_columns || []);
  if (creatorState.hiddenCluesEnabled && !creatorState.hiddenRows.size && !creatorState.hiddenColumns.size) {
    setAllHiddenLines(creatorState, creatorState.height, creatorState.width);
  }

  hideBanner("creator-status-banner");
  hideBanner("creator-check-banner");
  renderCreatorBoard();
  renderLevelsList();
}

document.addEventListener("DOMContentLoaded", async () => {
  if (APP_BASE !== "") {
    const backLink = document.getElementById("hub-back-link");
    if (backLink) backLink.classList.remove("hidden");
  }

  window.addEventListener("pointerup", endPaintStroke);
  window.addEventListener("pointercancel", endPaintStroke);

  // Size presets & resize
  document.querySelectorAll("[data-preset]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const n = Number(btn.dataset.preset);
      resizeCreatorBoard(n, n);
    });
  });

  document.getElementById("creator-resize-btn").addEventListener("click", () => {
    resizeCreatorBoard(
      document.getElementById("creator-width").value,
      document.getElementById("creator-height").value
    );
  });

  // Paint tool buttons
  document.querySelectorAll("[data-tool]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("[data-tool]").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      creatorState.tool = btn.dataset.tool;
    });
  });

  // Undo / Redo / Clear / Preview
  document.getElementById("creator-undo-btn").addEventListener("click", () => {
    if (!creatorState.undoStack.length) return;
    creatorState.redoStack.push({
      width: creatorState.width,
      height: creatorState.height,
      grid: cloneGrid(creatorState.grid),
    });
    const prev = creatorState.undoStack.pop();
    creatorState.width = prev.width;
    creatorState.height = prev.height;
    creatorState.grid = prev.grid;
    updateUndoRedoButtons();
    renderCreatorBoard();
  });

  document.getElementById("creator-redo-btn").addEventListener("click", () => {
    if (!creatorState.redoStack.length) return;
    creatorState.undoStack.push({
      width: creatorState.width,
      height: creatorState.height,
      grid: cloneGrid(creatorState.grid),
    });
    const nxt = creatorState.redoStack.pop();
    creatorState.width = nxt.width;
    creatorState.height = nxt.height;
    creatorState.grid = nxt.grid;
    updateUndoRedoButtons();
    renderCreatorBoard();
  });

  document.getElementById("creator-clear-btn").addEventListener("click", () => {
    pushUndoSnapshot();
    creatorState.grid = Array.from({ length: creatorState.height }, () =>
      Array(creatorState.width).fill("UNKNOWN")
    );
    hideBanner("creator-check-banner");
    renderCreatorBoard();
  });

  document.getElementById("creator-preview-btn").addEventListener("click", () => {
    creatorState.previewMode = !creatorState.previewMode;
    document.getElementById("creator-preview-btn").textContent = creatorState.previewMode
      ? "Thoát xem trước"
      : "Xem trước";
    renderCreatorBoard();
  });

  // Hidden Clues controls for Creator
  document.getElementById("creator-hidden-clues-toggle").addEventListener("change", (e) => {
    creatorState.hiddenCluesEnabled = e.target.checked;
    if (creatorState.hiddenCluesEnabled && !creatorState.hiddenRows.size && !creatorState.hiddenColumns.size) {
      setAllHiddenLines(creatorState, creatorState.height, creatorState.width);
    }
    renderCreatorBoard();
  });
  document.getElementById("creator-hide-all-btn").addEventListener("click", () => {
    setAllHiddenLines(creatorState, creatorState.height, creatorState.width);
    renderCreatorBoard();
  });
  document.getElementById("creator-unhide-all-btn").addEventListener("click", () => {
    clearAllHiddenLines(creatorState);
    renderCreatorBoard();
  });

  // New / Save / Copy / Delete
  document.getElementById("creator-new-btn").addEventListener("click", () => {
    creatorState.editingId = null;
    creatorState.undoStack = [];
    creatorState.redoStack = [];
    updateUndoRedoButtons();
    clearAllHiddenLines(creatorState);
    creatorState.grid = Array.from({ length: creatorState.height }, () =>
      Array(creatorState.width).fill("UNKNOWN")
    );
    document.getElementById("cfg-id").value = `nonogram-${Date.now().toString().slice(-4)}`;
    document.getElementById("cfg-name").value = "Màn Nonogram mới";
    document.getElementById("cfg-desc").value = "";
    renderCreatorBoard();
    renderLevelsList();
    hideBanner("creator-status-banner");
  });

  document.getElementById("creator-save-btn").addEventListener("click", async () => {
    try {
      const payload = readLevelPayload();
      let res;
      if (creatorState.editingId) {
        res = await api(`/api/levels/${encodeURIComponent(creatorState.editingId)}`, {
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
      showBanner("creator-status-banner", `Đã lưu màn '${res.level.id}' thành công!`, "success");
    } catch (err) {
      showBanner("creator-status-banner", err.message, "error");
    }
  });

  document.getElementById("creator-copy-btn").addEventListener("click", async () => {
    if (!creatorState.editingId) {
      showBanner("creator-status-banner", "Hãy lưu hoặc chọn màn chơi trước khi sao chép.", "warning");
      return;
    }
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
      await api(`/api/levels/${encodeURIComponent(creatorState.editingId)}`, {
        method: "DELETE",
      });
      creatorState.editingId = null;
      await loadLevels();
      if (creatorState.levels.length) loadLevelIntoCreator(creatorState.levels[0]);
      showBanner("creator-status-banner", "Đã xóa màn chơi.", "success");
    } catch (err) {
      showBanner("creator-status-banner", err.message, "error");
    }
  });

  // Uniqueness & Clue Verification
  document.getElementById("creator-check-btn").addEventListener("click", async () => {
    computeLocalClues();
    showBanner("creator-check-banner", "Đang kiểm tra tính duy nhất của nghiệm...", "info");
    try {
      const res = await api("/api/creator/check", {
        method: "POST",
        body: JSON.stringify({
          width: creatorState.width,
          height: creatorState.height,
          rows: creatorState.rows,
          columns: creatorState.columns,
        }),
      });
      const kind =
        res.status === "UNIQUE_SOLUTION"
          ? "success"
          : res.status === "MULTIPLE_SOLUTIONS" || res.status === "SEARCH_LIMIT_REACHED"
            ? "warning"
            : "error";
      showBanner(
        "creator-check-banner",
        `[${res.status}] ${res.message} (${res.states_explored} trạng thái, ${res.elapsed_ms} ms).`,
        kind
      );
    } catch (err) {
      showBanner("creator-check-banner", err.message, "error");
    }
  });

  // JSON Export / Import
  document.getElementById("creator-export-btn").addEventListener("click", () => {
    const payload = readLevelPayload();
    document.getElementById("creator-json-box").value = JSON.stringify(payload, null, 2);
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
      showBanner("creator-status-banner", `Đã nhập ${res.imported_count} màn chơi từ JSON.`, "success");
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

  document.getElementById("levels-search").addEventListener("input", loadLevels);
  document.getElementById("levels-diff-filter").addEventListener("change", loadLevels);
  document.getElementById("levels-pack-filter").addEventListener("change", loadLevels);
  document.getElementById("levels-fav-only").addEventListener("change", loadLevels);

  // Navigation switching
  document.querySelectorAll(".nav-btn[data-view]").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (!btn.disabled) switchView(btn.dataset.view);
    });
  });

  // Solver UI Tabs & Controls
  document.querySelectorAll("[data-solver-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      solverState.activeTab = btn.dataset.solverTab;
      document.querySelectorAll("[data-solver-tab]").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll("#view-solver .tab-panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      document.getElementById(`solver-tab-${solverState.activeTab}`).classList.add("active");
      if (solverState.activeTab !== "manual") {
        syncSolverTextFromManual();
      }
    });
  });

  document.querySelectorAll("[data-solver-preset]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const n = Number(btn.dataset.solverPreset);
      resizeSolverDimensions(n, n);
    });
  });

  document.getElementById("solver-resize-btn").addEventListener("click", () => {
    resizeSolverDimensions(
      document.getElementById("solver-width").value,
      document.getElementById("solver-height").value
    );
  });

  document.getElementById("solver-zoom").addEventListener("change", renderSolverBoard);

  document.getElementById("solver-from-creator-btn").addEventListener("click", () => {
    computeLocalClues();
    solverState.width = creatorState.width;
    solverState.height = creatorState.height;
    solverState.rows = creatorState.rows.map((r) => [...r]);
    solverState.columns = creatorState.columns.map((c) => [...c]);
    solverState.hiddenCluesEnabled = Boolean(creatorState.hiddenCluesEnabled);
    solverState.hiddenThreshold = creatorState.hiddenThreshold || 3;
    solverState.hiddenRows = new Set(creatorState.hiddenRows);
    solverState.hiddenColumns = new Set(creatorState.hiddenColumns);
    solverState.result = null;
    renderSolverManualClues();
    syncSolverTextFromManual();
    renderSolverBoard();
    showBanner("solver-status-banner", "Đã nạp gợi ý từ Creator vào Solver.", "info");
  });

  document.getElementById("solver-load-level-select").addEventListener("change", async (e) => {
    const id = e.target.value;
    if (!id) return;
    const res = await api(`/api/levels/${encodeURIComponent(id)}`);
    const lvl = res.level;
    solverState.width = lvl.width;
    solverState.height = lvl.height;
    solverState.rows = lvl.rows.map((r) => [...r]);
    solverState.columns = lvl.columns.map((c) => [...c]);
    solverState.hiddenCluesEnabled = Boolean(lvl.hidden_clues_enabled);
    solverState.hiddenThreshold = Number(lvl.hidden_reveal_threshold || 3);
    solverState.hiddenRows = new Set(lvl.hidden_rows || []);
    solverState.hiddenColumns = new Set(lvl.hidden_columns || []);
    if (solverState.hiddenCluesEnabled && !solverState.hiddenRows.size && !solverState.hiddenColumns.size) {
      setAllHiddenLines(solverState, solverState.height, solverState.width);
    }
    solverState.result = null;
    renderSolverManualClues();
    syncSolverTextFromManual();
    renderSolverBoard();
    showBanner("solver-status-banner", `Đã nạp màn '${lvl.name}'.`, "info");
  });

  // Hidden Clues controls for Solver
  document.getElementById("solver-hidden-clues-toggle").addEventListener("change", (e) => {
    solverState.hiddenCluesEnabled = e.target.checked;
    if (solverState.hiddenCluesEnabled && !solverState.hiddenRows.size && !solverState.hiddenColumns.size) {
      setAllHiddenLines(solverState, solverState.height, solverState.width);
    }
    renderSolverBoard();
  });
  document.getElementById("solver-hide-all-btn").addEventListener("click", () => {
    setAllHiddenLines(solverState, solverState.height, solverState.width);
    renderSolverBoard();
  });
  document.getElementById("solver-unhide-all-btn").addEventListener("click", () => {
    clearAllHiddenLines(solverState);
    renderSolverBoard();
  });

  document.getElementById("solver-parse-text-btn").addEventListener("click", async () => {
    try {
      const text = document.getElementById("solver-text-input").value;
      const parsed = await api("/api/solver/parse-text", {
        method: "POST",
        body: JSON.stringify({ text }),
      });
      solverState.width = parsed.width;
      solverState.height = parsed.height;
      solverState.rows = parsed.rows;
      solverState.columns = parsed.columns;
      try {
        const rawObj = JSON.parse(rawJson);
        if (rawObj && typeof rawObj.hidden_clues_enabled === "boolean") {
          solverState.hiddenCluesEnabled = rawObj.hidden_clues_enabled;
          solverState.hiddenThreshold = Number(rawObj.hidden_reveal_threshold || 3);
          solverState.hiddenRows = new Set(rawObj.hidden_rows || []);
          solverState.hiddenColumns = new Set(rawObj.hidden_columns || []);
          if (solverState.hiddenCluesEnabled && !solverState.hiddenRows.size && !solverState.hiddenColumns.size) {
            setAllHiddenLines(solverState, solverState.height, solverState.width);
          }
        }
      } catch (_) {}
      solverState.result = null;
      renderSolverManualClues();
      syncSolverTextFromManual();
      renderSolverBoard();
      showBanner("solver-status-banner", `Nạp văn bản thành công (${parsed.height}×${parsed.width}).`, "success");
    } catch (err) {
      showBanner("solver-status-banner", err.message, "error");
    }
  });

  document.getElementById("solver-parse-json-btn").addEventListener("click", async () => {
    try {
      const rawJson = document.getElementById("solver-json-input").value;
      const parsed = await api("/api/solver/parse-json", {
        method: "POST",
        body: JSON.stringify({ raw_json: rawJson, compat_zero: true }),
      });
      solverState.width = parsed.width;
      solverState.height = parsed.height;
      solverState.rows = parsed.rows;
      solverState.columns = parsed.columns;
      try {
        const rawObj = JSON.parse(rawJson);
        if (rawObj && typeof rawObj.hidden_clues_enabled === "boolean") {
          solverState.hiddenCluesEnabled = rawObj.hidden_clues_enabled;
          solverState.hiddenThreshold = Number(rawObj.hidden_reveal_threshold || 3);
          solverState.hiddenRows = new Set(rawObj.hidden_rows || []);
          solverState.hiddenColumns = new Set(rawObj.hidden_columns || []);
          if (solverState.hiddenCluesEnabled && !solverState.hiddenRows.size && !solverState.hiddenColumns.size) {
            setAllHiddenLines(solverState, solverState.height, solverState.width);
          }
        }
      } catch (_) {}
      solverState.result = null;
      renderSolverManualClues();
      syncSolverTextFromManual();
      renderSolverBoard();
      showBanner("solver-status-banner", `Nạp JSON thành công (${parsed.height}×${parsed.width}).`, "success");
    } catch (err) {
      showBanner("solver-status-banner", err.message, "error");
    }
  });

  document.getElementById("solver-export-json-btn").addEventListener("click", syncSolverTextFromManual);

  document.getElementById("solver-run-btn").addEventListener("click", async () => {
    setSolverLoading(true);
    try {
      // Collect manual inputs fresh if on manual tab
      const payload = {
        max_states: Number(document.getElementById("solver-max-states").value || 100000),
        timeout_seconds: Number(document.getElementById("solver-timeout").value || 10),
        max_solutions: Number(document.getElementById("solver-max-solutions").value || 2),
        max_line_patterns: Number(document.getElementById("solver-max-patterns").value || 50000),
        record_steps: true,
      };
      if (solverState.activeTab === "text") {
        payload.board_text = document.getElementById("solver-text-input").value;
      } else if (solverState.activeTab === "json") {
        payload.raw_json = document.getElementById("solver-json-input").value;
      } else {
        const rowInputs = document.querySelectorAll("#solver-row-clues-inputs input");
        const colInputs = document.querySelectorAll("#solver-col-clues-inputs input");
        solverState.rows = Array.from(rowInputs).map((inp, idx) => {
          try {
            return parseClueLineText(inp.value);
          } catch (err) {
            throw new Error(`Hàng ${idx + 1}: ${err.message}`);
          }
        });
        solverState.columns = Array.from(colInputs).map((inp, idx) => {
          try {
            return parseClueLineText(inp.value);
          } catch (err) {
            throw new Error(`Cột ${idx + 1}: ${err.message}`);
          }
        });
        payload.width = solverState.width;
        payload.height = solverState.height;
        payload.rows = solverState.rows;
        payload.columns = solverState.columns;
      }
      const res = await api("/api/solver/solve", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      renderSolverResult(res);
    } catch (err) {
      document.getElementById("solver-status-badge").textContent = "INVALID_INPUT";
      showBanner("solver-status-banner", err.message, "error");
    } finally {
      setSolverLoading(false);
    }
  });

  renderSolverManualClues();
  renderSolverBoard();

  // Play UI controls & stroke flush
  const flushPlayStroke = async () => {
    if (!playState.painting) return;
    playState.painting = false;
    const pendingMoves = playState.strokeMoves;
    playState.strokeMoves = [];
    playState.strokeVisited.clear();
    if (pendingMoves.length > 0) {
      try {
        await evaluatePlayMoves(pendingMoves);
      } catch (err) {
        showBanner("play-status-banner", err.message, "error");
      }
    }
  };
  window.addEventListener("pointerup", flushPlayStroke);
  window.addEventListener("pointercancel", flushPlayStroke);

  document.querySelectorAll("[data-play-tool]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("[data-play-tool]").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      playState.tool = btn.dataset.playTool;
    });
  });

  document.getElementById("play-level-select").addEventListener("change", async (e) => {
    const id = e.target.value;
    if (!id || id === "__creator_custom__") return;
    const res = await api(`/api/levels/${encodeURIComponent(id)}`);
    loadLevelIntoPlay(res.level);
  });

  document.getElementById("play-from-creator-btn").addEventListener("click", () => {
    const payload = readLevelPayload();
    loadLevelIntoPlay({ ...payload, id: "__creator_custom__", name: payload.name || "Màn từ Creator" });
  });

  document.getElementById("play-restart-btn").addEventListener("click", resetPlayBoardState);
  document.getElementById("play-next-level-btn").addEventListener("click", playNextLevel);
  document.getElementById("play-banner-next-btn").addEventListener("click", playNextLevel);
  document.getElementById("play-banner-replay-btn").addEventListener("click", resetPlayBoardState);
  document.getElementById("play-banner-creator-btn").addEventListener("click", () => switchView("creator"));
  document.getElementById("play-validation-mode").addEventListener("change", () => evaluatePlayMoves([]));
  document.getElementById("play-check-immediate").addEventListener("change", () => evaluatePlayMoves([]));
  document.getElementById("play-hidden-clues-toggle").addEventListener("change", (e) => {
    playState.hiddenCluesEnabled = e.target.checked;
    if (playState.hiddenCluesEnabled && !playState.hiddenRows.size && !playState.hiddenColumns.size) {
      setAllHiddenLines(playState, playState.height, playState.width);
    }
    renderPlayBoard();
  });
  document.getElementById("play-hide-all-btn").addEventListener("click", () => {
    setAllHiddenLines(playState, playState.height, playState.width);
    document.getElementById("play-hidden-clues-toggle").checked = true;
    renderPlayBoard();
  });
  document.getElementById("play-unhide-all-btn").addEventListener("click", () => {
    clearAllHiddenLines(playState);
    document.getElementById("play-hidden-clues-toggle").checked = false;
    renderPlayBoard();
  });
  document.getElementById("play-hint-filled-btn").addEventListener("click", () => requestPlayHint("filled"));
  document.getElementById("play-hint-empty-btn").addEventListener("click", () => requestPlayHint("empty"));
  document.getElementById("play-hint-line-btn").addEventListener("click", () => requestPlayHint("line"));

  // Solution Player buttons
  document.getElementById("sp-reset-btn").addEventListener("click", () => {
    stopSolverAutoPlay();
    if (!solverState.result?.steps?.length) return;
    solverState.playerActive = true;
    solverState.playerIndex = 0;
    renderSolutionPlayerUI();
    renderSolverBoard();
  });
  document.getElementById("sp-prev-btn").addEventListener("click", () => {
    stopSolverAutoPlay();
    if (!solverState.result?.steps?.length) return;
    solverState.playerActive = true;
    if (solverState.playerIndex > 0) solverState.playerIndex -= 1;
    renderSolutionPlayerUI();
    renderSolverBoard();
  });
  document.getElementById("sp-next-btn").addEventListener("click", () => {
    stopSolverAutoPlay();
    const total = solverState.result?.steps?.length || 0;
    if (!total) return;
    if (!solverState.playerActive) {
      solverState.playerActive = true;
      solverState.playerIndex = 0;
    }
    if (solverState.playerIndex < total) solverState.playerIndex += 1;
    renderSolutionPlayerUI();
    renderSolverBoard();
  });
  document.getElementById("sp-play-btn").addEventListener("click", startSolverAutoPlay);
  document.getElementById("sp-pause-btn").addEventListener("click", stopSolverAutoPlay);

  await loadLevels();
  if (creatorState.levels.length > 0) {
    loadLevelIntoCreator(creatorState.levels[0]);
    loadLevelIntoPlay(creatorState.levels[0]);
  } else {
    renderCreatorBoard();
    resetPlayBoardState();
  }
});
