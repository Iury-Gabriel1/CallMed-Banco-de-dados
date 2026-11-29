"""Normalização aditiva e idempotente de perfis legados.

Corrige inconsistências históricas em que contas antigas (admin e médico) foram
criadas sem o campo discriminador ``tipoClinica`` que o backend usa para
reconhecer o papel (admin/medico/paciente).

Regras de segurança:
- Apenas ADICIONA ``tipoClinica`` quando o campo está ausente ou vazio.
- Nunca sobrescreve um ``tipoClinica`` já existente nem altera outros campos.
- Nunca apaga documentos.
- Só atua sobre as contas canônicas de demonstração, cujo mapeamento de papel é
  o mesmo definido em ``CallMed-backend/services/demo_accounts.py``.
- É idempotente: executar novamente não produz alterações.

Uso:
    python normalize_legacy_roles.py             # padrão seguro: somente leitura
    python normalize_legacy_roles.py --dry-run   # explicita a simulação
    python normalize_legacy_roles.py --apply     # aplica após autorização
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv(Path(__file__).resolve().parent / ".env")

MONGO_URI = os.getenv("MONGO_URI")
DB_NAME = os.getenv("DB_NAME", "callmed")

# Mapeamento canônico de papel das contas legadas de demonstração que
# precisam do discriminador ``tipoClinica`` para serem reconhecidas.
# Mantido em sincronia com CallMed-backend/services/demo_accounts.py.
# A conta de paciente já é identificada por ``tipo: "paciente"`` e não usa
# ``tipoClinica`` no modelo, por isso não é incluída aqui.
CANONICAL_ROLES = {
    "admin@agendamed.com": "admin",
    "altemar@clinica.com": "medico",
}


def main(apply_changes: bool = False) -> int:
    if not MONGO_URI:
        print("MONGO_URI não definida no .env do projeto de dados.", file=sys.stderr)
        return 1

    client = MongoClient(MONGO_URI)
    usuarios = client[DB_NAME]["usuarios"]

    changed = 0
    for email, expected_clinic_role in CANONICAL_ROLES.items():
        user = usuarios.find_one(
            {"email": {"$regex": f"^{email}$", "$options": "i"}}
        )
        if user is None:
            print(f"- {email}: usuário não encontrado (nada a fazer)")
            continue

        current = str(user.get("tipoClinica", "") or "").strip().casefold()
        if current:
            print(f"- {email}: tipoClinica já definido como '{current}' (mantido)")
            continue

        print(
            f"- {email}: tipoClinica ausente -> '{expected_clinic_role}' "
            f"(tipo='{user.get('tipo')}')"
        )
        if apply_changes:
            result = usuarios.update_one(
                {"_id": user["_id"], "$or": [
                    {"tipoClinica": {"$exists": False}},
                    {"tipoClinica": None},
                    {"tipoClinica": {"$regex": "^\\s*$"}},
                ]},
                {"$set": {"tipoClinica": expected_clinic_role}},
            )
            if result.modified_count:
                changed += 1
                print(f"  atualizado ({result.modified_count} documento)")
            else:
                print("  sem alteração (condição não satisfeita)")

    if apply_changes:
        print(f"\nConcluído. Documentos atualizados: {changed}.")
    else:
        print("\nModo somente leitura: nenhuma alteração foi aplicada.")
    return 0


if __name__ == "__main__":
    if "--apply" in sys.argv and "--dry-run" in sys.argv:
        raise SystemExit("Use --apply ou --dry-run, nunca ambos.")
    raise SystemExit(main(apply_changes="--apply" in sys.argv))