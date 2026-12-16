# 🔬 Portal LabMC UFOPA

[![Testes](https://github.com/erik-breno/labmc-ufopa-portal/actions/workflows/testes.yml/badge.svg)](https://github.com/erik-breno/labmc-ufopa-portal/actions/workflows/testes.yml)
[![Licença MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-blue)](LICENSE)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

> Portal institucional do **Laboratório de Modelagem Computacional (LabMC)** da UFOPA, com CMS próprio, agendamento de máquinas e assistente com IA.

**[▶️ Abrir o portal](https://labmc-ufopa-portal.onrender.com/)**

> Hospedado no plano gratuito do Render: depois de um tempo sem visitas, a primeira abertura pode levar até 1 minuto.

![Página inicial do portal do LabMC, com a cena 3D do encontro das águas](docs/img/labmc-home.jpg)

## Funcionalidades

**Para estudantes e visitantes**
- Apresentação do laboratório, equipe, projetos, produções acadêmicas e agenda.
- Situação do laboratório em tempo real (`/api/occupancy`): faixa "Agora no laboratório" e ocupação na sala 3D, a partir da agenda fixa e das reservas aprovadas.
- Cenas 3D interativas (`static-src/3d`, com Three.js). Depois de editar, rode `npm run 3d`; o resultado vai para `static/js/cenas3d.js`.
- Simulador de escoamento (`/simulador`): o visitante desenha obstáculos e o navegador calcula a corrente (Lattice Boltzmann, `static/js/fluido.js`, testado com `npm test`).
- Uma página por projeto (`/projetos/<endereço>`), editada na aba 3 do painel; campos vazios não aparecem.
- Fotos do laboratório e dos projetos, enviadas pelo painel (abas 3 e 4) e guardadas em `static/assets/fotos`.
- Página do Projeto PEEx (`/peex`), com atividades, edições e equipe editáveis no painel (aba 6).
- **Agendamento de máquinas (PCs) e do espaço físico**, com calendário de horários livres e consulta de status por protocolo.
- **Assistente institucional com RAG:** responde dúvidas com base nos editais e documentos oficiais enviados e explica temas técnicos (CFD, OpenFOAM, CUDA, Python científico).

![Simulador de escoamento: o visitante desenha obstáculos e vê a corrente se desviar](docs/img/labmc-simulador.jpg)

**Para a coordenação (painel `/admin`)**
- Edição de todo o conteúdo do site (CMS em JSON), sem mexer no código.
- Aprovação, recusa (com parecer) e exclusão de agendamentos.
- Leitura das mensagens enviadas pelo formulário de contato.
- Upload e remoção de documentos PDF usados pelo assistente.
- Persistência opcional do conteúdo direto no repositório via API do GitHub.

## API

| Método | Rota | Descrição |
| :--- | :--- | :--- |
| GET | `/api/health` | Status do serviço |
| GET | `/api/content` | Conteúdo público do portal |
| GET | `/api/availability` | Horários livres da semana |
| POST | `/api/bookings` | Nova solicitação de agendamento |
| GET | `/api/bookings/status/{query}` | Consulta por protocolo |
| POST | `/api/contact` | Mensagem à coordenação |
| POST | `/api/chat` | Assistente com RAG |
| POST | `/api/admin/login` | Login do painel |
| PUT | `/api/admin/content` | Atualiza o conteúdo |
| GET | `/api/admin/bookings` | Lista agendamentos |
| PUT/DELETE | `/api/admin/bookings/{protocolo}` | Gerencia agendamentos |
| GET/DELETE | `/api/admin/messages`, `/api/admin/messages/{id}` | Mensagens de contato |
| POST/DELETE | `/api/admin/fotos`, `/api/admin/fotos/{nome}` | Gerencia fotos |
| POST/DELETE | `/api/admin/upload-doc`, `/api/admin/docs/{arquivo}` | Gerencia documentos |

## Tecnologias

- **Backend:** Python, FastAPI, SQLAlchemy, PostgreSQL, httpx, pypdf, Google Gemini API
- **Frontend:** HTML, Tailwind CSS, JavaScript

## Como rodar localmente

```bash
git clone https://github.com/erik-breno/labmc-ufopa-portal.git
cd labmc-ufopa-portal
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env    # preencha GEMINI_API_KEY e ADMIN_PASSWORD
uvicorn main:app --reload
```

Acesse `http://localhost:8000` (site) e `http://localhost:8000/admin` (painel).

### Alterando o visual

O CSS é compilado e versionado em `static/css/site.css`, então o servidor não precisa de Node. Ao usar novas classes do Tailwind no HTML, gere o arquivo de novo:

```bash
npm install
npm run css
```

As imagens originais ficam em `docs/originais/`; o site usa as versões reduzidas de `static/assets/`.

### Variáveis de ambiente

| Variável | Obrigatória | Descrição |
| :--- | :--- | :--- |
| `GEMINI_API_KEY` | sim | Chave da API Gemini |
| `GEMINI_MODEL` | não | Modelo (padrão `gemini-2.5-flash`) |
| `ADMIN_PASSWORD` | sim | Senha do painel administrativo |
| `DATABASE_URL` | em produção | PostgreSQL dos agendamentos e mensagens. Local: usa SQLite |
| `CHAT_DAILY_LIMIT` | não | Máximo de perguntas ao assistente por dia (padrão 500) |
| `SITE_URL` | não | Endereço público, usado nos metadados e no sitemap |
| `GOOGLE_SITE_VERIFICATION` | não | Código da metatag do Google Search Console |
| `GITHUB_TOKEN`, `GITHUB_REPO`, `GITHUB_BRANCH` | não | Persistência do conteúdo no GitHub |

### Regras de reserva

- Só pedidos aprovados ocupam horário, e o sistema recusa aprovações sem vaga.
- A agenda semanal fixa bloqueia reservas; cada turno pode ser liberado no painel.
- Feriados e recessos cadastrados no painel, aba 4, aparecem como "Fechado" e não aceitam reservas.
- Reservar o espaço impede o uso avulso das máquinas no mesmo horário, e vice-versa.
- Horário de funcionamento e quantidade de máquinas são editados no painel, aba 4.

### Dados pessoais (LGPD)

Agendamentos e mensagens ficam somente no banco de dados, nunca no `portal_content.json` nem no GitHub. No Render, sem `DATABASE_URL`, o portal recusa novos pedidos em vez de aceitá-los e perdê-los no próximo reinício.

## Testes

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

Os testes usam uma cópia dos dados e rodam no GitHub Actions a cada push. Cobrem a API pública (conteúdo sem dados pessoais, agendamento e consulta de status), o contato, os limites de uso, o login e as rotas do painel admin e o comportamento sem chave da IA.

## Licença

Código sob a [licença MIT](LICENSE).

## Autor

**Erik Breno** · [LinkedIn](https://www.linkedin.com/in/erik-breno) · Voluntário no LabMC / UFOPA
