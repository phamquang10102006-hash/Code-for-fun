/* Minesweeper Studio Frontend — Phase 7 Solver UI, Probability, Hint & Solution Player */

const APP_BASE = window.location.pathname.startsWith("/games/minesweeper")
  ? "/games/minesweeper"
  : "";

async function api(url, options = {}) {
  const { signal, headers, ...rest } = options;
  const res = await fetch(`${APP_BASE}${url}`, {
    headers: { "Content-Type": "application/json", ...(headers || {}) },
    signal,
    ...rest,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `HTTP ${res.status}`);
  }
  return data;
}

const uiState = {
  sessionId: null,
  state: null,
  settings: {
    playMode: "random",
    questionMarkEnabled: false,
    chordingEnabled: true,
  },
  difficulty: "beginner",
  activeView: "play",
  activeTool: "reveal", // "reveal" | "flag" | "question"
  timerIntervalId: null,
  displaySeconds: 0,
  busy: false,
  boardEpoch: 0,
  activeHint: null,
  solverAbortController: null,
  solverRequestSeq: 0,
  solverResult: null,
  replay: {
    stepIndex: 0, // 0 = before step 1; 1..N = after step k
    playing: false,
    timerId: null,
  },
};

function formatTime(seconds) {
  const safe = Math.max(0, Number(seconds) || 0);
  const mins = Math.floor(safe / 60);
  const secs = safe % 60;
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

function showFeedback(message, isInfo = false) {
  const box = document.getElementById("play-feedback");
  if (!box) return;
  if (!message) {
    box.classList.add("hidden");
    box.textContent = "";
    box.classList.remove("info");
    return;
  }
  box.textContent = message;
  box.classList.toggle("info", Boolean(isInfo));
  box.classList.remove("hidden");
}

function stopTimerTicker() {
  if (uiState.timerIntervalId !== null) {
    window.clearInterval(uiState.timerIntervalId);
    uiState.timerIntervalId = null;
  }
}

function syncTimerTicker() {
  stopTimerTicker();
  const status = uiState.state?.gameStatus;
  uiState.displaySeconds = uiState.state?.elapsedSeconds ?? 0;
  const timerEl = document.getElementById("hud-timer");
  if (timerEl) timerEl.textContent = formatTime(uiState.displaySeconds);

  if (status === "PLAYING") {
    uiState.timerIntervalId = window.setInterval(() => {
      uiState.displaySeconds += 1;
      if (timerEl) timerEl.textContent = formatTime(uiState.displaySeconds);
    }, 1000);
  }
}

function setActiveTool(tool) {
  if (tool === "question" && !uiState.settings.questionMarkEnabled) {
    return;
  }
  uiState.activeTool = tool;
  document.querySelectorAll(".tool-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.tool === tool);
  });
}

function syncToolControls() {
  const qEnabled = Boolean(uiState.settings.questionMarkEnabled);
  const qToggle = document.getElementById("toggle-question-mark");
  const cToggle = document.getElementById("toggle-chording");
  const qBtn = document.getElementById("tool-question");

  if (qToggle) qToggle.checked = qEnabled;
  if (cToggle) cToggle.checked = Boolean(uiState.settings.chordingEnabled);

  if (qBtn) {
    qBtn.classList.toggle("hidden", !qEnabled);
    qBtn.disabled = !qEnabled;
  }
  if (!qEnabled && uiState.activeTool === "question") {
    setActiveTool("reveal");
  }
}

