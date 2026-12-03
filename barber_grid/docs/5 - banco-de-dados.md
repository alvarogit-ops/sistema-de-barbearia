# 02. Modelagem de Dados e Regras de Disponibilidade

O modelo relacional foi projetado para garantir integridade transacional e impedir dupla reserva (*double booking*) no mesmo horário.

---

## 1. Entidades Principais (`models.py`)

### `User` (Django Auth estendido ou relacionado via `OneToOneField` com `Perfil`)
- `username` / `email`: Identificador único de login.
- `first_name` / `last_name`: Nome exibido nos agendamentos.
- `is_staff`: Define se o usuário é barbeiro/administrador (`True`) ou cliente (`False`).
- `telefone` (em `Perfil` ou modelo customizado): Contato para confirmação via WhatsApp/ligação.

### `Servico`
- `nome` (`CharField`): Título do serviço (ex.: *Corte Masculino*, *Barba*).
- `descricao` (`TextField`): Detalhamento exibido no card.
- `preco` (`DecimalField`): Valor monetário (`max_digits=8, decimal_places=2`).
- `duracao` (`IntegerField` ou `DurationField`): Tempo estimado em minutos utilizado no cálculo da grade.
- `ativo` (`BooleanField`): Permite ocultar serviços sem apagar o histórico de agendamentos antigos.

### `HorariodeFuncionamento`
- Registro singleton (`id=1`) que governa a abertura da agenda:
  - Dias ativos (`segunda` a `domingo` — `BooleanField`).
  - `hora_abertura` / `hora_fechamento` (`TimeField`).
  - `inicio_intervalo` / `fim_intervalo` (`TimeField`, opcional — bloqueia horários de almoço).

### `DadosNegocio`
- Registro singleton (`id=1`) com informações institucionais:
  - `nome_barbearia`, `endereco`, `telefone`, `instagram`, `descricao_sobre`.

### `Agendamento`
- `cliente` (`ForeignKey` -> `User`, `on_delete=CASCADE`)
- `servico` (`ForeignKey` -> `Servico`, `on_delete=PROTECT`)
- `data` (`DateField`)
- `horario` (`TimeField`)
- `observacoes` (`TextField`, `blank=True, null=True`)
- `status` (`CharField` com choices):
  - `'solicitado'`: Criado pelo cliente, aguardando aceite.
  - `'confirmado'`: Aprovado pelo administrador.
  - `'concluido'`: Atendimento finalizado.
  - `'cancelado'`: Cancelado pelo cliente ou administrador (libera o horário na grade).
- `criado_em` (`DateTimeField`, `auto_now_add=True`)

---

## 2. Integridade e Prevenção de Conflitos

Para impedir que dois clientes reservem o mesmo horário simultaneamente (condição de corrida entre o carregamento da página e o clique em *Confirmar*), o modelo `Agendamento` implementa uma restrição condicional no banco de dados:

```python
class Meta:
    constraints = [
        models.UniqueConstraint(
            fields=['data', 'horario'],
            condition=models.Q(status__in=['solicitado', 'confirmado']),
            name='unico_agendamento_ativo'
        )
    ]
```

Comportamento:
- Enquanto um agendamento estiver `solicitado` ou `confirmado`, o banco rejeita (`IntegrityError`) qualquer tentativa de inserir outro registro para a mesma `data` e `horario`.
- Se o agendamento for alterado para `cancelado`, a constraint deixa de atuar e o horário volta a ficar imediatamente disponível para novos clientes.

---

## 3. Algoritmo de Geração de Horários

1. **Bloqueio de datas passadas:** Datas anteriores a `timezone.localdate()` retornam lista vazia.
2. **Bloqueio de feriados:** Utiliza a biblioteca `holidays.Brazil()` para identificar feriados nacionais na data selecionada.
3. **Verificação do dia da semana:** Consulta `HorariodeFuncionamento.objects.get(id=1)` e verifica se o dia (`weekday()`) está habilitado.
4. **Iteração de slots:** Avança de `hora_abertura` até `hora_fechamento` somando o passo configurado (ex.: intervalos de 30 minutos), ignorando o intervalo de almoço e filtrando horários já ocupados no banco (`status__in=['solicitado', 'confirmado']`). 