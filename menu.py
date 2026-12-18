import tkinter as tk
from pathlib import Path
from tkinter import ttk
from tkinter.messagebox import showerror

import accounts
import arc02
import database
import geo01
import info02
import info05
import results


GAMES = {
    "geo01": geo01.open_window_geo_01,
    "info02": info02.open_window_info_02,
    "info05": info05.open_window_info_05,
    "arc02": arc02.open_window_arc_02,
}


def main():
    window = tk.Tk()
    window.title("Training, brain training")
    window.geometry("1100x900")
    background = "#8bc9c2"
    window.configure(bg=background)
    window.grid_columnconfigure((0, 1, 2), minsize=280, weight=1)
    game_windows = {}
    management_window = None

    def active_account():
        try:
            account = database.current_account()
        except Exception as exc:
            showerror("Braintraining", str(exc), parent=window)
            return None
        if account is None:
            logout()
        return account

    def play(name):
        account = active_account()
        if account is None:
            return
        game = game_windows.get(name)
        if game is not None and game.winfo_exists():
            game.lift()
            return
        game_windows[name] = GAMES[name](window, account.username)

    def display_results():
        account = active_account()
        if account is not None:
            results.open_window_results(window, account)

    def manage_users():
        nonlocal management_window
        account = active_account()
        if account is None or not account.is_teacher:
            return
        if management_window is not None and management_window.winfo_exists():
            management_window.lift()
            return
        management_window = accounts.open_management(window)

    def update_menu(account):
        if account is None:
            status.set("Sign in to play or view your results.")
        else:
            role = "Teacher" if account.is_teacher else "Student"
            status.set(f"{account.username} ({role})")
        guest_state = "normal" if account is None else "disabled"
        member_state = "normal" if account else "disabled"
        for button in (sign_in, register):
            button.configure(state=guest_state)
        for button in (*game_buttons, display, sign_out):
            button.configure(state=member_state)
        manage.configure(state="normal" if account and account.is_teacher else "disabled")

    def login():
        def submit(username, password):
            update_menu(database.login(username, password))

        accounts.credentials_form(window, "Sign in", submit)

    def logout():
        database.logout()
        for child in window.winfo_children():
            if isinstance(child, tk.Toplevel):
                child.destroy()
        game_windows.clear()
        update_menu(None)

    tk.Label(window, text="TRAINING MENU", font=("Arial", 15)).grid(
        row=0, column=1, padx=40, pady=(35, 20)
    )
    status = tk.StringVar(window)
    tk.Label(window, textvariable=status, bg=background).grid(row=1, column=0, columnspan=3)

    session = ttk.Frame(window, padding=6)
    session.grid(row=2, column=0, columnspan=3, pady=(4, 24))
    sign_in = ttk.Button(session, text="Sign in", command=login)
    register = ttk.Button(session, text="Register", command=lambda: accounts.open_registration(window))
    sign_out = ttk.Button(session, text="Sign out", command=logout)
    for button in (sign_in, register, sign_out):
        button.pack(side="left", padx=5)

    images = []
    game_buttons = []
    for column, name in enumerate(name for name in GAMES if name != "arc02"):
        image = tk.PhotoImage(file=Path(__file__).with_name("img") / f"{name}.gif")
        images.append(image)
        button = ttk.Button(window, text=name.upper(), image=image, compound="top",
                            command=lambda game=name: play(game))
        button.grid(row=3, column=column, padx=15, pady=10)
        game_buttons.append(button)

    mental_math = ttk.Button(window, text="Calcul mental", command=lambda: play("arc02"))
    mental_math.grid(row=4, column=0, columnspan=3, ipadx=24, ipady=8, pady=10)
    game_buttons.append(mental_math)

    actions = ttk.Frame(window, padding=6)
    actions.grid(row=5, column=0, columnspan=3, pady=20)
    display = ttk.Button(actions, text="Display results", command=display_results)
    manage = ttk.Button(actions, text="Manage users", command=manage_users)
    quit_button = ttk.Button(actions, text="Quit", command=window.destroy)
    for button in (display, manage, quit_button):
        button.pack(side="left", padx=6)

    update_menu(None)
    window.mainloop()


if __name__ == "__main__":
    main()