const ACTIVE_SESSION_STORAGE_KEY = "ms_active_session_id";
let pendingSavedSession = null;

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function downloadJsonFile(filename, data) {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function showBoxMessage(elId, message, isInfo = false) {
  const box = document.getElementById(elId);
  if (!box) return;
  if (!message) {
    box.classList.add("hidden");
    box.textContent = "";
    box.classList.remove("info");
    return;
  }
  box.textContent = message;
  box.classList.toggle("info", Boolean(isInfo));
  box.classList.remove("hidden");
}

function applySessionPayload(payload, { preserveHint = false } = {}) {
  const prevRevealed = uiState.state?.revealedCells?.length ?? -1;
  const prevFlags = uiState.state?.flaggedCells?.length ?? -1;
  const prevSession = uiState.sessionId;

  uiState.sessionId = payload.sessionId;
  uiState.state = payload.state;
  if (payload.settings) {
    uiState.settings = { ...uiState.settings, ...payload.settings };
  }

  try {
    const st = uiState.state?.gameStatus;
    if (st === "WON" || st === "LOST") {
      if (window.localStorage.getItem(ACTIVE_SESSION_STORAGE_KEY) === payload.sessionId) {
        window.localStorage.removeItem(ACTIVE_SESSION_STORAGE_KEY);
      }
    } else if (payload.sessionId) {
      window.localStorage.setItem(ACTIVE_SESSION_STORAGE_KEY, payload.sessionId);
    }
  } catch {
    // Ignore storage unavailability
  }

  const abandonBtn = document.getElementById("btn-abandon-current");
  if (abandonBtn) {
    const isFinished = ["WON", "LOST"].includes(uiState.state?.gameStatus);
    abandonBtn.classList.toggle("hidden", !uiState.sessionId || isFinished);
  }
  if (pendingSavedSession && pendingSavedSession.sessionId === payload.sessionId) {
    pendingSavedSession = null;
    document.getElementById("resume-session-banner")?.classList.add("hidden");
  }

  const nextRevealed = uiState.state?.revealedCells?.length ?? 0;
  const nextFlags = uiState.state?.flaggedCells?.length ?? 0;
  if (
    !preserveHint &&
    (prevSession !== uiState.sessionId || prevRevealed !== nextRevealed || prevFlags !== nextFlags)
  ) {
    uiState.boardEpoch += 1;
    uiState.activeHint = null;
    invalidateSolverState();
  }

  syncToolControls();
  renderAll();
  syncTimerTicker();
}

function renderHudAndOverlays() {
  const st = uiState.state;
  if (!st) return;

  const minesEl = document.getElementById("hud-mines");
  const revealsEl = document.getElementById("hud-reveals");
  const flagsEl = document.getElementById("hud-flags");
  const hintsEl = document.getElementById("hud-hints");
  const statusEl = document.getElementById("hud-status");
  const modeEl = document.getElementById("hud-play-mode");
  const pauseBtn = document.getElementById("btn-pause-resume");
  const pauseOverlay = document.getElementById("pause-overlay");
  const banner = document.getElementById("result-banner");
  const bannerTitle = document.getElementById("result-title");
  const bannerDetail = document.getElementById("result-detail");

  if (minesEl) minesEl.textContent = String(st.remainingMineCounter);
  if (revealsEl) revealsEl.textContent = String(st.revealActions ?? 0);
  if (flagsEl) flagsEl.textContent = String(st.flagCount ?? 0);
  if (hintsEl) hintsEl.textContent = `${st.hintsUsed ?? 0} (-${st.hintPenalty ?? 0})`;
  renderHintCard();

  if (statusEl) {
    statusEl.textContent = st.gameStatus;
    statusEl.className = "pill";
    if (st.gameStatus === "WON") statusEl.classList.add("ok");
    else if (st.gameStatus === "LOST") statusEl.classList.add("lost");
    else if (st.gameStatus === "PAUSED") statusEl.classList.add("warn");
  }

  if (modeEl) {
    const pm = uiState.settings.playMode || "random";
    if (pm === "fixed") modeEl.textContent = "Fixed Level";
    else if (pm === "remix") modeEl.textContent = "Remix Sandbox";
    else modeEl.textContent = "Random Free Play";
  }

  if (pauseBtn) {
    if (st.gameStatus === "PAUSED") {
      pauseBtn.textContent = "Tiếp tục";
      pauseBtn.disabled = false;
    } else if (st.gameStatus === "PLAYING") {
      pauseBtn.textContent = "Tạm dừng";
      pauseBtn.disabled = false;
    } else {
      pauseBtn.textContent = "Tạm dừng";
      pauseBtn.disabled = true;
    }
  }

  if (pauseOverlay) {
    pauseOverlay.classList.toggle("hidden", st.gameStatus !== "PAUSED");
  }

  if (banner && bannerTitle && bannerDetail) {
    const scoreBox = document.getElementById("result-score-summary");
    banner.classList.remove("won", "lost");
    if (st.gameStatus === "WON") {
      banner.classList.add("won");
      bannerTitle.textContent = "Chiến thắng! Bạn đã mở toàn bộ các ô an toàn.";
      bannerDetail.textContent =
        `Độ khó: ${st.difficulty} (${st.boardWidth}×${st.boardHeight}, ${st.mineCount} mìn) • ` +
        `Thời gian: ${formatTime(st.elapsedSeconds)} • Lần mở: ${st.revealActions}`;
      renderScoreSummaryBox(scoreBox, st.scoreBreakdown);
      banner.classList.remove("hidden");
    } else if (st.gameStatus === "LOST") {
      banner.classList.add("lost");
      const wrongCount = (st.wrongFlags || []).length;
      bannerTitle.textContent = "Thua cuộc! Bạn đã mở trúng mìn.";
      bannerDetail.textContent =
        `Thời gian: ${formatTime(st.elapsedSeconds)} • Cờ đặt sai vị trí: ${wrongCount}. ` +
        `Classic Mode không áp dụng ErrorPenalty.`;
      renderScoreSummaryBox(scoreBox, st.scoreBreakdown);
      banner.classList.remove("hidden");
    } else {
      banner.classList.add("hidden");
      if (scoreBox) scoreBox.classList.add("hidden");
    }
  }
}

function renderScoreSummaryBox(box, bd) {
  if (!box) return;
  if (!bd) {
    box.classList.add("hidden");
    box.replaceChildren();
    return;
  }
  const items = [
    ["Base", `+${bd.baseScore ?? 0}`],
    ["Completion", `+${bd.completionBonus ?? 0}`],
    ["Efficiency", `+${bd.efficiencyBonus ?? 0}`],
    ["Hint Penalty", `-${bd.hintPenalty ?? 0}`],
    ["Error Penalty", "0 (Classic Mode)"],
  ];
  const frag = document.createDocumentFragment();
  items.forEach(([lbl, val]) => {
    const sp = document.createElement("span");
    sp.className = "score-chip";
    sp.textContent = `${lbl}: ${val}`;
    frag.appendChild(sp);
  });
  const tot = document.createElement("span");
  tot.className = "score-chip total";
  tot.textContent = `Final Score: ${bd.finalScore ?? 0}`;
  frag.appendChild(tot);
  box.replaceChildren(frag);
  box.classList.remove("hidden");
}

function renderBoard() {
  const st = uiState.state;
  const gridEl = document.getElementById("minesweeper-grid");
  const scrollFrame = document.getElementById("board-scroll-frame");
  if (!st || !gridEl) return;

  const w = st.boardWidth;
  const h = st.boardHeight;
  const cellSize = w >= 24 ? "28px" : w >= 16 ? "32px" : "36px";
  const mobileCellSize = w >= 24 ? "28px" : w >= 16 ? "30px" : "34px";
  gridEl.style.setProperty("--cell-size", cellSize);
  gridEl.style.setProperty("--cell-size-mobile", mobileCellSize);
  gridEl.style.gridTemplateColumns = `repeat(${w}, var(--cell-size, 34px))`;

  if (scrollFrame) {
    scrollFrame.classList.toggle("wide-board", w >= 18);
  }

  const revealedSet = new Set((st.revealedCells || []).map(([r, c]) => `${r},${c}`));
  const flaggedSet = new Set((st.flaggedCells || []).map(([r, c]) => `${r},${c}`));
  const questionSet = new Set((st.questionCells || []).map(([r, c]) => `${r},${c}`));
  const wrongFlagSet = new Set((st.wrongFlags || []).map(([r, c]) => `${r},${c}`));
  const mineSet = new Set((st.minePositions || []).map(([r, c]) => `${r},${c}`));
  const explodedKey = st.explodedCell ? `${st.explodedCell[0]},${st.explodedCell[1]}` : null;
  const startKey = st.startCell ? `${st.startCell[0]},${st.startCell[1]}` : null;
  const hint = uiState.activeHint;
  const hintKey = hint?.suggestedCell ? `${hint.suggestedCell[0]},${hint.suggestedCell[1]}` : null;
  const isEnded = st.gameStatus === "WON" || st.gameStatus === "LOST";

  const frag = document.createDocumentFragment();
  for (let r = 0; r < h; r++) {
    for (let c = 0; c < w; c++) {
      const key = `${r},${c}`;
      const cellBtn = document.createElement("button");
      cellBtn.type = "button";
      cellBtn.className = "ms-cell";
      cellBtn.dataset.row = String(r);
      cellBtn.dataset.col = String(c);
      cellBtn.setAttribute("role", "gridcell");

      if (isEnded) {
        cellBtn.classList.add("ended");
      }
      if (!isEnded && key === hintKey && hint) {
        if (hint.isProbability) cellBtn.classList.add("hint-prob");
        else if (hint.hintType === "MINE_CELL") cellBtn.classList.add("hint-mine");
        else cellBtn.classList.add("hint-safe");
      }

      if (key === explodedKey) {
        cellBtn.classList.add("mine-exploded");
        cellBtn.textContent = "💥";
        cellBtn.setAttribute("aria-label", `Ô ${r + 1},${c + 1}: mìn đã nổ`);
      } else if (wrongFlagSet.has(key)) {
        cellBtn.classList.add("wrong-flag");
        cellBtn.textContent = "🚩✕";
        cellBtn.setAttribute("aria-label", `Ô ${r + 1},${c + 1}: cắm cờ sai`);
      } else if (flaggedSet.has(key)) {
        cellBtn.classList.add("flagged");
        if (st.gameStatus === "LOST" && mineSet.has(key)) {
          cellBtn.classList.add("true-flag");
        }
        cellBtn.textContent = "🚩";
        cellBtn.setAttribute("aria-label", `Ô ${r + 1},${c + 1}: đã cắm cờ`);
      } else if (st.gameStatus === "LOST" && mineSet.has(key)) {
        cellBtn.classList.add("mine-shown");
        cellBtn.textContent = "💣";
        cellBtn.setAttribute("aria-label", `Ô ${r + 1},${c + 1}: có mìn`);
      } else if (revealedSet.has(key)) {
        const val = st.adjacentMineCounts?.[r]?.[c];
        cellBtn.classList.add("revealed");
        if (typeof val === "number" && val > 0) {
          cellBtn.classList.add("num-cell", `n-${val}`);
          cellBtn.textContent = String(val);
          cellBtn.setAttribute("aria-label", `Ô ${r + 1},${c + 1}: ${val} mìn lân cận`);
        } else {
          cellBtn.setAttribute("aria-label", `Ô ${r + 1},${c + 1}: trống`);
        }
      } else if (questionSet.has(key)) {
        cellBtn.classList.add("questioned");
        cellBtn.textContent = "?";
        cellBtn.setAttribute("aria-label", `Ô ${r + 1},${c + 1}: dấu hỏi`);
      } else if (key === startKey && st.firstClick) {
        cellBtn.classList.add("start-cell");
        cellBtn.textContent = "S";
        cellBtn.setAttribute("aria-label", `Ô ${r + 1},${c + 1}: điểm xuất phát an toàn`);
      } else {
        cellBtn.setAttribute("aria-label", `Ô ${r + 1},${c + 1}: chưa mở`);
      }

      frag.appendChild(cellBtn);
    }
  }

  gridEl.replaceChildren(frag);
}

function renderAll() {
  renderHudAndOverlays();
  renderBoard();
}

function countAdjacentFlagsClient(r, c) {
  const st = uiState.state;
  if (!st) return 0;
  const flaggedSet = new Set((st.flaggedCells || []).map(([fr, fc]) => `${fr},${fc}`));
  let count = 0;
  for (let dr = -1; dr <= 1; dr++) {
    for (let dc = -1; dc <= 1; dc++) {
      if (dr === 0 && dc === 0) continue;
      if (flaggedSet.has(`${r + dr},${c + dc}`)) count += 1;
    }
  }
  return count;
}

async function runAction(fn) {
  if (uiState.busy) return;
  uiState.busy = true;
  showFeedback("");
  try {
    await fn();
  } catch (err) {
    showFeedback(err.message);
  } finally {
    uiState.busy = false;
  }
}

async function startNewGame() {
  const difficulty = uiState.difficulty;
  const firstClickMode = document.getElementById("first-click-mode")?.value || "SAFE_ZERO_REGION";
  const questionMarkEnabled = Boolean(document.getElementById("toggle-question-mark")?.checked);
  const chordingEnabled = Boolean(document.getElementById("toggle-chording")?.checked);
  const seedRaw = document.getElementById("game-seed")?.value?.trim();
  const seed = seedRaw ? Number.parseInt(seedRaw, 10) : null;

  const body = {
    difficulty,
    firstClickMode,
    questionMarkEnabled,
    chordingEnabled,
    seed: Number.isNaN(seed) ? null : seed,
  };

  if (difficulty === "custom") {
    body.width = Number.parseInt(document.getElementById("custom-width")?.value || "12", 10);
    body.height = Number.parseInt(document.getElementById("custom-height")?.value || "10", 10);
    body.mineCount = Number.parseInt(document.getElementById("custom-mines")?.value || "18", 10);
  }

  await runAction(async () => {
    const data = await api("/api/play/new", {
      method: "POST",
      body: JSON.stringify(body),
    });
    applySessionPayload(data);
  });
}

async function handleCellPrimaryAction(r, c, { explicitChord = false } = {}) {
  const st = uiState.state;
  if (!st || !uiState.sessionId) return;
  if (st.gameStatus === "WON" || st.gameStatus === "LOST" || st.gameStatus === "PAUSED") return;

  const isRevealed = (st.revealedCells || []).some(([rr, cc]) => rr === r && cc === c);
  const isFlagged = (st.flaggedCells || []).some(([fr, fc]) => fr === r && fc === c);

  if (isRevealed) {
    if (!uiState.settings.chordingEnabled) return;
    const val = st.adjacentMineCounts?.[r]?.[c];
    if (typeof val !== "number" || val <= 0) return;
    if (!explicitChord && countAdjacentFlagsClient(r, c) !== val) {
      return;
    }
    await runAction(async () => {
      const data = await api(`/api/play/${uiState.sessionId}/chord`, {
        method: "POST",
        body: JSON.stringify({ row: r, col: c }),
      });
      applySessionPayload(data);
    });
    return;
  }

  if (uiState.activeTool === "flag") {
    await handleCellMark(r, c, "cycle");
    return;
  }
  if (uiState.activeTool === "question") {
    const isQ = (st.questionCells || []).some(([qr, qc]) => qr === r && qc === c);
    await handleCellMark(r, c, isQ ? "unmarked" : "question");
    return;
  }

  if (isFlagged) {
    showFeedback("Ô đang được cắm cờ. Bỏ cờ trước khi mở ô.", true);
    return;
  }

  await runAction(async () => {
    const data = await api(`/api/play/${uiState.sessionId}/reveal`, {
      method: "POST",
      body: JSON.stringify({ row: r, col: c }),
    });
    applySessionPayload(data);
  });
}

async function handleCellMark(r, c, mode = "cycle") {
  const st = uiState.state;
  if (!st || !uiState.sessionId) return;
  if (st.gameStatus === "WON" || st.gameStatus === "LOST" || st.gameStatus === "PAUSED") return;

  const isRevealed = (st.revealedCells || []).some(([rr, cc]) => rr === r && cc === c);
  if (isRevealed) return;

  await runAction(async () => {
    const data = await api(`/api/play/${uiState.sessionId}/mark`, {
      method: "POST",
      body: JSON.stringify({ row: r, col: c, mode }),
    });
    applySessionPayload(data);
  });
}

function switchView(target) {
  if (uiState.activeView === "solver" && target !== "solver") {
    abortActiveSolverRequest();
    stopReplayTimer();
  }
  uiState.activeView = target;
  document.querySelectorAll(".nav-btn[data-view]").forEach((b) =>
    b.classList.toggle("active", b.dataset.view === target)
  );
  document.querySelectorAll(".view").forEach((v) =>
    v.classList.toggle("hidden", v.id !== `view-${target}`)
  );
  if (target === "solver") {
    renderSolverVisualization();
    analyzeCurrentBoard();
  } else if (target === "stats") {
    refreshProgressAndStats();
    refreshLevelsCatalog();
  }
}

function bindEvents() {
  // Navigation tabs
  document.querySelectorAll(".nav-btn[data-view]").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (btn.disabled) return;
      switchView(btn.dataset.view);
    });
  });

  // Difficulty buttons
  document.querySelectorAll(".diff-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      uiState.difficulty = btn.dataset.diff;
      document.querySelectorAll(".diff-btn").forEach((b) =>
        b.classList.toggle("active", b === btn)
      );
      document.getElementById("custom-board-fields")?.classList.toggle(
        "hidden",
        uiState.difficulty !== "custom"
      );
      if (uiState.difficulty !== "custom") {
        startNewGame();
      }
    });
  });

  // Mobile/Desktop tool selector
  document.querySelectorAll(".tool-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (!btn.disabled) setActiveTool(btn.dataset.tool);
    });
  });

  // Settings toggles sync live to active session
  document.getElementById("toggle-question-mark")?.addEventListener("change", async (e) => {
    const enabled = Boolean(e.target.checked);
    uiState.settings.questionMarkEnabled = enabled;
    syncToolControls();
    if (!uiState.sessionId) return;
    await runAction(async () => {
      const data = await api(`/api/play/${uiState.sessionId}/settings`, {
        method: "POST",
        body: JSON.stringify({ questionMarkEnabled: enabled }),
      });
      applySessionPayload(data);
    });
  });

  document.getElementById("toggle-chording")?.addEventListener("change", async (e) => {
    const enabled = Boolean(e.target.checked);
    uiState.settings.chordingEnabled = enabled;
    if (!uiState.sessionId) return;
    await runAction(async () => {
      const data = await api(`/api/play/${uiState.sessionId}/settings`, {
        method: "POST",
        body: JSON.stringify({ chordingEnabled: enabled }),
      });
      applySessionPayload(data);
    });
  });

  // Action buttons
  document.getElementById("btn-new-game")?.addEventListener("click", startNewGame);
  document.getElementById("btn-banner-new")?.addEventListener("click", startNewGame);

  const handleRestart = async () => {
    if (!uiState.sessionId) {
      await startNewGame();
      return;
    }
    await runAction(async () => {
      const data = await api(`/api/play/${uiState.sessionId}/restart`, {
        method: "POST",
        body: JSON.stringify({}),
      });
      applySessionPayload(data);
    });
  };
  document.getElementById("btn-restart-game")?.addEventListener("click", handleRestart);
  document.getElementById("btn-banner-restart")?.addEventListener("click", handleRestart);

  const handlePauseResume = async () => {
    if (!uiState.sessionId || !uiState.state) return;
    const action = uiState.state.gameStatus === "PAUSED" ? "resume" : "pause";
    await runAction(async () => {
      const data = await api(`/api/play/${uiState.sessionId}/${action}`, { method: "POST" });
      applySessionPayload(data);
    });
  };
  document.getElementById("btn-pause-resume")?.addEventListener("click", handlePauseResume);
  document.getElementById("btn-overlay-resume")?.addEventListener("click", handlePauseResume);

  // Delegated Grid Interactions (Desktop click, right-click, dblclick, middle-click + Touch long-press)
  const gridEl = document.getElementById("minesweeper-grid");
  if (gridEl) {
    let longPressTimer = null;
    let longPressTriggered = false;
    let startX = 0;
    let startY = 0;

    const clearLongPress = () => {
      if (longPressTimer !== null) {
        window.clearTimeout(longPressTimer);
        longPressTimer = null;
      }
    };

    gridEl.addEventListener("pointerdown", (e) => {
      const cell = e.target.closest(".ms-cell");
      if (!cell || e.pointerType !== "touch") return;
      longPressTriggered = false;
      startX = e.clientX;
      startY = e.clientY;
      const r = Number.parseInt(cell.dataset.row, 10);
      const c = Number.parseInt(cell.dataset.col, 10);
      longPressTimer = window.setTimeout(() => {
        longPressTriggered = true;
        handleCellMark(r, c, "cycle");
      }, 420);
    });

    gridEl.addEventListener("pointermove", (e) => {
      if (longPressTimer === null) return;
      if (Math.hypot(e.clientX - startX, e.clientY - startY) > 8) {
        clearLongPress();
      }
    });

    gridEl.addEventListener("pointerup", clearLongPress);
    gridEl.addEventListener("pointercancel", clearLongPress);

    gridEl.addEventListener("click", (e) => {
      if (longPressTriggered) {
        longPressTriggered = false;
        e.preventDefault();
        return;
      }
      const cell = e.target.closest(".ms-cell");
      if (!cell) return;
      const r = Number.parseInt(cell.dataset.row, 10);
      const c = Number.parseInt(cell.dataset.col, 10);
      handleCellPrimaryAction(r, c);
    });

    gridEl.addEventListener("dblclick", (e) => {
      const cell = e.target.closest(".ms-cell");
      if (!cell) return;
      const r = Number.parseInt(cell.dataset.row, 10);
      const c = Number.parseInt(cell.dataset.col, 10);
      handleCellPrimaryAction(r, c, { explicitChord: true });
    });

    gridEl.addEventListener("auxclick", (e) => {
      if (e.button !== 1) return;
      const cell = e.target.closest(".ms-cell");
      if (!cell) return;
      e.preventDefault();
      const r = Number.parseInt(cell.dataset.row, 10);
      const c = Number.parseInt(cell.dataset.col, 10);
      handleCellPrimaryAction(r, c, { explicitChord: true });
    });

    gridEl.addEventListener("contextmenu", (e) => {
      const cell = e.target.closest(".ms-cell");
      if (!cell) return;
      e.preventDefault();
      const r = Number.parseInt(cell.dataset.row, 10);
      const c = Number.parseInt(cell.dataset.col, 10);
      handleCellMark(r, c, "cycle");
    });
  }
}

