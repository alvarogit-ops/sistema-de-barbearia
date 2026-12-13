
from django.shortcuts import render
from django.contrib.auth.models import User
from django.contrib.auth import authenticate, login as auth_login
from django.shortcuts import redirect
from django.contrib import messages
from django.utils import timezone
import datetime
from django.db.models import Q
from django.contrib.auth.decorators import login_required, user_passes_test
from datetime import timedelta
from .models import (Servico, DadosNegocio, Cliente, Barbeiro, Agendamento, HorariodeFuncionamento, BloqueioHorario, DIAS_FERIADO, )
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from decimal import Decimal, InvalidOperation 
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.contrib.auth import logout as auth_logout
from django.contrib.auth.forms import PasswordResetForm
from django.views.decorators.http import require_POST
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth import update_session_auth_hash
import datetime
from datetime import timedelta
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from .models import (
    Agendamento,
    BloqueioHorario,
    Cliente,
    DIAS_FERIADO,
    HorariodeFuncionamento,
    Servico,
)
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib.auth import get_user_model
from functools import wraps
from django.conf import settings
from django.utils.http import url_has_allowed_host_and_scheme

from barber_grid.utils_verificacao import (
    gerar_e_salvar_codigo_sessao,
    validar_codigo_sessao,
)

User = get_user_model()
from django.contrib.auth import get_user_model

User = get_user_model()
from django.contrib.auth.hashers import make_password
from django.core.mail import send_mail



def _listar_profissionais_agendamento():
    """Retorna opções de profissionais (barbeiros ativos e admins) para o agendamento."""
    opcoes = []

    for barbeiro in Barbeiro.objects.filter(ativo=True).order_by("nome"):
        opcoes.append({
            "chave": f"barbeiro:{barbeiro.id}",
            "tipo": "barbeiro",
            "id": barbeiro.id,
            "nome": barbeiro.nome,
            "rotulo": f"{barbeiro.nome} (Barbeiro)",
            "objeto": barbeiro,
        })

    admins = (
        User.objects.filter(is_active=True)
        .filter(models.Q(is_staff=True) | models.Q(is_superuser=True))
        .order_by("first_name", "username")
    )
    for admin_user in admins:
        # Evita duplicar caso o admin também esteja cadastrado na tabela Barbeiro
        ja_existe_barbeiro = Barbeiro.objects.filter(usuario=admin_user, ativo=True).exists()
        if ja_existe_barbeiro:
            continue

        nome_admin = (
            admin_user.get_full_name().strip()
            or admin_user.username
        )
        opcoes.append({
            "chave": f"admin:{admin_user.id}",
            "tipo": "admin",
            "id": admin_user.id,
            "nome": nome_admin,
            "rotulo": f"{nome_admin} (Admin)",
            "objeto": admin_user,
        })

    return opcoes


def _resolver_profissional_selecionado(chave_ou_id):
    """
    Aceita formatos como:
    - 'barbeiro:1' ou '1' -> retorna ('barbeiro', Barbeiro)
    - 'admin:2' -> retorna ('admin', User)
    """
    if not chave_ou_id:
        return None, None

    valor = str(chave_ou_id).strip()
    if valor.startswith("admin:"):
        try:
            admin_id = int(valor.split(":", 1)[1])
            admin_user = User.objects.filter(
                id=admin_id,
                is_active=True,
            ).filter(models.Q(is_staff=True) | models.Q(is_superuser=True)).first()
            if admin_user:
                return "admin", admin_user
        except (ValueError, TypeError):
            return None, None

    if valor.startswith("barbeiro:"):
        valor = valor.split(":", 1)[1]

    try:
        barbeiro_id = int(valor)
        barbeiro = Barbeiro.objects.filter(id=barbeiro_id, ativo=True).first()
        if barbeiro:
            return "barbeiro", barbeiro
    except (ValueError, TypeError):
        pass

    return None, None

def admin_apenas(view_func):
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("login")
        if not (request.user.is_staff or request.user.is_superuser):
            messages.error(request, "Acesso restrito à administração.")
            if _eh_barbeiro_ativo(request.user):
                return redirect("painel_barbeiro")
            return redirect("pagina_servicos")
        return view_func(request, *args, **kwargs)

    return _wrapped


def barbeiro_apenas(view_func):
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("login")
        if not _eh_barbeiro_ativo(request.user):
            messages.error(request, "Área exclusiva para profissionais cadastrados.")
            return redirect(_destino_apos_login(request.user))
        return view_func(request, *args, **kwargs)

    return _wrapped


def _nome_profissional_padrao():
    superuser = User.objects.filter(is_superuser=True).order_by("id").first()
    if superuser:
        nome_super = (superuser.get_full_name() or superuser.first_name or superuser.username).strip()
        if nome_super:
            return nome_super
    return "Profissional"

def _intervalos_colidem(inicio_a, fim_a, inicio_b, fim_b):
    return inicio_a < fim_b and fim_a > inicio_b


def verificar_horario_disponivel(data_obj, horario_obj, duracao_minutos=30, barbeiro_id=None):
    hoje = timezone.localdate()
    if data_obj < hoje:
        return False, "Não é possível agendar para uma data passada."

    eh_feriado = (data_obj.month, data_obj.day) in DIAS_FERIADO
    if eh_feriado:
        return False, "Não é possível agendar em um feriado nacional."

    data_horario_aware = timezone.make_aware(
        datetime.datetime.combine(data_obj, horario_obj),
        timezone.get_current_timezone(),
    )
    if data_horario_aware <= timezone.localtime():
        return False, "Não é possível agendar para um horário que já passou."

    dia_escolhido = data_obj.weekday()
    funcionamento = HorariodeFuncionamento.objects.filter(
        dia_inicio__lte=dia_escolhido,
        dia_fim__gte=dia_escolhido,
    ).first()
    if not funcionamento:
        return False, "A barbearia não funciona neste dia da semana."

    fim_slot_dt = datetime.datetime.combine(data_obj, horario_obj) + timedelta(
        minutes=duracao_minutos
    )
    if fim_slot_dt.date() != data_obj:
        return False, "Horário fora do expediente de funcionamento."

    fim_slot = fim_slot_dt.time()
    if horario_obj < funcionamento.horario_inicio or fim_slot > funcionamento.horario_fim:
        return False, "Horário fora do expediente de funcionamento."

    if funcionamento.almoco_inicio and funcionamento.almoco_fim:
        if _intervalos_colidem(
            horario_obj, fim_slot, funcionamento.almoco_inicio, funcionamento.almoco_fim
        ):
            return False, "Horário indisponível devido ao intervalo de almoço."

    bloqueios = BloqueioHorario.objects.filter(
        data_inicio__lte=data_obj,
        data_fim__gte=data_obj,
    )
    for bloqueio in bloqueios:
        if not bloqueio.horario_inicio or not bloqueio.horario_fim:
            motivo_txt = f" ({bloqueio.motivo})" if bloqueio.motivo else ""
            return False, f"Horário bloqueado{motivo_txt}."
        if _intervalos_colidem(
            horario_obj, fim_slot, bloqueio.horario_inicio, bloqueio.horario_fim
        ):
            motivo_txt = f" ({bloqueio.motivo})" if bloqueio.motivo else ""
            return False, f"Horário bloqueado{motivo_txt}."

    # Conflito de intervalo [inicio, fim] filtrado pelo barbeiro (se informado)
    agendamentos_dia = (
        Agendamento.objects.filter(data=data_obj)
        .exclude(status="cancelado")
        .select_related("servico")
    )
    if barbeiro_id:
        agendamentos_dia = agendamentos_dia.filter(barbeiro_id=barbeiro_id)

    for ag in agendamentos_dia:
        duracao_ag = ag.servico.duracao_minutos or 30
        fim_ag = (
            datetime.datetime.combine(data_obj, ag.horario)
            + timedelta(minutes=duracao_ag)
        ).time()
        if _intervalos_colidem(horario_obj, fim_slot, ag.horario, fim_ag):
            return False, "Este horário entra em conflito com outro agendamento."

    return True, None

