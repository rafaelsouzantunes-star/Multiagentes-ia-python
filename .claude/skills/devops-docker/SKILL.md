---
name: devops-docker
description: Containerizar projetos Python desenvolvidos com
  Spec Kit, criando Dockerfile, Docker Compose e infraestrutura
  PostgreSQL para execução e testes locais.
---

# Objetivo

Preparar o projeto Python para execução em containers Docker.

# Instruções

1. Analisar as especificações do projeto Spec Kit.
2. Identificar o framework e a versão do Python.
3. Analisar as dependências existentes.
4. Criar ou atualizar o Dockerfile.
5. Criar o arquivo .dockerignore.
6. Criar o arquivo docker-compose.yml.
7. Configurar PostgreSQL no Docker Compose,
   caso seja utilizado pelo projeto.
8. Configurar volumes e healthchecks.
9. Criar o arquivo .env.example.
10. Configurar a aplicação para utilizar variáveis de ambiente.
11. Configurar o servidor para escutar em 0.0.0.0
    e utilizar a variável PORT.
12. Executar o build e inicializar os containers.
13. Executar as migrações e os testes da aplicação.

# Restrições

- Não alterar as regras de negócio.
- Não armazenar senhas no código-fonte.
- Não excluir volumes existentes.
- Não substituir tecnologias sem autorização.

# Critérios de conclusão

- Containers executando corretamente.
- Aplicação acessível localmente.
- Banco de dados conectado, quando aplicável.
- Testes executados com sucesso.
- README atualizado com instruções de execução.