// ---------------- Phase 4: Creator & Board Generator ----------------
const creatorState = {
  width: 9,
  height: 9,
  targetMines: 10,
  mines: new Set(), // "r,c"
  startCell: [4, 4],
  tool: "mine", // "mine" | "start"
  lastValidation: null,
  painting: false,
  paintAction: "add", // "add" | "remove"
  paintedInStroke: new Set(),
};

function showCreatorFeedback(message, isInfo = false) {
  const box = document.getElementById("creator-feedback");
  if (!box) return;
  if (!message) {
    box.classList.add("hidden");
    box.textContent = "";
    box.classList.remove("info");
    return;
  }
  box.textContent = message;
  box.classList.toggle("info", Boolean(isInfo));
  box.classList.remove("hidden");
}

function getCreatorMineList() {
  return Array.from(creatorState.mines)
    .map((key) => key.split(",").map((x) => Number.parseInt(x, 10)))
    .sort((a, b) => (a[0] - b[0]) || (a[1] - b[1]));
}

function countCreatorAdjacentMines(r, c) {
  let count = 0;
  for (let dr = -1; dr <= 1; dr++) {
    for (let dc = -1; dc <= 1; dc++) {
      if (dr === 0 && dc === 0) continue;
      if (creatorState.mines.has(`${r + dr},${c + dc}`)) count += 1;
    }
  }
  return count;
}

function renderCreatorBoard() {
  const gridEl = document.getElementById("creator-grid");
  const scrollFrame = document.getElementById("creator-scroll-frame");
  const minesHud = document.getElementById("creator-hud-mines");
  const startHud = document.getElementById("creator-hud-start");
  if (!gridEl) return;

  const w = creatorState.width;
  const h = creatorState.height;
  const cellSize = w >= 24 ? "28px" : w >= 16 ? "32px" : "36px";
  gridEl.style.setProperty("--cell-size", cellSize);
  gridEl.style.gridTemplateColumns = `repeat(${w}, var(--cell-size, 34px))`;
  if (scrollFrame) scrollFrame.classList.toggle("wide-board", w >= 18);

  if (minesHud) minesHud.textContent = `${creatorState.mines.size} / ${creatorState.targetMines}`;
  if (startHud) {
    startHud.textContent = creatorState.startCell
      ? `(${creatorState.startCell[0]}, ${creatorState.startCell[1]})`
      : "Chưa chọn";
  }

  const startKey = creatorState.startCell
    ? `${creatorState.startCell[0]},${creatorState.startCell[1]}`
    : null;
  const frag = document.createDocumentFragment();
  for (let r = 0; r < h; r++) {
    for (let c = 0; c < w; c++) {
      const key = `${r},${c}`;
      const cell = document.createElement("button");
      cell.type = "button";
      cell.className = "ms-cell creator-cell";
      cell.dataset.row = String(r);
      cell.dataset.col = String(c);

      if (creatorState.mines.has(key)) {
        cell.classList.add("has-mine");
        cell.textContent = "💣";
      } else if (key === startKey) {
        cell.classList.add("is-start");
        cell.textContent = "S";
      } else {
        const adj = countCreatorAdjacentMines(r, c);
        if (adj > 0) {
          cell.classList.add("num-preview", `n-${adj}`);
          cell.textContent = String(adj);
        }
      }
      frag.appendChild(cell);
    }
  }
  gridEl.replaceChildren(frag);
}

function applyCreatorDimensions() {
  const w = Number.parseInt(document.getElementById("creator-width")?.value || "9", 10);
  const h = Number.parseInt(document.getElementById("creator-height")?.value || "9", 10);
  const m = Number.parseInt(document.getElementById("creator-mines")?.value || "10", 10);
  if (!Number.isInteger(w) || w < 1 || !Number.isInteger(h) || h < 1) {
    showCreatorFeedback("Width và Height phải là số nguyên >= 1.");
    return;
  }
  if (!Number.isInteger(m) || m < 0 || m >= w * h) {
    showCreatorFeedback("Số mìn phải trong khoảng 0 đến (Width × Height - 1).");
    return;
  }
  creatorState.width = w;
  creatorState.height = h;
  creatorState.targetMines = m;
  const kept = new Set();
  creatorState.mines.forEach((key) => {
    const [r, c] = key.split(",").map((v) => Number.parseInt(v, 10));
    if (r >= 0 && r < h && c >= 0 && c < w) kept.add(key);
  });
  creatorState.mines = kept;
  if (
    !creatorState.startCell ||
    creatorState.startCell[0] >= h ||
    creatorState.startCell[1] >= w
  ) {
    creatorState.startCell = [Math.floor(h / 2), Math.floor(w / 2)];
  }
  showCreatorFeedback("");
  renderCreatorBoard();
}

function updateCreatorValidationDisplay(res) {
  const validBadge = document.getElementById("creator-valid-badge");
  const logicBadge = document.getElementById("creator-hud-logic");
  if (validBadge) {
    validBadge.textContent = res.valid ? "Hợp lệ" : "Không hợp lệ";
    validBadge.className = `pill ${res.valid ? "ok" : "lost"}`;
  }
  if (logicBadge) {
    if (res.logicSolvable === true) {
      logicBadge.textContent = `Đạt (${(res.techniquesDetected || []).join(", ") || "BASIC"})`;
      logicBadge.className = "pill ok";
    } else if (res.logicSolvable === false) {
      logicBadge.textContent = "Chưa đạt Zero-Guess";
      logicBadge.className = "pill warn";
    } else {
      logicBadge.textContent = "Chưa kiểm tra";
      logicBadge.className = "pill";
    }
  }
  if (res.errors?.length) {
    showCreatorFeedback(res.errors.join(" "));
  } else if (res.warnings?.length) {
    showCreatorFeedback(res.warnings.join(" "), true);
  } else {
    showCreatorFeedback("Bản đồ hợp lệ!", true);
  }
}

async function validateCreatorBoard(explicitCheckLogic = null) {
  applyCreatorDimensions();
  const published = Boolean(document.getElementById("creator-published")?.checked);
  const firstClickMode = document.getElementById("creator-first-click-mode")?.value || "SAFE_ZERO_REGION";
  const checkLogic =
    explicitCheckLogic !== null
      ? explicitCheckLogic
      : Boolean(document.getElementById("creator-check-logic")?.checked);

  const res = await api("/api/creator/validate", {
    method: "POST",
    body: JSON.stringify({
      width: creatorState.width,
      height: creatorState.height,
      mineCount: creatorState.targetMines,
      minePositions: getCreatorMineList(),
      startCell: creatorState.startCell,
      firstClickMode,
      published,
      allowFirstClickRelocation: false,
      checkLogicSolvable: checkLogic,
    }),
  });
  creatorState.lastValidation = res;
  updateCreatorValidationDisplay(res);
  return res;
}

