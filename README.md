# 🔬 Portal LabMC UFOPA

[![Testes](https://github.com/erik-breno/labmc-ufopa-portal/actions/workflows/testes.yml/badge.svg)](https://github.com/erik-breno/labmc-ufopa-portal/actions/workflows/testes.yml)
[![Licença MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-blue)](LICENSE)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

> Portal institucional do **Laboratório de Modelagem Computacional (LabMC)** da UFOPA, com CMS próprio, agendamento de máquinas e assistente com IA.

**[▶️ Abrir o portal](https://labmc-ufopa-portal.onrender.com/)**

> Hospedado no plano gratuito do Render: depois de um tempo sem visitas, a primeira abertura pode levar até 1 minuto.

![Página inicial do portal do LabMC](docs/img/labmc-home.jpg)

## Funcionalidades

**Para estudantes e visitantes**
- Apresentação do laboratório, equipe, projetos, produções acadêmicas e agenda.
- **Agendamento de máquinas (PCs) e do espaço físico**, com consulta de status por protocolo.
- **Assistente institucional com RAG:** responde dúvidas com base nos editais e documentos oficiais enviados e explica temas técnicos (CFD, OpenFOAM, CUDA, Python científico).

**Para a coordenação (painel `/admin`)**
- Edição de todo o conteúdo do site (CMS em JSON), sem mexer no código.
- Aprovação, edição e exclusão de agendamentos.
- Upload e remoção de documentos PDF usados pelo assistente.
- Persistência opcional do conteúdo direto no repositório via API do GitHub.

## API

| Método | Rota | Descrição |
| :--- | :--- | :--- |
| GET | `/api/health` | Status do serviço |
| GET | `/api/content` | Conteúdo público do portal |
| POST | `/api/bookings` | Nova solicitação de agendamento |
| GET | `/api/bookings/status/{query}` | Consulta por protocolo |
| POST | `/api/chat` | Assistente com RAG |
| POST | `/api/admin/login` | Login do painel |
| PUT | `/api/admin/content` | Atualiza o conteúdo |
| PUT/DELETE | `/api/admin/bookings/{protocolo}` | Gerencia agendamentos |
| POST/DELETE | `/api/admin/upload-doc`, `/api/admin/docs/{arquivo}` | Gerencia documentos |

## Tecnologias

- **Backend:** Python, FastAPI, httpx, pypdf, Google Gemini API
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

### Variáveis de ambiente

| Variável | Obrigatória | Descrição |
| :--- | :--- | :--- |
| `GEMINI_API_KEY` | sim | Chave da API Gemini |
| `GEMINI_MODEL` | não | Modelo (padrão `gemini-2.5-flash`) |
| `ADMIN_PASSWORD` | sim | Senha do painel administrativo |
| `GITHUB_TOKEN`, `GITHUB_REPO`, `GITHUB_BRANCH` | não | Persistência do conteúdo no GitHub |

## Testes

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

Os testes usam uma cópia dos dados e rodam no GitHub Actions a cada push. Cobrem a API pública (conteúdo sem dados pessoais, agendamento e consulta de status), o login e as rotas do painel admin e o comportamento sem chave da IA.

## Licença

Código sob a [licença MIT](LICENSE).

## Autor

**Erik Breno** · [LinkedIn](https://www.linkedin.com/in/erik-breno) · Voluntário no LabMC / UFOPA
