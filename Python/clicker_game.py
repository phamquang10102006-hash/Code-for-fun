from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import tkinter as tk
from tkinter import messagebox


SAVE_FILE = Path(__file__).resolve().parent / "clicker_save.json"
REBIRTH_UNLOCK_LEVEL = 100
REBIRTH_BONUS_PER_TOKEN = 0.1


def _round_money(val: float) -> float:
    return round(val + 1e-9, 1)


def format_num(val: float | int) -> str:
    rounded = _round_money(float(val))
    if abs(rounded - round(rounded)) < 1e-6:
        return f"{int(round(rounded)):,}"
    return f"{rounded:,.1f}"


@dataclass
class ClickerGameState:
    money: float = 0.0
    click_level: int = 0
    click_power: int = 1
    click_upgrade_cost: int = 10
    auto_level: int = 0
    auto_per_sec: int = 0
    auto_upgrade_cost: int = 25
    rebirth_tokens: int = 0
    rebirth_count: int = 0
    total_clicks: int = 0
    total_earned: float = 0.0
    saved_at: str = ""

    @property
    def multiplier(self) -> float:
        return round(1.0 + self.rebirth_tokens * REBIRTH_BONUS_PER_TOKEN, 1)

    @property
    def next_click_bonus(self) -> int:
        return self.click_level + 1

    @property
    def next_auto_bonus(self) -> int:
        return self.auto_level + 1

    @property
    def effective_click_gain(self) -> float:
        return _round_money(self.click_power * self.multiplier)

    @property
    def effective_auto_gain(self) -> float:
        return _round_money(self.auto_per_sec * self.multiplier)

    @property
    def can_rebirth(self) -> bool:
        return self.click_level >= REBIRTH_UNLOCK_LEVEL

    @property
    def pending_rebirth_tokens(self) -> int:
        if not self.can_rebirth:
            return 0
        # Mở khóa ở Lv.100 (1 token), mỗi cấp thêm sau đó cho +1 token
        return 1 + (self.click_level - REBIRTH_UNLOCK_LEVEL)

    def click(self) -> float:
        gained = self.effective_click_gain
        self.money = _round_money(self.money + gained)
        self.total_clicks += 1
        self.total_earned = _round_money(self.total_earned + gained)
        return gained

    def tick_second(self) -> float:
        if self.auto_per_sec <= 0:
            return 0.0
        gained = self.effective_auto_gain
        self.money = _round_money(self.money + gained)
        self.total_earned = _round_money(self.total_earned + gained)
        return gained

    def can_upgrade_click(self) -> bool:
        return self.money + 1e-9 >= self.click_upgrade_cost

    def can_upgrade_auto(self) -> bool:
        return self.money + 1e-9 >= self.auto_upgrade_cost

    def upgrade_click(self) -> bool:
        if not self.can_upgrade_click():
            return False
        self.money = _round_money(self.money - self.click_upgrade_cost)
        self.click_power += self.next_click_bonus
        self.click_level += 1
        self.click_upgrade_cost = max(
            self.click_upgrade_cost + 5, int(round(self.click_upgrade_cost * 1.12))
        )
        return True

    def upgrade_auto(self) -> bool:
        if not self.can_upgrade_auto():
            return False
        self.money = _round_money(self.money - self.auto_upgrade_cost)
        self.auto_per_sec += self.next_auto_bonus
        self.auto_level += 1
        self.auto_upgrade_cost = max(
            self.auto_upgrade_cost + 10, int(round(self.auto_upgrade_cost * 1.12))
        )
        return True

    def rebirth(self) -> int:
        tokens = self.pending_rebirth_tokens
        if tokens <= 0:
            return 0
        self.rebirth_tokens += tokens
        self.rebirth_count += 1
        self._reset_run_progress()
        return tokens

    def _reset_run_progress(self) -> None:
        fresh = ClickerGameState()
        self.money = fresh.money
        self.click_level = fresh.click_level
        self.click_power = fresh.click_power
        self.click_upgrade_cost = fresh.click_upgrade_cost
        self.auto_level = fresh.auto_level
        self.auto_per_sec = fresh.auto_per_sec
        self.auto_upgrade_cost = fresh.auto_upgrade_cost
        self.total_clicks = fresh.total_clicks
        self.total_earned = fresh.total_earned

    def reset(self) -> None:
        self._reset_run_progress()
        self.rebirth_tokens = 0
        self.rebirth_count = 0
        self.saved_at = ""

    def save(self, path: Path = SAVE_FILE) -> None:
        self.saved_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = path.with_suffix(".json.tmp")
        tmp_path.write_text(
            json.dumps(asdict(self), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        os.replace(tmp_path, path)

    @classmethod
    def load(cls, path: Path = SAVE_FILE) -> ClickerGameState:
        if not path.is_file():
            return cls()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                return cls()
            return cls(
                money=max(0.0, _round_money(float(data.get("money", 0.0)))),
                click_level=max(0, int(data.get("click_level", 0))),
                click_power=max(1, int(data.get("click_power", 1))),
                click_upgrade_cost=max(1, int(data.get("click_upgrade_cost", 10))),
                auto_level=max(0, int(data.get("auto_level", 0))),
                auto_per_sec=max(0, int(data.get("auto_per_sec", 0))),
                auto_upgrade_cost=max(1, int(data.get("auto_upgrade_cost", 25))),
                rebirth_tokens=max(0, int(data.get("rebirth_tokens", 0))),
                rebirth_count=max(0, int(data.get("rebirth_count", 0))),
                total_clicks=max(0, int(data.get("total_clicks", 0))),
                total_earned=max(0.0, _round_money(float(data.get("total_earned", 0.0)))),
                saved_at=str(data.get("saved_at", "")),
            )
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            return cls()


class ClickerGameApp:
    BG = "#0f172a"
    CARD = "#1e293b"
    CARD_ALT = "#162032"
    BORDER = "#334155"
    TEXT = "#f8fafc"
    MUTED = "#94a3b8"
    ACCENT = "#3b82f6"
    ACCENT_HOVER = "#2563eb"
    SUCCESS = "#10b981"
    WARN = "#f59e0b"
    REBIRTH = "#a855f7"
    REBIRTH_ACTIVE = "#9333ea"
    DANGER = "#ef4444"

    def __init__(self, root: tk.Tk, save_path: Path = SAVE_FILE) -> None:
        self.root = root
        self.save_path = save_path
        self.state = ClickerGameState.load(save_path)
        self._ticks_since_save = 0

        self.root.title("Clicker Tycoon - Python")
        self.root.geometry("560x760")
        self.root.minsize(500, 680)
        self.root.configure(bg=self.BG)

        self._build_ui()
        self._refresh_ui()

        self.root.bind("<space>", lambda _e: self._on_click())
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self.root.after(1000, self._on_second_tick)

    def _build_ui(self) -> None:
        container = tk.Frame(self.root, bg=self.BG, padx=22, pady=16)
        container.pack(fill="both", expand=True)

        # Header
        tk.Label(
            container,
            text="TRÒ CHƠI CLICKER",
            font=("Segoe UI", 16, "bold"),
            fg=self.TEXT,
            bg=self.BG,
        ).pack(anchor="w")

        # Money card
        money_card = tk.Frame(
            container,
            bg=self.CARD,
            highlightbackground=self.BORDER,
            highlightthickness=1,
            padx=16,
            pady=14,
        )
        money_card.pack(fill="x", pady=(10, 10))

        tk.Label(
            money_card,
            text="TỔNG TIỀN HIỆN CÓ",
            font=("Segoe UI", 9, "bold"),
            fg=self.MUTED,
            bg=self.CARD,
        ).pack()

        self.lbl_money = tk.Label(
            money_card,
            text="0",
            font=("Segoe UI", 30, "bold"),
            fg="#fde047",
            bg=self.CARD,
        )
        self.lbl_money.pack(pady=(2, 8))

        stats_row_1 = tk.Frame(money_card, bg=self.CARD)
        stats_row_1.pack(fill="x", pady=(0, 6))

        self.lbl_click_power = tk.Label(
            stats_row_1,
            text="+1 / click",
            font=("Segoe UI", 10, "bold"),
            fg="#93c5fd",
            bg=self.CARD_ALT,
            padx=10,
            pady=6,
        )
        self.lbl_click_power.pack(side="left", expand=True, fill="x", padx=(0, 5))

        self.lbl_auto_income = tk.Label(
            stats_row_1,
            text="+0 / giây",
            font=("Segoe UI", 10, "bold"),
            fg="#6ee7b7",
            bg=self.CARD_ALT,
            padx=10,
            pady=6,
        )
        self.lbl_auto_income.pack(side="left", expand=True, fill="x", padx=(5, 0))

        stats_row_2 = tk.Frame(money_card, bg=self.CARD)
        stats_row_2.pack(fill="x")

        self.lbl_tokens = tk.Label(
            stats_row_2,
            text="Xu tái sinh: 0 (0 lần)",
            font=("Segoe UI", 9, "bold"),
            fg="#e9d5ff",
            bg=self.CARD_ALT,
            padx=10,
            pady=5,
        )
        self.lbl_tokens.pack(side="left", expand=True, fill="x", padx=(0, 5))

        self.lbl_multi = tk.Label(
            stats_row_2,
            text="Hệ số: x1.0",
            font=("Segoe UI", 9, "bold"),
            fg="#fcd34d",
            bg=self.CARD_ALT,
            padx=10,
            pady=5,
        )
        self.lbl_multi.pack(side="left", expand=True, fill="x", padx=(5, 0))

        # Main Click button area
        click_area = tk.Frame(container, bg=self.BG)
        click_area.pack(fill="x", pady=(2, 12))

        self.lbl_feedback = tk.Label(
            click_area,
            text="Nhấn nút hoặc phím Space để kiếm tiền!",
            font=("Segoe UI", 10),
            fg=self.MUTED,
            bg=self.BG,
        )
        self.lbl_feedback.pack(pady=(0, 6))

        self.btn_click = tk.Button(
            click_area,
            text="CLICK (+1)",
            font=("Segoe UI", 17, "bold"),
            bg=self.ACCENT,
            fg="#ffffff",
            activebackground=self.ACCENT_HOVER,
            activeforeground="#ffffff",
            relief="flat",
            bd=0,
            cursor="hand2",
            pady=18,
            command=self._on_click,
        )
        self.btn_click.pack(fill="x")

        # Upgrades section
        tk.Label(
            container,
            text="NÂNG CẤP & TÁI SINH",
            font=("Segoe UI", 11, "bold"),
            fg=self.TEXT,
            bg=self.BG,
        ).pack(anchor="w", pady=(2, 6))

        # Upgrade 1: Click power
        self.card_up_click = tk.Frame(
            container,
            bg=self.CARD,
            highlightbackground=self.BORDER,
            highlightthickness=1,
            padx=14,
            pady=10,
        )
        self.card_up_click.pack(fill="x", pady=(0, 8))

        left_c = tk.Frame(self.card_up_click, bg=self.CARD)
        left_c.pack(side="left", fill="both", expand=True)

        self.lbl_up_click_title = tk.Label(
            left_c,
            text="Nâng cấp Nút Click (Cấp 0)",
            font=("Segoe UI", 10, "bold"),
            fg=self.TEXT,
            bg=self.CARD,
            anchor="w",
        )
        self.lbl_up_click_title.pack(anchor="w")

        self.lbl_up_click_desc = tk.Label(
            left_c,
            text="Tăng +1 tiền mỗi lần click",
            font=("Segoe UI", 9),
            fg=self.MUTED,
            bg=self.CARD,
            anchor="w",
        )
        self.lbl_up_click_desc.pack(anchor="w", pady=(2, 0))

        self.btn_up_click = tk.Button(
            self.card_up_click,
            text="Giá: 10",
            font=("Segoe UI", 10, "bold"),
            bg=self.SUCCESS,
            fg="#ffffff",
            activebackground="#059669",
            activeforeground="#ffffff",
            relief="flat",
            bd=0,
            cursor="hand2",
            padx=14,
            pady=8,
            command=self._on_upgrade_click,
        )
        self.btn_up_click.pack(side="right", padx=(10, 0))

        # Upgrade 2: Auto income per second
        self.card_up_auto = tk.Frame(
            container,
            bg=self.CARD,
            highlightbackground=self.BORDER,
            highlightthickness=1,
            padx=14,
            pady=10,
        )
        self.card_up_auto.pack(fill="x", pady=(0, 8))

        left_a = tk.Frame(self.card_up_auto, bg=self.CARD)
        left_a.pack(side="left", fill="both", expand=True)

        self.lbl_up_auto_title = tk.Label(
            left_a,
            text="Nâng cấp Tự động / giây (Cấp 0)",
            font=("Segoe UI", 10, "bold"),
            fg=self.TEXT,
            bg=self.CARD,
            anchor="w",
        )
        self.lbl_up_auto_title.pack(anchor="w")

        self.lbl_up_auto_desc = tk.Label(
            left_a,
            text="Tăng thêm +1 / giây (tổng sau nâng: 1 / giây)",
            font=("Segoe UI", 9),
            fg=self.MUTED,
            bg=self.CARD,
            anchor="w",
        )
        self.lbl_up_auto_desc.pack(anchor="w", pady=(2, 0))

        self.btn_up_auto = tk.Button(
            self.card_up_auto,
            text="Giá: 25",
            font=("Segoe UI", 10, "bold"),
            bg=self.WARN,
            fg="#0f172a",
            activebackground="#d97706",
            activeforeground="#0f172a",
            relief="flat",
            bd=0,
            cursor="hand2",
            padx=14,
            pady=8,
            command=self._on_upgrade_auto,
        )
        self.btn_up_auto.pack(side="right", padx=(10, 0))

        # Rebirth card
        self.card_rebirth = tk.Frame(
            container,
            bg=self.CARD,
            highlightbackground="#6b21a8",
            highlightthickness=1,
            padx=14,
            pady=10,
        )
        self.card_rebirth.pack(fill="x", pady=(0, 10))

        left_r = tk.Frame(self.card_rebirth, bg=self.CARD)
        left_r.pack(side="left", fill="both", expand=True)

        self.lbl_rebirth_title = tk.Label(
            left_r,
            text=f"Tái sinh (Mở khóa tại Click Lv.{REBIRTH_UNLOCK_LEVEL})",
            font=("Segoe UI", 10, "bold"),
            fg="#e9d5ff",
            bg=self.CARD,
            anchor="w",
        )
        self.lbl_rebirth_title.pack(anchor="w")

        self.lbl_rebirth_desc = tk.Label(
            left_r,
            text="Mỗi 1 xu tái sinh tăng +x0.1 tiền nhận được",
            font=("Segoe UI", 9),
            fg=self.MUTED,
            bg=self.CARD,
            anchor="w",
        )
        self.lbl_rebirth_desc.pack(anchor="w", pady=(2, 0))

        self.btn_rebirth = tk.Button(
            self.card_rebirth,
            text="Chưa mở khóa",
            font=("Segoe UI", 10, "bold"),
            bg="#334155",
            fg="#94a3b8",
            activebackground=self.REBIRTH_ACTIVE,
            activeforeground="#ffffff",
            relief="flat",
            bd=0,
            cursor="hand2",
            padx=14,
            pady=8,
            command=self._on_rebirth,
        )
        self.btn_rebirth.pack(side="right", padx=(10, 0))

        # Footer: total stats + save / reset controls
        footer = tk.Frame(container, bg=self.BG)
        footer.pack(fill="x", side="bottom", pady=(4, 0))

        self.lbl_status = tk.Label(
            footer,
            text="Sẵn sàng",
            font=("Segoe UI", 8),
            fg=self.MUTED,
            bg=self.BG,
            anchor="w",
        )
        self.lbl_status.pack(fill="x", pady=(0, 6))

        btn_row = tk.Frame(footer, bg=self.BG)
        btn_row.pack(fill="x")

        tk.Button(
            btn_row,
            text="Lưu game",
            font=("Segoe UI", 9, "bold"),
            bg=self.CARD,
            fg=self.TEXT,
            activebackground=self.BORDER,
            activeforeground=self.TEXT,
            relief="flat",
            padx=12,
            pady=7,
            cursor="hand2",
            command=self._on_manual_save,
        ).pack(side="left", padx=(0, 8))

        tk.Button(
            btn_row,
            text="Chơi lại (Reset)",
            font=("Segoe UI", 9, "bold"),
            bg=self.DANGER,
            fg="#ffffff",
            activebackground="#dc2626",
            activeforeground="#ffffff",
            relief="flat",
            padx=12,
            pady=7,
            cursor="hand2",
            command=self._on_reset,
        ).pack(side="left")

        self.lbl_totals = tk.Label(
            btn_row,
            text="Clicks: 0 | Tổng kiếm: 0",
            font=("Segoe UI", 9),
            fg=self.MUTED,
            bg=self.BG,
        )
        self.lbl_totals.pack(side="right")

    def _refresh_ui(self) -> None:
        s = self.state
        self.lbl_money.config(text=format_num(s.money))
        self.lbl_click_power.config(
            text=f"+{format_num(s.effective_click_gain)} / click (gốc {s.click_power:,})"
        )
        self.lbl_auto_income.config(
            text=f"+{format_num(s.effective_auto_gain)} / giây (gốc {s.auto_per_sec:,})"
        )
        self.lbl_tokens.config(text=f"Xu tái sinh: {s.rebirth_tokens:,} ({s.rebirth_count} lần)")
        self.lbl_multi.config(text=f"Hệ số: x{s.multiplier:.1f}")
        self.btn_click.config(text=f"CLICK (+{format_num(s.effective_click_gain)})")

        self.lbl_up_click_title.config(text=f"Nâng cấp Nút Click (Cấp {s.click_level})")
        self.lbl_up_click_desc.config(
            text=f"Tăng +{s.next_click_bonus:,} gốc/click (sau nâng gốc: {s.click_power + s.next_click_bonus:,})"
        )
        self.btn_up_click.config(text=f"Giá: {s.click_upgrade_cost:,}")
        if s.can_upgrade_click():
            self.btn_up_click.config(state="normal", bg=self.SUCCESS, fg="#ffffff")
        else:
            self.btn_up_click.config(state="disabled", bg="#334155", fg="#94a3b8")

        self.lbl_up_auto_title.config(text=f"Nâng cấp Tự động / giây (Cấp {s.auto_level})")
        self.lbl_up_auto_desc.config(
            text=f"Tăng +{s.next_auto_bonus:,} gốc/giây (sau nâng gốc: {s.auto_per_sec + s.next_auto_bonus:,})"
        )
        self.btn_up_auto.config(text=f"Giá: {s.auto_upgrade_cost:,}")
        if s.can_upgrade_auto():
            self.btn_up_auto.config(state="normal", bg=self.WARN, fg="#0f172a")
        else:
            self.btn_up_auto.config(state="disabled", bg="#334155", fg="#94a3b8")

        if s.can_rebirth:
            pending = s.pending_rebirth_tokens
            new_multi = round(1.0 + (s.rebirth_tokens + pending) * REBIRTH_BONUS_PER_TOKEN, 1)
            self.lbl_rebirth_title.config(
                text=f"Tái sinh đã mở khóa! (+{pending} xu tái sinh)"
            )
            self.lbl_rebirth_desc.config(
                text=f"Đặt lại tiền & nâng cấp, hệ số mới sẽ thành x{new_multi:.1f} (+0.1/xu)"
            )
            self.btn_rebirth.config(
                text=f"Tái sinh (+{pending} xu)",
                state="normal",
                bg=self.REBIRTH,
                fg="#ffffff",
            )
        else:
            self.lbl_rebirth_title.config(
                text=f"Tái sinh (Click Lv.{s.click_level}/{REBIRTH_UNLOCK_LEVEL})"
            )
            self.lbl_rebirth_desc.config(
                text="Đạt Lv.100 để mở khóa; mỗi cấp thêm +1 xu (1 xu = +x0.1 tiền)"
            )
            self.btn_rebirth.config(
                text=f"Lv.{s.click_level}/{REBIRTH_UNLOCK_LEVEL}",
                state="disabled",
                bg="#334155",
                fg="#94a3b8",
            )

        self.lbl_totals.config(
            text=f"Clicks: {s.total_clicks:,} | Tổng kiếm: {format_num(s.total_earned)}"
        )
        if s.saved_at:
            self.lbl_status.config(text=f"Đã lưu lần cuối: {s.saved_at} ({self.save_path.name})")
        else:
            self.lbl_status.config(text=f"Chưa có bản lưu ({self.save_path.name})")

    def _on_click(self) -> None:
        gained = self.state.click()
        self.lbl_feedback.config(text=f"+{format_num(gained)} đơn vị tiền tệ!", fg="#fde047")
        self._refresh_ui()

    def _on_upgrade_click(self) -> None:
        if self.state.upgrade_click():
            self.state.save(self.save_path)
            self.lbl_feedback.config(
                text=f"Đã nâng Click lên cấp {self.state.click_level} (+{format_num(self.state.effective_click_gain)} / click)!",
                fg="#93c5fd",
            )
            self._refresh_ui()

    def _on_upgrade_auto(self) -> None:
        if self.state.upgrade_auto():
            self.state.save(self.save_path)
            self.lbl_feedback.config(
                text=f"Đã nâng Tự động lên cấp {self.state.auto_level} (+{format_num(self.state.effective_auto_gain)} / giây)!",
                fg="#6ee7b7",
            )
            self._refresh_ui()

    def _on_rebirth(self) -> None:
        if not self.state.can_rebirth:
            return
        pending = self.state.pending_rebirth_tokens
        new_tokens = self.state.rebirth_tokens + pending
        new_multi = round(1.0 + new_tokens * REBIRTH_BONUS_PER_TOKEN, 1)
        if not messagebox.askyesno(
            "Xác nhận Tái sinh",
            (
                f"Bạn sẽ nhận được +{pending} xu tái sinh (tổng: {new_tokens} xu).\n"
                f"Hệ số tiền sẽ tăng từ x{self.state.multiplier:.1f} lên x{new_multi:.1f}.\n\n"
                "Toàn bộ tiền và cấp nâng cấp sẽ đặt lại về ban đầu (chỉ giữ lại xu tái sinh). Tiếp tục?"
            ),
        ):
            return

        gained_tokens = self.state.rebirth()
        self.state.save(self.save_path)
        self.lbl_feedback.config(
            text=f"Tái sinh thành công! +{gained_tokens} xu tái sinh (Hệ số: x{self.state.multiplier:.1f})",
            fg="#e9d5ff",
        )
        self._refresh_ui()

    def _on_second_tick(self) -> None:
        gained = self.state.tick_second()
        self._ticks_since_save += 1
        if gained > 0 or self._ticks_since_save >= 5:
            if self._ticks_since_save >= 5:
                self.state.save(self.save_path)
                self._ticks_since_save = 0
            self._refresh_ui()
        self.root.after(1000, self._on_second_tick)

    def _on_manual_save(self) -> None:
        self.state.save(self.save_path)
        self.lbl_feedback.config(text="Đã lưu tiến trình trò chơi!", fg="#6ee7b7")
        self._refresh_ui()

    def _on_reset(self) -> None:
        if not messagebox.askyesno(
            "Xác nhận chơi lại",
            "Bạn có chắc muốn đặt lại TOÀN BỘ tiền, nâng cấp và xu tái sinh về 0?",
        ):
            return
        self.state.reset()
        self.state.save(self.save_path)
        self.lbl_feedback.config(text="Đã đặt lại trò chơi mới hoàn toàn.", fg=self.MUTED)
        self._refresh_ui()

    def _on_close(self) -> None:
        self.state.save(self.save_path)
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    ClickerGameApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
