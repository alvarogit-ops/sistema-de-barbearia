from django.db import models
from django.contrib.auth.models import User
from django.conf import settings


# Create your models here.


class Servico(models.Model):
    nome_servico = models.CharField(max_length=80)

    preco = models.DecimalField(
        max_digits=10,
        decimal_places=2,
    )

    duracao_minutos = models.PositiveIntegerField(
        verbose_name='Duração estimada (minutos)',
    )

    imagem = models.ImageField(
        upload_to='servicos/',
        blank=True,
        null=True
    )

    ativo = models.BooleanField(default=True)

    class Meta:
        ordering = ['nome_servico']

    def __str__(self):
        return self.nome_servico


class Cliente(models.Model):
    usuario = models.OneToOneField(User, on_delete=models.CASCADE)
    telefone = models.CharField(max_length=15)
    foto_perfil = models.ImageField(
        upload_to="fotos_perfil/",
        blank=True,
        null=True
    )


DIA_DA_SEMANA_CHOICES = [
    (0, 'Segunda-Feira'),
    (1, 'Terça-Feira'),
    (2, 'Quarta-Feira'),
    (3, 'Quinta-Feira'),
    (4, 'Sexta-Feira'),
    (5, 'Sábado'),
    (6, 'Domingo'),
]

DIAS_FERIADO = [
    (1, 1),    # Confraternização Universal
    (4, 21),   # Tiradentes
    (5, 1),    # Dia do Trabalho
    (9, 7),    # Independência do Brasil
    (11, 2),   # Finados
    (11, 15),  # Proclamação da República
    (11, 20),  # Dia Nacional de Zumbi e da Consciência Negra
    (12, 25),  # Natal
]

STATUS_CHOICES = [
    ('solicitado', 'Solicitado'),
    ('confirmado', 'Confirmado'),
    ('cancelado', 'Cancelado'),
    ('concluido', 'Concluído'),
    ('nao_compareceu', 'Não compareceu'),
]


class HorariodeFuncionamento(models.Model):
    dia_inicio = models.PositiveSmallIntegerField(choices=DIA_DA_SEMANA_CHOICES)
    dia_fim = models.PositiveSmallIntegerField(choices=DIA_DA_SEMANA_CHOICES)
    horario_inicio = models.TimeField()
    horario_fim = models.TimeField()
    almoco_inicio = models.TimeField(null=True, blank=True)
    almoco_fim = models.TimeField(null=True, blank=True)

    def __str__(self):
        return (
            f"{self.get_dia_inicio_display()} a {self.get_dia_fim_display()} "
            f"({self.horario_inicio.strftime('%H:%M')} - {self.horario_fim.strftime('%H:%M')})"
        )


class BloqueioHorario(models.Model):
    data_inicio = models.DateField()
    data_fim = models.DateField()
    horario_inicio = models.TimeField(null=True, blank=True)
    horario_fim = models.TimeField(null=True, blank=True)
    motivo = models.CharField(max_length=50, blank=True)

    class Meta:
        ordering = ["data_inicio", "horario_inicio"]

    def __str__(self):
        return f"{self.data_inicio} a {self.data_fim} - {self.motivo or 'Bloqueio'}"


class Agendamento(models.Model):

    @property
    def nome_profissional(self):
        if self.barbeiro:
            if getattr(self.barbeiro, "nome", None):
                return self.barbeiro.nome
            if getattr(self.barbeiro, "usuario", None):
                return (
                    self.barbeiro.usuario.get_full_name().strip()
                    or self.barbeiro.usuario.username
                )
        return "Profissional"
    cliente = models.ForeignKey(
        Cliente,
        on_delete=models.CASCADE
    )

    servico = models.ForeignKey(
        Servico,
        on_delete=models.CASCADE
    )

    data = models.DateField()

    horario = models.TimeField()

    observacoes = models.TextField(blank=True, default="")

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='solicitado')

    def __str__(self):
        return f"{self.cliente} - {self.servico} - {self.data} {self.horario}"

    barbeiro = models.ForeignKey(
    "Barbeiro",
    on_delete=models.SET_NULL,
    null=True,
    blank=True,
    related_name="agendamentos",
)
    @property
    def nome_barbeiro_exibicao(self):
        if self.barbeiro:
            if getattr(self.barbeiro, "nome", None):
                return self.barbeiro.nome.strip()
            usuario = getattr(self.barbeiro, "usuario", None)
            if usuario:
                nome_user = (usuario.get_full_name() or usuario.first_name or usuario.username or "").strip()
                if nome_user:
                    return nome_user
        return "Profissional"

    class Meta:
        constraints = [
            models.UniqueConstraint(
    fields=["barbeiro", "data", "horario"],
    condition=~models.Q(status="cancelado"),
    name="unico_agendamento_ativo"
)
        ]


class DadosNegocio(models.Model):
    nome = models.CharField(max_length=100, default="Barber Grid")
    descricao = models.TextField(blank=True, default="")
    telefone = models.CharField(max_length=30, blank=True, default="")
    endereco = models.CharField(max_length=200, blank=True, default="")
    imagem_titulo = models.ImageField(upload_to="negocio/", blank=True, null=True)
    logo = models.ImageField(upload_to="negocio/", blank=True, null=True)
    icone = models.ImageField(upload_to="negocio/", blank=True, null=True)
    imagem_fundo = models.ImageField(upload_to="negocio/", blank=True, null=True)

    def __str__(self):
        return self.nome

class Barbeiro(models.Model):
    nome = models.CharField(max_length=120)
    ativo = models.BooleanField(default=True)
    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="perfil_barbeiro",
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nome", "id"]

    def __str__(self):
        return self.nome
