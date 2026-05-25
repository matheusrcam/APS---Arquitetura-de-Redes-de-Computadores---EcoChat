import socket
import threading
import struct
import logging
import json
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))
import database as db

logging.basicConfig(level=logging.INFO, format='[%(asctime)s] %(message)s', datefmt='%H:%M:%S')

HOST = '0.0.0.0'
PORT = 12345

server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
server.bind((HOST, PORT))
server.listen()

clients = []       # sockets
usernames = []     # nomes correspondentes
lock = threading.Lock()


# ── Framing ───────────────────────────────────────────────────────────────────

def send_framed(sock, data: bytes):
    sock.sendall(struct.pack('>I', len(data)) + data)

def recv_framed(sock) -> bytes:
    raw = recv_exact(sock, 4)
    if not raw:
        return b''
    return recv_exact(sock, struct.unpack('>I', raw)[0])

def recv_exact(sock, n: int) -> bytes:
    data = b''
    while len(data) < n:
        chunk = sock.recv(n - len(data))
        if not chunk:
            return b''
        data += chunk
    return data


# ── Mensagens especiais (JSON) ────────────────────────────────────────────────

def make_packet(kind: str, **kwargs) -> bytes:
    return json.dumps({"kind": kind, **kwargs}).encode()

def broadcast_users():
    """Envia lista atualizada de usuários online para todos."""
    with lock:
        users = list(usernames)
        targets = list(clients)
    pkt = make_packet("users", users=users)
    for c in targets:
        try:
            send_framed(c, pkt)
        except OSError:
            pass


# ── Broadcast ─────────────────────────────────────────────────────────────────

def broadcast(data: bytes, sender=None):
    with lock:
        targets = list(clients)
    for c in targets:
        if c != sender:
            try:
                send_framed(c, data)
            except OSError:
                pass


# ── Remoção de cliente ────────────────────────────────────────────────────────

def remove_client(client):
    with lock:
        if client not in clients:
            return None
        idx = clients.index(client)
        username = usernames[idx]
        clients.pop(idx)
        usernames.pop(idx)
    return username


# ── Handler por cliente ───────────────────────────────────────────────────────

def handle_client(client, username):
    while True:
        try:
            data = recv_framed(client)
            if not data:
                raise ConnectionResetError

            # Arquivo — repassa sem parsear
            if data.startswith(b"FILE::"):
                try:
                    header_str, _ = data.split(b":DATA:", 1)
                    filename = header_str.decode().split("::")[1]
                    db.save_message(username, f"[arquivo] {filename}", kind="file")
                except (ValueError, IndexError):
                    pass
                broadcast(data, sender=client)
                continue

            # Mensagem JSON do cliente
            try:
                pkt = json.loads(data.decode())
                kind = pkt.get("kind")

                if kind == "text":
                    text = pkt.get("text", "")
                    db.save_message(username, text, kind="text")
                    out = make_packet("text", username=username, text=text)
                    broadcast(out, sender=client)

            except (json.JSONDecodeError, UnicodeDecodeError):
                # Fallback texto simples
                broadcast(data, sender=client)

        except (ConnectionResetError, OSError):
            uname = remove_client(client)
            if uname:
                logging.info(f"{uname} saiu.")
                db.save_message("Sistema", f"{uname} saiu do chat.", kind="system")
                broadcast(make_packet("system", text=f"🍃 {uname} saiu do chat."))
                broadcast_users()
            try:
                client.close()
            except OSError:
                pass
            break


# ── Aceitar conexões ──────────────────────────────────────────────────────────

def receive():
    logging.info(f"Servidor EcoChat rodando em {HOST}:{PORT}")
    while True:
        try:
            client, addr = server.accept()
            logging.info(f"Conexão de {addr}")

            # 1) Solicita credenciais
            send_framed(client, make_packet("auth_request"))

            auth_data = recv_framed(client)
            if not auth_data:
                client.close()
                continue

            try:
                auth = json.loads(auth_data.decode())
                username = auth.get("username", "").strip()
                password = auth.get("password", "")
                action   = auth.get("action", "login")   # "login" ou "register"
            except (json.JSONDecodeError, UnicodeDecodeError):
                client.close()
                continue

            if not username or not password:
                send_framed(client, make_packet("auth_fail", reason="Preencha todos os campos."))
                client.close()
                continue

            # Verifica se já está conectado
            with lock:
                if username in usernames:
                    send_framed(client, make_packet("auth_fail", reason="Usuário já está online."))
                    client.close()
                    continue

            # Registro ou login
            if action == "register":
                if db.register_user(username, password):
                    send_framed(client, make_packet("auth_ok", username=username))
                else:
                    send_framed(client, make_packet("auth_fail", reason="Nome de usuário já existe."))
                    client.close()
                    continue
            else:
                if not db.user_exists(username):
                    # Auto-registro na primeira vez
                    db.register_user(username, password)
                    send_framed(client, make_packet("auth_ok", username=username))
                elif db.authenticate_user(username, password):
                    send_framed(client, make_packet("auth_ok", username=username))
                else:
                    send_framed(client, make_packet("auth_fail", reason="Senha incorreta."))
                    client.close()
                    continue

            # Adiciona à lista
            with lock:
                clients.append(client)
                usernames.append(username)

            # Envia histórico
            history = db.get_recent_messages(50)
            for row in history:
                if row["kind"] == "text":
                    send_framed(client, make_packet("text", username=row["username"], text=row["content"]))
                elif row["kind"] == "system":
                    send_framed(client, make_packet("system", text=row["content"]))

            # Notifica entrada
            db.save_message("Sistema", f"{username} entrou no chat.", kind="system")
            broadcast(make_packet("system", text=f"🌱 {username} entrou no chat!"))
            broadcast_users()

            logging.info(f"{username} autenticado.")
            threading.Thread(target=handle_client, args=(client, username), daemon=True).start()

        except OSError as e:
            logging.error(f"Erro ao aceitar conexão: {e}")


receive()
