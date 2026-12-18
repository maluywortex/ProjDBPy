import tkinter as tk
from tkinter import ttk
from tkinter.messagebox import askyesno, showerror, showinfo

import database


def credentials_form(parent, title, submit, account=None):
    form = tk.Toplevel(parent)
    form.title(title)
    form.transient(parent)
    form.resizable(False, False)

    frame = ttk.Frame(form, padding=16)
    frame.grid()
    ttk.Label(frame, text="Username").grid(row=0, column=0, sticky="w")
    username = ttk.Entry(frame, width=28)
    username.grid(row=0, column=1, padx=(12, 0), pady=4)
    ttk.Label(frame, text="Password").grid(row=1, column=0, sticky="w")
    password = ttk.Entry(frame, width=28, show="*")
    password.grid(row=1, column=1, padx=(12, 0), pady=4)

    if account is not None:
        username.insert(0, account.username)
        hint = (
            "Set a password to activate this legacy username."
            if account.role == 0 else "Leave the password blank to keep it."
        )
        ttk.Label(frame, text=hint).grid(row=2, column=0, columnspan=2, sticky="w", pady=4)

    def save(event=None):
        try:
            if account is not None and account.role == 0 and not password.get():
                raise ValueError("Set a password to activate this username.")
            submit(username.get(), password.get())
        except Exception as exc:
            showerror(title, str(exc), parent=form)
            return
        form.destroy()

    buttons = ttk.Frame(frame)
    buttons.grid(row=3, column=0, columnspan=2, sticky="e", pady=(12, 0))
    ttk.Button(buttons, text="Cancel", command=form.destroy).pack(side="left", padx=6)
    ttk.Button(buttons, text=title, command=save).pack(side="left")
    form.bind("<Return>", save)
    form.bind("<Escape>", lambda event: form.destroy())
    form.wait_visibility()
    form.grab_set()
    username.focus_set()


def open_registration(parent):
    def register(username, password):
        database.register(username, password)
        showinfo("Register", "Account created. You can now sign in.", parent=parent)

    credentials_form(parent, "Register", register)


def open_management(parent):
    window = tk.Toplevel(parent)
    window.title("Manage users")
    frame = ttk.Frame(window, padding=16)
    frame.pack(fill="both", expand=True)
    frame.columnconfigure(0, weight=1)
    frame.rowconfigure(0, weight=1)

    tree = ttk.Treeview(frame, columns=("username", "role"), show="headings", selectmode="browse")
    tree.heading("username", text="Username")
    tree.heading("role", text="Role")
    tree.grid(row=0, column=0, sticky="nsew")
    scroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    scroll.grid(row=0, column=1, sticky="ns")
    tree.configure(yscrollcommand=scroll.set)

    users = {}
    roles = {0: "Legacy username", database.STUDENT: "Student", database.TEACHER: "Teacher"}

    def reload():
        try:
            accounts = database.list_managed_users()
        except Exception as exc:
            showerror("Manage users", str(exc), parent=window)
            return
        for item in tree.get_children():
            tree.delete(item)
        users.clear()
        for account in accounts:
            key = str(account.id)
            users[key] = account
            tree.insert("", "end", iid=key, values=(account.username, roles.get(account.role, account.role)))
        sync_actions()

    def selected():
        return next((users[item] for item in tree.selection()), None)

    def add_student():
        def add(username, password):
            database.create_student(username, password)
            reload()

        credentials_form(window, "Add student", add)

    def edit_student():
        account = selected()
        if account is None:
            return

        def edit(username, password):
            database.update_student(account.id, username, password)
            reload()

        credentials_form(window, "Save changes", edit, account=account)

    def change_account(promote):
        account = selected()
        if account is None:
            return
        title = "Promote to teacher" if promote else "Delete account"
        question = (
            f"Give {account.username} teacher access?" if promote
            else f"Delete {account.username} and all their results?"
        )
        if not askyesno(title, question, parent=window):
            return
        try:
            action = database.promote_student if promote else database.delete_student
            action(account.id)
        except Exception as exc:
            showerror(title, str(exc), parent=window)
        reload()

    buttons = ttk.Frame(frame)
    buttons.grid(row=1, column=0, pady=(12, 0), sticky="w")
    ttk.Button(buttons, text="Add student", command=add_student).pack(side="left", padx=3)
    edit = ttk.Button(buttons, text="Edit", command=edit_student)
    delete = ttk.Button(buttons, text="Delete", command=lambda: change_account(False))
    promote = ttk.Button(buttons, text="Promote to teacher", command=lambda: change_account(True))
    for button in (edit, delete, promote):
        button.pack(side="left", padx=3)

    def sync_actions(event=None):
        account = selected()
        editable = account is not None and account.role in (0, database.STUDENT)
        edit.configure(state="normal" if editable else "disabled")
        delete.configure(state="normal" if editable else "disabled")
        promote.configure(state="normal" if account and account.role == database.STUDENT else "disabled")

    tree.bind("<<TreeviewSelect>>", sync_actions)
    reload()
    return window

