#############################
# Training (RESULTS)
# Écran d'affichage des résultats
# PRO DB PY
#############################
#
# Fonctionnalités :
#  - filtre par élève (pseudo) et par exercice
#  - BONUS 1 : filtre par date de début / date de fin
#  - BONUS 2 : résumé des lignes (partie « Total »)
#  - BONUS 3 : pagination (20 lignes par page)

import datetime
import tkinter as tk
from tkinter import ttk
from tkinter.messagebox import showerror, askyesno

import database

LINES_PER_PAGE = 20     # nombre de lignes affichées par page
BAR_WIDTH = 150         # largeur max de la barre « % réussi » (en pixels)
BAR_HEIGHT = 14
DATE_FORMATS = ("%d.%m.%Y", "%d/%m/%Y", "%Y-%m-%d")   # formats acceptés

COLUMNS = ["Élève", "Date heure", "Temps", "Exercice", "nb OK", "nb Total", "% réussi", "Actions"]

# données courantes (toutes les lignes correspondant aux filtres) et page affichée
rows = []
page = 0

# widgets (créés dans open_window_results)
window_results = None
hex_color = '#%02x%02x%02x' % (139, 201, 194)
cbo_pseudo = cbo_exercice = entry_date_start = entry_date_end = None
frame_table = frame_total = None
lbl_page = btn_prev = btn_next = None
table_widgets = []      # widgets des lignes de données (pour les effacer au rafraîchissement)
total_widgets = []


# ---------------------------------------------------------------- utilitaires
def parse_date(text, label):
    """'' -> None ; sinon datetime.date. Lève ValueError si le format est faux."""
    text = text.strip()
    if not text:
        return None
    for fmt in DATE_FORMATS:
        try:
            return datetime.datetime.strptime(text, fmt).date()
        except ValueError:
            pass
    raise ValueError(f"{label} invalide : « {text} ».\nFormat attendu : JJ.MM.AAAA (ex : 24.10.2023)")


def duration_to_seconds(text):
    """'MM:SS' (format enregistré en base) -> secondes."""
    try:
        minutes, seconds = str(text).split(":")
        return int(minutes) * 60 + int(seconds)
    except ValueError:
        return 0


def parse_time(text):
    """Texte saisi 'MM:SS' ou 'H:MM:SS' -> secondes. Lève ValueError si le format est faux."""
    parts = text.strip().split(":")
    if len(parts) not in (2, 3) or not all(p.strip().isdigit() for p in parts):
        raise ValueError("Temps invalide. Format attendu : MM:SS (ex : 01:14)")
    numbers = [int(p) for p in parts]
    if len(numbers) == 2:
        numbers.insert(0, 0)
    hours, minutes, seconds = numbers
    if minutes > 59 or seconds > 59:
        raise ValueError("Temps invalide : minutes et secondes doivent être entre 0 et 59.")
    return hours * 3600 + minutes * 60 + seconds


def parse_counts(text_ok, text_total):
    """Vérifie nb OK / nb Total. Renvoie (nb_ok, nb_total) ou lève ValueError."""
    if not text_ok.strip().isdigit() or not text_total.strip().isdigit():
        raise ValueError("Le nombre d'essais réussis et le nombre total doivent être des entiers positifs.")
    nb_ok, nb_total = int(text_ok), int(text_total)
    if nb_ok > nb_total:
        raise ValueError("Le nombre d'essais réussis ne peut pas dépasser le nombre total.")
    return nb_ok, nb_total


def format_seconds(total):
    """secondes -> 'h:mm:ss' (ex : 0:01:14)."""
    hours, rest = divmod(int(total), 3600)
    minutes, seconds = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{seconds:02d}"


def percent(nb_ok, nb_total):
    return 100 * nb_ok / nb_total if nb_total > 0 else 0


def bar_color(pct):
    if pct >= 70:
        return "green"
    if pct >= 40:
        return "orange"
    return "red"


def make_bar(parent, pct):
    """Petit canvas contenant une barre colorée proportionnelle au pourcentage."""
    bar = tk.Canvas(parent, width=BAR_WIDTH, height=BAR_HEIGHT, bg=hex_color, highlightthickness=0)
    width = max(3, int(BAR_WIDTH * pct / 100))   # 3 px minimum pour voir les 0 %
    bar.create_rectangle(0, 0, width, BAR_HEIGHT, fill=bar_color(pct), width=0)
    return bar