def _renderizar_landing(request):
    negocio = DadosNegocio.objects.first()  # ajuste se usar get_object_or_404 ou outro filtro
    servicos = Servico.objects.filter(ativo=True)  # remova .filter(ativo=True) se não tiver campo 'ativo'

    contexto = {
        "negocio": negocio,
        "servicos": servicos,
    }
    return render(request, "barber_grid/landing.html", contexto)


def inicio(request):
    if not request.user.is_authenticated:
        return _renderizar_landing(request)
    if request.user.is_staff or request.user.is_superuser:
        messages.warning(request, "Essa página é exclusiva para clientes.")
        return redirect("painel_admin")  # ex: "admin:index" ou "painel_barbeiro"

    proxima_reserva = None
    cliente = Cliente.objects.filter(usuario=request.user).first()

    if cliente:
        agora = timezone.localtime()
        agendamentos = Agendamento.objects.filter(
            cliente=cliente,
            data__gte=agora.date()
        ).exclude(
            status="cancelado"
        ).order_by("data", "horario")

        for agendamento in agendamentos:
            data_horario = datetime.datetime.combine(
                agendamento.data,
                agendamento.horario
            )
            data_horario = timezone.make_aware(
                data_horario,
                timezone.get_current_timezone()
            )

            if data_horario > agora:
                proxima_reserva = agendamento
                break

    return render(
        request,
        "barber_grid/inicio.html",
        {"proxima_reserva": proxima_reserva}
    )

def pagina_servicos(request):
    servicos = Servico.objects.filter(ativo=True)
    context = {
        'servicos': servicos
    }

    return render(request, 'barber_grid/pagina_servicos.html', context)

def _eh_barbeiro_ativo(user):
    if not user or not user.is_authenticated:
        return False
    return Barbeiro.objects.filter(usuario=user, ativo=True).exists()


def _destino_apos_login(user):
    if user.is_staff or user.is_superuser:
        return "painel_admin"
    if _eh_barbeiro_ativo(user):
        return "painel_barbeiro"
    return "inicio"


def login(request):
    proximo_url = (request.POST.get("next") or request.GET.get("next") or "").strip()

    if request.user.is_authenticated:
        if proximo_url and url_has_allowed_host_and_scheme(
            url=proximo_url,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        ):
            return redirect(proximo_url)
        return redirect(_destino_apos_login(request.user))

    if request.method == "POST":
        identificador = (request.POST.get("username") or "").strip()
        password = request.POST.get("senha") or ""

        username_para_auth = identificador
        if "@" in identificador:
            usuario_encontrado = User.objects.filter(email__iexact=identificador).first()
            if usuario_encontrado:
                username_para_auth = usuario_encontrado.username

        user = authenticate(request, username=username_para_auth, password=password)

        if user is not None:
            auth_login(request, user)
            if proximo_url and url_has_allowed_host_and_scheme(
                url=proximo_url,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            ):
                return redirect(proximo_url)
            return redirect(_destino_apos_login(user))

        messages.error(request, "Usuário / senha inválidos")

    return render(request, "barber_grid/login.html", {"next": proximo_url})

def _enviar_email_codigo(nome: str, email: str, codigo: str, reenvio: bool = False):
    assunto = (
        "Novo código de verificação — Barber Grid"
        if reenvio
        else "Código de verificação — Barber Grid"
    )
    introducao = (
        "Aqui está o seu novo código de verificação:"
        if reenvio
        else f"Olá, {nome}!\n\nSeu código de verificação é:"
    )
    send_mail(
        subject=assunto,
        message=f"{introducao} {codigo}\nEle expira em 10 minutos.",
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[email],
        fail_silently=False,
    )


def registro(request):
    if request.user.is_authenticated:
        return redirect("painel_admin" if request.user.is_staff else "pagina_servicos")

    if request.method == "POST":
        nome = (request.POST.get("nome") or "").strip()
        telefone = (request.POST.get("telefone") or "").strip()
        email = (request.POST.get("email") or "").strip()
        password = request.POST.get("senha") or ""

        if not nome or not telefone or not email or not password:
            messages.error(request, "Preencha todos os campos.")
            return render(request, "barber_grid/registro.html")

        if User.objects.filter(username__iexact=email).exists():
            messages.error(request, "Este nome de usuário já está cadastrado.")
            return render(request, "barber_grid/registro.html")

        if User.objects.filter(email__iexact=email).exists():
            messages.error(request, "Este e-mail já está cadastrado.")
            return render(request, "barber_grid/registro.html")

        try:
            validate_password(password)
        except ValidationError as erro:
            for mensagem in erro.messages:
                messages.error(request, mensagem)
            return render(request, "barber_grid/registro.html")

        email_normalizado = email.lower()
        request.session["cadastro_pendente"] = {
            "nome": nome,
            "telefone": telefone,
            "email": email_normalizado,
            "senha_hash": make_password(password),
        }

        codigo = gerar_e_salvar_codigo_sessao(request, email=email_normalizado, minutos=10)
        _enviar_email_codigo(nome=nome, email=email_normalizado, codigo=codigo, reenvio=False)

        messages.info(request, "Enviamos um código de verificação para o seu e-mail.")
        return redirect("verificar_email")

    return render(request, "barber_grid/registro.html")


