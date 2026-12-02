# 01. Arquitetura e Fluxos do Sistema

O **Barber Grid** segue o padrão arquitetural **MVT (Model-View-Template)** do Django, com separação clara entre a interface pública/cliente e o painel administrativo do estabelecimento.

---

## 1. Perfis de Acesso e Segurança

O controle de acesso utiliza o sistema nativo `django.contrib.auth` baseado na flag `is_staff`:

| Perfil | Condição de Autenticação | Rotas Permitidas | Restrições |
| :--- | :--- | :--- | :--- |
| **Visitante** | Não autenticado | `/`, `/login`, `/cadastro`, `/manual` | Não pode reservar horários nem acessar painéis. |
| **Cliente** | `is_authenticated=True` e `is_staff=False` | `/pagina_servicos`, `/agendar/<id>`, `/confirmar-agendamento/<id>`, `/enviado/<id>`, `/usuario_historico`, `/perfil` | Redirecionado automaticamente caso tente acessar rotas `/painel*`. |
| **Administrador** | `is_authenticated=True` e `is_staff=True` | `/painel_admin`, `/painel/confirmar/`, `/painel/servicos/`, `/painel/horarios/`, `/painel/negocio/` | Bloqueado de realizar agendamentos como cliente para evitar conflito de sessão. |

> **Nota para desenvolvedores:** Todas as views administrativas devem utilizar o decorador `@staff_member_required` (ou verificação explícita `if not request.user.is_staff: return redirect(...)`), e views exclusivas de clientes devem validar `if request.user.is_staff: return redirect('painel_admin')`.

---

## 2. Mapa de Rotas Principais (`urls.py`)

### Fluxo do Cliente
- `GET /` — Landing page institucional com serviços em destaque, horários e informações do negócio.
- `GET /pagina_servicos` — Catálogo completo de serviços ativos para seleção.
- `GET /agendar/<int:servico_id>` — Seleção de data e consulta dinâmica dos slots de horários livres.
- `GET, POST /confirmar-agendamento/<int:servico_id>` — Resumo da reserva, inserção de observações e persistência no banco.
- `GET /enviado/<int:agendamento_id>` — Comprovante visual da solicitação criada.
- `GET /usuario_historico` — Histórico dividido em abas (*Próximas* e *Anteriores*) com opção de cancelamento pelo cliente.

### Fluxo do Administrador
- `GET /painel_admin` — Agenda diária/filtrada por data com visualização de todos os agendamentos confirmados e concluídos.
- `GET, POST /painel/confirmar/` — Fila de agendamentos com status `solicitado` aguardando aprovação ou recusa.
- `GET, POST /painel/servicos/` — CRUD completo de serviços (criar, editar, ativar/inativar, excluir).
- `GET, POST /painel/horarios/` — Edição da grade de funcionamento semanal (`HorariodeFuncionamento`).
- `GET, POST /painel/negocio/` — Edição dos metadados da barbearia exibidos no site.

---

## 3. Fluxo de Agendamento (Passo a Passo)

```text
[Cliente seleciona Serviço] 
       │
       ▼
[Escolhe Data no Calendário] ──► Validações: Data >= Hoje? Dia da semana ativo? Não é feriado?
       │
       ▼
[Cálculo de Slots Disponíveis] ──► Gera grade (Abertura até Fechamento - Duração do Serviço)
       │                            e subtrai horários com status ('solicitado', 'confirmado')
       ▼
[Tela de Confirmação] ──► Revalida disponibilidade no POST (proteção contra concorrência)
       │
       ▼
[Gravação no Banco] ──► Status inicial: 'solicitado'
       │
       ▼
[Barbeiro aprova no Painel] ──► Status atualizado para: 'confirmado'
```