async function generateCreatorBoard() {
  applyCreatorDimensions();
  const mode = document.getElementById("creator-gen-mode")?.value || "LOGIC_SOLVABLE";
  const firstClickMode = document.getElementById("creator-first-click-mode")?.value || "SAFE_ZERO_REGION";
  const seedRaw = document.getElementById("creator-seed")?.value?.trim();
  const seed = seedRaw ? Number.parseInt(seedRaw, 10) : null;
  const maxAttempts = Number.parseInt(document.getElementById("creator-max-attempts")?.value || "120", 10);
  const timeoutSeconds = Number.parseFloat(document.getElementById("creator-timeout")?.value || "3.0");

  showCreatorFeedback("Đang sinh bản đồ...", true);
  try {
    const res = await api("/api/creator/generate", {
      method: "POST",
      body: JSON.stringify({
        width: creatorState.width,
        height: creatorState.height,
        mineCount: creatorState.targetMines,
        mode,
        firstClickMode,
        seed: Number.isNaN(seed) ? null : seed,
        startCell: creatorState.startCell,
        maxAttempts,
        timeoutSeconds,
      }),
    });
    if (res.status !== "GENERATED") {
      showCreatorFeedback(res.message || "Không sinh được bản đồ đạt yêu cầu.");
      return;
    }
    creatorState.mines = new Set((res.minePositions || []).map(([r, c]) => `${r},${c}`));
    creatorState.startCell = res.startCell || creatorState.startCell;
    renderCreatorBoard();
    const logicBadge = document.getElementById("creator-hud-logic");
    if (logicBadge) {
      if (res.logicSolvable === true) {
        logicBadge.textContent = `Đạt (${(res.techniquesDetected || []).join(", ") || "BASIC"})`;
        logicBadge.className = "pill ok";
      } else {
        logicBadge.textContent = "CLASSIC_RANDOM";
        logicBadge.className = "pill";
      }
    }
    showCreatorFeedback(`${res.message} (${res.elapsedMs}ms)`, true);
  } catch (err) {
    showCreatorFeedback(err.message);
  }
}

async function saveCreatorMap() {
  applyCreatorDimensions();
  const mapId = document.getElementById("creator-map-id")?.value?.trim() || null;
  const name = document.getElementById("creator-name")?.value?.trim() || "Custom Map";
  const description = document.getElementById("creator-description")?.value?.trim() || "";
  const solvabilityMode = document.getElementById("creator-gen-mode")?.value || "CLASSIC_RANDOM";
  const firstClickMode = document.getElementById("creator-first-click-mode")?.value || "SAFE_ZERO_REGION";
  const published = Boolean(document.getElementById("creator-published")?.checked);
  const seedRaw = document.getElementById("creator-seed")?.value?.trim();
  const seed = seedRaw ? Number.parseInt(seedRaw, 10) : null;

  try {
    const res = await api("/api/creator/maps", {
      method: "POST",
      body: JSON.stringify({
        id: mapId,
        name,
        description,
        width: creatorState.width,
        height: creatorState.height,
        mineCount: creatorState.targetMines,
        seed: Number.isNaN(seed) ? null : seed,
        minePositions: getCreatorMineList(),
        startCell: creatorState.startCell,
        firstClickMode,
        solvabilityMode,
        allowFirstClickRelocation: false,
        published,
      }),
    });
    const saved = res.map;
    if (document.getElementById("creator-map-id")) {
      document.getElementById("creator-map-id").value = saved.id;
    }
    showCreatorFeedback(`Đã lưu bản đồ '${saved.name}' (id: ${saved.id}).`, true);
    await refreshSavedCreatorMaps();
  } catch (err) {
    showCreatorFeedback(err.message);
  }
}

function loadMapIntoCreator(mapData) {
  creatorState.width = mapData.width;
  creatorState.height = mapData.height;
  creatorState.targetMines = mapData.mineCount;
  creatorState.mines = new Set((mapData.minePositions || []).map(([r, c]) => `${r},${c}`));
  creatorState.startCell = mapData.startCell || [Math.floor(mapData.height / 2), Math.floor(mapData.width / 2)];

  if (document.getElementById("creator-map-id")) document.getElementById("creator-map-id").value = mapData.id || "";
  if (document.getElementById("creator-name")) document.getElementById("creator-name").value = mapData.name || "";
  if (document.getElementById("creator-description")) document.getElementById("creator-description").value = mapData.description || "";
  if (document.getElementById("creator-width")) document.getElementById("creator-width").value = String(mapData.width);
  if (document.getElementById("creator-height")) document.getElementById("creator-height").value = String(mapData.height);
  if (document.getElementById("creator-mines")) document.getElementById("creator-mines").value = String(mapData.mineCount);
  if (document.getElementById("creator-published")) document.getElementById("creator-published").checked = Boolean(mapData.published);
  if (document.getElementById("creator-first-click-mode")) {
    document.getElementById("creator-first-click-mode").value = mapData.firstClickMode || "SAFE_ZERO_REGION";
  }
  renderCreatorBoard();
  showCreatorFeedback(`Đã tải bản đồ '${mapData.name}'.`, true);
}

async function previewCreatorInPlay(playMode) {
  applyCreatorDimensions();
  const minePositions = getCreatorMineList();
  if (minePositions.length !== creatorState.targetMines) {
    showCreatorFeedback(
      `Số mìn đang đặt (${minePositions.length}) chưa khớp Mìn mục tiêu (${creatorState.targetMines}).`
    );
    return;
  }
  const firstClickMode = document.getElementById("creator-first-click-mode")?.value || "SAFE_ZERO_REGION";
  const questionMarkEnabled = Boolean(document.getElementById("toggle-question-mark")?.checked);
  const chordingEnabled = Boolean(document.getElementById("toggle-chording")?.checked);

  try {
    const data = await api("/api/play/new", {
      method: "POST",
      body: JSON.stringify({
        difficulty: "custom",
        width: creatorState.width,
        height: creatorState.height,
        mineCount: creatorState.targetMines,
        playMode,
        minePositions,
        startCell: creatorState.startCell,
        firstClickMode,
        allowFirstClickRelocation: playMode === "remix",
        questionMarkEnabled,
        chordingEnabled,
      }),
    });
    applySessionPayload(data);
    switchView("play");
  } catch (err) {
    showCreatorFeedback(err.message);
  }
}

async function refreshSavedCreatorMaps() {
  const listEl = document.getElementById("creator-saved-list");
  if (!listEl) return;
  try {
    const data = await api("/api/creator/maps");
    const maps = data.maps || [];
    if (!maps.length) {
      listEl.textContent = "Chưa có bản đồ nào được lưu.";
      return;
    }
    const frag = document.createDocumentFragment();
    maps.forEach((m) => {
      const card = document.createElement("div");
      card.className = "saved-item";
      const badge = m.published ? "Fixed Published" : "Draft";
      card.innerHTML =
        `<div><strong>${escapeHtml(m.name)}</strong> <span class="muted">(${escapeHtml(m.width)}×${escapeHtml(m.height)}, ${escapeHtml(m.mineCount)} mìn • ${escapeHtml(badge)})</span></div>`;
      const actions = document.createElement("div");
      actions.className = "saved-item-actions";

      const btnLoad = document.createElement("button");
      btnLoad.type = "button";
      btnLoad.className = "btn-mini";
      btnLoad.textContent = "Tải";
      btnLoad.addEventListener("click", async () => {
        showBoxMessage("creator-feedback", "");
        btnLoad.disabled = true;
        btnLoad.textContent = "Đang tải...";
        try {
          const res = await api(`/api/creator/maps/${encodeURIComponent(m.id)}`);
          loadMapIntoCreator(res.map);
          showBoxMessage("creator-feedback", `Đã nạp bản đồ '${m.name}'.`, true);
        } catch (err) {
          showBoxMessage("creator-feedback", `Không tải được bản đồ: ${err.message}`);
        } finally {
          btnLoad.disabled = false;
          btnLoad.textContent = "Tải";
        }
      });

      const btnPlayFixed = document.createElement("button");
      btnPlayFixed.type = "button";
      btnPlayFixed.className = "btn-mini";
      btnPlayFixed.textContent = "Chơi (Fixed)";
      btnPlayFixed.addEventListener("click", async () => {
        showBoxMessage("creator-feedback", "");
        btnPlayFixed.disabled = true;
        btnPlayFixed.textContent = "Đang mở...";
        try {
          const res = await api(`/api/creator/maps/${encodeURIComponent(m.id)}`);
          loadMapIntoCreator(res.map);
          await previewCreatorInPlay("fixed");
        } catch (err) {
          showBoxMessage("creator-feedback", `Không mở được bản đồ Fixed: ${err.message}`);
        } finally {
          btnPlayFixed.disabled = false;
          btnPlayFixed.textContent = "Chơi (Fixed)";
        }
      });

      const btnDel = document.createElement("button");
      btnDel.type = "button";
      btnDel.className = "btn-mini danger";
      btnDel.textContent = "Xóa";
      btnDel.addEventListener("click", async () => {
        if (!window.confirm(`Xác nhận xóa bản đồ '${m.name}' (${m.id})?`)) return;
        btnDel.disabled = true;
        try {
          await api(`/api/creator/maps/${encodeURIComponent(m.id)}`, { method: "DELETE" });
          await refreshSavedCreatorMaps();
        } catch (err) {
          showBoxMessage("creator-feedback", err.message);
        } finally {
          btnDel.disabled = false;
        }
      });

      actions.append(btnLoad, btnPlayFixed, btnDel);
      card.appendChild(actions);
      frag.appendChild(card);
    });
    listEl.replaceChildren(frag);
  } catch (err) {
    listEl.textContent = `Lỗi tải danh sách: ${err.message}`;
  }
}