def verificar_email(request):
    if request.user.is_authenticated:
        return redirect("painel_admin" if request.user.is_staff else "pagina_servicos")

    pendente = request.session.get("cadastro_pendente")
    if not pendente:
        messages.warning(request, "Nenhum cadastro pendente encontrado. Preencha o formulário novamente.")
        return redirect("registro")

    email = pendente["email"]

    if request.method == "POST":
        if request.POST.get("acao") == "reenviar":
            novo_codigo = gerar_e_salvar_codigo_sessao(request, email=email, minutos=10)
            _enviar_email_codigo(
                nome=pendente["nome"],
                email=email,
                codigo=novo_codigo,
                reenvio=True,
            )
            messages.success(request, "Um novo código foi enviado para o seu e-mail.")
            return redirect("verificar_email")

        codigo_digitado = request.POST.get("codigo") or ""
        valido, mensagem = validar_codigo_sessao(
            request,
            email=email,
            codigo_digitado=codigo_digitado,
        )

        if not valido:
            messages.error(request, mensagem)
            return render(request, "barber_grid/verificar_email.html", {"email": email})

        if User.objects.filter(username__iexact=email).exists() or User.objects.filter(email__iexact=email).exists():
            request.session.pop("cadastro_pendente", None)
            messages.error(request, "Este e-mail já está cadastrado.")
            return redirect("login")

        usuario = User(
            username=email,
            email=email,
            first_name=pendente["nome"],
            password=pendente["senha_hash"],
        )
        usuario.save()

        Cliente.objects.create(
            usuario=usuario,
            telefone=pendente["telefone"],
        )

        request.session.pop("cadastro_pendente", None)
        messages.success(request, "Conta criada com sucesso!")
        return redirect("login")

    return render(request, "barber_grid/verificar_email.html", {"email": email})


def agendamento(request, servico_id):
    # Impedir que administradores acessem o fluxo de agendamento de clientes
    if request.user.is_staff or request.user.is_superuser:
        messages.error(
            request,
            "Administradores não podem realizar agendamentos por esta página."
        )
        return redirect("painel_admin")

    # Impedir que barbeiros acessem o fluxo de agendamento de clientes
    if _eh_barbeiro_ativo(request.user):
        messages.info(
            request,
            "Você está conectado como barbeiro. Acesse sua área profissional."
        )
        return redirect("painel_barbeiro")

    servico = get_object_or_404(Servico, id=servico_id)
    data = request.GET.get("data", "")
    agora = timezone.localtime()
    data_atual = agora.date().strftime("%Y-%m-%d")
    _garantir_barbeiro_gestor()
    barbeiros = Barbeiro.objects.filter(ativo=True)

    if request.method == "POST":
        data = request.POST.get("data")
        horario = request.POST.get("horario")
        barbeiro_id = request.POST.get("barbeiro") or request.POST.get("barbeiro_id")

        # Validar os dados recebidos.
        try:
            data_convertida = datetime.datetime.strptime(
                data, "%Y-%m-%d"
            ).date()
            horario_convertido = datetime.datetime.strptime(
                horario, "%H:%M"
            ).time()
        except (ValueError, TypeError):
            messages.error(
                request,
                "Data ou horário inválido."
            )
            return redirect("agendamento", servico_id=servico_id)

        # Buscar o cliente de forma segura.
        cliente = Cliente.objects.filter(usuario=request.user).first()
        if not cliente:
            messages.error(
                request,
                "Seu usuário não possui um cadastro de cliente."
            )
            return redirect("inicio")

        # Buscar o barbeiro responsável.
        barbeiro = _obter_barbeiro_selecionado(barbeiro_id)

        # Validar disponibilidade considerando data, hora, duração, bloqueios e barbeiro.
        disponivel, mensagem_erro = verificar_horario_disponivel(
            data_convertida,
            horario_convertido,
            duracao_minutos=servico.duracao_minutos or 30,
            barbeiro_id=barbeiro.id if barbeiro else None,
        )
        if not disponivel:
            messages.error(request, mensagem_erro)
            return redirect("agendamento", servico_id=servico_id)

        # Criar o agendamento já vinculado ao barbeiro.
        Agendamento.objects.create(
            cliente=cliente,
            servico=servico,
            barbeiro=barbeiro,
            data=data_convertida,
            horario=horario_convertido,
        )

        messages.success(
            request,
            "Agendamento feito com sucesso!"
        )
        return redirect("usuario_historico")

    return render(
        request,
        "barber_grid/agendamento.html",
        {
            "servico": servico,
            "data": data,
            "data_atual": data_atual,
            "barbeiros": barbeiros,
            "nome_profissional_padrao": _nome_profissional_padrao(),
        }
    )

  
@login_required
@barbeiro_apenas
def barbeiro_confirmar(request):
    barbeiro = Barbeiro.objects.filter(usuario=request.user, ativo=True).first()

    if request.method == "POST":
        agendamento_id = request.POST.get("agendamento_id")
        acao = request.POST.get("acao")
        agendamento = get_object_or_404(
            Agendamento,
            id=agendamento_id,
            barbeiro=barbeiro,
        )

        if agendamento.status != "solicitado":
            messages.error(
                request,
                "Este agendamento não está mais aguardando confirmação.",
            )
            return redirect("barbeiro_confirmar")

        if acao == "confirmar":
            agendamento.status = "confirmado"
            agendamento.save(update_fields=["status"])
            messages.success(request, "Agendamento confirmado com sucesso!")
        elif acao == "cancelar":
            agendamento.status = "cancelado"
            agendamento.save(update_fields=["status"])
            messages.success(request, "Agendamento cancelado com sucesso!")
        else:
            messages.error(request, "Ação inválida.")

        return redirect("barbeiro_confirmar")

    agendamentos = (
        Agendamento.objects.filter(barbeiro=barbeiro, status="solicitado")
        .select_related("cliente__usuario", "servico", "barbeiro")
        .order_by("data", "horario")
    )
    return render(
        request,
        "barber_grid/barbeiro_confirmar.html",
        {"agendamentos": agendamentos},
    )


