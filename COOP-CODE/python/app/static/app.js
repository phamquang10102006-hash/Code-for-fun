const state = {
  categories: [],
  selectedCategoryId: null,
  selectedCategory: null,
  items: [],
  categoryFilter: "",
  itemFilter: "",
  itemTypeFilter: "",
};

const el = (id) => document.getElementById(id);

function showToast(message, type = "success") {
  const toast = document.createElement("div");
  toast.className = `toast ${type === "error" ? "toast-error" : "toast-success"}`;
  toast.textContent = message;
  el("toastContainer").appendChild(toast);
  setTimeout(() => toast.remove(), 3500);
}

async function copyText(text, label) {
  try {
    await navigator.clipboard.writeText(text);
    showToast(`Đã sao chép ${label}.`);
  } catch {
    showToast("Trình duyệt không cho phép sao chép tự động.", "error");
  }
}

async function apiFetch(url, options = {}) {
  const resp = await fetch(url, options);
  const contentType = resp.headers.get("content-type") || "";
  const data = contentType.includes("application/json") ? await resp.json() : null;
  if (!resp.ok) {
    throw new Error((data && data.detail) || `Lỗi HTTP ${resp.status}`);
  }
  return data;
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function openModal(title, renderBody) {
  el("modalTitle").textContent = title;
  const body = el("modalBody");
  body.innerHTML = "";
  renderBody(body);
  el("modalBackdrop").classList.remove("hidden");
}

function closeModal() {
  el("modalBackdrop").classList.add("hidden");
}

function syncCreateItemTypeUI() {
  const isAccount = el("newItemType").value === "account";
  el("newAccountFields").classList.toggle("hidden", !isAccount);
  if (!isAccount) {
    el("newItemUsername").value = "";
    el("newItemPassword").value = "";
    el("newItemPassword").type = "password";
    el("btnToggleNewPwd").textContent = "Hiện";
  }
}

async function loadHealth() {
  const badge = el("dbStatusBadge");
  try {
    const data = await apiFetch("/api/health");
    badge.className = "status-pill status-ok";
    badge.textContent = `PG ${data.timezone} · ${data.category_count} chỉ mục / ${data.item_count} mục`;
  } catch (err) {
    badge.className = "status-pill status-err";
    badge.textContent = "Mất kết nối PostgreSQL";
    showToast(err.message, "error");
  }
}

async function loadCategories() {
  const data = await apiFetch("/api/categories");
  state.categories = data.categories || [];
  el("categoryCountBadge").textContent = String(state.categories.length);

  if (
    state.selectedCategoryId !== null &&
    !state.categories.some((c) => c.id === state.selectedCategoryId)
  ) {
    state.selectedCategoryId = null;
    state.selectedCategory = null;
    state.items = [];
  }

  if (state.selectedCategoryId === null && state.categories.length > 0) {
    state.selectedCategoryId = state.categories[0].id;
  }

  renderCategories();
  if (state.selectedCategoryId !== null) {
    await loadItems(state.selectedCategoryId);
  } else {
    renderDetail();
  }
}

function renderCategories() {
  const list = el("categoryList");
  list.innerHTML = "";

  const filter = state.categoryFilter.trim().toLowerCase();
  const filtered = state.categories.filter((c) =>
    c.name.toLowerCase().includes(filter)
  );

  if (filtered.length === 0) {
    const li = document.createElement("li");
    li.className = "empty-items";
    li.textContent =
      state.categories.length === 0
        ? "Chưa có chỉ mục nào."
        : "Không tìm thấy chỉ mục phù hợp.";
    list.appendChild(li);
    return;
  }

  for (const cat of filtered) {
    const li = document.createElement("li");
    li.className = `category-item ${
      cat.id === state.selectedCategoryId ? "active" : ""
    }`;

    const main = document.createElement("div");
    main.className = "category-main";
    main.innerHTML = `
      <div class="category-name">${escapeHtml(cat.name)}</div>
      <div class="category-sub">#${cat.id} · ${cat.item_count} thành phần</div>
    `;
    main.addEventListener("click", () => selectCategory(cat.id));

    const actions = document.createElement("div");
    actions.className = "category-actions";

    const btnEdit = document.createElement("button");
    btnEdit.type = "button";
    btnEdit.className = "btn btn-secondary btn-sm";
    btnEdit.textContent = "Sửa";
    btnEdit.addEventListener("click", (e) => {
      e.stopPropagation();
      openRenameCategoryModal(cat);
    });

    const btnDel = document.createElement("button");
    btnDel.type = "button";
    btnDel.className = "btn btn-danger btn-sm";
    btnDel.textContent = "Xóa";
    btnDel.addEventListener("click", (e) => {
      e.stopPropagation();
      openDeleteCategoryModal(cat);
    });

    actions.append(btnEdit, btnDel);
    li.append(main, actions);
    list.appendChild(li);
  }
}

async function selectCategory(categoryId) {
  state.selectedCategoryId = categoryId;
  state.itemFilter = "";
  state.itemTypeFilter = "";
  el("itemSearchInput").value = "";
  el("itemTypeFilter").value = "";
  renderCategories();
  await loadItems(categoryId);
}

async function loadItems(categoryId) {
  const params = new URLSearchParams();
  if (state.itemFilter.trim()) {
    params.set("q", state.itemFilter.trim());
  }
  if (state.itemTypeFilter) {
    params.set("item_type", state.itemTypeFilter);
  }
  const query = params.toString();
  const data = await apiFetch(
    `/api/categories/${categoryId}/items${query ? `?${query}` : ""}`
  );
  state.selectedCategory = data.category;
  state.items = data.items || [];
  renderDetail();
}

function buildDetailCell(item) {
  const td = document.createElement("td");
  if (item.item_type === "account") {
    const wrap = document.createElement("div");
    wrap.className = "account-detail";

    const userRow = document.createElement("div");
    userRow.className = "cred-row";
    userRow.innerHTML = `<span class="cred-label">TK:</span><code class="cred-code">${escapeHtml(
      item.account_username || ""
    )}</code>`;
    const btnCopyUser = document.createElement("button");
    btnCopyUser.type = "button";
    btnCopyUser.className = "btn btn-ghost btn-xs";
    btnCopyUser.textContent = "Copy";
    btnCopyUser.addEventListener("click", () =>
      copyText(item.account_username || "", "tên đăng nhập")
    );
    userRow.appendChild(btnCopyUser);

    const passRow = document.createElement("div");
    passRow.className = "cred-row";
    const passLabel = document.createElement("span");
    passLabel.className = "cred-label";
    passLabel.textContent = "MK:";
    const passCode = document.createElement("code");
    passCode.className = "cred-code";
    const masked = "•".repeat(Math.min((item.account_password || "").length || 8, 12));
    passCode.textContent = masked;
    let shown = false;

    const btnReveal = document.createElement("button");
    btnReveal.type = "button";
    btnReveal.className = "btn btn-ghost btn-xs";
    btnReveal.textContent = "Hiện";
    btnReveal.addEventListener("click", () => {
      shown = !shown;
      passCode.textContent = shown ? item.account_password || "" : masked;
      btnReveal.textContent = shown ? "Ẩn" : "Hiện";
    });

    const btnCopyPass = document.createElement("button");
    btnCopyPass.type = "button";
    btnCopyPass.className = "btn btn-ghost btn-xs";
    btnCopyPass.textContent = "Copy";
    btnCopyPass.addEventListener("click", () =>
      copyText(item.account_password || "", "mật khẩu")
    );

    passRow.append(passLabel, passCode, btnReveal, btnCopyPass);
    wrap.append(userRow, passRow);

    if (item.note) {
      const noteDiv = document.createElement("div");
      noteDiv.className = "muted-label";
      noteDiv.textContent = `Ghi chú: ${item.note}`;
      wrap.appendChild(noteDiv);
    }
    td.appendChild(wrap);
  } else {
    td.innerHTML = item.note
      ? escapeHtml(item.note)
      : '<span class="note-empty">(không có)</span>';
  }
  return td;
}

function renderDetail() {
  const emptyView = el("emptySelectionState");
  const detailView = el("categoryDetailView");

  if (!state.selectedCategory) {
    emptyView.classList.remove("hidden");
    detailView.classList.add("hidden");
    return;
  }

  emptyView.classList.add("hidden");
  detailView.classList.remove("hidden");

  const cat = state.selectedCategory;
  el("selectedCategoryTitle").textContent = cat.name;
  el("selectedCategoryMetaId").textContent = `#${cat.id}`;
  el("selectedCategoryTimestamps").textContent =
    `Tạo lúc: ${cat.created_at_utc} · Cập nhật: ${cat.updated_at_utc}`;
  el("itemCountText").textContent = `${state.items.length} thành phần`;

  const tbody = el("itemsTableBody");
  tbody.innerHTML = "";
  if (state.items.length === 0) {
    el("noItemsBox").classList.remove("hidden");
    return;
  }
  el("noItemsBox").classList.add("hidden");

  for (const item of state.items) {
    const tr = document.createElement("tr");
    const isAcc = item.item_type === "account";
    const badgeHtml = isAcc
      ? '<span class="type-badge badge-account">Tài khoản</span>'
      : '<span class="type-badge badge-note">Ghi chú</span>';

    const tdId = document.createElement("td");
    tdId.textContent = `#${item.id}`;

    const tdType = document.createElement("td");
    tdType.innerHTML = badgeHtml;

    const tdName = document.createElement("td");
    tdName.innerHTML = `<strong>${escapeHtml(item.name)}</strong>`;

    const tdDetail = buildDetailCell(item);

    const tdUpdated = document.createElement("td");
    tdUpdated.textContent = item.updated_at_utc;

    const tdActions = document.createElement("td");
    tdActions.innerHTML = `
      <div class="row-actions">
        <button type="button" class="btn btn-secondary btn-sm btn-edit-item">Sửa</button>
        <button type="button" class="btn btn-danger btn-sm btn-del-item">Xóa</button>
      </div>
    `;
    tdActions.querySelector(".btn-edit-item").addEventListener("click", () =>
      openEditItemModal(item)
    );
    tdActions.querySelector(".btn-del-item").addEventListener("click", () =>
      openDeleteItemModal(item)
    );

    tr.append(tdId, tdType, tdName, tdDetail, tdUpdated, tdActions);
    tbody.appendChild(tr);
  }
}

function openRenameCategoryModal(cat) {
  openModal(`Sửa tên chỉ mục #${cat.id}`, (body) => {
    const form = document.createElement("form");
    form.innerHTML = `
      <label class="field-label">Tên chỉ mục mới</label>
      <input id="modalCatName" type="text" maxlength="150" value="${escapeHtml(cat.name)}" />
      <div class="modal-footer">
        <button type="button" class="btn btn-ghost" id="modalCancel">Hủy</button>
        <button type="submit" class="btn btn-primary">Lưu thay đổi</button>
      </div>
    `;
    form.querySelector("#modalCancel").addEventListener("click", closeModal);
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const newName = form.querySelector("#modalCatName").value;
      try {
        const res = await apiFetch(`/api/categories/${cat.id}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ name: newName }),
        });
        closeModal();
        showToast(res.message);
        await refreshAll();
      } catch (err) {
        showToast(err.message, "error");
      }
    });
    body.appendChild(form);
    form.querySelector("#modalCatName").focus();
  });
}

function openDeleteCategoryModal(cat) {
  openModal(`Xóa chỉ mục "${cat.name}"`, (body) => {
    const warn =
      cat.item_count > 0
        ? `Cảnh báo: Chỉ mục này đang chứa ${cat.item_count} thành phần. Xóa chỉ mục sẽ xóa luôn toàn bộ thành phần bên trong!`
        : "Chỉ mục này hiện đang trống (0 thành phần).";

    body.innerHTML = `
      <div class="warning-box">${escapeHtml(warn)}</div>
      <div class="modal-footer">
        <button type="button" class="btn btn-ghost" id="modalCancel">Hủy</button>
        <button type="button" class="btn btn-danger" id="modalConfirmDel">Xác nhận xóa</button>
      </div>
    `;
    body.querySelector("#modalCancel").addEventListener("click", closeModal);
    body.querySelector("#modalConfirmDel").addEventListener("click", async () => {
      try {
        const res = await apiFetch(`/api/categories/${cat.id}`, { method: "DELETE" });
        closeModal();
        showToast(res.message);
        await refreshAll();
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  });
}

function openEditItemModal(item) {
  openModal(`Sửa thành phần #${item.id}`, (body) => {
    const form = document.createElement("form");
    form.innerHTML = `
      <div>
        <label class="field-label">Loại thành phần</label>
        <select id="modalItemType">
          <option value="note">1. Ghi chú</option>
          <option value="account">2. Tài khoản</option>
        </select>
      </div>
      <div>
        <label class="field-label">Tên thành phần</label>
        <input id="modalItemName" type="text" maxlength="200" value="${escapeHtml(item.name)}" />
      </div>
      <div id="modalAccountBox" class="hidden" style="display:flex; flex-direction:column; gap:10px;">
        <div>
          <label class="field-label">Tên đăng nhập (username)</label>
          <input id="modalItemUsername" type="text" maxlength="200" value="${escapeHtml(
            item.account_username || ""
          )}" />
        </div>
        <div>
          <label class="field-label">Mật khẩu (password)</label>
          <div class="password-input-wrap">
            <input id="modalItemPassword" type="password" value="${escapeHtml(
              item.account_password || ""
            )}" />
            <button type="button" class="btn btn-ghost btn-sm" id="modalTogglePwd">Hiện</button>
          </div>
        </div>
      </div>
      <div>
        <label class="field-label">Ghi chú (để trống nếu muốn xóa ghi chú)</label>
        <input id="modalItemNote" type="text" value="${escapeHtml(item.note || "")}" />
      </div>
      <div class="modal-footer">
        <button type="button" class="btn btn-ghost" id="modalCancel">Hủy</button>
        <button type="submit" class="btn btn-primary">Cập nhật</button>
      </div>
    `;

    const typeSelect = form.querySelector("#modalItemType");
    const accBox = form.querySelector("#modalAccountBox");
    const pwdInput = form.querySelector("#modalItemPassword");
    const toggleBtn = form.querySelector("#modalTogglePwd");

    typeSelect.value = item.item_type || "note";
    const syncModalType = () => {
      accBox.classList.toggle("hidden", typeSelect.value !== "account");
    };
    syncModalType();
    typeSelect.addEventListener("change", syncModalType);

    toggleBtn.addEventListener("click", () => {
      const show = pwdInput.type === "password";
      pwdInput.type = show ? "text" : "password";
      toggleBtn.textContent = show ? "Ẩn" : "Hiện";
    });

    form.querySelector("#modalCancel").addEventListener("click", closeModal);
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const itemType = typeSelect.value;
      const payload = {
        item_type: itemType,
        name: form.querySelector("#modalItemName").value,
        account_username:
          itemType === "account" ? form.querySelector("#modalItemUsername").value : null,
        account_password: itemType === "account" ? pwdInput.value : null,
        note: form.querySelector("#modalItemNote").value,
      };
      try {
        const res = await apiFetch(
          `/api/categories/${item.category_id}/items/${item.id}`,
          {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload),
          }
        );
        closeModal();
        showToast(res.message);
        await refreshAll();
      } catch (err) {
        showToast(err.message, "error");
      }
    });
    body.appendChild(form);
    form.querySelector("#modalItemName").focus();
  });
}

