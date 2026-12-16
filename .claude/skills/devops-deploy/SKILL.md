---
name: devops-deploy
description: Publicar aplicações Python desenvolvidas com
  Spec Kit utilizando Docker, Render Free e PostgreSQL Neon Free,
  validando a infraestrutura e a URL pública.
---

# Objetivo

Publicar a aplicação na internet sem gerar custos financeiros.

# Infraestrutura

- Aplicação: Render Free.
- Banco de dados: Neon Free, quando necessário.
- Repositório: GitHub.
- Containerização: Docker.

# Instruções

1. Analisar as especificações e a arquitetura do projeto.
2. Verificar se a aplicação está funcionando localmente.
3. Verificar se o código está publicado no GitHub.
4. Consultar os planos gratuitos e suas limitações atuais.
5. Verificar as configurações de cobrança das contas.
6. Criar ou reutilizar um banco PostgreSQL no Neon.
7. Obter a string de conexão segura do banco.
8. Configurar a variável DATABASE_URL.
9. Executar as migrações de forma controlada.
10. Criar ou reutilizar um Web Service no Render.
11. Vincular o repositório GitHub.
12. Selecionar o runtime Docker.
13. Selecionar exclusivamente o plano gratuito.
14. Configurar as variáveis de ambiente.
15. Configurar o endpoint de health check.
16. Executar o deploy.
17. Verificar os logs da aplicação.
18. Testar a URL pública.
19. Validar a comunicação com o banco de dados.
20. Configurar o Deploy Hook para o GitHub Actions.
21. Desabilitar o deploy automático do Render
    caso o GitHub Actions controle a publicação.
22. Atualizar a documentação do projeto.

# Restrições

- Não contratar serviços pagos.
- Não habilitar cobrança automática por excedentes.
- Não expor senhas ou tokens.
- Não alterar regras de negócio.
- Não excluir recursos existentes.
- Interromper o provisionamento se houver risco de cobrança.
- Solicitar intervenção humana quando faltar autenticação.

# Critérios de conclusão

- Aplicação publicada com HTTPS.
- Banco de dados conectado, quando aplicável.
- Endpoint de saúde funcionando.
- URL pública testada.
- Commit publicado identificado.
- Infraestrutura gratuita confirmada.

# Relatório final

Apresentar:

- URL da aplicação.
- URL do repositório.
- Status do deploy.
- Status do banco de dados.
- Resultado dos testes.
- Planos e limites dos serviços utilizados.
- Pendências que necessitam de intervenção humana.