function bindCreatorEvents() {
  document.querySelectorAll("[data-creator-tool]").forEach((btn) => {
    btn.addEventListener("click", () => {
      creatorState.tool = btn.dataset.creatorTool;
      document.querySelectorAll("[data-creator-tool]").forEach((b) =>
        b.classList.toggle("active", b === btn)
      );
    });
  });

  document.getElementById("btn-creator-resize")?.addEventListener("click", applyCreatorDimensions);
  document.getElementById("btn-creator-generate")?.addEventListener("click", generateCreatorBoard);
  document.getElementById("btn-creator-validate")?.addEventListener("click", () => validateCreatorBoard());
  document.getElementById("btn-creator-save")?.addEventListener("click", saveCreatorMap);
  document.getElementById("btn-creator-refresh")?.addEventListener("click", refreshSavedCreatorMaps);
  document.getElementById("btn-creator-preview-fixed")?.addEventListener("click", () => previewCreatorInPlay("fixed"));
  document.getElementById("btn-creator-preview-remix")?.addEventListener("click", () => previewCreatorInPlay("remix"));
  document.getElementById("btn-creator-clear")?.addEventListener("click", () => {
    creatorState.mines.clear();
    showCreatorFeedback("");
    renderCreatorBoard();
  });

  const cGrid = document.getElementById("creator-grid");
  if (cGrid) {
    const paintCell = (cellEl) => {
      if (!cellEl) return;
      const r = Number.parseInt(cellEl.dataset.row, 10);
      const c = Number.parseInt(cellEl.dataset.col, 10);
      const key = `${r},${c}`;
      if (creatorState.paintedInStroke.has(key)) return;
      creatorState.paintedInStroke.add(key);

      if (creatorState.tool === "start") {
        if (creatorState.mines.has(key)) {
          showCreatorFeedback("Không thể đặt Start Cell lên ô đang có mìn.");
          return;
        }
        creatorState.startCell = [r, c];
        renderCreatorBoard();
        return;
      }

      if (creatorState.startCell && creatorState.startCell[0] === r && creatorState.startCell[1] === c) {
        showCreatorFeedback("Không đặt mìn đè lên Start Cell hiện tại.");
        return;
      }
      if (creatorState.paintAction === "add") creatorState.mines.add(key);
      else creatorState.mines.delete(key);
      renderCreatorBoard();
    };

    cGrid.addEventListener("pointerdown", (e) => {
      const cellEl = e.target.closest(".creator-cell");
      if (!cellEl || e.button === 2) return;
      const r = Number.parseInt(cellEl.dataset.row, 10);
      const c = Number.parseInt(cellEl.dataset.col, 10);
      const key = `${r},${c}`;
      creatorState.painting = true;
      creatorState.paintedInStroke = new Set();
      creatorState.paintAction = creatorState.mines.has(key) ? "remove" : "add";
      paintCell(cellEl);
    });

    cGrid.addEventListener("pointerover", (e) => {
      if (!creatorState.painting || creatorState.tool !== "mine") return;
      const cellEl = e.target.closest(".creator-cell");
      paintCell(cellEl);
    });

    window.addEventListener("pointerup", () => {
      creatorState.painting = false;
      creatorState.paintedInStroke.clear();
    });
  }
}

document.addEventListener("DOMContentLoaded", async () => {
  const baseEl = document.getElementById("ms-app-base");
  if (baseEl) {
    baseEl.textContent = APP_BASE === "" ? "(standalone)" : APP_BASE;
  }

  if (APP_BASE !== "") {
    document.getElementById("hub-back-link")?.classList.remove("hidden");
  }

  const badge = document.getElementById("ms-health-badge");
  try {
    await api("/api/health");
    if (badge) {
      badge.textContent = "API Sẵn sàng";
      badge.classList.add("ok");
    }
  } catch {
    if (badge) badge.textContent = "Lỗi kết nối API";
  }

  bindEvents();
  bindCreatorEvents();
  bindPhase7Events();
  bindPhase8Events();
  bindPhase9Events();
  renderCreatorBoard();
  await refreshSavedCreatorMaps();
  const restored = await tryAutoRestoreOnStartup();
  if (!restored) {
    await startNewGame();
  }
  await checkPendingSavedSessions();
});

// ---------------- Phase 7: Hint UI, Solver UI, Probability Visualization, Solution Player & AbortController ----------------

function renderHintCard() {
  const card = document.getElementById("play-hint-card");
  if (!card) return;
  const h = uiState.activeHint;
  if (!h) {
    card.classList.add("hidden");
    return;
  }
  const typeEl = document.getElementById("hint-type-badge");
  const techEl = document.getElementById("hint-technique-badge");
  const expEl = document.getElementById("hint-explanation");
  const penEl = document.getElementById("hint-penalty-note");

  if (typeEl) {
    typeEl.textContent = h.hintType;
    typeEl.className = "pill";
    if (h.isDeduction) typeEl.classList.add("ok");
    else if (h.isProbability) typeEl.classList.add("warn");
  }
  if (techEl) techEl.textContent = h.technique || "";
  if (expEl) expEl.textContent = h.explanation || "";
  if (penEl) {
    if (h.penaltyApplied) {
      penEl.textContent = `Đã tính HintPenalty: -${h.penaltyAmount} điểm (tổng -${uiState.state?.hintPenalty ?? 0}). Không tự động mở/cắm cờ.`;
    } else if (h.duplicateHint) {
      penEl.textContent = "Gợi ý trùng trên cùng trạng thái bảng: không tính phí lặp.";
    } else {
      penEl.textContent = "Không tính điểm phạt Hint.";
    }
  }
  card.classList.remove("hidden");
}

async function requestPlayHint() {
  if (!uiState.sessionId || !uiState.state) return;
  const allowProb = Boolean(document.getElementById("toggle-hint-probability")?.checked);
  const trustFlags = Boolean(document.getElementById("toggle-hint-trust-flags")?.checked);
  await runAction(async () => {
    const data = await api(`/api/play/${uiState.sessionId}/hint`, {
      method: "POST",
      body: JSON.stringify({
        trustPlayerFlags: trustFlags,
        allowProbability: allowProb,
      }),
    });
    uiState.activeHint = data.hint;
    applySessionPayload(data, { preserveHint: true });
  });
}

function stopReplayTimer() {
  if (uiState.replay.timerId !== null) {
    window.clearInterval(uiState.replay.timerId);
    uiState.replay.timerId = null;
  }
  uiState.replay.playing = false;
  const btn = document.getElementById("btn-replay-play");
  if (btn) btn.textContent = "▶ Phát";
}

function abortActiveSolverRequest() {
  if (uiState.solverAbortController) {
    try {
      uiState.solverAbortController.abort("Aborted by newer state or view switch");
    } catch {
      // Ignore abort errors
    }
    uiState.solverAbortController = null;
  }
  const pill = document.getElementById("solver-loading-pill");
  if (pill) {
    pill.textContent = "Sẵn sàng";
    pill.className = "pill";
  }
}

function invalidateSolverState() {
  abortActiveSolverRequest();
  stopReplayTimer();
  uiState.solverResult = null;
  uiState.replay.stepIndex = 0;
  if (uiState.activeView === "solver") {
    renderSolverVisualization();
  }
}

async function analyzeCurrentBoard() {
  if (!uiState.sessionId || !uiState.state) return;
  abortActiveSolverRequest();
  stopReplayTimer();

  const controller = new AbortController();
  uiState.solverAbortController = controller;
  uiState.solverRequestSeq += 1;
  const mySeq = uiState.solverRequestSeq;
  const myEpoch = uiState.boardEpoch;

  const trustFlags = Boolean(document.getElementById("solver-trust-flags")?.checked);
  const allowEstimation = Boolean(document.getElementById("solver-allow-estimation")?.checked);
  const maxStates = Number.parseInt(document.getElementById("solver-max-states")?.value || "25000", 10);
  const timeoutSeconds = Number.parseFloat(document.getElementById("solver-timeout")?.value || "1.5");
  const maxCompVars = Number.parseInt(document.getElementById("solver-max-comp-vars")?.value || "28", 10);

  document.getElementById("solver-trust-warning")?.classList.toggle("hidden", !trustFlags);

  const pill = document.getElementById("solver-loading-pill");
  if (pill) {
    pill.textContent = "Đang phân tích...";
    pill.className = "pill warn";
  }

  try {
    const res = await api("/api/solver/analyze", {
      method: "POST",
      signal: controller.signal,
      body: JSON.stringify({
        sessionId: uiState.sessionId,
        trustPlayerFlags: trustFlags,
        allowEstimation,
        maxStates,
        timeoutSeconds,
        maxComponentVars: maxCompVars,
        includeProbabilities: true,
      }),
    });

    // Guard against stale / out-of-order responses
    if (mySeq !== uiState.solverRequestSeq || myEpoch !== uiState.boardEpoch || uiState.activeView !== "solver") {
      return;
    }

    uiState.solverResult = res;
    uiState.replay.stepIndex = 0;
    if (pill) {
      pill.textContent = "Hoàn tất";
      pill.className = "pill ok";
    }
    renderSolverVisualization();
  } catch (err) {
    if (err.name === "AbortError") {
      return;
    }
    if (mySeq !== uiState.solverRequestSeq) return;
    if (pill) {
      pill.textContent = "Lỗi phân tích";
      pill.className = "pill lost";
    }
    const unavail = document.getElementById("solver-unavailable-banner");
    if (unavail) {
      unavail.textContent = err.message;
      unavail.classList.remove("hidden");
    }
  } finally {
    if (uiState.solverAbortController === controller) {
      uiState.solverAbortController = null;
    }
  }
}

function renderReplayPanel() {
  const res = uiState.solverResult;
  const steps = res?.steps || [];
  const total = steps.length;
  const idx = Math.max(0, Math.min(uiState.replay.stepIndex, total));
  uiState.replay.stepIndex = idx;

  const counterEl = document.getElementById("replay-step-counter");
  const techEl = document.getElementById("replay-step-technique");
  const natEl = document.getElementById("replay-step-nature");
  const expEl = document.getElementById("replay-step-explanation");
  const refsEl = document.getElementById("replay-step-refs");
  const listEl = document.getElementById("replay-step-list");

  if (counterEl) counterEl.textContent = `Bước ${idx} / ${total}`;

  if (idx === 0 || total === 0) {
    if (techEl) techEl.textContent = "TRẠNG THÁI BAN ĐẦU";
    if (natEl) {
      natEl.textContent = total > 0 ? "Sẵn sàng phát" : "Không có bước suy luận";
      natEl.className = "pill";
    }
    if (expEl) {
      expEl.textContent =
        total > 0
          ? "Bấm 'Tiếp' hoặc 'Phát' để xem từng bước suy luận trên trạng thái bàn hiện tại."
          : res?.message || "Chưa có bước giải từ Solver cho trạng thái này.";
    }
    if (refsEl) refsEl.textContent = "";
  } else {
    const step = steps[idx - 1];
    if (techEl) techEl.textContent = step.technique;
    if (natEl) {
      if (step.isContradiction) {
        natEl.textContent = "Mâu thuẫn (CONTRADICTION)";
        natEl.className = "pill lost";
      } else if (step.isProbability) {
        natEl.textContent = "Xác suất (Không chắc chắn)";
        natEl.className = "pill warn";
      } else if (step.isGuess) {
        natEl.textContent = "Phỏng đoán";
        natEl.className = "pill warn";
      } else {
        natEl.textContent = "Suy luận logic chắc chắn";
        natEl.className = "pill ok";
      }
    }
    if (expEl) expEl.textContent = step.explanation || "";
    if (refsEl) {
      const refCells = (step.constraintReferences || [])
        .filter((r) => r.cell)
        .map((r) => `(${r.cell[0]},${r.cell[1]})=${r.number}`);
      refsEl.textContent = refCells.length ? `Ràng buộc tham chiếu: ${refCells.join(", ")}` : "";
    }
  }

  if (listEl) {
    const frag = document.createDocumentFragment();
    steps.forEach((s, i) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = `btn-mini${idx === i + 1 ? " active" : ""}`;
      if (idx === i + 1) {
        b.style.borderColor = "var(--primary)";
        b.style.color = "var(--primary)";
      }
      b.textContent = `#${s.stepNumber} ${s.technique}`;
      b.addEventListener("click", () => {
        stopReplayTimer();
        uiState.replay.stepIndex = i + 1;
        renderSolverVisualization();
      });
      frag.appendChild(b);
    });
    listEl.replaceChildren(frag);
  }
}

