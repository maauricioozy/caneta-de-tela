# Segurança

Encontrou uma falha? Conte em particular: na página do projeto, abra **Security** e clique em [**Report a vulnerability**](https://github.com/maauricioozy/caneta-de-tela/security/advisories/new). Só o autor lê. Informe a versão, o que dá para fazer com a falha e como repetir.

Não coloque senhas, tokens ou dados pessoais no relato, e não abra uma issue pública sobre o assunto antes da correção.

## O que o app já faz

- Funciona sem internet: não envia nada, não recebe comandos e não abre porta de rede.
- Roda com as permissões do seu usuário, sem administrador.
- Recebe do Windows o aviso das teclas só para atender o `PrtSc`. As outras passam direto, sem registro.
- A tarja do recorte entra na própria imagem como cor sólida. O que estava embaixo não vai para o arquivo nem para a área de transferência.
- O instalador baixa versões exatas dos componentes, do PyPI, e só instala o Python se você aceitar.
- O desinstalador fecha e apaga só o que é da própria Caneta.

## O que ele não faz

- O instalador não tem assinatura digital. Baixe só da [página de versões](https://github.com/maauricioozy/caneta-de-tela/releases) deste projeto.
- As capturas salvas são imagens comuns, sem senha. Quem usa a sua conta do Windows consegue abrir.

A versão mais recente é a que recebe correções.
