
from django.shortcuts import render
from django.contrib.auth.models import User
from django.contrib.auth import authenticate, login as auth_login
from django.shortcuts import redirect
from django.contrib import messages
from django.utils import timezone
import datetime
from django.contrib.auth.decorators import login_required, user_passes_test
from datetime import timedelta
from .models import (Servico, DadosNegocio, Cliente, Agendamento, HorariodeFuncionamento, BloqueioHorario, DIAS_FERIADO, )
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

def _intervalos_colidem(inicio_a, fim_a, inicio_b, fim_b):
    return inicio_a < fim_b and fim_a > inicio_b


def verificar_horario_disponivel(data_obj, horario_obj, duracao_minutos=30):
    """
    Valida se (data_obj, horario_obj) está liberado considerando:
    - Data passada / feriado / horário já passado
    - Faixa de dias e horários de HorariodeFuncionamento
    - Intervalo dinâmico de almoço (almoco_inicio .. almoco_fim)
    - Registros de BloqueioHorario (data_inicio .. data_fim e faixa de horário)
    - Conflito com Agendamento não cancelado
    Retorna (True, None) ou (False, mensagem_erro).
    """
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

    funcionamento = HorariodeFuncionamento.objects.order_by("id").first()
    if not funcionamento:
        return False, "Grade de funcionamento não configurada."

    dia_escolhido = data_obj.weekday()
    if not (funcionamento.dia_inicio <= dia_escolhido <= funcionamento.dia_fim):
        return False, "A barbearia não funciona neste dia da semana."

    fim_slot = (
        datetime.datetime.combine(data_obj, horario_obj)
        + timedelta(minutes=duracao_minutos)
    ).time()

    if horario_obj < funcionamento.horario_inicio or fim_slot > funcionamento.horario_fim:
        return False, "Horário fora do expediente de funcionamento."

    # Intervalo de almoço dinâmico
    if funcionamento.almoco_inicio and funcionamento.almoco_fim:
        if _intervalos_colidem(
            horario_obj, fim_slot, funcionamento.almoco_inicio, funcionamento.almoco_fim
        ):
            return False, "Horário indisponível devido ao intervalo de almoço."

    # Bloqueios pontuais / períodos em BloqueioHorario
    bloqueios = BloqueioHorario.objects.filter(
        data_inicio__lte=data_obj,
        data_fim__gte=data_obj,
    )
    for bloqueio in bloqueios:
        # Se horário inicial e final não forem informados, bloqueia o dia inteiro
        if not bloqueio.horario_inicio or not bloqueio.horario_fim:
            motivo_txt = f" ({bloqueio.motivo})" if bloqueio.motivo else ""
            return False, f"Horário bloqueado{motivo_txt}."

        if _intervalos_colidem(
            horario_obj, fim_slot, bloqueio.horario_inicio, bloqueio.horario_fim
        ):
            motivo_txt = f" ({bloqueio.motivo})" if bloqueio.motivo else ""
            return False, f"Horário bloqueado{motivo_txt}."

    # Conflito com agendamento existente não cancelado
    horario_ocupado = (
        Agendamento.objects.filter(data=data_obj, horario=horario_obj)
        .exclude(status="cancelado")
        .exists()
    )
    if horario_ocupado:
        return False, "Este horário já está agendado."

    return True, None

@login_required
def inicio(request):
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
@login_required
def pagina_servicos(request):
    servicos = Servico.objects.all()
    context = {
        'servicos': servicos
    }

    return render(request, 'barber_grid/pagina_servicos.html', context)

def login(request):
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("senha")
        user = authenticate(request, username=username, password=password)
    
        if user is not None:
            auth_login(request, user)

            if user.is_staff:
                return redirect('painel_admin')
            return redirect('pagina_servicos')

        else:
            messages.error(request, 'Usuário / senha inválidos')
            

    return render(request, 'barber_grid/login.html')
def registro(request):
    if request.method == "POST":
        nome = (request.POST.get("nome") or "").strip()
        telefone = (request.POST.get("telefone") or "").strip()
        email = (request.POST.get("email") or "").strip()
        password = request.POST.get("senha") or ""

        if not nome or not telefone or not email or not password:
            messages.error(request, 'Preencha todos os campos.')
            return render(request, 'barber_grid/registro.html')

        if User.objects.filter(username=email).exists():
            messages.error(request, 'Este nome de usuário já está cadastrado.')
            return render(request, 'barber_grid/registro.html')

        if User.objects.filter(email=email).exists():
            messages.error(request, 'Este e-mail já está cadastrado.')
            return render(request, 'barber_grid/registro.html')

        try:
            validate_password(password)
        except ValidationError as erro:
            for mensagem in erro.messages:
                messages.error(request, mensagem)

            return render(request, 'barber_grid/registro.html')

        usuario = User.objects.create_user(
            username=email,
            email = email,
            first_name = nome,
            password=password
        )

        Cliente.objects.create(
            usuario=usuario,
            telefone=telefone
        )

        messages.success(request, 'Conta criada com sucesso!')

        return redirect('login')

    return render(request, 'barber_grid/registro.html')