function renderSolverVisualization() {
  const st = uiState.state;
  const res = uiState.solverResult;
  if (!st) return;

  const statusEl = document.getElementById("solver-hud-status");
  const probEl = document.getElementById("solver-hud-prob-status");
  const solsEl = document.getElementById("solver-hud-solutions");
  const statesEl = document.getElementById("solver-hud-states");
  const timeEl = document.getElementById("solver-hud-time");
  const summaryEl = document.getElementById("solver-summary-text");
  const techsEl = document.getElementById("solver-techniques");
  const estBanner = document.getElementById("solver-estimated-banner");
  const unavailBanner = document.getElementById("solver-unavailable-banner");
  const nfInfoEl = document.getElementById("solver-nonfrontier-info");

  if (statusEl) {
    statusEl.textContent = res ? res.status : "—";
    statusEl.className = "pill";
    if (res?.status === "CONTRADICTION") statusEl.classList.add("lost");
    else if (res?.status === "SAFE_CELLS_FOUND" || res?.status === "SOLVED") statusEl.classList.add("ok");
    else if (res?.status === "SEARCH_LIMIT_REACHED") statusEl.classList.add("warn");
  }

  const pStatus = res?.probabilityStatus || "—";
  if (probEl) {
    probEl.textContent = pStatus;
    probEl.className = "pill";
    if (pStatus === "EXACT") probEl.classList.add("ok");
    else if (pStatus === "ESTIMATED") probEl.classList.add("warn");
    else if (pStatus === "UNAVAILABLE") probEl.classList.add("lost");
  }

  if (solsEl) solsEl.textContent = res?.totalSolutions != null ? String(res.totalSolutions) : "—";
  if (statesEl) statesEl.textContent = res ? String(res.statesExplored ?? 0) : "0";
  if (timeEl) timeEl.textContent = res ? `${res.elapsedMs ?? 0}ms` : "0ms";
  if (summaryEl && res) summaryEl.textContent = res.message || "";

  if (techsEl) {
    const frag = document.createDocumentFragment();
    (res?.techniquesUsed || []).forEach((t) => {
      const span = document.createElement("span");
      span.className = "pill";
      span.textContent = t;
      frag.appendChild(span);
    });
    techsEl.replaceChildren(frag);
  }

  if (estBanner) {
    const showEst = Boolean(res && (pStatus === "ESTIMATED" || res.trustPlayerFlags));
    estBanner.textContent = (res?.warnings || []).join(" ");
    estBanner.classList.toggle("hidden", !showEst || !(res?.warnings || []).length);
  }
  if (unavailBanner) {
    const showUnavail = Boolean(res && pStatus === "UNAVAILABLE");
    unavailBanner.textContent = showUnavail
      ? `Không hiển thị xác suất giả định (${pStatus}): ${res.message || ""}`
      : "";
    unavailBanner.classList.toggle("hidden", !showUnavail);
  }
  if (nfInfoEl) {
    const nf = res?.nonFrontierProbability;
    if (nf && nf.cellCount > 0 && nf.mineProbability != null) {
      const prefix = nf.isExact ? "" : "~";
      nfInfoEl.textContent = `Non-frontier (${nf.cellCount} ô): ${prefix}${(nf.mineProbability * 100).toFixed(1)}% mìn (${nf.isExact ? "EXACT" : "ESTIMATED"})`;
    } else {
      nfInfoEl.textContent = "";
    }
  }

  renderReplayPanel();

  // Render Solver & Probability Grid (non-mutating)
  const gridEl = document.getElementById("solver-board-grid");
  const scrollFrame = document.getElementById("solver-scroll-frame");
  if (!gridEl) return;

  const w = st.boardWidth;
  const h = st.boardHeight;
  const cellSize = w >= 24 ? "28px" : w >= 16 ? "32px" : "36px";
  gridEl.style.setProperty("--cell-size", cellSize);
  gridEl.style.gridTemplateColumns = `repeat(${w}, var(--cell-size, 34px))`;
  if (scrollFrame) scrollFrame.classList.toggle("wide-board", w >= 18);

  const revealedSet = new Set((st.revealedCells || []).map(([r, c]) => `${r},${c}`));
  const flaggedSet = new Set((st.flaggedCells || []).map(([r, c]) => `${r},${c}`));
  const safeDeducedSet = new Set((res?.safeCells || []).map(([r, c]) => `${r},${c}`));
  const mineDeducedSet = new Set((res?.mineCells || []).map(([r, c]) => `${r},${c}`));
  const cellProbs = res?.cellProbabilities || {};

  // Replay highlights when inspecting Step Trace
  const steps = res?.steps || [];
  const activeStep = uiState.replay.stepIndex > 0 ? steps[uiState.replay.stepIndex - 1] : null;
  const stepKnownSafe = new Set((activeStep?.boardStateAfterStep?.knownSafeCells || []).map(([r, c]) => `${r},${c}`));
  const stepKnownMine = new Set((activeStep?.boardStateAfterStep?.knownMineCells || []).map(([r, c]) => `${r},${c}`));
  const stepAffected = new Set((activeStep?.affectedCells || []).map(([r, c]) => `${r},${c}`));
  const stepRefs = new Set(
    (activeStep?.constraintReferences || [])
      .filter((rf) => rf.cell)
      .map((rf) => `${rf.cell[0]},${rf.cell[1]}`)
  );

  const frag = document.createDocumentFragment();
  for (let r = 0; r < h; r++) {
    for (let c = 0; c < w; c++) {
      const key = `${r},${c}`;
      const cell = document.createElement("div");
      cell.className = "ms-cell";
      cell.dataset.row = String(r);
      cell.dataset.col = String(c);

      if (stepAffected.has(key)) cell.classList.add("replay-affected");
      else if (stepRefs.has(key)) cell.classList.add("replay-ref");

      if (revealedSet.has(key)) {
        const val = st.adjacentMineCounts?.[r]?.[c];
        cell.classList.add("revealed");
        if (typeof val === "number" && val > 0) {
          cell.classList.add(`n-${val}`);
          cell.textContent = String(val);
        }
      } else if (
        (activeStep && stepKnownSafe.has(key)) ||
        (!activeStep && safeDeducedSet.has(key))
      ) {
        cell.classList.add("solver-safe");
        cell.textContent = "✓";
      } else if (
        (activeStep && stepKnownMine.has(key)) ||
        (!activeStep && mineDeducedSet.has(key))
      ) {
        cell.classList.add("solver-mine");
        cell.textContent = "💣";
      } else if (res && (pStatus === "EXACT" || pStatus === "ESTIMATED") && cellProbs[key]) {
        const pInfo = cellProbs[key];
        const pVal = Number(pInfo.mineProbability);
        const pct = Math.round(pVal * 100);
        const prefix = pInfo.isExact ? "" : "~";
        if (pVal <= 0.2) cell.classList.add("prob-low");
        else if (pVal <= 0.5) cell.classList.add("prob-mid");
        else cell.classList.add("prob-high");
        cell.textContent = `${prefix}${pct}%`;
        cell.title = pInfo.reason || "";
      } else if (flaggedSet.has(key)) {
        cell.classList.add("flagged");
        cell.textContent = "🚩";
      }

      frag.appendChild(cell);
    }
  }
  gridEl.replaceChildren(frag);
}

function stepReplayNext() {
  const steps = uiState.solverResult?.steps || [];
  if (uiState.replay.stepIndex < steps.length) {
    uiState.replay.stepIndex += 1;
    renderSolverVisualization();
  } else {
    stopReplayTimer();
  }
}

function bindPhase7Events() {
  document.getElementById("btn-request-hint")?.addEventListener("click", requestPlayHint);
  document.getElementById("btn-open-solver-tab")?.addEventListener("click", () => switchView("solver"));
  document.getElementById("btn-solver-back-play")?.addEventListener("click", () => switchView("play"));
  document.getElementById("btn-solver-analyze")?.addEventListener("click", analyzeCurrentBoard);

  document.getElementById("solver-trust-flags")?.addEventListener("change", (e) => {
    document.getElementById("solver-trust-warning")?.classList.toggle("hidden", !e.target.checked);
    analyzeCurrentBoard();
  });

  document.getElementById("btn-replay-restart")?.addEventListener("click", () => {
    stopReplayTimer();
    uiState.replay.stepIndex = 0;
    renderSolverVisualization();
  });

  document.getElementById("btn-replay-prev")?.addEventListener("click", () => {
    stopReplayTimer();
    if (uiState.replay.stepIndex > 0) {
      uiState.replay.stepIndex -= 1;
      renderSolverVisualization();
    }
  });

  document.getElementById("btn-replay-next")?.addEventListener("click", () => {
    stopReplayTimer();
    stepReplayNext();
  });

  document.getElementById("btn-replay-play")?.addEventListener("click", () => {
    const steps = uiState.solverResult?.steps || [];
    if (!steps.length) return;
    if (uiState.replay.playing) {
      stopReplayTimer();
      return;
    }
    if (uiState.replay.stepIndex >= steps.length) {
      uiState.replay.stepIndex = 0;
    }
    const speedMs = Number.parseInt(document.getElementById("replay-speed")?.value || "900", 10);
    uiState.replay.playing = true;
    const btn = document.getElementById("btn-replay-play");
    if (btn) btn.textContent = "⏸ Tạm dừng";
    uiState.replay.timerId = window.setInterval(stepReplayNext, speedMs);
  });

  document.getElementById("replay-speed")?.addEventListener("change", () => {
    if (!uiState.replay.playing) return;
    stopReplayTimer();
    document.getElementById("btn-replay-play")?.click();
  });
}

// ---------------- Phase 8: Progress, Statistics, Level Manager & Difficulty Analyzer ----------------

function showLevelFeedback(message, isInfo = false) {
  const box = document.getElementById("level-feedback");
  if (!box) return;
  if (!message) {
    box.classList.add("hidden");
    box.textContent = "";
    box.classList.remove("info");
    return;
  }
  box.textContent = message;
  box.classList.toggle("info", Boolean(isInfo));
  box.classList.remove("hidden");
}