@login_required
@login_required
@barbeiro_apenas
def barbeiro_atualizar_status_agendamento(request, agendamento_id):
    barbeiro = Barbeiro.objects.filter(usuario=request.user, ativo=True).first()
    if request.method == "POST":
        agendamento = get_object_or_404(
            Agendamento,
            id=agendamento_id,
            barbeiro=barbeiro,
        )
        novo_status = request.POST.get("status")
        status_permitidos = {"confirmado", "cancelado", "concluido", "nao_compareceu"}
        if novo_status not in status_permitidos:
            messages.error(request, "Status inválido.")
            return redirect("painel_barbeiro")

        agendamento.status = novo_status
        agendamento.save(update_fields=["status"])
        messages.success(
            request,
            f"Status atualizado para '{agendamento.get_status_display()}'.",
        )
        return redirect(
            f"{reverse('painel_barbeiro')}?data={agendamento.data.strftime('%Y-%m-%d')}"
        )
    return redirect("painel_barbeiro")

def _eh_barbeiro_ativo(user):
    if not user or not user.is_authenticated:
        return False
    return Barbeiro.objects.filter(usuario=user, ativo=True).exists()


def _pode_gerenciar_servicos(user):
    if not user or not user.is_authenticated:
        return False
    return bool(user.is_staff or user.is_superuser or _eh_barbeiro_ativo(user))


def _template_base_gestao(user):
    if _eh_barbeiro_ativo(user) and not (user.is_staff or user.is_superuser):
        return "barber_grid/base_barbeiro.html"
    return "barber_grid/base_admin.html"

@login_required
@barbeiro_apenas
def barbeiro_atualizar_status_agendamento(request, agendamento_id):
    barbeiro = Barbeiro.objects.filter(usuario=request.user, ativo=True).first()
    if request.method == "POST":
        agendamento = get_object_or_404(
            Agendamento,
            id=agendamento_id,
            barbeiro=barbeiro,
        )
        novo_status = request.POST.get("status")
        status_permitidos = {"confirmado", "cancelado", "concluido", "nao_compareceu"}
        if novo_status not in status_permitidos:
            messages.error(request, "Status inválido.")
            return redirect("painel_barbeiro")

        agendamento.status = novo_status
        agendamento.save(update_fields=["status"])
        messages.success(
            request,
            f"Status atualizado para '{agendamento.get_status_display()}'.",
        )
    return redirect("painel_barbeiro")

def _obter_barbeiro_padrao():
    return Barbeiro.objects.filter(ativo=True).order_by("id").first()


def _redirecionar_se_barbeiro(request):
    if _eh_barbeiro_ativo(request.user) and not (
        request.user.is_staff or request.user.is_superuser
    ):
        return redirect("painel_barbeiro")
    return None


@login_required
@barbeiro_apenas
def painel_barbeiro(request):
    barbeiro = Barbeiro.objects.filter(usuario=request.user, ativo=True).first()
    data_selecionada = request.GET.get("data", "")
    status_selecionado = request.GET.get("status", "")

    try:
        data_agenda = (
            datetime.datetime.strptime(data_selecionada, "%Y-%m-%d").date()
            if data_selecionada
            else timezone.localdate()
        )
    except ValueError:
        data_agenda = timezone.localdate()

    agendamentos = (
        Agendamento.objects.filter(barbeiro=barbeiro, data=data_agenda)
        .select_related("cliente__usuario", "servico", "barbeiro")
        .order_by("horario")
    )
    if status_selecionado:
        agendamentos = agendamentos.filter(status=status_selecionado)

    return render(
        request,
        "barber_grid/painel_barbeiro.html",
        {
            "barbeiro": barbeiro,
            "agendamentos": agendamentos,
            "data_agenda": data_agenda.strftime("%Y-%m-%d"),
            "status_selecionado": status_selecionado,
        },
    )

def _garantir_barbeiro_gestor():
    gestor = (
        User.objects.filter(is_active=True)
        .filter(Q(is_superuser=True) | Q(is_staff=True))
        .order_by("-is_superuser", "id")
        .first()
    )
    if not gestor:
        return None

    nome_gestor = (
        gestor.get_full_name().strip()
        or gestor.first_name.strip()
        or gestor.username
        or _nome_profissional_padrao()
    )

    barbeiro = Barbeiro.objects.filter(usuario=gestor).first()
    if barbeiro:
        campos_atualizar = []
        if not barbeiro.ativo:
            barbeiro.ativo = True
            campos_atualizar.append("ativo")
        if not (barbeiro.nome or "").strip():
            barbeiro.nome = nome_gestor
            campos_atualizar.append("nome")
        if campos_atualizar:
            barbeiro.save(update_fields=campos_atualizar)
        return barbeiro

    return Barbeiro.objects.create(
        usuario=gestor,
        nome=nome_gestor,
        ativo=True,
    )

def _obter_barbeiro_selecionado(barbeiro_id=None):
    if barbeiro_id:
        barbeiro = Barbeiro.objects.filter(id=barbeiro_id, ativo=True).first()
        if barbeiro:
            return barbeiro

    barbeiro_gestor = _garantir_barbeiro_gestor()
    if barbeiro_gestor:
        return barbeiro_gestor

    barbeiro = Barbeiro.objects.filter(ativo=True).order_by("id").first()
    if barbeiro:
        return barbeiro

    nome_padrao = _nome_profissional_padrao()
    barbeiro, _ = Barbeiro.objects.get_or_create(
        nome=nome_padrao,
        defaults={"ativo": True},
    )
    return barbeiro

def horarios_disponiveis(request):
    horarios_livres = []
    data = request.GET.get("data")
    servico_id = request.GET.get("servico_id")
    barbeiro_id = request.GET.get("barbeiro_id")
    duracao = 30

    if servico_id:
        servico_obj = Servico.objects.filter(id=servico_id).first()
        if servico_obj and servico_obj.duracao_minutos:
            duracao = servico_obj.duracao_minutos

    barbeiro_id_resolvido = None
    if barbeiro_id:
        barbeiro_obj = Barbeiro.objects.filter(id=barbeiro_id, ativo=True).first()
        if barbeiro_obj:
            barbeiro_id_resolvido = barbeiro_obj.id

    if data:
        try:
            data_convertida = datetime.datetime.strptime(data, "%Y-%m-%d").date()
        except ValueError:
            return JsonResponse(
                {
                    "data": data,
                    "horarios_disponiveis": [],
                    "erro": "Data inválida.",
                },
                status=400,
            )

        dia_semana = data_convertida.weekday()
        funcionamento = HorariodeFuncionamento.objects.filter(
            dia_inicio__lte=dia_semana,
            dia_fim__gte=dia_semana,
        ).first()

        if funcionamento:
            horario_atual = funcionamento.horario_inicio
            while horario_atual < funcionamento.horario_fim:
                disponivel, _ = verificar_horario_disponivel(
                    data_convertida,
                    horario_atual,
                    duracao_minutos=duracao,
                    barbeiro_id=barbeiro_id_resolvido,
                )
                if disponivel:
                    horarios_livres.append(horario_atual.strftime("%H:%M"))

                proximo_dt = datetime.datetime.combine(
                    data_convertida, horario_atual
                ) + datetime.timedelta(minutes=30)

                if proximo_dt.date() != data_convertida:
                    break

                horario_atual = proximo_dt.time()

    return JsonResponse(
        {
            "data": data,
            "horarios_disponiveis": horarios_livres,
        }
    )

