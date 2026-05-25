
EcoChat — Versão Final Completa 🌿
====================================

Funcionalidades:
- Chat em tempo real (TCP/IP - sockets)
- Múltiplos clientes simultâneos
- Interface gráfica tema natureza (Tkinter)
- Autenticação real com senha (SQLite + SHA-256 + salt)
- Histórico de mensagens (últimas 50 ao entrar)
- Lista de usuários online em tempo real
- Transferência de arquivos/vídeos com botão "Abrir" direto
- Notificação de nova mensagem no título da janela
- Tela de configuração de IP do servidor
- Registro automático de novo usuário na primeira entrada

Como rodar:
-----------
1) Servidor:
   python server.py

2) Clientes:
   python client.py
   → Uma tela de login vai aparecer pedindo IP, nome e senha

Para conectar em rede local:
   → Troque o IP na tela de login para o IP do servidor (ex: 192.168.0.10)

Requisitos:
-----------
- Python 3.8+
- Sem dependências externas (só biblioteca padrão)

Arquivos:
---------
- server.py   → Servidor TCP com autenticação e broadcast
- client.py   → Interface gráfica completa
- database.py → Banco SQLite com usuários e histórico
- ecochat.db  → Criado automaticamente ao rodar

Novidades desta versão:
-----------------------
✅ Autenticação real com senha (SHA-256 + salt)
✅ Registro de novo usuário integrado à tela de login
✅ Histórico das últimas 50 mensagens ao entrar
✅ Painel lateral com usuários online em tempo real
✅ Botão "Abrir" direto na mensagem de arquivo recebido
✅ Notificação (1) no título quando há mensagens não lidas
✅ Campo de IP na tela de login — sem editar código
✅ Tema visual natureza completo com bolhas de mensagem