async function refreshProgressAndStats() {
  try {
    const [pRes, sRes, hRes] = await Promise.all([
      api("/api/progress"),
      api("/api/statistics"),
      api("/api/history?limit=15"),
    ]);
    const prog = pRes.progress || {};
    const stats = sRes.statistics || {};
    const history = hRes.history || [];

    const setEl = (id, txt) => {
      const el = document.getElementById(id);
      if (el) el.textContent = String(txt);
    };

    setEl("stat-total-games", stats.totalGames ?? prog.totalGames ?? 0);
    setEl("stat-wins-losses", `${stats.wins ?? prog.wins ?? 0} / ${stats.losses ?? prog.losses ?? 0}`);
    setEl("stat-win-rate", `${Math.round(Number(stats.winRate || 0) * 100)}%`);
    setEl("stat-high-score", stats.highestScore ?? prog.highestScore ?? 0);
    setEl(
      "stat-best-time",
      stats.bestCompletionTime != null ? formatTime(stats.bestCompletionTime) : "—"
    );
    setEl("stat-total-hints", prog.totalHintsUsed ?? 0);

    const diffBody = document.getElementById("stats-difficulty-body");
    if (diffBody) {
      const rows = ["beginner", "intermediate", "expert", "custom"].map((diff) => {
        const b = stats.byDifficulty?.[diff] || {};
        const tr = document.createElement("tr");
        tr.innerHTML =
          `<td>${escapeHtml(diff)}</td>` +
          `<td>${escapeHtml(b.totalGames ?? 0)}</td>` +
          `<td>${escapeHtml(b.wins ?? 0)}</td>` +
          `<td>${escapeHtml(`${Math.round(Number(b.winRate || 0) * 100)}%`)}</td>` +
          `<td>${escapeHtml(b.averageCompletionTime != null ? `${b.averageCompletionTime}s` : "—")}</td>` +
          `<td>${escapeHtml(b.bestCompletionTime != null ? `${b.bestCompletionTime}s` : "—")}</td>` +
          `<td>${escapeHtml(b.averageScore ?? 0)}</td>` +
          `<td>${escapeHtml(b.highestScore ?? 0)}</td>`;
        return tr;
      });
      diffBody.replaceChildren(...rows);
    }

    const lvlBody = document.getElementById("stats-level-body");
    if (lvlBody) {
      const entries = Object.entries(stats.byLevel || {});
      if (!entries.length) {
        const emptyRow = document.createElement("tr");
        emptyRow.innerHTML = `<td colspan="6" class="muted">Chưa có dữ liệu cấp độ nào hoàn thành.</td>`;
        lvlBody.replaceChildren(emptyRow);
      } else {
        const rows = entries.map(([lid, b]) => {
          const tr = document.createElement("tr");
          tr.innerHTML =
            `<td>${escapeHtml(b.levelName || lid)}</td>` +
            `<td>${escapeHtml(b.totalGames ?? 0)}</td>` +
            `<td>${escapeHtml(b.wins ?? 0)}</td>` +
            `<td>${escapeHtml(b.bestCompletionTime != null ? `${b.bestCompletionTime}s` : "—")}</td>` +
            `<td>${escapeHtml(b.highestScore ?? 0)}</td>` +
            `<td>${escapeHtml(b.averageHintsUsed ?? 0)}</td>`;
          return tr;
        });
        lvlBody.replaceChildren(...rows);
      }
    }

    const histBody = document.getElementById("history-table-body");
    if (histBody) {
      if (!history.length) {
        const emptyRow = document.createElement("tr");
        emptyRow.innerHTML = `<td colspan="5" class="muted">Chưa có ván chơi nào kết thúc.</td>`;
        histBody.replaceChildren(emptyRow);
      } else {
        const rows = history.map((item) => {
          const tr = document.createElement("tr");
          tr.innerHTML =
            `<td>${escapeHtml(item.levelName || item.difficulty)}</td>` +
            `<td>${escapeHtml(item.gameStatus)}</td>` +
            `<td>${escapeHtml(formatTime(item.elapsedSeconds))}</td>` +
            `<td>${escapeHtml(item.hintsUsed ?? 0)}</td>` +
            `<td>${escapeHtml(item.finalScore ?? 0)}</td>`;
          return tr;
        });
        histBody.replaceChildren(...rows);
      }
    }
  } catch (err) {
    showLevelFeedback(`Không tải được thống kê: ${err.message}`);
  }
}

async function analyzeAndShowLevelDifficulty(levelId) {
  const box = document.getElementById("difficulty-analysis-box");
  const content = document.getElementById("difficulty-analysis-content");
  if (!box || !content) return;
  try {
    const res = await api("/api/difficulty/analyze", {
      method: "POST",
      body: JSON.stringify({ levelId }),
    });
    const a = res.analysis;
    const techs = (a.techniquesRequired || []).map((t) => escapeHtml(t)).join(", ") || "—";
    content.innerHTML =
      `<div><strong>${escapeHtml(res.levelName || levelId)}</strong> (${escapeHtml(a.width)}×${escapeHtml(a.height)}, ${escapeHtml(a.mineCount)} mìn, density ${escapeHtml((Number(a.mineDensity || 0) * 100).toFixed(1))}%)</div>` +
      `<div>Preset: <code>${escapeHtml(a.presetDifficulty)}</code> • Thuật toán: <code>${escapeHtml(a.algorithmicDifficulty)}</code> (score ${escapeHtml(a.algorithmicScore)}) • Thực tế người chơi: <code>${escapeHtml(a.playerEmpiricalDifficulty?.rating || "NO_DATA")}</code></div>` +
      `<div>Logic thuần: <code>${escapeHtml(a.solvableByPureLogic === null ? "N/A (Random)" : a.solvableByPureLogic)}</code> • Backtracking: <code>${escapeHtml(a.usesComponentBacktracking)}</code> • Kỹ thuật: ${techs}</div>`;
    box.classList.remove("hidden");
  } catch (err) {
    showLevelFeedback(err.message);
  }
}

async function refreshLevelsCatalog() {
  const listEl = document.getElementById("levels-catalog-list");
  if (!listEl) return;
  try {
    const data = await api("/api/levels");
    const levels = data.levels || [];
    if (!levels.length) {
      listEl.textContent = "Chưa có cấp độ nào.";
      return;
    }
    const frag = document.createDocumentFragment();
    levels.forEach((lvl) => {
      const card = document.createElement("div");
      card.className = "saved-item";
      const tag =
        lvl.category === "preset"
          ? "Built-in Preset"
          : lvl.category === "builtin"
            ? "Built-in Fixed"
            : lvl.category === "creator"
              ? lvl.published
                ? "Creator (Published)"
                : "Creator (Draft)"
              : "Custom Level";
      card.innerHTML =
        `<div><strong>${escapeHtml(lvl.name)}</strong> <span class="muted">(${escapeHtml(lvl.width)}×${escapeHtml(lvl.height)}, ${escapeHtml(lvl.mineCount)} mìn • ${escapeHtml(tag)})</span></div>`;
      const actions = document.createElement("div");
      actions.className = "saved-item-actions";

      const btnPlay = document.createElement("button");
      btnPlay.type = "button";
      btnPlay.className = "btn-mini";
      btnPlay.textContent = "Chơi";
      btnPlay.addEventListener("click", async () => {
        showLevelFeedback("");
        btnPlay.disabled = true;
        btnPlay.textContent = "Đang mở...";
        try {
          const qEnabled = Boolean(document.getElementById("toggle-question-mark")?.checked);
          const cEnabled = Boolean(document.getElementById("toggle-chording")?.checked);
          const resp = await api(
            `/api/levels/${encodeURIComponent(lvl.id)}/play?questionMarkEnabled=${qEnabled}&chordingEnabled=${cEnabled}`,
            { method: "POST" }
          );
          applySessionPayload(resp);
          switchView("play");
        } catch (err) {
          showLevelFeedback(`Không mở được cấp độ '${lvl.name}': ${err.message}`);
        } finally {
          btnPlay.disabled = false;
          btnPlay.textContent = "Chơi";
        }
      });

      const btnDiff = document.createElement("button");
      btnDiff.type = "button";
      btnDiff.className = "btn-mini";
      btnDiff.textContent = "Phân tích độ khó";
      btnDiff.addEventListener("click", async () => {
        btnDiff.disabled = true;
        try {
          await analyzeAndShowLevelDifficulty(lvl.id);
        } finally {
          btnDiff.disabled = false;
        }
      });

      const btnExport = document.createElement("button");
      btnExport.type = "button";
      btnExport.className = "btn-mini";
      btnExport.textContent = "Xuất JSON";
      btnExport.addEventListener("click", async () => {
        btnExport.disabled = true;
        try {
          const exported = await api(`/api/levels/${encodeURIComponent(lvl.id)}/export`);
          downloadJsonFile(`${lvl.id}.json`, exported);
          const box = document.getElementById("lvl-import-json");
          if (box) box.value = JSON.stringify(exported, null, 2);
          showBoxMessage("level-import-feedback", `Đã xuất cấp độ '${lvl.name}' (schemaVersion ${exported.schemaVersion}).`, true);
        } catch (err) {
          showBoxMessage("level-import-feedback", `Xuất JSON thất bại: ${err.message}`);
        } finally {
          btnExport.disabled = false;
        }
      });

      actions.append(btnPlay, btnDiff, btnExport);

      if (lvl.category === "custom") {
        const btnDel = document.createElement("button");
        btnDel.type = "button";
        btnDel.className = "btn-mini danger";
        btnDel.textContent = "Xóa";
        btnDel.addEventListener("click", async () => {
          if (!window.confirm(`Xác nhận xóa Custom Level '${lvl.name}' (${lvl.id})?`)) return;
          btnDel.disabled = true;
          try {
            await api(`/api/levels/${encodeURIComponent(lvl.id)}`, { method: "DELETE" });
            showLevelFeedback(`Đã xóa cấp độ '${lvl.name}'.`, true);
            await refreshLevelsCatalog();
          } catch (err) {
            showLevelFeedback(`Không thể xóa: ${err.message}`);
          } finally {
            btnDel.disabled = false;
          }
        });
        actions.appendChild(btnDel);
      }

      card.appendChild(actions);
      frag.appendChild(card);
    });
    listEl.replaceChildren(frag);
  } catch (err) {
    listEl.textContent = `Lỗi tải cấp độ: ${err.message}`;
  }
}

async function createQuickCustomLevel() {
  showLevelFeedback("");
  const btn = document.getElementById("btn-lvl-create");
  const name = document.getElementById("lvl-create-name")?.value?.trim() || "Custom Level";
  const id = document.getElementById("lvl-create-id")?.value?.trim() || null;
  const width = Number.parseInt(document.getElementById("lvl-create-w")?.value || "10", 10);
  const height = Number.parseInt(document.getElementById("lvl-create-h")?.value || "10", 10);
  const mineCount = Number.parseInt(document.getElementById("lvl-create-m")?.value || "14", 10);
  if (btn) {
    btn.disabled = true;
    btn.textContent = "Đang tạo...";
  }
  try {
    const res = await api("/api/levels", {
      method: "POST",
      body: JSON.stringify({
        id,
        name,
        width,
        height,
        mineCount,
        difficulty: "custom",
        playMode: "random",
      }),
    });
    showLevelFeedback(`Đã tạo cấp độ '${res.level.name}' (${res.level.id}).`, true);
    await refreshLevelsCatalog();
  } catch (err) {
    showLevelFeedback(err.message);
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = "Tạo Custom Level";
    }
  }
}

function bindPhase8Events() {
  document.getElementById("btn-refresh-stats")?.addEventListener("click", refreshProgressAndStats);
  document.getElementById("btn-refresh-levels")?.addEventListener("click", refreshLevelsCatalog);
  document.getElementById("btn-lvl-create")?.addEventListener("click", createQuickCustomLevel);
}

// ---------------- Phase 9: Session Recovery, Level Import/Export & UX Hardening ----------------

