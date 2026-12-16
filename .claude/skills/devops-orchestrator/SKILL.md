---
name: devops-orchestrator
description: Orquestrar todo o processo de DevOps de projetos
  Python com Spec Kit, desde a containerização até a publicação
  gratuita na internet.
---

# Objetivo

Executar o processo completo de DevOps do projeto.

# Fluxo de execução

1. Analisar as especificações do Spec Kit.
2. Ler e aplicar as instruções da skill devops-docker.
3. Validar a execução local.
4. Ler e aplicar as instruções da skill devops-github.
5. Validar o repositório remoto.
6. Ler e aplicar as instruções da skill devops-cicd.
7. Validar os testes e o build.
8. Ler e aplicar as instruções da skill devops-deploy.
9. Configurar os secrets necessários para o deploy.
10. Validar a execução completa da pipeline.
11. Testar a aplicação publicada.
12. Gerar um relatório final.

# Regras

- Executar as etapas sequencialmente.
- Não avançar se a etapa anterior falhar.
- Solicitar intervenção humana quando necessário.
- Utilizar exclusivamente infraestrutura gratuita.
- Reutilizar recursos existentes.
- Não expor credenciais.
- Não alterar regras de negócio.
- Não declarar sucesso sem verificar os resultados.

# Resultado esperado

Entregar a aplicação funcionando na internet,
com banco de dados, versionamento, Docker e CI/CD.