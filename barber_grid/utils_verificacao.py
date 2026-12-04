import random
from datetime import timedelta
from django.utils import timezone


def gerar_e_salvar_codigo_sessao(request, email: str, minutos: int = 10) -> str:
    codigo = f"{random.randint(0, 999999):06d}"
    request.session["verificacao_email"] = {
        "email": email.strip().lower(),
        "codigo": codigo,
        "expira_em": (timezone.now() + timedelta(minutes=minutos)).timestamp(),
        "tentativas": 0,
    }
    return codigo


def validar_codigo_sessao(request, email: str, codigo_digitado: str):
    dados = request.session.get("verificacao_email")
    if not dados:
        return False, "Nenhum código de verificação encontrado. Solicite um novo."

    if timezone.now().timestamp() > dados.get("expira_em", 0):
        request.session.pop("verificacao_email", None)
        return False, "O código expirou. Solicite um novo código."

    if dados.get("email") != email.strip().lower():
        return False, "O e-mail informado não corresponde ao código enviado."

    tentativas = dados.get("tentativas", 0) + 1
    if tentativas > 5:
        request.session.pop("verificacao_email", None)
        return False, "Muitas tentativas inválidas. Solicite um novo código."

    dados["tentativas"] = tentativas
    request.session["verificacao_email"] = dados

    if codigo_digitado.strip() != dados.get("codigo"):
        return False, "Código de verificação inválido."

    # Código válido: consome para não ser reutilizado
    request.session.pop("verificacao_email", None)
    return True, "Código verificado com sucesso."
