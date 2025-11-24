import sqlite3

db = sqlite3.connect("sistema.db")
cursor = db.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS anexos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chamado_id INTEGER,
    nome_arquivo TEXT,
    caminho TEXT,
    data_enviado DATE DEFAULT CURRENT_DATE
);
""")

db.commit()
db.close()

print("Tabela 'anexos' criada com sucesso!")
