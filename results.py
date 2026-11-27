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
from tkinter.messagebox import showerror

import database

LINES_PER_PAGE = 20     # nombre de lignes affichées par page
BAR_WIDTH = 150         # largeur max de la barre « % réussi » (en pixels)
BAR_HEIGHT = 14
DATE_FORMATS = ("%d.%m.%Y", "%d/%m/%Y", "%Y-%m-%d")   # formats acceptés

COLUMNS = ["Élève", "Date heure", "Temps", "Exercice", "nb OK", "nb Total", "% réussi"]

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
    for i, (pseudo, date_time, duration, exercise, nb_tries, nb_win) in enumerate(
            rows[start:start + LINES_PER_PAGE], start=1):
        date_text = date_time.strftime("%d.%m.%Y %H:%M:%S") if hasattr(date_time, "strftime") else str(date_time)
        values = [pseudo, date_text, format_seconds(duration_to_seconds(duration)),
                  exercise, nb_win, nb_tries]
        for col, value in enumerate(values):
            table_widgets.append(make_label(frame_table, value, i, col))
        bar = make_bar(frame_table, percent(nb_win, nb_tries))
        bar.grid(row=i, column=6, padx=8, pady=2)
        table_widgets.append(bar)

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


def load_results(event=None):
    """Lit les filtres, interroge la base et affiche la première page."""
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
    page = 0
    refresh()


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