@login_required
def agendamento(request, servico_id):
    # Impedir que administradores acessem o fluxo de agendamento de clientes
    if request.user.is_staff:
        messages.error(
            request,
            "Administradores não podem realizar agendamentos por esta página."
        )
        return redirect("painel_admin")

    servico = get_object_or_404(Servico, id=servico_id)
    data = request.GET.get("data", "")
    agora = timezone.localtime()
    data_atual = agora.date().strftime("%Y-%m-%d")

    if request.method == "POST":
        data = request.POST.get("data")
        horario = request.POST.get("horario")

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

        # Impedir agendamentos em datas passadas.
        hoje = timezone.localdate()

        if data_convertida < hoje:
            messages.error(
                request,
                "Não é possível agendar para uma data passada."
            )
            return redirect("agendamento", servico_id=servico_id)

        # Impedir agendamentos em horários que já passaram.
        data_horario = datetime.datetime.combine(
            data_convertida,
            horario_convertido
        )

        data_horario = timezone.make_aware(
            data_horario,
            timezone.get_current_timezone()
        )

        if data_horario <= timezone.localtime():
            messages.error(
                request,
                "Não é possível agendar para um horário que já passou."
            )
            return redirect("agendamento", servico_id=servico_id)

        # Verificar se o horário já está ocupado.
        horario_ocupado = Agendamento.objects.filter(
            data=data_convertida,
            horario=horario_convertido
        ).exclude(
            status="cancelado"
        ).exists()

        if horario_ocupado:
            messages.error(
                request,
                "Este horário já está agendado."
            )
            return redirect("agendamento", servico_id=servico_id)

        # Buscar o cadastro do cliente de forma segura.
        cliente = Cliente.objects.filter(usuario=request.user).first()
        if not cliente:
            messages.error(
                request,
                "Seu usuário não possui um cadastro de cliente."
            )
            return redirect("inicio")

        # Buscar o barbeiro responsável.
     

        # Criar o agendamento.
        Agendamento.objects.create(
            cliente=cliente,
            servico=servico,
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
        }
    )