def make_label(parent, text, row, column, bold=False):
    font = ("Arial", 11, "bold") if bold else ("Arial", 11)
    lbl = tk.Label(parent, text=text, font=font, bg=hex_color)
    lbl.grid(row=row, column=column, padx=8, pady=2)
    return lbl


# ---------------------------------------------------------------- affichage
def refresh():
    """Redessine le tableau (page courante) et la zone « Total »."""
    global table_widgets, total_widgets

    for widget in table_widgets + total_widgets:
        widget.destroy()
    table_widgets, total_widgets = [], []

    # --- lignes de la page courante
    start = page * LINES_PER_PAGE
    for i, row in enumerate(rows[start:start + LINES_PER_PAGE], start=1):
        pseudo, date_time, duration, exercise, nb_tries, nb_win, result_id = row
        date_text = date_time.strftime("%d.%m.%Y %H:%M:%S") if hasattr(date_time, "strftime") else str(date_time)
        values = [pseudo, date_text, format_seconds(duration_to_seconds(duration)),
                  exercise, nb_win, nb_tries]
        for col, value in enumerate(values):
            table_widgets.append(make_label(frame_table, value, i, col))
        bar = make_bar(frame_table, percent(nb_win, nb_tries))
        bar.grid(row=i, column=6, padx=8, pady=2)
        table_widgets.append(bar)

        # boutons d'action de la ligne (Update / Delete)
        frame_actions = tk.Frame(frame_table, bg=hex_color)
        frame_actions.grid(row=i, column=7, padx=4, pady=1)
        tk.Button(frame_actions, text="Modifier", font=("Arial", 9),
                  command=lambda r=row: open_form(r)).grid(row=0, column=0, padx=2)
        tk.Button(frame_actions, text="Supprimer", font=("Arial", 9),
                  command=lambda r=row: delete_row(r)).grid(row=0, column=1, padx=2)
        table_widgets.append(frame_actions)

    # --- zone Total (sur toutes les lignes filtrées, pas seulement la page)
    total_secs = sum(duration_to_seconds(r[2]) for r in rows)
    total_tries = sum(r[4] for r in rows)
    total_win = sum(r[5] for r in rows)
    headers = ["NbLignes", "Temps total", "Nb OK", "Nb Total", "% Total"]
    values = [len(rows), format_seconds(total_secs), total_win, total_tries]
    for col, text in enumerate(headers):
        total_widgets.append(make_label(frame_total, text, 0, col, bold=True))
    for col, value in enumerate(values):
        total_widgets.append(make_label(frame_total, value, 1, col))
    bar = make_bar(frame_total, percent(total_win, total_tries))
    bar.grid(row=1, column=4, padx=8, pady=2)
    total_widgets.append(bar)

    # --- pagination
    nb_pages = max(1, -(-len(rows) // LINES_PER_PAGE))   # division arrondie au-dessus
    lbl_page.configure(text=f"Page {page + 1} / {nb_pages}")
    btn_prev.configure(state="normal" if page > 0 else "disabled")
    btn_next.configure(state="normal" if page < nb_pages - 1 else "disabled")


def load_results(event=None, keep_page=False):
    """Lit les filtres, interroge la base et affiche la première page (ou la page courante si keep_page)."""
    global rows, page
    try:
        date_start = parse_date(entry_date_start.get(), "Date de début")
        date_end = parse_date(entry_date_end.get(), "Date de fin")
    except ValueError as exc:
        showerror("Filtre invalide", str(exc), parent=window_results)
        return
    if date_start and date_end and date_start > date_end:
        showerror("Filtre invalide", "La date de début est après la date de fin.", parent=window_results)
        return

    try:
        rows = database.get_results(
            pseudo=cbo_pseudo.get().strip() or None,
            exercice=cbo_exercice.get().strip() or None,
            date_debut=date_start,
            date_fin=date_end,
        )
    except Exception as exc:
        showerror("Erreur", f"Impossible de lire les résultats : {exc}", parent=window_results)
        rows = []
    if keep_page:
        page = min(page, max(0, (len(rows) - 1) // LINES_PER_PAGE))   # la page peut avoir disparu
    else:
        page = 0
    refresh()


# ---------------------------------------------------------------- CRUD
def delete_row(row):
    """DELETE : demande confirmation puis supprime le résultat."""
    pseudo, date_time, duration, exercise, nb_tries, nb_win, result_id = row
    if not askyesno("Supprimer", f"Supprimer le résultat de {pseudo} ({exercise}) ?", parent=window_results):
        return
    try:
        database.delete_result(result_id)
    except Exception as exc:
        showerror("Erreur", f"Impossible de supprimer : {exc}", parent=window_results)
        return
    load_results(keep_page=True)


def open_form(row=None):
    """Écran de modification (row = ligne existante) ou de création (row = None)."""
    editing = row is not None
    try:
        known_users, known_exercises = database.get_users(), database.get_exercises()
    except Exception:
        known_users, known_exercises = [], []
    form = tk.Toplevel(window_results)
    form.title("Modifier un résultat" if editing else "Nouveau résultat")
    form.configure(bg=hex_color)
    form.transient(window_results)
    form.grab_set()                       # fenêtre modale

    tk.Label(form, text="Modifier un résultat" if editing else "Créer un résultat",
             font=("Arial", 15), bg="white").grid(row=0, column=0, columnspan=2, padx=20, pady=15)

    def add_label(text, r):
        tk.Label(form, text=text, font=("Arial", 11), bg=hex_color).grid(row=r, column=0, padx=10, pady=5, sticky="E")

    # élève et exercice : fixes en modification, saisis en création
    add_label("Pseudo :", 1)
    add_label("Exercice :", 2)
    if editing:
        tk.Label(form, text=row[0], font=("Arial", 11, "bold"), bg=hex_color).grid(row=1, column=1, padx=10, sticky="W")
        tk.Label(form, text=row[3], font=("Arial", 11, "bold"), bg=hex_color).grid(row=2, column=1, padx=10, sticky="W")
    else:
        cbo_form_pseudo = ttk.Combobox(form, font=("Arial", 11), width=18, values=known_users)
        cbo_form_pseudo.grid(row=1, column=1, padx=10, pady=5)
        cbo_form_exercice = ttk.Combobox(form, font=("Arial", 11), width=18, values=known_exercises)
        cbo_form_exercice.grid(row=2, column=1, padx=10, pady=5)

    add_label("Temps (MM:SS) :", 3)
    entry_time = tk.Entry(form, font=("Arial", 11), width=20)
    entry_time.grid(row=3, column=1, padx=10, pady=5)
    add_label("Nb essais réussis :", 4)
    entry_ok = tk.Entry(form, font=("Arial", 11), width=20)
    entry_ok.grid(row=4, column=1, padx=10, pady=5)
    add_label("Nb essais total :", 5)
    entry_total = tk.Entry(form, font=("Arial", 11), width=20)
    entry_total.grid(row=5, column=1, padx=10, pady=5)

    if editing:
        secs = duration_to_seconds(row[2])
        entry_time.insert(0, f"{secs // 60:02d}:{secs % 60:02d}")
        entry_ok.insert(0, str(row[5]))
        entry_total.insert(0, str(row[4]))

    def save(event=None):
        try:
            seconds = parse_time(entry_time.get())
            nb_ok, nb_total = parse_counts(entry_ok.get(), entry_total.get())
            if not editing:
                pseudo = cbo_form_pseudo.get().strip()
                exercice = cbo_form_exercice.get().strip()
                if not pseudo or not exercice:
                    raise ValueError("Le pseudo et l'exercice sont obligatoires.")
        except ValueError as exc:
            showerror("Saisie invalide", str(exc), parent=form)
            return
        try:
            if editing:
                database.update_result(row[6], seconds, nb_total, nb_ok)
            else:
                database.create_result(exercice, pseudo, nb_total, nb_ok, seconds)
        except Exception as exc:
            showerror("Erreur", f"Impossible d'enregistrer : {exc}", parent=form)
            return
        form.destroy()
        if not editing:
            load_filter_lists()           # nouveau pseudo / exercice éventuel
        load_results(keep_page=editing)

    frame_buttons = tk.Frame(form, bg=hex_color)
    frame_buttons.grid(row=6, column=0, columnspan=2, pady=15)
    tk.Button(frame_buttons, text="Enregistrer", font=("Arial", 11), command=save).grid(row=0, column=0, padx=10)
    tk.Button(frame_buttons, text="Annuler", font=("Arial", 11), command=form.destroy).grid(row=0, column=1, padx=10)
    form.bind("<Return>", save)
    form.bind("<Escape>", lambda e: form.destroy())


def previous_page(event=None):
    global page
    if page > 0:
        page -= 1
        refresh()


def next_page(event=None):
    global page
    if (page + 1) * LINES_PER_PAGE < len(rows):
        page += 1
        refresh()


def load_filter_lists():
    """Remplit les listes déroulantes avec les pseudos et exercices connus."""
    try:
        cbo_pseudo.configure(values=[""] + database.get_users())
        cbo_exercice.configure(values=[""] + database.get_exercises())
    except Exception as exc:
        showerror("Erreur", f"Impossible de lire les filtres : {exc}", parent=window_results)


# ---------------------------------------------------------------- fenêtre
def open_window_results(window):
    global window_results, cbo_pseudo, cbo_exercice, entry_date_start, entry_date_end
    global frame_table, frame_total, lbl_page, btn_prev, btn_next, table_widgets, total_widgets

    # une seule fenêtre à la fois : si elle existe déjà, on la ramène devant et on recharge
    if window_results is not None and window_results.winfo_exists():
        window_results.lift()
        load_filter_lists()
        load_results()
        return

    window_results = tk.Toplevel(window)
    window_results.title("Affichage braintraining")
    window_results.geometry("1100x900")
    window_results.configure(bg=hex_color)
    window_results.grid_columnconfigure(0, weight=1)
    table_widgets, total_widgets = [], []

    tk.Label(window_results, text="TRAINING : AFFICHAGE", font=("Arial", 15), bg="white") \
        .grid(row=0, column=0, padx=20, pady=15)

    # --- filtres
    frame_filters = tk.Frame(window_results, bg=hex_color)
    frame_filters.grid(row=1, column=0, padx=20, pady=5)

    tk.Label(frame_filters, text="Pseudo :", font=("Arial", 11), bg=hex_color).grid(row=0, column=0, padx=5, pady=3, sticky="E")
    cbo_pseudo = ttk.Combobox(frame_filters, font=("Arial", 11), width=14)
    cbo_pseudo.grid(row=0, column=1, padx=5)

    tk.Label(frame_filters, text="Exercice :", font=("Arial", 11), bg=hex_color).grid(row=0, column=2, padx=5, sticky="E")
    cbo_exercice = ttk.Combobox(frame_filters, font=("Arial", 11), width=14)
    cbo_exercice.grid(row=0, column=3, padx=5)

    tk.Label(frame_filters, text="Date début (JJ.MM.AAAA) :", font=("Arial", 11), bg=hex_color).grid(row=1, column=0, padx=5, pady=3, sticky="E")
    entry_date_start = tk.Entry(frame_filters, font=("Arial", 11), width=16)
    entry_date_start.grid(row=1, column=1, padx=5)

    tk.Label(frame_filters, text="Date fin (JJ.MM.AAAA) :", font=("Arial", 11), bg=hex_color).grid(row=1, column=2, padx=5, sticky="E")
    entry_date_end = tk.Entry(frame_filters, font=("Arial", 11), width=16)
    entry_date_end.grid(row=1, column=3, padx=5)

    btn_show = tk.Button(frame_filters, text="Voir résultats", font=("Arial", 11), command=load_results)
    btn_show.grid(row=0, column=4, rowspan=2, padx=15)
    btn_new = tk.Button(frame_filters, text="+ Nouveau résultat", font=("Arial", 11), command=open_form)
    btn_new.grid(row=0, column=5, rowspan=2, padx=5)

    for entry in (cbo_pseudo, cbo_exercice, entry_date_start, entry_date_end):
        entry.bind("<Return>", load_results)

    # --- tableau (l'en-tête est fixe, les lignes sont recréées par refresh())
    frame_table = tk.Frame(window_results, bg=hex_color)
    frame_table.grid(row=2, column=0, padx=20, pady=10)
    for col, title in enumerate(COLUMNS):
        make_label(frame_table, title, 0, col, bold=True)

    # --- pagination
    frame_pages = tk.Frame(window_results, bg=hex_color)
    frame_pages.grid(row=3, column=0, pady=5)
    btn_prev = tk.Button(frame_pages, text="◀ Précédent", font=("Arial", 11), command=previous_page)
    btn_prev.grid(row=0, column=0, padx=10)
    lbl_page = tk.Label(frame_pages, text="Page 1 / 1", font=("Arial", 11), bg=hex_color)
    lbl_page.grid(row=0, column=1, padx=10)
    btn_next = tk.Button(frame_pages, text="Suivant ▶", font=("Arial", 11), command=next_page)
    btn_next.grid(row=0, column=2, padx=10)

    # --- total
    tk.Label(window_results, text="Total (toutes les lignes filtrées)", font=("Arial", 11, "bold"),
             bg="white").grid(row=4, column=0, pady=(15, 0))
    frame_total = tk.Frame(window_results, bg=hex_color)
    frame_total.grid(row=5, column=0, padx=20, pady=5)

    # --- premier affichage
    load_filter_lists()
    load_results()