@login_required
def confirmar_agendamento(request, servico_id):
    # Impedir que administradores agendem por esta página.
    if request.user.is_staff:
        messages.error(
            request,
            "Administradores não podem realizar agendamentos por esta página.",
        )
        return redirect("painel_admin")

    servico = get_object_or_404(Servico, id=servico_id)
    barbeiro_id = request.GET.get("barbeiro_id") or request.POST.get("barbeiro_id")
    barbeiro = _obter_barbeiro_selecionado(barbeiro_id)
    data = request.GET.get("data")
    horario = request.GET.get("horario")

    # Garante que o cliente possui um perfil criado (evita o erro se o user foi criado sem o profile)
    cliente, _ = Cliente.objects.get_or_create(
        usuario=request.user,
        defaults={"telefone": "00000000000"},
    )

    if request.method == "POST":
        data = request.POST.get("data")
        horario = request.POST.get("horario")
        observacoes = (request.POST.get("observacoes") or "").strip()

        try:
            data_convertida = datetime.datetime.strptime(
                data, "%Y-%m-%d"
            ).date()
            horario_convertido = datetime.datetime.strptime(
                horario, "%H:%M"
            ).time()
        except (ValueError, TypeError):
            messages.error(request, "Data ou horário inválido.")
            return redirect("agendamento", servico_id=servico_id)

        disponivel, mensagem_erro = verificar_horario_disponivel(
            data_convertida,
            horario_convertido,
            duracao_minutos=servico.duracao_minutos or 30,
            barbeiro_id=barbeiro.id if barbeiro else None,
        )
        if not disponivel:
            messages.error(request, mensagem_erro)
            return redirect("agendamento", servico_id=servico_id)

        agendamento = Agendamento.objects.create(
            cliente=cliente,
            servico=servico,
            barbeiro=barbeiro,
            data=data_convertida,
            horario=horario_convertido,
            observacoes=observacoes,
        )
        return redirect(
            "enviado",
            agendamento_id=agendamento.id,
        )

    return render(
        request,
        "barber_grid/confirmar-agendamento.html",
        {
            "servico": servico,
            "barbeiro": barbeiro,
            "nome_profissional_padrao": _nome_profissional_padrao(),
            "data": data,
            "horario": horario,
            "servico_id": servico_id,
        },
    )


@login_required
@staff_member_required
def gerenciar_horarios_bloqueios(request):
    funcionamento = HorariodeFuncionamento.objects.order_by("id").first()
    if not funcionamento:
        funcionamento = HorariodeFuncionamento.objects.create(
            dia_inicio=0,
            dia_fim=5,
            horario_inicio=datetime.time(8, 0),
            horario_fim=datetime.time(18, 0),
            almoco_inicio=datetime.time(12, 0),
            almoco_fim=datetime.time(13, 0),
        )

    if request.method == "POST":
        acao = request.POST.get("acao")

        if acao == "salvar_funcionamento":
            try:
                dia_inicio = int(request.POST.get("dia_inicio"))
                dia_fim = int(request.POST.get("dia_fim"))
                h_inicio = datetime.datetime.strptime(
                    request.POST.get("horario_inicio"), "%H:%M"
                ).time()
                h_fim = datetime.datetime.strptime(
                    request.POST.get("horario_fim"), "%H:%M"
                ).time()
            except (ValueError, TypeError):
                messages.error(request, "Preencha corretamente os dias e horários de funcionamento.")
                return redirect("gerenciar_horarios_bloqueios")

            almoco_ini_str = (request.POST.get("almoco_inicio") or "").strip()
            almoco_fim_str = (request.POST.get("almoco_fim") or "").strip()

            almoco_ini = None
            almoco_fim = None
            if almoco_ini_str or almoco_fim_str:
                if not (almoco_ini_str and almoco_fim_str):
                    messages.error(request, "Informe o início e o fim do intervalo de almoço.")
                    return redirect("gerenciar_horarios_bloqueios")
                try:
                    almoco_ini = datetime.datetime.strptime(almoco_ini_str, "%H:%M").time()
                    almoco_fim = datetime.datetime.strptime(almoco_fim_str, "%H:%M").time()
                except ValueError:
                    messages.error(request, "Horário de almoço inválido.")
                    return redirect("gerenciar_horarios_bloqueios")

                if almoco_ini >= almoco_fim:
                    messages.error(request, "O início do almoço deve ser anterior ao fim do almoço.")
                    return redirect("gerenciar_horarios_bloqueios")

            if dia_inicio > dia_fim or h_inicio >= h_fim:
                messages.error(request, "Verifique o intervalo de dias e horários de funcionamento.")
                return redirect("gerenciar_horarios_bloqueios")

            funcionamento.dia_inicio = dia_inicio
            funcionamento.dia_fim = dia_fim
            funcionamento.horario_inicio = h_inicio
            funcionamento.horario_fim = h_fim
            funcionamento.almoco_inicio = almoco_ini
            funcionamento.almoco_fim = almoco_fim
            funcionamento.save()

            messages.success(request, "Grade de funcionamento e intervalo de almoço salvos com sucesso!")
            return redirect("gerenciar_horarios_bloqueios")

        elif acao == "adicionar_bloqueio":
            data_ini_str = (request.POST.get("data_inicio") or "").strip()
            data_fim_str = (request.POST.get("data_fim") or "").strip()
            h_ini_str = (request.POST.get("horario_inicio") or "").strip()
            h_fim_str = (request.POST.get("horario_fim") or "").strip()
            motivo = (request.POST.get("motivo") or "").strip()

            try:
                d_inicio = datetime.datetime.strptime(data_ini_str, "%Y-%m-%d").date()
                d_fim = datetime.datetime.strptime(data_fim_str or data_ini_str, "%Y-%m-%d").date()
            except ValueError:
                messages.error(request, "Informe datas válidas para o bloqueio.")
                return redirect("gerenciar_horarios_bloqueios")

            if d_inicio > d_fim:
                messages.error(request, "A data inicial do bloqueio não pode ser maior que a data final.")
                return redirect("gerenciar_horarios_bloqueios")

            h_inicio = None
            h_fim = None
            if h_ini_str or h_fim_str:
                if not (h_ini_str and h_fim_str):
                    messages.error(request, "Informe o horário inicial e final do bloqueio ou deixe ambos em branco.")
                    return redirect("gerenciar_horarios_bloqueios")
                try:
                    h_inicio = datetime.datetime.strptime(h_ini_str, "%H:%M").time()
                    h_fim = datetime.datetime.strptime(h_fim_str, "%H:%M").time()
                except ValueError:
                    messages.error(request, "Horário de bloqueio inválido.")
                    return redirect("gerenciar_horarios_bloqueios")

                if h_inicio >= h_fim:
                    messages.error(request, "O horário inicial do bloqueio deve ser anterior ao final.")
                    return redirect("gerenciar_horarios_bloqueios")

            BloqueioHorario.objects.create(
                data_inicio=d_inicio,
                data_fim=d_fim,
                horario_inicio=h_inicio,
                horario_fim=h_fim,
                motivo=motivo[:50],
            )
            messages.success(request, "Bloqueio cadastrado com sucesso!")
            return redirect("gerenciar_horarios_bloqueios")

    bloqueios = BloqueioHorario.objects.all()
    return render(
        request,
        "barber_grid/gerenciar_horarios_bloqueios.html",
        {
            "funcionamento": funcionamento,
            "bloqueios": bloqueios,
            "dias_semana": HorariodeFuncionamento._meta.get_field("dia_inicio").choices,
        },
    )


