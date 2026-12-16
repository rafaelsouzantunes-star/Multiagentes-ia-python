---
name: devops-cicd
description: Criar pipelines de integração e entrega contínua
  com GitHub Actions para projetos Python desenvolvidos
  utilizando Spec Kit e Docker.
---

# Objetivo

Automatizar os processos de testes, build e deploy.

# Instruções

1. Analisar a estrutura do projeto Python.
2. Identificar o framework de testes utilizado.
3. Criar a pasta .github/workflows.
4. Criar o arquivo pipeline.yml.
5. Configurar execução em pushes na branch main
   e pull requests.
6. Criar um job chamado TESTS.
7. Instalar as dependências e executar os testes.
8. Criar um job chamado BUILD.
9. Configurar BUILD para depender de TESTS.
10. Executar o build da imagem Docker.
11. Criar um job chamado DEPLOY.
12. Configurar DEPLOY para depender de BUILD.
13. Executar DEPLOY somente na branch main
    e após a aprovação dos testes.
14. Utilizar um Deploy Hook do Render,
    armazenado nos secrets do GitHub.
15. Validar o resultado da publicação no Render.

# Restrições

- Não publicar se os testes falharem.
- Não armazenar credenciais no workflow.
- Não contratar serviços pagos.
- Não executar deploy em pull requests.
- Evitar deploy duplicado pelo Render.

# Critérios de conclusão

- Pipeline criada e versionada.
- Testes automatizados.
- Build Docker validado.
- Deploy condicionado ao sucesso das etapas anteriores.