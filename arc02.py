import random
import re
import time
import tkinter as tk
from decimal import Decimal
from tkinter.messagebox import askyesno, showerror

import database


EXERCISE = "ARC02"
NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)")


def new_question():
    operation = random.choice(("+", "−", "×", "÷", "decimal"))
    if operation == "+":
        left, right = random.randint(10, 99), random.randint(1, 99)
        return f"{left} + {right}", Decimal(left + right)
    if operation == "−":
        left, right = random.randint(10, 99), random.randint(1, 99)
        return f"{left} − {right}", Decimal(left - right)
    if operation == "×":
        left, right = random.randint(2, 12), random.randint(2, 12)
        return f"{left} × {right}", Decimal(left * right)
    if operation == "÷":
        quotient, divisor = random.randint(2, 12), random.randint(2, 12)
        return f"{quotient * divisor} ÷ {divisor}", Decimal(quotient)

    value = random.randint(1, 250) * random.choice((1, 10, 100))
    factor = random.choice((Decimal("0.1"), Decimal("0.01"), Decimal("0.001")))
    return f"{value} × {str(factor).replace('.', ',')}", value * factor


def parse_answer(text):
    normalized = "".join(text.split()).replace(",", ".").replace("−", "-")
    if not NUMBER.fullmatch(normalized):
        raise ValueError("Saisis un nombre.")
    return Decimal(normalized)


class MentalMath:
    def __init__(self, parent, username):
        self.window = tk.Toplevel(parent)
        self.window.title("Calcul mental")
        self.window.geometry("1100x900")
        self.window.configure(bg="#8bc9c2")
        self.window.grid_columnconfigure((0, 1, 2), minsize=150, weight=1, uniform="columns")

        self.started = time.monotonic()
        self.attempts = 0
        self.correct = 0
        self.solved = False
        self.timer_id = None
        self.statement = tk.StringVar(self.window)
        self.feedback = tk.StringVar(self.window)
        self.score = tk.StringVar(self.window)
        self.clock = tk.StringVar(self.window)
        self.auto_next = tk.BooleanVar(self.window, value=True)

        font = ("Arial", 15)
        tk.Label(self.window, text=EXERCISE, font=font).grid(
            row=0, column=1, ipady=5, padx=20, pady=20)
        tk.Label(self.window, textvariable=self.clock, font=font).grid(
            row=0, column=2, ipady=5, padx=10, pady=10)

        tk.Label(self.window, text="Utilisateur :", font=font).grid(row=1, column=0)
        tk.Label(self.window, text=username, font=font, wraplength=280).grid(row=1, column=1)
        tk.Label(self.window, textvariable=self.score, font=font).grid(
            row=1, column=2, ipady=5, padx=20, pady=20)

        tk.Label(self.window, textvariable=self.statement, font=font).grid(
            row=2, column=0, ipady=5, padx=10, pady=10)
        self.answer = tk.Entry(self.window, font=font, justify="center")
        self.answer.grid(row=2, column=1, ipady=5, padx=10, pady=10)
        self.answer.bind("<Return>", self.submit)
        self.feedback_label = tk.Label(self.window, textvariable=self.feedback,
                                       font=font, wraplength=260)
        self.feedback_label.grid(row=2, column=2, ipady=5, padx=10, pady=10)
        self.feedback_label.grid_remove()

        actions = (
            ("Suivant", self.advance),
            ("Valider", self.submit),
            ("Terminer et enregistrer", self.finish),
            ("Recommencer", self.restart),
        )
        for row, (label, command) in enumerate(actions, start=3):
            tk.Button(self.window, text=label, font=font, command=command).grid(
                row=row, column=0, columnspan=3, padx=10, pady=10)

        tk.Checkbutton(self.window, text="Question suivante si la réponse est juste",
                       font=font, variable=self.auto_next).grid(
            row=7, column=0, columnspan=3, pady=10)
        tk.Label(self.window, text="Entrée pour valider. La virgule et le point sont acceptés.",
                 font=font).grid(row=8, column=0, columnspan=3, pady=10)

        self.window.bind("<Destroy>", self.cancel_timer)
        self.update_score()
        self.advance()
        self.update_clock()

    def show_feedback(self, message, success=False):
        self.feedback.set(message)
        if message:
            self.feedback_label.configure(bg="green" if success else "red", fg="white")
            self.feedback_label.grid()
        else:
            self.feedback_label.grid_remove()

    def advance(self, feedback=""):
        statement, self.solution = new_question()
        self.statement.set(f"{statement} =")
        self.solved = False
        self.show_feedback(feedback, success=True)
        self.answer.delete(0, tk.END)
        self.answer.focus_set()

    def submit(self, event=None):
        if self.solved:
            return
        try:
            answer = parse_answer(self.answer.get())
        except ValueError as exc:
            self.show_feedback(str(exc))
            return
        self.attempts += 1
        if answer == self.solution:
            self.correct += 1
            self.solved = True
            if self.auto_next.get():
                self.advance("Correct !")
            else:
                self.show_feedback("Correct ! Clique sur Suivant.", success=True)
        else:
            self.show_feedback("Essaie encore.")
            self.answer.selection_range(0, tk.END)
            self.answer.focus_set()
        self.update_score()

    def restart(self):
        if self.attempts and not askyesno(
            "Recommencer", "Remettre le score et le chronomètre à zéro ?", parent=self.window
        ):
            return
        self.started = time.monotonic()
        self.attempts = self.correct = 0
        self.update_score()
        self.clock.set("00:00")
        self.advance()

    def update_score(self):
        self.score.set(f"Réussites : {self.correct} / {self.attempts}")

    def elapsed(self):
        return int(time.monotonic() - self.started)

    def update_clock(self):
        minutes, seconds = divmod(self.elapsed(), 60)
        self.clock.set(f"{minutes:02d}:{seconds:02d}")
        self.timer_id = self.window.after(1000, self.update_clock)

    def cancel_timer(self, event):
        if event.widget is self.window and self.timer_id is not None:
            self.window.after_cancel(self.timer_id)

    def finish(self):
        try:
            database.save_result(EXERCISE, self.attempts, self.correct, self.elapsed())
        except Exception as exc:
            showerror("Enregistrement impossible", str(exc), parent=self.window)
            return
        self.window.destroy()


def open_window_arc_02(window, username):
    return MentalMath(window, username).window