@login_required
@staff_member_required
def excluir_bloqueio(request, bloqueio_id):
    bloqueio = get_object_or_404(BloqueioHorario, id=bloqueio_id)
    bloqueio.delete()
    messages.success(request, "Bloqueio removido com sucesso!")
    return redirect("gerenciar_horarios_bloqueios")

@staff_member_required
def painel_admin(request):
    data_selecionada = request.GET.get("data", "")
    status_selecionado = request.GET.get("status", "")

    try:
        data_agenda = (
            datetime.datetime.strptime(data_selecionada, "%Y-%m-%d").date()
            if data_selecionada
            else timezone.localdate()
        )
    except ValueError:
        data_agenda = timezone.localdate()

    agendamentos = (
        Agendamento.objects.filter(data=data_agenda)
        .select_related(
            "cliente__usuario",
            "servico",
            "barbeiro",
        )
        .order_by("horario")
    )

    if status_selecionado:
        agendamentos = agendamentos.filter(status=status_selecionado)

    return render(
        request,
        "barber_grid/painel_admin.html",
        {
            "agendamentos": agendamentos,
            "data_agenda": data_agenda.strftime("%Y-%m-%d"),
            "status_selecionado": status_selecionado,
        },
    )

@login_required
def usuario_historico(request):
    cliente = Cliente.objects.get(usuario=request.user)

    agendamentos = Agendamento.objects.filter(
        cliente=cliente
    ).order_by("data", "horario")

    agora = timezone.localtime()

    proximos = []
    historico = []

    for agendamento in agendamentos:
        data_horario = datetime.datetime.combine(
            agendamento.data,
            agendamento.horario
        )

        data_horario = timezone.make_aware(data_horario)

        if data_horario >= agora:
            proximos.append(agendamento)
        else:
            historico.append(agendamento)

    context = {
        "proximos": proximos,
        "historico": historico,
    }

    return render(
        request,
        "barber_grid/usuario_historico.html",
        context
    )

@login_required
def enviado(request, agendamento_id):
    agendamento = Agendamento.objects.get(id=agendamento_id)

    return render(
        request,
        'barber_grid/enviado.html',
        {'agendamento': agendamento}
    )
@login_required
def detalhe_agendamento(request, agendamento_id):
    agendamento = get_object_or_404(
        Agendamento.objects.select_related("cliente__usuario", "servico", "barbeiro"),
        id=agendamento_id,
    )

    if not request.user.is_staff and agendamento.cliente.usuario != request.user:
        raise PermissionDenied("Você não tem permissão para visualizar este agendamento.")

    return render(
        request,
        "barber_grid/detalhe-agendamento.html",
        {"agendamento": agendamento},
    )

@login_required
def cancelar_agendamento(request, agendamento_id):
    if request.method == "POST":
        agendamento = get_object_or_404(
            Agendamento,
            id=agendamento_id,
            cliente__usuario=request.user
        )

        agendamento.status = "cancelado"
        agendamento.save()

        return JsonResponse({
            "sucesso": True,
            "status": agendamento.get_status_display()
        })

    return JsonResponse({
        "sucesso": False
    }, status=405)


def logout(request):
    if request.method == "POST":
        auth_logout(request)
        return redirect("inicio")

    return redirect("inicio")


@require_POST
def solicitar_redefinicao_senha_ajax(request):
    form = PasswordResetForm(data=request.POST)

    if form.is_valid():
        form.save(
            request=request,
            use_https=request.is_secure(),
            email_template_name="barber_grid/email_redefinir_senha.html",
            subject_template_name="barber_grid/assunto_redefinir_senha.txt",
        )

    return JsonResponse({
        "mensagem": (
            "Se o e-mail estiver cadastrado, você receberá "
            "um link para criar uma nova senha."
        )
    })






@login_required

@login_required
def editar_perfil(request):
    if request.user.is_staff:
        return redirect("editar_perfil_admin")

    cliente = Cliente.objects.filter(usuario=request.user).first()

    if cliente is None:
        messages.error(
            request,
            "Não foi encontrado um perfil de cliente para esta conta."
        )
        return redirect("pagina_servicos")

    if request.method == "POST":
        nome = (request.POST.get("nome") or "").strip()
        email = (request.POST.get("email") or "").strip()
        telefone = (request.POST.get("telefone") or "").strip()
        foto = request.FILES.get("foto")

        if not nome or not email or not telefone:
            messages.error(request, "Preencha todos os campos.")
            return render(
                request,
                "barber_grid/editar_perfil.html",
                {"cliente": cliente}
            )

        if User.objects.filter(email=email).exclude(
            pk=request.user.pk
        ).exists():
            messages.error(request, "Este e-mail já está cadastrado.")
            return render(
                request,
                "barber_grid/editar_perfil.html",
                {"cliente": cliente}
            )

        request.user.first_name = nome
        request.user.email = email
        request.user.username = email
        request.user.save()

        cliente.telefone = telefone

        if foto:
            cliente.foto_perfil = foto

        cliente.save()

        messages.success(request, "Perfil atualizado com sucesso.")
        return redirect("usuario_historico")

    return render(
        request,
        "barber_grid/editar_perfil.html",
        {"cliente": cliente}
    )

