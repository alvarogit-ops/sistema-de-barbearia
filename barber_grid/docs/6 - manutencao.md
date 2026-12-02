# 03. Guia de Manutenção, Testes e Evolução

Este documento orienta desenvolvedores responsáveis pela operação contínua, correção de bugs e implementação de novas funcionalidades no **Barber Grid**.

---

## 1. Rotinas de Manutenção e Operação

### Alteração de Modelos (`models.py`)
Sempre que adicionar campos ou alterar constraints:

```bash
python manage.py makemigrations
python manage.py sqlmigrate agendamentos <numero_da_migracao>  # Revisar SQL gerado
python manage.py migrate
```

Atenção: Ao criar novos campos obrigatórios em tabelas já populadas em produção (MySQL), forneça sempre um `default` ou `null=True` para evitar falha na migração.

### Backup do Banco MySQL (Ambiente Docker)

```bash
# Gerar dump completo
docker compose exec db mysqldump -u root -p barber_grid > backup_$(date +%F).sql

# Restaurar dump
docker compose exec -T db mysql -u root -p barber_grid < backup_YYYY-MM-DD.sql
```

### Inspeção de Logs em Produção

```bash
# Logs da aplicação Django/Gunicorn
docker compose logs -f web

# Logs do banco de dados
docker compose logs -f db
```

---

## 2. Checklist de Validação e Qualidade (QA)

Antes de mesclar qualquer Pull Request na branch `main`, execute e valide os cenários críticos:

1. **Isolamento de Permissões:** Garantir que usuários sem `is_staff=True` recebam redirecionamento ao tentar acessar `/painel_admin` ou `/painel/servicos/`.
2. **Propagação de Dados Institucionais:** Alterar o nome ou endereço em `/painel/negocio/` e confirmar que o rodapé/cabeçalho da página inicial (`/`) reflete a alteração sem necessidade de reiniciar o servidor.
3. **Concorrência de Agendamento:** Simular duas requisições `POST` para `/confirmar-agendamento/` com a mesma data e horário; a segunda deve capturar `IntegrityError` graciosamente e exibir a mensagem `"Este horário já está agendado."` sem gerar erro HTTP 500.
4. **CRUD de Serviços:** Verificar que a edição de um serviço atualiza preço/duração corretamente e que mensagens de feedback (Django Messages) não sejam renderizadas em duplicidade nos templates.

---

## 3. Pontos de Extensão (Evolução do Código)

Para evoluir o sistema nas próximas versões, recomenda-se atuar nos seguintes pontos:

- **Suporte a Múltiplos Barbeiros (Multi-profissional):**
  - Criar o modelo `Profissional` vinculado a `User`.
  - Adicionar `ForeignKey(Profissional)` em `Agendamento`.
  - Atualizar `unico_agendamento_ativo` para `fields=['profissional', 'data', 'horario']`.
- **Notificações Automáticas (E-mail / WhatsApp):**
  - Conectar sinais (`post_save` em `Agendamento`) ou tarefas assíncronas (`Celery`/`Redis`) para disparar notificações quando o status mudar de `solicitado` para `confirmado` ou `cancelado`.
- **Bloqueio de Horários Avulsos / Folgas:**
  - Criar um modelo `BloqueioAgenda(data, hora_inicio, hora_fim, motivo)` e incluí-lo na subtração de slots disponíveis na view de agendamento.
- **Relatórios Financeiros no Painel:**
  - Agregar `Sum('servico__preco')` filtrando `Agendamento.objects.filter(status='concluido')` por período mensal/semanal em `/painel_admin`.