async function tryAutoRestoreOnStartup() {
  let savedSid = null;
  try {
    savedSid = window.localStorage.getItem(ACTIVE_SESSION_STORAGE_KEY);
  } catch {
    return false;
  }
  if (!savedSid) return false;
  try {
    const resp = await api(`/api/play/${encodeURIComponent(savedSid)}/resume-saved`, { method: "POST" });
    if (["WON", "LOST"].includes(resp.state?.gameStatus)) {
      window.localStorage.removeItem(ACTIVE_SESSION_STORAGE_KEY);
      return false;
    }
    applySessionPayload(resp, { preserveHint: false });
    if (resp.restored) {
      showFeedback(
        `Đã khôi phục phiên chơi '${savedSid}' (${resp.state.boardWidth}×${resp.state.boardHeight}, ${formatTime(resp.state.elapsedSeconds)}).`,
        true
      );
    }
    return true;
  } catch {
    try {
      window.localStorage.removeItem(ACTIVE_SESSION_STORAGE_KEY);
    } catch {
      // ignore
    }
    return false;
  }
}

function renderActiveSessionsList(activeSessions) {
  const listEl = document.getElementById("active-sessions-list");
  if (!listEl) return;
  if (!activeSessions.length) {
    listEl.textContent = "Chưa có phiên đang chơi dở.";
    return;
  }
  const frag = document.createDocumentFragment();
  activeSessions.forEach((s) => {
    const card = document.createElement("div");
    card.className = "saved-item";
    const label = escapeHtml(s.levelName || s.difficulty || "Free Play");
    card.innerHTML =
      `<div><strong>${label}</strong> <span class="muted">(${escapeHtml(s.boardWidth)}×${escapeHtml(s.boardHeight)}, ${escapeHtml(s.gameStatus)} • ${escapeHtml(formatTime(s.elapsedSeconds))} • ${escapeHtml(s.flagCount ?? 0)}🚩)</span></div>`;
    const actions = document.createElement("div");
    actions.className = "saved-item-actions";

    const btnResume = document.createElement("button");
    btnResume.type = "button";
    btnResume.className = "btn-mini";
    btnResume.textContent = "Khôi phục";
    btnResume.addEventListener("click", async () => {
      btnResume.disabled = true;
      btnResume.textContent = "Đang khôi phục...";
      try {
        await resumeSavedSession(s.sessionId);
      } finally {
        btnResume.disabled = false;
        btnResume.textContent = "Khôi phục";
      }
    });

    const btnAbandon = document.createElement("button");
    btnAbandon.type = "button";
    btnAbandon.className = "btn-mini danger";
    btnAbandon.textContent = "Hủy";
    btnAbandon.addEventListener("click", async () => {
      btnAbandon.disabled = true;
      try {
        await abandonSavedSession(s.sessionId);
      } finally {
        btnAbandon.disabled = false;
      }
    });

    actions.append(btnResume, btnAbandon);
    card.appendChild(actions);
    frag.appendChild(card);
  });
  listEl.replaceChildren(frag);
}

async function checkPendingSavedSessions() {
  try {
    const res = await api("/api/progress");
    const sessions = res.progress?.activeSessions || [];
    renderActiveSessionsList(sessions);

    const other = sessions.find(
      (s) => s.sessionId !== uiState.sessionId && (s.revealActions > 0 || s.flagCount > 0 || s.gameStatus !== "READY")
    );
    const banner = document.getElementById("resume-session-banner");
    const detail = document.getElementById("resume-banner-detail");
    if (other && banner && detail) {
      pendingSavedSession = other;
      detail.textContent = `${other.levelName || other.difficulty} • ${other.boardWidth}×${other.boardHeight} • ${other.gameStatus} • ${formatTime(other.elapsedSeconds)}`;
      banner.classList.remove("hidden");
    } else if (banner) {
      pendingSavedSession = null;
      banner.classList.add("hidden");
    }
  } catch {
    // Non-fatal startup check
  }
}

async function resumeSavedSession(sessionId) {
  if (!sessionId) return;
  try {
    const resp = await api(`/api/play/${encodeURIComponent(sessionId)}/resume-saved`, { method: "POST" });
    applySessionPayload(resp);
    switchView("play");
    showFeedback(`Đã khôi phục ván chơi '${sessionId}'.`, true);
    await checkPendingSavedSessions();
  } catch (err) {
    showFeedback(`Không khôi phục được phiên '${sessionId}': ${err.message}`);
  }
}

async function abandonSavedSession(sessionId) {
  if (!sessionId) return;
  if (!window.confirm("Xác nhận hủy bỏ ván chơi dở này? (Ván hủy sẽ không tính vào thống kê Thắng/Thua)")) {
    return;
  }
  try {
    await api(`/api/play/${encodeURIComponent(sessionId)}/abandon`, { method: "POST" });
    if (uiState.sessionId === sessionId) {
      try {
        window.localStorage.removeItem(ACTIVE_SESSION_STORAGE_KEY);
      } catch {
        // ignore
      }
      await startNewGame();
    }
    showFeedback(`Đã hủy ván chơi dở '${sessionId}' (không tính vào Thắng/Thua).`, true);
    await checkPendingSavedSessions();
  } catch (err) {
    showFeedback(`Hủy ván thất bại: ${err.message}`);
  }
}

async function exportLevelsBundleFromUi() {
  const btn = document.getElementById("btn-lvl-export-all");
  if (btn) btn.disabled = true;
  try {
    const bundle = await api("/api/levels/export", {
      method: "POST",
      body: JSON.stringify({ includeBuiltins: false }),
    });
    downloadJsonFile("minesweeper-levels-bundle.json", bundle);
    const box = document.getElementById("lvl-import-json");
    if (box) box.value = JSON.stringify(bundle, null, 2);
    showBoxMessage(
      "level-import-feedback",
      `Đã xuất bundle gồm ${bundle.count} cấp độ Custom/Creator.`,
      true
    );
  } catch (err) {
    showBoxMessage("level-import-feedback", `Xuất bundle thất bại: ${err.message}`);
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function importLevelsFromUi() {
  showBoxMessage("level-import-feedback", "");
  const btn = document.getElementById("btn-lvl-import");
  const rawText = document.getElementById("lvl-import-json")?.value?.trim();
  const conflictPolicy = document.getElementById("lvl-import-policy")?.value || "reject";
  const overwritePublished = Boolean(document.getElementById("lvl-import-overwrite-pub")?.checked);

  if (!rawText) {
    showBoxMessage("level-import-feedback", "Vui lòng chọn file .json hoặc dán nội dung JSON trước khi Import.");
    return;
  }

  let parsed;
  try {
    parsed = JSON.parse(rawText);
  } catch (err) {
    showBoxMessage("level-import-feedback", `JSON không hợp lệ: ${err.message}`);
    return;
  }

  if (btn) {
    btn.disabled = true;
    btn.textContent = "Đang import...";
  }
  try {
    const res = await api("/api/levels/import", {
      method: "POST",
      body: JSON.stringify({
        payload: parsed,
        conflictPolicy,
        overwritePublished,
      }),
    });
    const names = (res.levels || []).map((l) => `${l.name} (${l.id})`).join(", ");
    showBoxMessage(
      "level-import-feedback",
      `Import thành công ${res.importedCount} cấp độ: ${names}`,
      true
    );
    await refreshLevelsCatalog();
    await refreshSavedCreatorMaps();
  } catch (err) {
    showBoxMessage("level-import-feedback", `Import thất bại: ${err.message}`);
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = "Import Level JSON";
    }
  }
}

async function runIntegrityCheckFromUi() {
  const btn = document.getElementById("btn-integrity-check");
  if (btn) btn.disabled = true;
  try {
    const res = await api("/api/integrity/repair", { method: "POST" });
    showBoxMessage(
      "integrity-feedback",
      `Toàn vẹn OK (history: ${res.historyCount} ván, activeSessions: ${res.activeGamesCount}, corruptedRecovered: ${res.corruptedRecovered}).`,
      true
    );
    await refreshProgressAndStats();
    await checkPendingSavedSessions();
  } catch (err) {
    showBoxMessage("integrity-feedback", `Lỗi kiểm tra toàn vẹn: ${err.message}`);
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function exportBackupFromUi() {
  const btn = document.getElementById("btn-backup-export");
  if (btn) {
    btn.disabled = true;
    btn.textContent = "Đang tạo backup...";
  }
  try {
    const bundle = await api("/api/integrity/backup");
    downloadJsonFile("minesweeper-progress-backup.json", bundle);
    showBoxMessage(
      "integrity-feedback",
      `Đã tạo file Backup JSON (history: ${(bundle.history || []).length} ván).`,
      true
    );
  } catch (err) {
    showBoxMessage("integrity-feedback", `Backup thất bại: ${err.message}`);
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = "Tải Backup JSON";
    }
  }
}

async function restoreBackupFromUi() {
  const btn = document.getElementById("btn-backup-restore");
  const input = document.getElementById("backup-restore-file");
  const file = input?.files?.[0];
  if (!file) {
    showBoxMessage("integrity-feedback", "Vui lòng chọn file Backup JSON trước khi khôi phục.");
    return;
  }
  if (!window.confirm("Xác nhận khôi phục Backup? Dữ liệu tiến trình và lịch sử hiện tại sẽ được thay thế bằng bản sao lưu.")) {
    return;
  }
  if (btn) {
    btn.disabled = true;
    btn.textContent = "Đang khôi phục...";
  }
  try {
    const text = await file.text();
    const bundle = JSON.parse(text);
    const res = await api("/api/integrity/restore", {
      method: "POST",
      body: JSON.stringify({ bundle }),
    });
    showBoxMessage(
      "integrity-feedback",
      `Đã khôi phục Backup thành công (${res.restoredHistoryCount} ván lịch sử).`,
      true
    );
    await refreshProgressAndStats();
    await checkPendingSavedSessions();
  } catch (err) {
    showBoxMessage("integrity-feedback", `Khôi phục thất bại: ${err.message}`);
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = "Khôi phục Backup";
    }
  }
}

function bindPhase9Events() {
  document.getElementById("btn-resume-saved-session")?.addEventListener("click", () => {
    if (pendingSavedSession?.sessionId) resumeSavedSession(pendingSavedSession.sessionId);
  });
  document.getElementById("btn-abandon-saved-session")?.addEventListener("click", () => {
    if (pendingSavedSession?.sessionId) abandonSavedSession(pendingSavedSession.sessionId);
  });
  document.getElementById("btn-abandon-current")?.addEventListener("click", () => {
    if (uiState.sessionId) abandonSavedSession(uiState.sessionId);
  });
  document.getElementById("btn-refresh-active-sessions")?.addEventListener("click", checkPendingSavedSessions);
  document.getElementById("btn-lvl-export-all")?.addEventListener("click", exportLevelsBundleFromUi);
  document.getElementById("btn-lvl-import")?.addEventListener("click", importLevelsFromUi);
  document.getElementById("lvl-import-file")?.addEventListener("change", async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const text = await file.text();
    const area = document.getElementById("lvl-import-json");
    if (area) area.value = text;
  });
  document.getElementById("btn-integrity-check")?.addEventListener("click", runIntegrityCheckFromUi);
  document.getElementById("btn-backup-export")?.addEventListener("click", exportBackupFromUi);
  document.getElementById("btn-backup-restore")?.addEventListener("click", restoreBackupFromUi);
}