@login_required
def alterar_senha(request):
    if request.method == "POST":
        formulario = PasswordChangeForm(
            user=request.user,
            data=request.POST
        )

        if formulario.is_valid():
            usuario = formulario.save()
            update_session_auth_hash(request, usuario)

            messages.success(
                request,
                "Senha alterada com sucesso."
            )

            if usuario.is_staff:
                return redirect("editar_perfil_admin")

            return redirect("editar_perfil")
    else:
        formulario = PasswordChangeForm(user=request.user)

    return render(
        request,
        "barber_grid/alterar_senha.html",
        {"formulario": formulario}
    )

@login_required
def editar_perfil_admin(request):
    usuario = request.user

    if not usuario.is_staff:
        messages.error(request, "Acesso permitido apenas ao administrador.")
        return redirect("inicio")

    cliente = Cliente.objects.filter(usuario=usuario).first()

    if request.method == "POST":
        nome = (request.POST.get("nome") or "").strip()
        email = (request.POST.get("email") or "").strip()
        foto = request.FILES.get("foto")

        if not nome or not email:
            messages.error(request, "Preencha todos os campos.")

        elif User.objects.filter(email=email).exclude(
            pk=usuario.pk
        ).exists():
            messages.error(request, "Este e-mail já está cadastrado.")

        elif foto and cliente is None:
            messages.error(
                request,
                "Não existe um perfil associado para salvar a foto."
            )

        else:
            usuario.first_name = nome
            usuario.email = email
            usuario.save()
        if foto:
          if cliente is None:
              cliente = Cliente.objects.create(
                    usuario=usuario,
                    telefone="",
                )
              cliente.foto_perfil = foto
              cliente.save(update_fields=["foto_perfil"])
        messages.success(request, "Perfil atualizado com sucesso.")
        return redirect("editar_perfil_admin")

    return render(
        request,
        "barber_grid/editar_perfil_admin.html",
        {
            "usuario": usuario,
            "cliente": cliente,
        }
    )

@login_required
def admin_confirmar(request):
    if not request.user.is_staff:
        messages.error(
            request,
            "Acesso restrito a administradores.",
        )
        return redirect("inicio")

    if request.method == "POST":
        agendamento_id = request.POST.get("agendamento_id")
        acao = request.POST.get("acao")

        agendamento = get_object_or_404(
            Agendamento,
            id=agendamento_id,
        )

        if agendamento.status != "solicitado":
            messages.error(
                request,
                "Este agendamento não está mais aguardando confirmação.",
            )
            return redirect("admin_confirmar")

        if acao == "confirmar":
            agendamento.status = "confirmado"
            agendamento.save(update_fields=["status"])
            messages.success(
                request,
                "Agendamento confirmado com sucesso!",
            )

        elif acao == "cancelar":
            agendamento.status = "cancelado"
            agendamento.save(update_fields=["status"])
            messages.success(
                request,
                "Agendamento cancelado com sucesso!",
            )

        else:
            messages.error(request, "Ação inválida.")

        return redirect("admin_confirmar")

    agendamentos = (
        Agendamento.objects.filter(status="solicitado")
        .select_related(
            "cliente__usuario",
            "servico",
            "barbeiro",
        )
        .order_by("data", "horario")
    )

    return render(
        request,
        "barber_grid/admin_confirmar.html",
        {"agendamentos": agendamentos},
    )
@staff_member_required
def alterar_senha_admin(request):
    if request.method == "POST":
        formulario = PasswordChangeForm(
            user=request.user,
            data=request.POST
        )

        if formulario.is_valid():
            usuario = formulario.save()

            # Mantém o administrador autenticado após trocar a senha.
            update_session_auth_hash(request, usuario)

            messages.success(
                request,
                "Senha alterada com sucesso."
            )

            return redirect("alterar_senha_admin")
    else:
        formulario = PasswordChangeForm(user=request.user)

    return render(
        request,
        "barber_grid/alterar_senha_admin.html",
        {"formulario": formulario}
    )


@login_required
def lista_servicos(request):
    if not _pode_gerenciar_servicos(request.user):
        messages.error(request, "Acesso restrito a profissionais e administradores.")
        return redirect(_destino_apos_login(request.user))

    servicos = Servico.objects.all()
    ativo = request.GET.get("ativo")
    if ativo == "true":
        servicos = servicos.filter(ativo=True)
    elif ativo == "false":
        servicos = servicos.filter(ativo=False)

    return render(
        request,
        "barber_grid/servicos.html",
        {
            "servicos": servicos,
            "template_base": _template_base_gestao(request.user),
        },
    )

@login_required
def servico(request):
    if not _pode_gerenciar_servicos(request.user):
        messages.error(request, "Acesso restrito a profissionais e administradores.")
        return redirect(_destino_apos_login(request.user))

    template_base = _template_base_gestao(request.user)

    if request.method == "POST":
        nome_servico = (request.POST.get("nome_servico") or "").strip()
        preco = request.POST.get("preco")
        duracao_minutos = request.POST.get("duracao_minutos")
        imagem = request.FILES.get("imagem")

        if not nome_servico or not preco or not duracao_minutos:
            messages.error(request, "Preencha todos os campos obrigatórios.")
            return render(
                request,
                "barber_grid/novo_servico.html",
                {"template_base": template_base},
            )

        try:
            preco_convertido = Decimal(str(preco).replace(",", "."))
            duracao_convertida = int(duracao_minutos)
            if preco_convertido < 0 or duracao_convertida <= 0:
                raise ValueError
        except (ValueError, TypeError, InvalidOperation):
            messages.error(request, "Informe um preço e uma duração válidos.")
            return render(
                request,
                "barber_grid/novo_servico.html",
                {"template_base": template_base},
            )

        Servico.objects.create(
            nome_servico=nome_servico,
            preco=preco_convertido,
            duracao_minutos=duracao_convertida,
            imagem=imagem,
            ativo=True,
        )
        messages.success(request, "Serviço adicionado com sucesso!")
        return redirect("servico")

    return render(
        request,
        "barber_grid/novo_servico.html",
        {"template_base": template_base},
    )

def enviar_email_redefinicao(email_usuario, link_redefinicao):
    remetente = os.getenv("DEFAULT_FROM_EMAIL") or os.getenv("EMAIL_USER") or "webmaster@localhost"
    mensagem = f"Para redefinir sua senha, acesse:\n{link_redefinicao}"

    try:
        return send_mail(
            subject="Redefinição de senha - Barber Grid",
            message=mensagem,
            from_email=remetente,
            recipient_list=[email_usuario],
            fail_silently=False,
        )
    except Exception as erro:
        print("Erro ao enviar e-mail:", erro)
        return None
    

