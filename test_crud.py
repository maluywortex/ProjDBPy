
import database

# ---------------------------------
# 1. CREATE : créer un résultat
# ---------------------------------

print("CREATE")

database.create_result(
    "TEST",
    "EleveTest",
    10,   # Nombre total d'essais
    7,    # Nombre de réussites
    120   # Durée en secondes
)

print("Résultat créé !")


# ---------------------------------
# 2. READ : lire les résultats
# ---------------------------------

print("\nREAD")

results = database.get_results(pseudo="EleveTest")

for result in results:
    print(result)


# Récupérer l'identifiant du résultat
result_id = results[-1][6]


# ---------------------------------
# 3. UPDATE : modifier le résultat
# ---------------------------------

print("\nUPDATE")

database.update_result(
    result_id,
    180,  # Nouvelle durée en secondes
    15,   # Nouveau nombre total d'essais
    12    # Nouveau nombre de réussites
)

print("Résultat modifié !")


# ---------------------------------
# 4. DELETE : supprimer le résultat
# ---------------------------------

print("\nDELETE")

database.delete_result(result_id)

print("Résultat supprimé !")
