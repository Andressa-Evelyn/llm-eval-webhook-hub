# llm-eval-webhook-hub

Projeto de portfólio focado em **API REST**, **webhooks**, **avaliação de qualidade de respostas de LLM**, **bot de resumo diário**, **dashboard** e **CI/CD com GitLab**, rodando no **Google Cloud Platform** (Cloud Run e Firestore) dentro das cotas gratuitas.

## Visão geral do fluxo

1. **Ingestão via Webhook (`POST /webhooks/llm-evaluations`):** recebe eventos com prompt, contexto/referência, resposta do modelo e latência, aplicando validação e idempotência.
2. **Avaliação e Persistência:** executa checagens objetivas e critérios de qualidade, classifica o resultado (`aprovado`, `revisar`, `reprovado`) e salva o histórico no Firestore.
3. **API REST & Reprocessamento:** permite consultar avaliações, filtrar falhas e reprocessar registros (`POST /evaluations/{id}/reprocess`).
4. **Bot de Resumo Diário & Dashboard:** consolida indicadores do dia, envia resumo periódico e alimenta a visualização das métricas.
5. **CI/CD no GitLab:** executa testes automatizados no pipeline e realiza *build* e *deploy* no Cloud Run ao atualizar a branch principal.

## CI/CD (`.gitlab-ci.yml`)

Pipeline com três stages, nessa ordem: `test` → `build` → `deploy`.

- **`test`** (`test:backend`, `test:bot`, `test:dashboard`): roda a suíte de testes de
  cada componente de forma isolada. Não depende de nenhuma variável de CI/CD —
  só instala o `requirements.txt` de cada pasta.
- **`build`** (`build:backend`): builda a imagem Docker do backend e publica no
  Container Registry do próprio GitLab. Usa só variáveis predefinidas do GitLab
  (`CI_REGISTRY`, `CI_REGISTRY_USER`, `CI_REGISTRY_PASSWORD`, `CI_REGISTRY_IMAGE`) —
  já disponíveis automaticamente em todo job, sem configuração manual. Roda só na
  branch padrão (`main`).
- **`deploy`** (`deploy:cloud-run`): promove a imagem publicada no stage anterior pro
  Artifact Registry do GCP e faz o deploy no Cloud Run. Roda só na branch padrão.

### Variáveis de CI/CD necessárias para o stage `deploy`

Nenhuma configurada ainda neste repositório (ainda não há projeto GCP/deploy real —
ver seção de decisões em `contexto.md`). Quando o deploy real for habilitado, cadastrar
em *Settings → CI/CD → Variables* no GitLab:

| Variável | Descrição |
|---|---|
| `GCP_SERVICE_ACCOUNT_KEY` | Chave JSON (em base64) de uma service account do GCP com permissão para publicar no Artifact Registry e fazer deploy no Cloud Run (`roles/artifactregistry.writer`, `roles/run.admin`, `roles/iam.serviceAccountUser`). Marcar como *Protected* e *Masked*. |
| `GCP_PROJECT_ID` | ID do projeto no GCP de destino. |
| `GCP_REGION` | Região do Artifact Registry/Cloud Run (ex.: `us-central1`). |
| `AR_REPOSITORY` | Nome do repositório Docker no Artifact Registry que vai receber a imagem do backend. |

Nenhuma dessas variáveis fica no código — só os nomes, aqui e no `.gitlab-ci.yml`.