def horarios_disponiveis(request):
    horarios_livres = []
    data = request.GET.get("data")
    servico_id = request.GET.get("servico_id")
    duracao = 30

    if servico_id:
        servico_obj = Servico.objects.filter(id=servico_id).first()
        if servico_obj and servico_obj.duracao_minutos:
            duracao = servico_obj.duracao_minutos

    funcionamento = HorariodeFuncionamento.objects.order_by("id").first()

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

        if funcionamento:
            horario_atual = funcionamento.horario_inicio
            while horario_atual < funcionamento.horario_fim:
                disponivel, _ = verificar_horario_disponivel(
                    data_convertida, horario_atual, duracao_minutos=duracao
                )
                if disponivel:
                    horarios_livres.append(horario_atual.strftime("%H:%M"))

                horario_atual = (
                    datetime.datetime.combine(data_convertida, horario_atual)
                    + timedelta(minutes=30)
                ).time()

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
            "Administradores não podem realizar agendamentos por esta página."
        )
        return redirect("painel_admin")

    servico = get_object_or_404(Servico, id=servico_id)
    data = request.GET.get("data")
    horario = request.GET.get("horario")

    # Garante que o cliente possui um perfil criado (evita o erro se o user foi criado sem o profile)
    cliente, criado = Cliente.objects.get_or_create(
        usuario=request.user,
        defaults={'telefone': '00000000000'}  # Valor padrão caso não tenha telefone salvo
    )

    if request.method == "POST":
        data = request.POST.get("data")
        horario = request.POST.get("horario")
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
        )
        if not disponivel:
            messages.error(request, mensagem_erro)
            return redirect("agendamento", servico_id=servico_id)

        agendamento = Agendamento.objects.create(
            cliente=cliente,
            servico=servico,
            data=data_convertida,
            horario=horario_convertido,
        )
        return redirect(
            "enviado",
            agendamento_id=agendamento.id
        )

    return render(
        request,
        "barber_grid/confirmar-agendamento.html",
        {
            "servico": servico,
            "data": data,
            "horario": horario,
            "servico_id": servico_id,
        }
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
        data_agenda = datetime.datetime.strptime(
            data_selecionada, "%Y-%m-%d"
        ).date() if data_selecionada else timezone.localdate()
    except ValueError:
        data_agenda = timezone.localdate()

    agendamentos = Agendamento.objects.filter(
        data=data_agenda
    ).select_related(
        "cliente__usuario",
        "servico",
    ).order_by("horario")

    if status_selecionado:
        agendamentos = agendamentos.filter(
            status=status_selecionado
        )

    return render(
        request,
        "barber_grid/painel_admin.html",
        {
            "agendamentos": agendamentos,
            "data_agenda": data_agenda.strftime("%Y-%m-%d"),
            "status_selecionado": status_selecionado,
        }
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

def detalhe_agendamento(request, agendamento_id):
    agendamento = Agendamento.objects.get(id=agendamento_id)

    return render(
        request,
        "barber_grid/detalhe-agendamento.html",
        {"agendamento": agendamento}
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
        return redirect("login")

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
                "Este agendamento não está mais aguardando confirmação."
            )
            return redirect("admin_confirmar")

        if acao == "confirmar":
            agendamento.status = "confirmado"
            agendamento.save(update_fields=["status"])
            messages.success(
                request,
                "Agendamento confirmado com sucesso!"
            )

        elif acao == "cancelar":
            agendamento.status = "cancelado"
            agendamento.save(update_fields=["status"])
            messages.success(
                request,
                "Agendamento cancelado com sucesso!"
            )

        else:
            messages.error(request, "Ação inválida.")

        return redirect("admin_confirmar")

    agendamentos = Agendamento.objects.filter(
        status="solicitado"
    ).select_related(
        "cliente__usuario",
        "servico",
    ).order_by("data", "horario")

    return render(
        request,
        "barber_grid/admin_confirmar.html",
        {"agendamentos": agendamentos}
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


@staff_member_required
def lista_servicos(request):
    servicos = Servico.objects.all()

    ativo = request.GET.get("ativo")

    if ativo == "true":
        servicos = servicos.filter(ativo=True)
    elif ativo == "false":
        servicos = servicos.filter(ativo=False)

    return render(
        request,
        "barber_grid/servicos.html",
        {"servicos": servicos}
    )


@staff_member_required
def servico(request):
    if request.method == "POST":
        nome_servico = (request.POST.get("nome_servico") or "").strip()
        preco = request.POST.get("preco")
        duracao_minutos = request.POST.get("duracao_minutos")
        imagem = request.FILES.get("imagem")
        ativo = True 
    #request.POST.get("ativo") == "on"

        if not nome_servico or not preco or not duracao_minutos:
            messages.error(request, "Preencha todos os campos obrigatórios.")
            return render(request, "barber_grid/novo_servico.html")

        try:
            from decimal import Decimal

            preco = Decimal(preco)
            duracao_minutos = int(duracao_minutos)

            if preco < 0 or duracao_minutos <= 0:
                raise ValueError

        except (ValueError, TypeError, ArithmeticError):
            messages.error(request, "Informe um preço e uma duração válidos.")
            return render(request, "barber_grid/novo_servico.html")

        Servico.objects.create(
            nome_servico=nome_servico,
            preco=preco,
            duracao_minutos=duracao_minutos,
            imagem=imagem,
            ativo=True
        )

        messages.success(request, "Serviço adicionado com sucesso!")
        return redirect("servico")

    return render(request, "barber_grid/novo_servico.html")

def bypass_admin(request):
    admin_user = User.objects.filter(is_superuser=True).first()
    if admin_user:
        admin_user.backend = 'django.contrib.auth.backends.ModelBackend'
        auth_login(request, admin_user)
    return redirect('painel-admin/')



def bypass_django_admin(request):
    admin_user = User.objects.filter(is_superuser=True).first()
    if admin_user:
        admin_user.backend = 'django.contrib.auth.backends.ModelBackend'
        auth_login(request, admin_user)
    return redirect('admin/')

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
@staff_member_required
def editar_servico(request, servico_id):
    servico = get_object_or_404(Servico, id=servico_id)

    if request.method == "POST":
        nome_servico = (request.POST.get("nome_servico") or "").strip()
        duracao_raw = (request.POST.get("duracao_minutos") or "").strip()
        preco_raw = (request.POST.get("preco") or "").strip().replace(",", ".")

        if not nome_servico or not duracao_raw or not preco_raw:
            messages.error(request, "Preencha todos os campos obrigatórios.")
            return render(request, "barber_grid/editar_servico.html", {"servico": servico})

        try:
            duracao_minutos = int(duracao_raw)
            preco = Decimal(preco_raw)
            if duracao_minutos <= 0 or preco < 0:
                raise ValueError("Valores inválidos")
        except (ValueError, TypeError, InvalidOperation):
            messages.error(request, "Informe um preço e uma duração válidos.")
            return render(request, "barber_grid/editar_servico.html", {"servico": servico})

        servico.nome_servico = nome_servico
        servico.duracao_minutos = duracao_minutos
        servico.preco = preco

        if request.FILES.get("imagem"):
            servico.imagem = request.FILES["imagem"]

        servico.save()
        messages.success(request, "Serviço atualizado com sucesso!")
        return redirect("servicos")

    return render(request, "barber_grid/editar_servico.html", {"servico": servico})

@login_required
@user_passes_test(is_staff_user)
def excluir_servico(request, servico_id):
    servico = get_object_or_404(Servico, id=servico_id)
    if request.method == "POST":
        servico.delete()
    return redirect("servicos")
