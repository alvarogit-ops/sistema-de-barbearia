<div align="center">

# 💈 Barber Grid

**Sistema web para consulta de serviços e agendamento de horários em uma barbearia.**

[![Python](https://img.shields.io/badge/Python-3.14-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-6.1-092E20?style=for-the-badge&logo=django&logoColor=white)](https://www.djangoproject.com/)
[![Bootstrap](https://img.shields.io/badge/Bootstrap-5.3%20%2F%205.3.8-7952B3?style=for-the-badge&logo=bootstrap&logoColor=white)](https://getbootstrap.com/)
[![JavaScript](https://img.shields.io/badge/JavaScript-ES6%2B-F7DF1E?style=for-the-badge&logo=javascript&logoColor=black)](https://developer.mozilla.org/en-US/docs/Web/JavaScript)
[![MySQL](https://img.shields.io/badge/MySQL-8.4-4479A1?style=for-the-badge&logo=mysql&logoColor=white)](https://www.mysql.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-750014?style=for-the-badge)](https://opensource.org/licenses/MIT)

<br>

[📋 Sobre](#-sobre-o-projeto) •
[🚀 Funcionalidades](#-funcionalidades) •
[🛠️ Tecnologias](#️-tecnologias-utilizadas) •
[🏗️ Arquitetura](#️-arquitetura-mvt) •
[⚙️ Como executar](#️-como-executar-o-projeto) •
[🐳 Docker](#-execução-via-docker-produção--vm-linux) •
[🗺️ Roadmap](#️-roadmap) •
[📚 Documentação](#-documentação--links)

<br>

</div>

---

## 📋 Sobre o projeto

O **Barber Grid** é um sistema de agendamento e gestão para barbearias desenvolvido com **Django 6.1**. A plataforma atende clientes, profissionais (barbeiros) e administradores em fluxos separados: o cliente navega pelos serviços, escolhe profissional, data e horário livre e acompanha suas reservas; o barbeiro gerencia a própria agenda e confirma atendimentos; o administrador configura serviços, equipe, horários, bloqueios e dados do negócio.

O projeto segue o padrão **MVT (Model-View-Template)** do Django, com validações de disponibilidade no backend, suporte a **múltiplos barbeiros** e uma restrição condicional no banco de dados (`unico_agendamento_ativo`) sobre `(barbeiro, data, horario)` para agendamentos não cancelados.

> **Status:** em desenvolvimento ativo. Há diferenças pontuais entre a documentação interna (`barber_grid/docs/`), a suíte de testes (`barber_grid/tests.py`) e a implementação atual — veja [Observações e pendências](#️-roadmap).

---

## 🚀 Funcionalidades

### 👤 Área do cliente e landing page

- **Landing page pública (`/`):** apresentação do negócio, consulta de horários livres do dia no widget interativo e acesso rápido ao catálogo.
- **Cadastro e login:** registro com nome, telefone, e-mail e senha; login por e-mail ou usuário.
- **Catálogo de serviços:** cards com imagem, preço e duração estimada, com ações de editar/apagar visíveis para *staff*.
- **Agendamento:** seleção de profissional (com fallback para profissional padrão), data (com navegação anterior/próximo e bloqueio de feriados fixos no frontend), consulta assíncrona (`fetch`) em `/horarios-disponiveis/`, confirmação com campo de **observações** (até 500 caracteres) e tela de comprovante (`/enviado/<id>/`).
- **Minhas reservas:** abas *Próximas* e *Histórico*, estados (`Solicitado`, `Confirmado`, `Cancelado`, `Concluído`, `Não compareceu`), tela de detalhes e **cancelamento assíncrono** via `fetch`.
- **Perfil e senha:** edição de nome, e-mail, telefone e foto de perfil; alteração de senha e recuperação por código de sessão/e-mail (`/esqueci-senha/`, `/verificar-email/`).
- **Identidade visual:** tema escuro com acento dourado (`theme-gold.css`, `landing.css`, `inicio.css`, `servicos.css`, `login.css`) e suporte a imagens customizadas do negócio.

### 💈 Área do barbeiro (profissional)

- **Minha agenda (`/painel/barbeiro/`):** filtro por data e status, confirmação de solicitações (`confirmado`) e marcação de `concluido` ou `nao_compareceu`.
- **A confirmar (`/painel/barbeiro/a-confirmar/`):** fila de solicitações pendentes com identificação de itens expirados e ações de confirmar/cancelar.
- **Serviços e senha:** acesso à gestão de serviços e alteração de senha.

### 🛡️ Painel administrativo

- **Agenda do dia (`/painel_admin` e `/admin/painel/`):** visualização filtrável por data e status com observações e profissional vinculado.
- **A confirmar (`/painel/confirmar/`):** aprovação ou cancelamento de agendamentos pendentes.
- **Cadastros:**
  - **Serviços (`/painel/servicos/`, `/painel/servicos/novo/`, `/servicos/<id>/editar/`, `/servicos/<id>/excluir/`):** CRUD e filtro por ativo/inativo.
  - **Barbeiros (`/painel/barbeiros/`):** criação de conta de acesso, vinculação ao perfil `Barbeiro` e ativação/desativação.
  - **Dados do negócio (`/painel/dados-negocio/`):** nome, descrição, telefone/WhatsApp, endereço, logo, imagem do título, ícone (favicon) e imagem de fundo.
  - **Horários e bloqueios (`/painel/horarios-bloqueios/`):** grade semanal (`dia_inicio`, `dia_fim`, expediente e intervalo de almoço) e bloqueios pontuais por data/horário.
- **Perfil e senha do admin:** edição de dados/foto e alteração de senha, além do **Django Admin** (`/admin/`).

---

## 🛠️ Tecnologias utilizadas

| Tecnologia | Função / utilização |
|---|---|
| 🐍 **Python 3.10+ / 3.14** | Linguagem principal (`python:3.14-slim` no `dockerfile`) |
| 🟢 **Django 6.1** | Framework web (rotas, ORM, autenticação, MVT) |
| 🚀 **Gunicorn** | Servidor WSGI em produção (`>=26.0` em `requirements-prod.txt`) |
| 🖼️ **Pillow** | Processamento e upload de imagens (serviços, perfis e negócio) |
| 🌐 **HTML5 / CSS3** | Estrutura semântica e temas visuais (`theme-gold.css` e folhas por página) |
| 🟣 **Bootstrap 5.3 / 5.3.8 + Icons** | Componentes responsivos, modais, abas e ícones |
| 🟨 **JavaScript (ES6+)** | Busca de horários, navegação de datas, pré-visualização de imagem e cancelamento AJAX |
| 🗃️ **SQLite / MySQL 8.4** | SQLite por omissão local; MySQL 8.4 (`mysqlclient>=2.3`) quando `DB_ENGINE=mysql` |
| 🐳 **Docker & Nginx** | `docker-compose.yml` com `db` (MySQL 8.4), `web` (Gunicorn) e `nginx` (`nginx:alpine`) |
| 🔧 **Git & GitHub** | Controle de versão |

---

## 🏗️ Arquitetura (MVT)

```text
               ┌────────────────────────────────────────┐
               │         Navegador / Nginx (8080)       │
               └───────────────────┬────────────────────┘
                                   │  HTTP Request (/static, /media, /)
                                   ▼
                       ┌───────────────────────┐
                       │  URL Router (urls.py) │
                       └───────────┬───────────┘
                                   │
                                   ▼
                       ┌───────────────────────┐
                       │   Views (views.py)    │
                       └─────┬───────────┬─────┘
                             │           │
            Consulta / Salva │           │ Renderiza + context_processors
                             ▼           ▼
┌──────────────────────────────┐   ┌──────────────────────────────┐
│     Models (models.py)       │   │   Templates (HTML/CSS/JS)    │
│ (Barbeiro, Agendamento...)   │   │ (base, base_admin, barbeiro) │
└──────────────────────────────┘   └──────────────────────────────┘
```

---

## 🗃️ Modelos principais

- **`Servico`**: `nome_servico`, `preco`, `duracao_minutos`, `imagem` e `ativo`.
- **`Cliente`**: vinculado ao `User` (`OneToOneField` via `usuario`), com `telefone` e `foto_perfil`.
- **`Barbeiro`**: `nome`, `ativo`, `usuario` (`OneToOneField` opcional para `AUTH_USER_MODEL`) e `criado_em`.
- **`HorariodeFuncionamento`**: `dia_inicio`, `dia_fim`, `horario_inicio`, `horario_fim`, `almoco_inicio` e `almoco_fim`.
- **`BloqueioHorario`**: `data_inicio`, `data_fim`, `horario_inicio`, `horario_fim` e `motivo`.
- **`DadosNegocio`**: `nome`, `descricao`, `telefone`, `endereco`, `imagem_titulo`, `logo`, `icone` e `imagem_fundo` (exposto globalmente via `dados_negocio_context`).
- **`Agendamento`**: conecta `cliente`, `servico`, `barbeiro` (`ForeignKey` para `Barbeiro`, `on_delete=SET_NULL`), `data`, `horario`, `observacoes` e `status` (`solicitado`, `confirmado`, `cancelado`, `concluido`, `nao_compareceu`). Possui a restrição `UniqueConstraint` condicional `unico_agendamento_ativo` em `("barbeiro", "data", "horario")` para registros com `status != "cancelado"`.

---

## 🔗 Principais rotas

| Rota | Descrição | Acesso |
| --- | --- | --- |
| `/` | Landing page (deslogado) / Início e próxima reserva (logado) | Público / Logado |
| `/login`, `/registro` | Autenticação e registo | Público |
| `/verificar-email/` | Validação de código de verificação em sessão | Público |
| `/esqueci-senha/`, `/esqueci-senha/ajax/` | Solicitação de recuperação de senha | Público |
| `/redefinir-senha/<uidb64>/<token>/` | Redefinição de senha via link | Público |
| `/pagina_servicos`, `/servicos/` | Catálogo de serviços | Logado |
| `/agendamento/<servico_id>/` | Escolha de profissional, data e horário | Logado |
| `/horarios-disponiveis/` | JSON com horários livres | Público |
| `/confirmar-agendamento/<servico_id>` | Confirmação e observações | Logado |
| `/enviado/<agendamento_id>` | Comprovante da solicitação | Logado |
| `/usuario_historico` | Minhas reservas (*Próximas* e *Histórico*) | Logado |
| `/detalhe-agendamento/<id>/`, `/cancelar-agendamento/<id>/` | Detalhes e cancelamento | Logado |
| `/editar-perfil/`, `/alterar-senha/` | Perfil e senha do cliente | Logado |
| `/painel_admin`, `/admin/painel/` | Agenda do dia (admin) | Admin |
| `/painel/confirmar/` | Agendamentos a confirmar (admin) | Admin |
| `/painel/dados-negocio/` | Dados da barbearia | Admin |
| `/painel/horarios-bloqueios/` | Grade semanal, almoço e bloqueios | Admin |
| `/painel/barbeiros/` | Cadastro e ativação de barbeiros | Admin |
| `/painel/servicos/`, `/painel/servicos/novo/` | Listagem e criação de serviços | Admin / Staff |
| `/servicos/<id>/editar/`, `/servicos/<id>/excluir/` | Edição e exclusão de serviços | Admin / Staff |
| `/painel/barbeiro/`, `/painel/barbeiro/a-confirmar/` | Agenda e confirmações do barbeiro | Barbeiro |
| `/editar-perfil-admin/`, `/painel/alterar-senha/` | Perfil e senha do admin | Admin |

---

## 📁 Estrutura do projeto

```text
alvarogit-ops-sistema-de-barbearia/
├── .env.exemplo
├── .gitignore
├── docker-compose.yml
├── dockerfile
├── entrypoint.sh
├── manage.py
├── README.MD
├── requirements.txt
├── requirements-prod.txt
│
├── config/
│   ├── __init__.py
│   ├── asgi.py
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
│
├── barber_grid/
│   ├── __init__.py
│   ├── admin.py
│   ├── apps.py
│   ├── context_processors.py
│   ├── models.py
│   ├── tests.py
│   ├── urls.py
│   ├── utils_verificacao.py
│   ├── verificacao.py
│   │
│   ├── migrations/
│   │   ├── 0001_initial.py
│   │   ├── 0002_dadosnegocio_alter_bloqueiohorario_options_and_more.py
│   │   ├── 0003_agendamento_observacoes_dadosnegocio_endereco_and_more.py
│   │   ├── 0004_barbeiro_alter_agendamento_barbeiro.py
│   │   └── 0005_remove_agendamento_unico_agendamento_ativo_and_more.py
│   │
│   ├── static/
│   │   ├── css/
│   │   │   ├── inicio.css
│   │   │   ├── landing.css
│   │   │   ├── login.css
│   │   │   ├── servicos.css
│   │   │   └── theme-gold.css
│   │   └── js/
│   │       └── script.js
│   │
│   ├── templates/
│   │   └── barber_grid/
│   │       ├── base.html
│   │       ├── base_admin.html
│   │       ├── base_barbeiro.html
│   │       ├── cadastrar_barbeiro.html
│   │       ├── painel_barbeiro.html
│   │       ├── barbeiro_confirmar.html
│   │       ├── gerenciar_horarios_bloqueios.html
│   │       └── ... (demais telas de auth, serviços, agenda e perfil)
│   │
│   └── docs/
│       ├── 1 - análise de requisitos/
│       ├── 3 - manual do usuario/
│       │   └── index.html
│       ├── 4 - arquitetura.md
│       ├── 5 - banco-de-dados.md
│       └── 6 - manutencao.md
│
├── media/
│   └── servicos/
│
├── nginx/
│   ├── .dockerignore
│   └── nginx.conf
│
└── staticfiles/                # Gerado pelo collectstatic
```

---

## ⚙️ Como executar o projeto

### Pré-requisitos

- **Python 3.10+** (compatível com o ambiente local; imagem Docker em `python:3.14-slim`)
- **Git**

### 1. Clonar o repositório e criar o ambiente virtual

```bash
git clone [https://github.com/alvarogit-ops/sistema-de-barbearia.git](https://github.com/alvarogit-ops/sistema-de-barbearia.git)
cd sistema-de-barbearia
```

**Linux / macOS:**

```bash
python3 -m venv venv
source venv/bin/activate
```

**Windows (PowerShell):**

```bash
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 2. Instalar dependências

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Configurar variáveis de ambiente

Crie um arquivo `.env` na raiz (baseado em `.env.exemplo`). Em `config/settings.py`, o banco só alterna para MySQL quando `DB_ENGINE=mysql`; fora disso, usa **SQLite** (`db.sqlite3`):

```env
DEBUG=True
SECRET_KEY=sua-chave-secreta-django-aqui
ALLOWED_HOSTS=127.0.0.1,localhost

# Para usar MySQL em vez de SQLite:
# DB_ENGINE=mysql
# DB_HOST=127.0.0.1
# DB_NAME=barber_grid
# DB_USER=barber_user
# DB_PASSWORD=senha_segura

# E-mail (SMTP Gmail)
EMAIL_HOST_USER=seu-email@gmail.com
EMAIL_HOST_PASSWORD=sua-senha-de-app-de-16-letras
DEFAULT_FROM_EMAIL="Barber Grid <seu-email@gmail.com>"
```

### 4. Preparar o banco de dados e criar administrador

```bash
python manage.py migrate
python manage.py createsuperuser
```

### 5. Configuração inicial obrigatória (Seed)

Com o superusuário criado, acesse `/admin` ou os painéis administrativos e cadastre:

1. **Horário de funcionamento:** dias inicial e final, expediente e intervalo de almoço (`gerenciar_horarios_bloqueios` ou `/admin/`).
2. **Dados do negócio:** nome, descrição, telefone, endereço e imagens (`painel/dados-negocio/`).
3. **Barbeiros:** contas e perfis profissionais (`painel/barbeiros/`).
4. **Serviços:** nome, preço, duração em minutos, imagem e status ativo.

### 6. Executar o servidor de desenvolvimento

```bash
python manage.py runserver
```

Acesse **http://127.0.0.1:8000/**.

### Observações sobre a configuração

- Fuso horário configurado: `America/Recife`; idioma: `pt-br`.
- `EMAIL_BACKEND` está configurado para `smtp.EmailBackend` (`smtp.gmail.com`, porta `587`, TLS) em `config/settings.py`.
- `CSRF_TRUSTED_ORIGINS` inclui `http://barbergrid.chilecentral.cloudapp.azure.com` e `https://barbergrid.chilecentral.cloudapp.azure.com`.

---

## 🐳 Execução via Docker (Produção / VM Linux)

O `docker-compose.yml` orquestra `db` (`mysql:8.4` com healthcheck), `web` (build do `dockerfile` na porta `8000` com `entrypoint.sh`) e `nginx` (`nginx:alpine` exposto em `127.0.0.1:8080:80`).

```bash
# Subir os containers em background
docker compose up -d --build

# Acompanhar logs da aplicação e do banco
docker compose logs -f web db

# Criar superusuário no container web
docker compose exec web python manage.py createsuperuser
```

O `entrypoint.sh` executa `python manage.py migrate --noinput`, `python manage.py collectstatic --noinput` e inicia o Gunicorn com 3 *workers*.

---

## 🧪 Testes automatizados

```bash
python manage.py test barber_grid
```

> ⚠️ `barber_grid/tests.py` ainda contém referências legadas (como `nome_cliente`, `user`, `usuario`, `data_agendamento` e `Agendamento.Status`) que não correspondem aos models atuais em `barber_grid/models.py`.

---

## 🗺️ Roadmap

### ✅ Implementado no código atual

- [x] Cadastro, login, logout, alteração de senha e recuperação por código/e-mail
- [x] Landing page com widget de horários, catálogo de serviços e CRUD de serviços
- [x] Suporte a múltiplos barbeiros (`Barbeiro`) e constraint `unico_agendamento_ativo` por barbeiro/data/horário
- [x] Campo de observações em `Agendamento` e estados `concluido` / `nao_compareceu`
- [x] Minhas reservas (*Próximas* e *Histórico*), detalhes e cancelamento AJAX
- [x] Painel do barbeiro (`painel_barbeiro`, `barbeiro_confirmar`) e painel administrativo
- [x] Gestão de `DadosNegocio` (incluindo logo, título, ícone, fundo, telefone e endereço) e `HorariodeFuncionamento` / `BloqueioHorario`
- [x] Stack Docker com `mysql:8.4`, Gunicorn e Nginx

### 🚧 Pendências e inconsistências para alinhar

- [ ] Reescrever `barber_grid/tests.py` para o schema e rotas atuais
- [ ] Alinhar `.env.exemplo` (`DB_ENGINE=postgresql` no exemplo vs. `mysql`/SQLite em `settings.py`) e o comentário sobre PostgreSQL em `entrypoint.sh`
- [ ] Remover rota duplicada de `painel_barbeiro` em `barber_grid/urls.py` e `urlpatterns += static(...)` duplicado em `config/urls.py` (além de restringir `media` a `DEBUG` se aplicável)
- [ ] Atualizar `barber_grid/docs/4 - arquitetura.md`, `5 - banco-de-dados.md` e `6 - manutencao.md` para refletir o modelo multi-barbeiro atual

---

## 📚 Documentação & links

- 📖 **[Manual do Usuário](https://alvarogit-ops.github.io/manual-sistema-de-barbearia/)**
- 🎨 **[Protótipo no Figma](https://www.figma.com/design/DEjI9zGjpfAGLJwP4ejRe2/Barber-Scheduling---Prot%C3%B3tipo-de-Alta-Fidelidade?node-id=0-1&t=wsz3jwY1O719cKFE-1)**
- 📘 [Documentação do Django](https://docs.djangoproject.com/)
- 📘 [Documentação do Bootstrap 5.3](https://getbootstrap.com/docs/5.3/)

### Documentação técnica complementar

- [Arquitetura e Fluxos do Sistema](barber_grid/docs/4%20-%20arquitetura.md)
- [Modelagem de Dados e Regras de Disponibilidade](barber_grid/docs/5%20-%20banco-de-dados.md)
- [Guia de Manutenção, Testes e Evolução](barber_grid/docs/6%20-%20manutencao.md)

---

## 👥 Equipe & desenvolvimento

| Nome | Função | GitHub |
| --- | --- | --- |
| **Álvaro Yuri** | Project Owner, Scrum Master e Desenvolvedor Full-Stack | [@alvarogit-ops](https://github.com/alvarogit-ops) |

---

## 📌 Informações acadêmicas

| Campo | Detalhes |
| --- | --- |
| **Instituição** | Instituto Federal do Rio Grande do Norte (IFRN) — Campus São Paulo do Potengi |
| **Curso** | Tecnologia em Sistemas para Internet |
| **Disciplina** | Projeto de Desenvolvimento de Sistemas para Internet |
| **Professora** | Fernanda Lígia |
| **Orientador** | Diego Cirilo |

---

## 📄 Licença

Este projeto é desenvolvido para fins exclusivamente acadêmicos e educacionais, sob a licença [MIT](https://opensource.org/licenses/MIT).

---

Desenvolvido por **[Álvaro Yuri](https://github.com/alvarogit-ops)** 💈