def esqueci_senha(request):
    if request.method == "POST":
        email = request.POST.get("email")
        print("ENTROU NO AJAX REDEFINICAO - METHOD:", request.method, "POST:", request.POST, flush=True)
        link_redefinicao = f"{request.scheme}://{request.get_host()}/redefinir-senha/?email={email}"
        enviar_email_redefinicao(email, link_redefinicao)

        return render(request, "esqueci_senha.html", {"enviado": True})

    return render(request, "esqueci_senha.html")

@staff_member_required
def dados_negocio(request):
    negocio = DadosNegocio.objects.first() or DadosNegocio()

    if request.method == "POST":
        negocio.nome = request.POST.get("nome", "").strip() or "Barber Grid"
        negocio.descricao = request.POST.get("descricao", "").strip()

        if request.FILES.get("logo"):
            negocio.logo = request.FILES["logo"]

        if request.FILES.get("imagem_titulo"):
            negocio.imagem_titulo = request.FILES["imagem_titulo"]

        if request.FILES.get("icone"):
            negocio.icone = request.FILES["icone"]

        if request.FILES.get("imagem_fundo"):
            negocio.imagem_fundo = request.FILES["imagem_fundo"]

        negocio.save()
        messages.success(request, "Dados do negócio atualizados com sucesso!")
        return redirect("dados_negocio")

    return render(request, "barber_grid/dados_negocio.html", {"negocio": negocio})

def is_staff_user(user):
    return user.is_authenticated and user.is_staff

@login_required
def editar_servico(request, servico_id):
    if not _pode_gerenciar_servicos(request.user):
        messages.error(request, "Acesso restrito a profissionais e administradores.")
        return redirect(_destino_apos_login(request.user))

    servico_obj = get_object_or_404(Servico, id=servico_id)
    template_base = _template_base_gestao(request.user)

    if request.method == "POST":
        nome_servico = (request.POST.get("nome_servico") or "").strip()
        duracao_raw = (request.POST.get("duracao_minutos") or "").strip()
        preco_raw = (request.POST.get("preco") or "").strip().replace(",", ".")

        if not nome_servico or not duracao_raw or not preco_raw:
            messages.error(request, "Preencha todos os campos obrigatórios.")
            return render(
                request,
                "barber_grid/editar_servico.html",
                {"servico": servico_obj, "template_base": template_base},
            )

        try:
            duracao_minutos = int(duracao_raw)
            preco = Decimal(preco_raw)
            if duracao_minutos <= 0 or preco < 0:
                raise ValueError("Valores inválidos")
        except (ValueError, TypeError, InvalidOperation):
            messages.error(request, "Informe um preço e uma duração válidos.")
            return render(
                request,
                "barber_grid/editar_servico.html",
                {"servico": servico_obj, "template_base": template_base},
            )

        servico_obj.nome_servico = nome_servico
        servico_obj.duracao_minutos = duracao_minutos
        servico_obj.preco = preco
        if request.FILES.get("imagem"):
            servico_obj.imagem = request.FILES["imagem"]
        servico_obj.save()
        messages.success(request, "Serviço atualizado com sucesso!")
        return redirect("servico")

    return render(
        request,
        "barber_grid/editar_servico.html",
        {"servico": servico_obj, "template_base": template_base},
    )

@login_required
def excluir_servico(request, servico_id):
    if not _pode_gerenciar_servicos(request.user):
        messages.error(request, "Acesso restrito a profissionais e administradores.")
        return redirect(_destino_apos_login(request.user))

    servico_obj = get_object_or_404(Servico, id=servico_id)
    if request.method == "POST":
        servico_obj.delete()
        messages.success(request, "Serviço excluído com sucesso!")
    return redirect("servico")

@login_required
def admin_atualizar_status_agendamento(request, agendamento_id):
    if not request.user.is_staff:
        messages.error(request, "Acesso restrito a administradores.")
        return redirect("inicio")

    if request.method == "POST":
        agendamento = get_object_or_404(Agendamento, id=agendamento_id)
        novo_status = request.POST.get("status")
        status_permitidos = {"confirmado", "cancelado", "concluido", "nao_compareceu"}

        if novo_status not in status_permitidos:
            messages.error(request, "Status inválido.")
            return redirect("painel_admin")

        agendamento.status = novo_status
        agendamento.save(update_fields=["status"])
        messages.success(
            request,
            f"Status atualizado para '{agendamento.get_status_display()}'.",
        )

    return redirect("painel_admin")

from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction


@login_required
def cadastrar_barbeiro(request):
    if not request.user.is_staff:
        messages.error(request, "Acesso restrito a administradores.")
        return redirect("inicio")

    if request.method == "POST":
        acao = request.POST.get("acao", "criar")

        if acao == "criar":
            nome = (request.POST.get("nome") or "").strip()
            username = (request.POST.get("username") or "").strip()
            email = (request.POST.get("email") or "").strip()
            senha = request.POST.get("senha") or ""

            if not nome or not username or not senha:
                messages.error(request, "Preencha nome, usuário e senha.")
                return redirect("cadastrar_barbeiro")

            if User.objects.filter(username__iexact=username).exists():
                messages.error(request, "Já existe um usuário com esse login.")
                return redirect("cadastrar_barbeiro")

            if email and User.objects.filter(email__iexact=email).exists():
                messages.error(request, "Já existe um usuário com esse e-mail.")
                return redirect("cadastrar_barbeiro")

            try:
                validate_password(senha)
            except ValidationError as erro:
                for msg in erro.messages:
                    messages.error(request, msg)
                return redirect("cadastrar_barbeiro")

            with transaction.atomic():
                usuario = User.objects.create_user(
                    username=username,
                    email=email,
                    first_name=nome,
                    password=senha,
                    is_staff=False,
                    is_superuser=False,
                )
                Barbeiro.objects.create(
                    usuario=usuario,
                    nome=nome,
                    ativo=True,
                )

            messages.success(request, f"Barbeiro '{nome}' cadastrado com sucesso!")

        elif acao == "alternar_ativo":
            barbeiro_id = request.POST.get("barbeiro_id")
            barbeiro = get_object_or_404(Barbeiro, id=barbeiro_id)
            barbeiro.ativo = not barbeiro.ativo
            barbeiro.save(update_fields=["ativo"])
            estado = "ativado" if barbeiro.ativo else "desativado"
            messages.success(request, f"Barbeiro '{barbeiro.nome}' {estado}.")

        return redirect("cadastrar_barbeiro")

    barbeiros = Barbeiro.objects.select_related("usuario").all()
    return render(
        request,
        "barber_grid/cadastrar_barbeiro.html",
        {"barbeiros": barbeiros},
    )
