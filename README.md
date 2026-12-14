# llm-eval-webhook-hub

Projeto de portfólio focado em **API REST**, **webhooks**, **avaliação de qualidade de respostas de LLM**, **bot de resumo diário**, **dashboard** e **CI/CD com GitLab**, rodando no **Google Cloud Platform** (Cloud Run e Firestore) dentro das cotas gratuitas.

## Visão geral do fluxo

1. **Ingestão via Webhook (`POST /webhooks/llm-evaluations`):** recebe eventos com prompt, contexto/referência, resposta do modelo e latência, aplicando validação e idempotência.
2. **Avaliação e Persistência:** executa checagens objetivas e critérios de qualidade, classifica o resultado (`aprovado`, `revisar`, `reprovado`) e salva o histórico no Firestore.
3. **API REST & Reprocessamento:** permite consultar avaliações, filtrar falhas e reprocessar registros (`POST /evaluations/{id}/reprocess`).
4. **Bot de Resumo Diário & Dashboard:** consolida indicadores do dia, envia resumo periódico e alimenta a visualização das métricas.
5. **CI/CD no GitLab:** executa testes automatizados no pipeline e realiza *build* e *deploy* no Cloud Run ao atualizar a branch principal.