---
name: devops-github
description: Versionar e publicar projetos Spec Kit no GitHub,
  configurando Git, branches, commits e proteção de informações
  sensíveis.
---

# Objetivo

Publicar o código-fonte do projeto no GitHub.

# Instruções

1. Verificar se o projeto possui um repositório Git.
2. Inicializar o Git caso necessário.
3. Criar ou atualizar o arquivo .gitignore.
4. Verificar se existem senhas, tokens ou chaves de API.
5. Verificar se o GitHub CLI está instalado e autenticado.
6. Identificar se existe um repositório remoto.
7. Solicitar o nome e a visibilidade do repositório,
   caso seja necessário criá-lo.
8. Versionar o código-fonte e os artefatos do Spec Kit.
9. Criar um commit com mensagem descritiva.
10. Publicar a branch autorizada no GitHub.
11. Validar a sincronização com o repositório remoto.

# Restrições

- Não versionar arquivos .env.
- Não versionar credenciais.
- Não utilizar force push.
- Não excluir branches.
- Não sobrescrever alterações de outros desenvolvedores.

# Critérios de conclusão

- Repositório publicado no GitHub.
- Código-fonte sincronizado.
- Especificações do Spec Kit versionadas.
- URL do repositório apresentada ao desenvolvedor.