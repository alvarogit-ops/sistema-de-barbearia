
<div align="center">

# 💈 Barber Grid

**Sistema web para consulta de serviços e agendamento de horários em uma barbearia.**

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-6.1-092E20?style=for-the-badge&logo=django&logoColor=white)](https://www.djangoproject.com/)
[![Bootstrap](https://img.shields.io/badge/Bootstrap-5.3-7952B3?style=for-the-badge&logo=bootstrap&logoColor=white)](https://getbootstrap.com/)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?style=for-the-badge&logo=javascript&logoColor=black)](https://developer.mozilla.org/en-US/docs/Web/JavaScript)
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

O **Barber Grid** é um sistema de agendamento e gestão para barbearias desenvolvido com **Django**. A plataforma conecta clientes e o barbeiro em uma interface simples e responsiva: o cliente navega pelos serviços, escolhe um dia e um horário livre e acompanha a confirmação; o barbeiro visualiza a agenda do dia e confirma ou cancela as solicitações.

O projeto segue o padrão **MVT (Model-View-Template)** do Django, com validações de data, horário, feriado e conflito feitas no backend e uma restrição no banco de dados que impede dois agendamentos ativos no mesmo horário.

> **Status:** em desenvolvimento. A seção [Roadmap](#️-roadmap) lista o que já funciona e o que ainda está planejado.

---

## 🚀 Funcionalidades

### 👤 Área do cliente

- **Cadastro e login:** registro com nome, telefone, e-mail e senha (validada pelas regras de senha do Django). O e-mail é usado como nome de usuário.
- **Catálogo de serviços:** cards com imagem, preço e duração estimada.
- **Horários disponíveis:** consulta assíncrona (`fetch`) dos horários livres de um dia, em intervalos de 30 minutos, respeitando horário de funcionamento, pausa de almoço (12h–13h), feriados nacionais fixos, horários já passados e horários já ocupados.
- **Agendamento em 3 passos:** escolha do serviço → escolha de data e horário → confirmação, com tela de "agendamento enviado".
- **Minhas reservas:** abas *Próximas* e *Histórico*, com status (Solicitado, Confirmado, Cancelado) e tela de detalhes.
- **Cancelamento:** o cliente cancela o próprio agendamento pela tela de detalhes, sem recarregar a página.
- **Perfil:** edição de nome, e-mail, telefone e foto; alteração de senha.
- **Recuperação de senha:** solicitação por e-mail com link de redefinição (em desenvolvimento, o e-mail é exibido no console do servidor).
- **Tema claro/escuro** automático conforme a preferência do sistema.

### 💈 Área do barbeiro / administrador

- **Agenda do dia:** navegação por dia (anterior/próximo) e filtro por status.
- **Agendamentos a confirmar:** lista de solicitações pendentes com ações de confirmar e cancelar.
- **Serviços:** listagem com filtro de ativos/inativos e cadastro de novos serviços (nome, preço, duração, imagem e status ativo).
- **Perfil e senha** do administrador.
- **Django Admin** (`/admin/`) para cadastrar o horário de funcionamento e os demais dados.

> O painel do barbeiro é restrito ao usuário `barbeirofelipe` (veja [Configuração inicial obrigatória (Seed)](#5-configuração-inicial-obrigatória-seed)).

---

## 🛠️ Tecnologias utilizadas

| Tecnologia | Função / utilização |
|---|---|
| 🐍 **Python 3.10+** | Linguagem principal do backend |
| 🟢 **Django 6.1** | Framework web (rotas, ORM, autenticação, MVT) |
| 🖼️ **Pillow** | Processamento e upload de imagens (serviços e fotos de perfil) |
| 🌐 **HTML5 / CSS3** | Estrutura semântica e estilização customizada |
| 🟣 **Bootstrap 5.3 + Bootstrap Icons** | Componentes visuais responsivos e ícones |
| 🟨 **JavaScript (ES6+)** | Busca de horários, navegação de datas, cancelamento e tema |
| 🗃️ **SQLite / MySQL** | Banco de dados para desenvolvimento (SQLite) e produção/containers (MySQL) |
| 🐳 **Docker & Docker Compose** | Containerização e orquestração da aplicação e banco de dados |
| 🔧 **Git & GitHub** | Controle de versão |

---

## 🏗️ Arquitetura (MVT)

```text
               ┌────────────────────────────────────────┐
               │              Navegador                 │
               └───────────────────┬────────────────────┘
                                   │  HTTP Request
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
            Consulta / Salva │           │ Renderiza com contexto
                             ▼           ▼
┌──────────────────────────────┐   ┌──────────────────────────────┐
│     Models (models.py)       │   │   Templates (HTML/CSS/JS)    │
│ (Servico, Agendamento, etc.) │   │ (inicio.html, login.html...) │
└──────────────────────────────┘   └──────────────────────────────┘

```

---

## 🗃️ Modelos principais

* **`Servico`**: `nome_servico`, `preco`, `duracao_minutos`, `imagem` e `ativo`.
* **`Cliente`**: vinculado ao `User` nativo do Django (`OneToOneField`), com `telefone` e `foto_perfil`.
* **`HorariodeFuncionamento`**: dias da semana (`dia_inicio`, `dia_fim`) e faixa de horário (`horario_inicio`, `horario_fim`). O sistema usa o registro de `id=1`.
* **`BloqueioHorario`**: intervalo de datas e horas bloqueadas, com motivo. *Cadastrável no Django Admin, ainda não aplicado ao cálculo de horários (veja o Roadmap).*
* **`Agendamento`**: conecta `Cliente`, `Servico` e `barbeiro` (`User`) a uma `data` e um `horario`, com `status` (`solicitado`, `confirmado`, `cancelado`). Uma `UniqueConstraint` condicional (`unico_agendamento_ativo`) garante que não existam dois agendamentos não cancelados no mesmo dia e horário.

---

## 🔗 Principais rotas

| Rota | Descrição | Acesso |
| --- | --- | --- |
| `/` | Início e próxima reserva | Logado |
| `/login`, `/registro` | Autenticação | Público |
| `/pagina_servicos` | Catálogo de serviços | Logado |
| `/agendamento/<servico_id>/` | Escolha de data e horário | Logado |
| `/horarios-disponiveis/?data=AAAA-MM-DD` | JSON com horários livres | Público |
| `/confirmar-agendamento/<servico_id>` | Confirmação do agendamento | Logado |
| `/usuario_historico` | Minhas reservas | Logado |
| `/detalhe-agendamento/<id>/` | Detalhes e cancelamento | Logado |
| `/editar-perfil/`, `/alterar-senha/` | Perfil do cliente | Logado |
| `/esqueci-senha/` | Recuperação de senha | Público |
| `/painel_admin` | Agenda do dia | Barbeiro |
| `/painel/confirmar/` | Agendamentos a confirmar | Barbeiro |
| `/painel/servicos/`, `/painel/servicos/novo/` | Gestão de serviços | Staff |

---

## 📁 Estrutura do projeto

```text
└── alvarogit-ops-sistema-de-barbearia/
    ├── README.MD
    ├── docker-compose.yml
    ├── dockerfile
    ├── entrypoint.sh
    ├── manage.py
    ├── requirements-prod.txt
    ├── requirements.txt
    ├── .env.exemplo
    ├── barber_grid/
    │   ├── __init__.py
    │   ├── admin.py
    │   ├── apps.py
    │   ├── context_processors.py
    │   ├── models.py
    │   ├── tests.py
    │   ├── urls.py
    │   ├── views.py
    │   ├── docs/
    │   │   └── 3 - manual do usuario/
    │   │       └── index.html
    │   ├── migrations/
    │   │   ├── 0001_initial.py
    │   │   └── __init__.py
    │   ├── static/
    │   │   ├── css/
    │   │   │   └── estilo.css
    │   │   └── js/
    │   │       └── script.js
    │   └── templates/
    │       └── barber_grid/
    │           ├── admin_confirmar.html
    │           ├── agendamento.html
    │           ├── alterar_senha.html
    │           ├── alterar_senha_admin.html
    │           ├── assunto_redefinir_senha.txt
    │           ├── base.html
    │           ├── base_admin.html
    │           ├── confirmar-agendamento.html
    │           ├── dados_negocio.html
    │           ├── detalhe-agendamento.html
    │           ├── editar_perfil.html
    │           ├── editar_perfil_admin.html
    │           ├── editar_servico.html
    │           ├── email_redefinir_senha.html
    │           ├── enviado.html
    │           ├── esqueci_senha.html
    │           ├── esqueci_senha.html.save
    │           ├── historico_agendamentos.html
    │           ├── inicio.html
    │           ├── inicio.html.save
    │           ├── login.html
    │           ├── novo_servico.html
    │           ├── pagina_servicos.html
    │           ├── painel_admin.html
    │           ├── redefinir_senha.html
    │           ├── redefinir_senha_concluido.html
    │           ├── registro.html
    │           ├── registro.html.save
    │           ├── servicos.html
    │           ├── sucesso.html
    │           └── usuario_historico.html
    ├── config/
    │   ├── __init__.py
    │   ├── asgi.py
    │   ├── settings.py
    │   ├── urls.py
    │   └── wsgi.py
    ├── media/
    │   └── servicos/
    │       ├── images.jfif
    │       └── mens-skin-fade-haircut-260nw-2651397297.webp
    ├── nginx/
    │   ├── nginx.conf
    │   └── .dockerignore
    └── staticfiles/
        ├── admin/
        │   ├── css/
        │   │   ├── autocomplete.css
        │   │   ├── base.css
        │   │   ├── changelists.css
        │   │   ├── dark_mode.css
        │   │   ├── dashboard.css
        │   │   ├── forms.css
        │   │   ├── login.css
        │   │   ├── nav_sidebar.css
        │   │   ├── responsive.css
        │   │   ├── responsive_rtl.css
        │   │   ├── rtl.css
        │   │   ├── unusable_password_field.css
        │   │   └── widgets.css
        │   ├── img/
        │   │   └── README.md
        │   └── js/
        │       ├── actions.js
        │       ├── autocomplete.js
        │       ├── calendar.js
        │       ├── cancel.js
        │       ├── change_form.js
        │       ├── core.js
        │       ├── filters.js
        │       ├── inlines.js
        │       ├── jquery.init.js
        │       ├── nav_sidebar.js
        │       ├── popup_response.js
        │       ├── prepopulate.js
        │       ├── prepopulate_init.js
        │       ├── SelectBox.js
        │       ├── SelectFilter2.js
        │       ├── theme.js
        │       ├── urlify.js
        │       └── admin/
        │           ├── DateTimeShortcuts.js
        │           └── RelatedObjectLookups.js
        ├── css/
        │   └── estilo.css
        └── js/
            └── script.js

```

---

## ⚙️ Como executar o projeto

### Pré-requisitos

* **Python 3.10+** instalado
* **Git** instalado

### 1. Clonar o repositório e criar o ambiente virtual

```bash
git clone [https://github.com/seu-usuario/sistema-de-barbearia.git](https://github.com/seu-usuario/sistema-de-barbearia.git)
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

Caso prefira instalar direto: `pip install django pillow`

### 3. Configurar variáveis de ambiente

Crie um arquivo `.env` na raiz do projeto com base nos parâmetros abaixo:

```env
SECRET_KEY=sua-chave-secreta-django-aqui
DEBUG=True
ALLOWED_HOSTS=127.0.0.1,localhost

# Configuração de Banco de Dados (Deixe comentado para usar SQLite local)
# DB_ENGINE=django.db.backends.mysql
# DB_NAME=barber_grid
# DB_USER=barber_user
# DB_PASSWORD=senha_segura
# DB_HOST=127.0.0.1
# DB_PORT=3306

```

### 4. Preparar o banco de dados e criar administrador

```bash
python manage.py makemigrations
python manage.py migrate
python manage.py createsuperuser

```

> ⚠️ Use o nome de usuário **`barbeirofelipe`**. Por enquanto, o sistema procura exatamente esse usuário para atribuir os agendamentos e liberar o painel do barbeiro.

### 5. Configuração inicial obrigatória (Seed)

Antes do primeiro uso por clientes, acesse `/admin` ou `/painel_admin` com o superusuário criado e cadastre:

1. **Horário de Funcionamento (`id=1`)**: Defina os dias da semana ativos, horário de abertura, fechamento e intervalo de almoço/pausa (ex.: `Segunda-Feira` a `Sábado`, das `08:00` às `18:00`). Sem esse registro, a tela de horários retorna erro.
2. **Dados da Barbearia**: Nome, endereço, telefone e redes sociais exibidos na landing page.
3. **Serviços**: Pelo menos um serviço ativo (nome, descrição, preço e duração em minutos).

Depois crie uma conta de cliente em `/registro` para testar o fluxo completo.

### 6. Executar o servidor de desenvolvimento

```bash
python manage.py runserver

```

Acesse **http://127.0.0.1:8000/**.

### Observações sobre a configuração

* Em desenvolvimento, o sistema utiliza fuso `America/Recife` e exibe e-mails de recuperação de senha no **terminal** onde o servidor está rodando.

---

## 🐳 Execução via Docker (Produção / VM Linux)

```bash
# Subir os containers (Django + MySQL) em background
docker compose up -d --build

# Aplicar migrações dentro do container da aplicação
docker compose exec web python manage.py migrate

# Coletar arquivos estáticos
docker compose exec web python manage.py collectstatic --noinput

# Criar usuário administrador
docker compose exec web python manage.py createsuperuser

```

---

## 🧪 Testes automatizados

```bash
python manage.py test barber_grid

```

> ⚠️ O arquivo `tests.py` ainda está desatualizado em relação aos models e rotas atuais e está sendo reescrito. Até lá, a execução pode falhar.

---

## 🗺️ Roadmap

### ✅ Implementado

* [x] Cadastro, login, logout, alteração e recuperação de senha
* [x] Catálogo de serviços com imagem, preço e duração
* [x] Consulta de horários livres (funcionamento, almoço, feriados, ocupados)
* [x] Agendamento com validação de data/horário passado, feriado e conflito
* [x] Constraint no banco contra agendamentos ativos duplicados
* [x] Minhas reservas (próximas/histórico), detalhes e cancelamento
* [x] Agenda do dia e confirmação/cancelamento pelo barbeiro
* [x] Cadastro e listagem de serviços (com filtro ativo/inativo)
* [x] Perfil com foto para cliente e administrador
* [x] Tema claro/escuro automático

### 🚧 Em andamento / planejado

* [ ] Reescrever a suíte de testes automatizados
* [ ] Aplicar `BloqueioHorario` no cálculo de horários disponíveis
* [ ] Considerar a duração do serviço na disponibilidade dos horários
* [ ] Editar e remover serviços; ocultar serviços inativos para clientes
* [ ] Salvar o campo "Observações" do agendamento
* [ ] Tela "Dados do negócio" funcional
* [ ] Suporte a mais de um barbeiro (hoje o barbeiro é fixo no código)
* [ ] Ler `SECRET_KEY` e `DEBUG` de variáveis de ambiente (`.env`)
* [ ] Proteger as telas de detalhe/histórico para que cada cliente veja apenas os próprios dados
* [ ] Centralizar a lista de feriados no backend
* [ ] Consolidar as validações de agendamento em uma única função

---

## 📚 Documentação & links

* 📖 **[Manual do Usuário](https://alvarogit-ops.github.io/manual-sistema-de-barbearia/)**
* 🎨 **[Protótipo no Figma](https://www.figma.com/design/DEjI9zGjpfAGLJwP4ejRe2/Barber-Scheduling---Prot%C3%B3tipo-de-Alta-Fidelidade?node-id=0-1&t=wsz3jwY1O719cKFE-1)**
* 📘 [Documentação do Django](https://docs.djangoproject.com/)
* 📘 [Documentação do Bootstrap 5.3](https://getbootstrap.com/docs/5.3/)

### Documentação Técnica Complementar

* [Arquitetura e Fluxos do Sistema](https://www.google.com/search?q=docs/01-arquitetura.md)
* [Modelagem de Dados e Regras de Disponibilidade](https://www.google.com/search?q=docs/02-banco-de-dados.md)
* [Guia de Manutenção, Testes e Evolução](https://www.google.com/search?q=docs/03-manutencao.md)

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