function openDeleteItemModal(item) {
  openModal(`Xóa thành phần "${item.name}"`, (body) => {
    body.innerHTML = `
      <div class="warning-box">Bạn có chắc muốn xóa thành phần #${item.id} "${escapeHtml(item.name)}" khỏi chỉ mục này?</div>
      <div class="modal-footer">
        <button type="button" class="btn btn-ghost" id="modalCancel">Hủy</button>
        <button type="button" class="btn btn-danger" id="modalConfirmDel">Xác nhận xóa</button>
      </div>
    `;
    body.querySelector("#modalCancel").addEventListener("click", closeModal);
    body.querySelector("#modalConfirmDel").addEventListener("click", async () => {
      try {
        const res = await apiFetch(
          `/api/categories/${item.category_id}/items/${item.id}`,
          { method: "DELETE" }
        );
        closeModal();
        showToast(res.message);
        await refreshAll();
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  });
}

function openImportModal() {
  openModal("Nhập dữ liệu từ JSON / CSV", (body) => {
    const form = document.createElement("form");
    form.innerHTML = `
      <div>
        <label class="field-label">Chọn tệp (.json hoặc .csv)</label>
        <input id="importFileInput" type="file" accept=".json,.csv" required />
      </div>
      <label class="radio-row">
        <input type="radio" name="importMode" value="merge" checked />
        Gộp vào dữ liệu hiện có (merge)
      </label>
      <label class="radio-row">
        <input type="radio" name="importMode" value="replace" />
        Ghi đè toàn bộ dữ liệu hiện có (replace)
      </label>
      <div id="importResultBox" class="result-box hidden"></div>
      <div class="modal-footer">
        <button type="button" class="btn btn-ghost" id="modalCancel">Đóng</button>
        <button type="submit" class="btn btn-primary">Bắt đầu nhập</button>
      </div>
    `;
    form.querySelector("#modalCancel").addEventListener("click", closeModal);
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fileInput = form.querySelector("#importFileInput");
      if (!fileInput.files || fileInput.files.length === 0) {
        showToast("Vui lòng chọn một tệp .json hoặc .csv.", "error");
        return;
      }
      const mode = form.querySelector('input[name="importMode"]:checked').value;
      if (
        mode === "replace" &&
        !window.confirm("Chế độ 'replace' sẽ XÓA TOÀN BỘ dữ liệu cũ trước khi nhập. Tiếp tục?")
      ) {
        return;
      }

      const fd = new FormData();
      fd.append("file", fileInput.files[0]);
      fd.append("mode", mode);

      try {
        const res = await apiFetch("/api/import", { method: "POST", body: fd });
        const s = res.summary;
        const box = form.querySelector("#importResultBox");
        box.classList.remove("hidden");
        box.textContent =
          `Chế độ: ${s.mode}\n` +
          `Chỉ mục thêm mới: ${s.categories_added} | Đã có: ${s.categories_existing}\n` +
          `Thành phần thêm mới: ${s.items_added} | Cập nhật: ${s.items_updated} | Giữ nguyên: ${s.items_unchanged}\n` +
          `Bản ghi bỏ qua lỗi: ${s.skipped_invalid}`;
        showToast(res.message);
        await refreshAll();
      } catch (err) {
        showToast(err.message, "error");
      }
    });
    body.appendChild(form);
  });
}

function openMaintenanceModal() {
  openModal("Chuẩn hóa & Dọn dẹp Dữ liệu", (body) => {
    body.innerHTML = `
      <div class="result-box">
        <strong>Chuẩn hóa:</strong> gộp khoảng trắng thừa trong tên chỉ mục, tên thành phần, tên đăng nhập, ghi chú và đưa ghi chú rỗng về NULL.
      </div>
      <div class="modal-footer" style="justify-content: flex-start;">
        <button type="button" class="btn btn-secondary" id="btnNormDry">Xem trước chuẩn hóa</button>
        <button type="button" class="btn btn-primary" id="btnNormApply">Áp dụng chuẩn hóa</button>
      </div>
      <hr style="border: 0; border-top: 1px solid var(--border); width: 100%;" />
      <label class="checkbox-row">
        <input type="checkbox" id="chkRemoveEmptyCats" />
        Xóa luôn các chỉ mục rỗng (0 thành phần)
      </label>
      <div class="modal-footer" style="justify-content: flex-start;">
        <button type="button" class="btn btn-secondary" id="btnCleanDry">Xem trước dọn dẹp</button>
        <button type="button" class="btn btn-danger" id="btnCleanApply">Áp dụng dọn dẹp</button>
      </div>
      <div id="maintResultBox" class="result-box hidden"></div>
    `;

    const resultBox = body.querySelector("#maintResultBox");
    const runNorm = async (dryRun) => {
      try {
        const res = await apiFetch("/api/maintenance/normalize", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ dry_run: dryRun }),
        });
        const s = res.summary;
        resultBox.classList.remove("hidden");
        resultBox.textContent =
          `${dryRun ? "[XEM TRƯỚC] " : ""}Chuẩn hóa:\n` +
          `- Chỉ mục sửa: ${s.categories_updated} (trùng bỏ qua: ${s.categories_conflicts})\n` +
          `- Thành phần sửa: ${s.items_updated} (trùng bỏ qua: ${s.items_conflicts})\n` +
          `- Ghi chú rỗng về NULL: ${s.notes_cleared}`;
        if (!dryRun) {
          showToast("Đã chuẩn hóa dữ liệu.");
          await refreshAll();
        }
      } catch (err) {
        showToast(err.message, "error");
      }
    };

    const runClean = async (dryRun) => {
      const removeEmpty = body.querySelector("#chkRemoveEmptyCats").checked;
      if (
        !dryRun &&
        removeEmpty &&
        !window.confirm("Xác nhận xóa vĩnh viễn tất cả chỉ mục đang trống?")
      ) {
        return;
      }
      try {
        const res = await apiFetch("/api/maintenance/clean", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            remove_empty_categories: removeEmpty,
            clear_blank_notes: true,
            dry_run: dryRun,
          }),
        });
        const s = res.summary;
        resultBox.classList.remove("hidden");
        resultBox.textContent =
          `${dryRun ? "[XEM TRƯỚC] " : ""}Dọn dẹp:\n` +
          `- Ghi chú trắng về NULL: ${s.blank_notes_cleared}\n` +
          `- Chỉ mục rỗng đã/sẽ xóa: ${s.empty_categories_removed}`;
        if (!dryRun) {
          showToast("Đã dọn dẹp dữ liệu.");
          await refreshAll();
        }
      } catch (err) {
        showToast(err.message, "error");
      }
    };

    body.querySelector("#btnNormDry").addEventListener("click", () => runNorm(true));
    body.querySelector("#btnNormApply").addEventListener("click", () => runNorm(false));
    body.querySelector("#btnCleanDry").addEventListener("click", () => runClean(true));
    body.querySelector("#btnCleanApply").addEventListener("click", () => runClean(false));
  });
}

