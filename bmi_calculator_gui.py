import sqlite3
import tkinter as tk
from datetime import datetime
from tkinter import ttk, messagebox

import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

DB_PATH = "bmi_records.db"

CATEGORIES = (
    (18.5, "Underweight", "#1e88e5"),   # blue
    (25.0, "Normal", "#43a047"),        # green
    (30.0, "Overweight", "#fb8c00"),    # orange
    (float("inf"), "Obese", "#e53935"), # red
)

class BMIDatabase:
    """Thin wrapper around the SQLite records table with error handling."""

    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        self._init_db()

    def _connect(self):
        return sqlite3.connect(self.db_path)

    def _init_db(self):
        try:
            with self._connect() as conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS bmi_records (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_name TEXT NOT NULL,
                        weight_kg REAL NOT NULL,
                        height_m REAL NOT NULL,
                        bmi REAL NOT NULL,
                        category TEXT NOT NULL,
                        recorded_at TEXT NOT NULL
                    )
                    """
                )
        except sqlite3.Error as e:
            raise RuntimeError(f"Failed to initialize database: {e}")

    def add_record(self, user_name: str, weight_kg: float, height_m: float,
                    bmi: float, category: str) -> None:
        try:
            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO bmi_records (user_name, weight_kg, height_m, bmi, category, recorded_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (user_name, weight_kg, height_m, bmi, category,
                     datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
                )
        except sqlite3.Error as e:
            raise RuntimeError(f"Failed to save record: {e}")

    def get_user_history(self, user_name: str):
        try:
            with self._connect() as conn:
                cursor = conn.execute(
                    """
                    SELECT bmi, recorded_at FROM bmi_records
                    WHERE user_name = ?
                    ORDER BY recorded_at ASC
                    """,
                    (user_name,),
                )
                return cursor.fetchall()
        except sqlite3.Error as e:
            raise RuntimeError(f"Failed to read history: {e}")

    def get_known_users(self):
        try:
            with self._connect() as conn:
                cursor = conn.execute("SELECT DISTINCT user_name FROM bmi_records ORDER BY user_name")
                return [row[0] for row in cursor.fetchall()]
        except sqlite3.Error as e:
            raise RuntimeError(f"Failed to read user list: {e}")

def calculate_bmi(weight_kg: float, height_m: float) -> float:
    return weight_kg / (height_m ** 2)


def classify_bmi(bmi: float):
    """Returns (category_name, colour_hex)."""
    for threshold, category, color in CATEGORIES:
        if bmi < threshold:
            return category, color
    return "Obese", CATEGORIES[-1][2]

class BMIApp:
    def __init__(self, root):
        self.root = root
        self.root.title("BMI Calculator — Advanced")
        self.root.resizable(False, False)

        try:
            self.db = BMIDatabase()
        except RuntimeError as e:
            messagebox.showerror("Database Error", str(e))
            self.db = None

        self._build_widgets()
        self._refresh_user_list()

    def _build_widgets(self):
        pad = {"padx": 10, "pady": 6}
        main = ttk.Frame(self.root, padding=15)
        main.grid(row=0, column=0, sticky="nsew")

        user_frame = ttk.LabelFrame(main, text="User")
        user_frame.grid(row=0, column=0, columnspan=2, sticky="ew", **pad)

        ttk.Label(user_frame, text="Name:").grid(row=0, column=0, padx=8, pady=8, sticky="e")
        self.user_var = tk.StringVar()
        self.user_combo = ttk.Combobox(user_frame, textvariable=self.user_var, width=22)
        self.user_combo.grid(row=0, column=1, padx=8, pady=8)

        input_frame = ttk.LabelFrame(main, text="Measurements")
        input_frame.grid(row=1, column=0, columnspan=2, sticky="ew", **pad)

        ttk.Label(input_frame, text="Weight (kg):").grid(row=0, column=0, padx=8, pady=8, sticky="e")
        self.weight_var = tk.StringVar()
        ttk.Entry(input_frame, textvariable=self.weight_var, width=15).grid(row=0, column=1, padx=8, pady=8)

        ttk.Label(input_frame, text="Height (m):").grid(row=1, column=0, padx=8, pady=8, sticky="e")
        self.height_var = tk.StringVar()
        ttk.Entry(input_frame, textvariable=self.height_var, width=15).grid(row=1, column=1, padx=8, pady=8)

        btn_frame = ttk.Frame(main)
        btn_frame.grid(row=2, column=0, columnspan=2, sticky="ew", **pad)

        ttk.Button(btn_frame, text="Calculate", command=self.calculate).grid(row=0, column=0, padx=5)
        ttk.Button(btn_frame, text="View Trend", command=self.view_trend).grid(row=0, column=1, padx=5)

        result_frame = ttk.LabelFrame(main, text="Result")
        result_frame.grid(row=3, column=0, columnspan=2, sticky="ew", **pad)

        self.result_label = tk.Label(
            result_frame, text="Enter your details and press Calculate",
            font=("Segoe UI", 12, "bold"), fg="#333333", wraplength=280, justify="center",
        )
        self.result_label.grid(row=0, column=0, padx=10, pady=12)

    def _refresh_user_list(self):
        if not self.db:
            return
        try:
            users = self.db.get_known_users()
            self.user_combo["values"] = users
        except RuntimeError as e:
            messagebox.showerror("Database Error", str(e))

    def _validate_inputs(self):
        """Returns (weight, height) as floats, or None (with a dialog shown) if invalid."""
        name = self.user_var.get().strip()
        if not name:
            messagebox.showerror("Missing name", "Please enter a user name.")
            return None

        try:
            weight = float(self.weight_var.get().strip())
        except ValueError:
            messagebox.showerror("Invalid weight", "Weight must be a number (e.g. 70.5).")
            return None

        try:
            height = float(self.height_var.get().strip())
        except ValueError:
            messagebox.showerror("Invalid height", "Height must be a number (e.g. 1.75).")
            return None

        if weight <= 0:
            messagebox.showerror("Invalid weight", "Weight must be greater than zero.")
            return None
        if height <= 0:
            messagebox.showerror("Invalid height", "Height must be greater than zero.")
            return None

        return name, weight, height

    def calculate(self):
        validated = self._validate_inputs()
        if validated is None:
            return
        name, weight, height = validated

        bmi = calculate_bmi(weight, height)
        category, color = classify_bmi(bmi)

        self.result_label.config(
            text=f"{name}'s BMI: {bmi:.2f}\nCategory: {category}",
            fg=color,
        )

        if self.db:
            try:
                self.db.add_record(name, weight, height, bmi, category)
                self._refresh_user_list()
            except RuntimeError as e:
                messagebox.showerror("Database Error", f"Could not save record:\n{e}")

    def view_trend(self):
        name = self.user_var.get().strip()
        if not name:
            messagebox.showerror("Missing name", "Please enter a user name first.")
            return
        if not self.db:
            messagebox.showerror("Database Error", "Database is unavailable.")
            return

        try:
            history = self.db.get_user_history(name)
        except RuntimeError as e:
            messagebox.showerror("Database Error", str(e))
            return

        if not history:
            messagebox.showinfo("No data", f"No BMI records found for '{name}' yet.")
            return

        bmis = [row[0] for row in history]
        dates = [row[1] for row in history]

        chart_window = tk.Toplevel(self.root)
        chart_window.title(f"{name}'s BMI Trend")

        fig, ax = plt.subplots(figsize=(6, 4))
        ax.plot(range(len(bmis)), bmis, marker="o", color="#1e88e5")
        ax.set_title(f"BMI Trend for {name}")
        ax.set_xlabel("Record #")
        ax.set_ylabel("BMI")
        ax.set_xticks(range(len(dates)))
        ax.set_xticklabels([d.split(" ")[0] for d in dates], rotation=45, ha="right")
        ax.axhspan(18.5, 25.0, color="#43a047", alpha=0.1)  # normal range shading
        fig.tight_layout()

        canvas = FigureCanvasTkAgg(fig, master=chart_window)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)


def main():
    root = tk.Tk()
    app = BMIApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