async function refreshAll() {
  await Promise.all([loadHealth(), loadCategories()]);
}

function wireEvents() {
  el("modalCloseBtn").addEventListener("click", closeModal);
  el("modalBackdrop").addEventListener("click", (e) => {
    if (e.target === el("modalBackdrop")) {
      closeModal();
    }
  });

  el("newItemType").addEventListener("change", syncCreateItemTypeUI);
  el("btnToggleNewPwd").addEventListener("click", () => {
    const pwd = el("newItemPassword");
    const show = pwd.type === "password";
    pwd.type = show ? "text" : "password";
    el("btnToggleNewPwd").textContent = show ? "Ẩn" : "Hiện";
  });

  el("btnRefreshAll").addEventListener("click", () => refreshAll());
  el("btnOpenImport").addEventListener("click", openImportModal);
  el("btnOpenMaintenance").addEventListener("click", openMaintenanceModal);

  el("categorySearchInput").addEventListener("input", (e) => {
    state.categoryFilter = e.target.value;
    renderCategories();
  });

  el("itemSearchInput").addEventListener("input", async (e) => {
    state.itemFilter = e.target.value;
    if (state.selectedCategoryId !== null) {
      await loadItems(state.selectedCategoryId);
    }
  });

  el("itemTypeFilter").addEventListener("change", async (e) => {
    state.itemTypeFilter = e.target.value;
    if (state.selectedCategoryId !== null) {
      await loadItems(state.selectedCategoryId);
    }
  });

  el("addCategoryForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const input = el("newCategoryName");
    try {
      const res = await apiFetch("/api/categories", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: input.value }),
      });
      input.value = "";
      state.selectedCategoryId = res.category.id;
      showToast(res.message);
      await refreshAll();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  el("addItemForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (state.selectedCategoryId === null) {
      return;
    }
    const itemType = el("newItemType").value;
    const nameInput = el("newItemName");
    const userInput = el("newItemUsername");
    const passInput = el("newItemPassword");
    const noteInput = el("newItemNote");

    try {
      const res = await apiFetch(
        `/api/categories/${state.selectedCategoryId}/items`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            item_type: itemType,
            name: nameInput.value,
            account_username: itemType === "account" ? userInput.value : null,
            account_password: itemType === "account" ? passInput.value : null,
            note: noteInput.value || null,
          }),
        }
      );
      nameInput.value = "";
      userInput.value = "";
      passInput.value = "";
      passInput.type = "password";
      el("btnToggleNewPwd").textContent = "Hiện";
      noteInput.value = "";
      showToast(res.message);
      await refreshAll();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  el("btnRenameSelectedCategory").addEventListener("click", () => {
    if (state.selectedCategory) {
      openRenameCategoryModal(state.selectedCategory);
    }
  });

  el("btnDeleteSelectedCategory").addEventListener("click", () => {
    if (state.selectedCategory) {
      openDeleteCategoryModal(state.selectedCategory);
    }
  });
}

syncCreateItemTypeUI();
wireEvents();
refreshAll();
