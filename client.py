import socket
import threading
import struct
import tkinter as tk
from tkinter import filedialog, messagebox
import os
import json
import time
import subprocess
import sys
import platform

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

def make_packet(kind: str, **kwargs) -> bytes:
    return json.dumps({"kind": kind, **kwargs}).encode()

# ── Paleta EcoChat 🌿 ─────────────────────────────────────────────────────────

BG_DARK      = "#0f1f0f"
BG_PANEL     = "#162616"
BG_INPUT     = "#1e3a1e"
BG_MSG_SELF  = "#2d5a27"
BG_MSG_OTHER = "#1a3320"
BG_MSG_SYS   = "#0d1f14"
ACCENT       = "#5dba4a"
ACCENT2      = "#a8d5a2"
ACCENT_RED   = "#e05555"
TEXT_MAIN    = "#d4edda"
TEXT_DIM     = "#6b9c6b"
TEXT_SYS     = "#4caf78"
BORDER       = "#2a4a2a"

FONT_TITLE  = ("Georgia", 15, "bold")
FONT_MSG    = ("Consolas", 11)
FONT_INPUT  = ("Consolas", 11)
FONT_BTN    = ("Georgia", 10, "bold")
FONT_STATUS = ("Consolas", 9)
FONT_USERS  = ("Consolas", 10)

LEAVES = ["🌿", "🍃", "🌱", "🍀", "🌲", "🌳"]

RECV_DIR = "recebidos"
os.makedirs(RECV_DIR, exist_ok=True)

# ── Estado global ─────────────────────────────────────────────────────────────

root = tk.Tk()
root.withdraw()
root.configure(bg=BG_DARK)

client_sock = None
username = ""
window = None
unread_count = 0
window_focused = True

# ── Tela de conexão / login ───────────────────────────────────────────────────

def show_connect_screen():
    global client_sock, username

    win = tk.Toplevel(root)
    win.title("EcoChat — Conectar")
    win.configure(bg=BG_DARK)
    win.resizable(False, False)
    win.grab_set()
    w, h = 380, 480
    win.geometry(f"{w}x{h}+{(win.winfo_screenwidth()-w)//2}+{(win.winfo_screenheight()-h)//2}")

    tk.Label(win, text="🌿", font=("Arial", 40), bg=BG_DARK, fg=ACCENT).pack(pady=(28, 4))
    tk.Label(win, text="EcoChat", font=("Georgia", 18, "bold"), bg=BG_DARK, fg=ACCENT).pack()
    tk.Label(win, text="chat sustentável em tempo real", font=("Georgia", 9, "italic"),
             bg=BG_DARK, fg=TEXT_DIM).pack(pady=(2, 20))

    def field(parent, label, show=""):
        tk.Label(parent, text=label, font=FONT_STATUS, bg=BG_DARK, fg=TEXT_DIM, anchor="w").pack(fill=tk.X, padx=36)
        wrap = tk.Frame(parent, bg=BORDER, padx=1, pady=1)
        wrap.pack(fill=tk.X, padx=34, pady=(2, 10))
        e = tk.Entry(wrap, font=FONT_INPUT, bg=BG_INPUT, fg=TEXT_MAIN,
                     insertbackground=ACCENT, relief=tk.FLAT, bd=6, show=show)
        e.pack(fill=tk.X)
        return e

    ip_entry    = field(win, "🌐  IP do Servidor")
    ip_entry.insert(0, "127.0.0.1")
    user_entry  = field(win, "🌱  Nome de Usuário")
    pass_entry  = field(win, "🔒  Senha", show="•")

    # Toggle registro/login
    mode_var = tk.StringVar(value="login")
    toggle_frame = tk.Frame(win, bg=BG_DARK)
    toggle_frame.pack(pady=(0, 10))
    tk.Label(toggle_frame, text="Novo por aqui?", font=FONT_STATUS, bg=BG_DARK, fg=TEXT_DIM).pack(side=tk.LEFT)
    toggle_lbl = tk.Label(toggle_frame, text=" Criar conta", font=(FONT_STATUS[0], FONT_STATUS[1], "underline"),
                          bg=BG_DARK, fg=ACCENT, cursor="hand2")
    toggle_lbl.pack(side=tk.LEFT)

    def toggle_mode(e=None):
        if mode_var.get() == "login":
            mode_var.set("register")
            toggle_lbl.config(text=" Já tenho conta")
            connect_btn.config(text="🌱  Criar Conta e Entrar")
        else:
            mode_var.set("login")
            toggle_lbl.config(text=" Criar conta")
            connect_btn.config(text="🌿  Entrar no Chat")
    toggle_lbl.bind("<Button-1>", toggle_mode)

    error_lbl = tk.Label(win, text="", font=FONT_STATUS, bg=BG_DARK, fg=ACCENT_RED)
    error_lbl.pack()

    result = [False]

    def try_connect(event=None):
        host = ip_entry.get().strip() or "127.0.0.1"
        uname = user_entry.get().strip()
        password = pass_entry.get()

        if not uname or not password:
            error_lbl.config(text="Preencha todos os campos.")
            return

        connect_btn.config(state=tk.DISABLED, text="Conectando...")
        error_lbl.config(text="")
        win.update()

        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5)
            sock.connect((host, 12345))
            sock.settimeout(None)

            # Aguarda auth_request
            data = recv_framed(sock)
            pkt = json.loads(data.decode())
            if pkt.get("kind") != "auth_request":
                raise ConnectionError("Protocolo inesperado.")

            # Envia credenciais
            send_framed(sock, make_packet("auth", username=uname, password=password, action=mode_var.get()))

            # Aguarda resposta
            resp_data = recv_framed(sock)
            resp = json.loads(resp_data.decode())

            if resp.get("kind") == "auth_ok":
                global client_sock, username
                client_sock = sock
                username = uname
                result[0] = True
                win.destroy()
            else:
                reason = resp.get("reason", "Erro desconhecido.")
                error_lbl.config(text=reason)
                connect_btn.config(state=tk.NORMAL, text="🌿  Entrar no Chat")
                sock.close()

        except (OSError, ConnectionRefusedError, socket.timeout) as e:
            error_lbl.config(text=f"Não foi possível conectar: {e}")
            connect_btn.config(state=tk.NORMAL, text="🌿  Entrar no Chat")

    connect_btn = tk.Button(win, text="🌿  Entrar no Chat", font=FONT_BTN,
                            bg=ACCENT, fg=BG_DARK, activebackground=ACCENT2, activeforeground=BG_DARK,
                            relief=tk.FLAT, bd=0, padx=20, pady=9, cursor="hand2", command=try_connect)
    connect_btn.pack(pady=6)
    pass_entry.bind("<Return>", try_connect)

    win.protocol("WM_DELETE_WINDOW", lambda: (win.destroy(), root.destroy()))
    win.wait_window()
    return result[0]


# ── Janela principal ──────────────────────────────────────────────────────────

def build_main_window():
    global window, window_focused

    window = tk.Toplevel(root)
    window.title("EcoChat 🌿")
    window.configure(bg=BG_DARK)
    window.minsize(640, 540)
    sw, sh = window.winfo_screenwidth(), window.winfo_screenheight()
    window.geometry(f"860x640+{(sw-860)//2}+{(sh-640)//2}")
    window.protocol("WM_DELETE_WINDOW", lambda: root.destroy())

    def on_focus_in(e):
        global unread_count, window_focused
        unread_count = 0
        window_focused = True
        window.title("EcoChat 🌿")
    def on_focus_out(e):
        global window_focused
        window_focused = False
    window.bind("<FocusIn>", on_focus_in)
    window.bind("<FocusOut>", on_focus_out)

    # ── Header ────────────────────────────────────────────────────────────────
    header = tk.Frame(window, bg=BG_PANEL, pady=10)
    header.pack(fill=tk.X)
    tk.Label(header, text="🌿 EcoChat", font=FONT_TITLE, bg=BG_PANEL, fg=ACCENT).pack(side=tk.LEFT, padx=16)
    tk.Label(header, text=f"🌱 {username}", font=FONT_STATUS, bg=BG_PANEL, fg=ACCENT2).pack(side=tk.RIGHT, padx=16)
    tk.Frame(window, bg=BORDER, height=1).pack(fill=tk.X)

    # ── Layout central ────────────────────────────────────────────────────────
    main_frame = tk.Frame(window, bg=BG_DARK)
    main_frame.pack(fill=tk.BOTH, expand=True)

    # ── Painel de usuários online (direita) ───────────────────────────────────
    users_panel = tk.Frame(main_frame, bg=BG_PANEL, width=160)
    users_panel.pack(side=tk.RIGHT, fill=tk.Y)
    users_panel.pack_propagate(False)
    tk.Frame(users_panel, bg=BORDER, width=1).pack(side=tk.LEFT, fill=tk.Y)
    inner_users = tk.Frame(users_panel, bg=BG_PANEL)
    inner_users.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
    tk.Label(inner_users, text="Online", font=("Georgia", 10, "bold"), bg=BG_PANEL, fg=ACCENT).pack(anchor="w")
    tk.Frame(inner_users, bg=BORDER, height=1).pack(fill=tk.X, pady=4)
    users_list_frame = tk.Frame(inner_users, bg=BG_PANEL)
    users_list_frame.pack(fill=tk.BOTH, expand=True)

    def update_users_panel(users: list):
        for w in users_list_frame.winfo_children():
            w.destroy()
        for u in users:
            leaf = LEAVES[hash(u) % len(LEAVES)]
            color = ACCENT if u == username else TEXT_MAIN
            tk.Label(users_list_frame, text=f"{leaf} {u}", font=FONT_USERS,
                     bg=BG_PANEL, fg=color, anchor="w").pack(fill=tk.X, pady=1)

    # ── Área de chat ──────────────────────────────────────────────────────────
    chat_outer = tk.Frame(main_frame, bg=BG_DARK)
    chat_outer.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    chat_canvas = tk.Canvas(chat_outer, bg=BG_DARK, highlightthickness=0)
    scrollbar = tk.Scrollbar(chat_outer, orient=tk.VERTICAL, command=chat_canvas.yview,
                             bg=BG_PANEL, troughcolor=BG_DARK, activebackground=ACCENT)
    chat_canvas.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
    chat_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    msgs_frame = tk.Frame(chat_canvas, bg=BG_DARK)
    msgs_win_id = chat_canvas.create_window((0, 0), window=msgs_frame, anchor="nw")

    def on_msgs_configure(e):
        chat_canvas.configure(scrollregion=chat_canvas.bbox("all"))
    def on_canvas_configure(e):
        chat_canvas.itemconfig(msgs_win_id, width=e.width)
    msgs_frame.bind("<Configure>", on_msgs_configure)
    chat_canvas.bind("<Configure>", on_canvas_configure)

    def scroll_bottom():
        chat_canvas.yview_moveto(1.0)

    # ── Bolhas de mensagem ────────────────────────────────────────────────────

    last_files = {}  # filename -> save_path, para o botão abrir

    def add_bubble(uname: str, text: str, kind: str, ts: str = ""):
        outer = tk.Frame(msgs_frame, bg=BG_DARK)
        outer.pack(fill=tk.X, padx=10, pady=3)

        if kind == "system":
            tk.Label(outer, text=text, font=("Consolas", 9, "italic"),
                     bg=BG_MSG_SYS, fg=TEXT_SYS, padx=10, pady=4,
                     wraplength=500, justify=tk.CENTER).pack(anchor="center")
            return

        is_self = (uname == username)
        bg = BG_MSG_SELF if is_self else BG_MSG_OTHER
        anchor = "e" if is_self else "w"
        leaf = LEAVES[hash(uname) % len(LEAVES)]

        bubble = tk.Frame(outer, bg=bg, padx=10, pady=6)
        bubble.pack(anchor=anchor)

        if not is_self:
            tk.Label(bubble, text=f"{leaf} {uname}", font=("Consolas", 9, "bold"),
                     bg=bg, fg=ACCENT).pack(anchor="w")

        if kind == "file":
            fname = text
            save_path = last_files.get(fname, "")
            ext = os.path.splitext(fname)[1].lower()
            is_video = ext in (".mp4", ".avi", ".mov", ".mkv", ".webm", ".wmv", ".flv", ".m4v")

            # Ícone do tipo de arquivo
            icon = "🎬" if is_video else "📁"
            tk.Label(bubble, text=f"{icon} {fname}", font=FONT_MSG, bg=bg, fg=TEXT_MAIN).pack(anchor="w")

            if save_path and os.path.exists(save_path):
                btn_frame = tk.Frame(bubble, bg=bg)
                btn_frame.pack(anchor="w", pady=(4, 0))

                # Botão Visualizar (abre no player padrão do sistema)
                verb = "▶  Reproduzir" if is_video else "👁  Abrir"
                tk.Button(btn_frame, text=verb, font=("Consolas", 9, "bold"),
                          bg=ACCENT, fg=BG_DARK, relief=tk.FLAT, bd=0,
                          padx=8, pady=3, cursor="hand2",
                          command=lambda p=save_path: open_file(p)
                          ).pack(side=tk.LEFT, padx=(0, 6))

                # Botão Salvar como (escolhe onde salvar)
                tk.Button(btn_frame, text="💾  Salvar como...", font=("Consolas", 9),
                          bg="#2d5a27", fg=TEXT_MAIN, relief=tk.FLAT, bd=0,
                          padx=8, pady=3, cursor="hand2",
                          command=lambda p=save_path, f=fname: save_as(p, f)
                          ).pack(side=tk.LEFT)
        else:
            tk.Label(bubble, text=text, font=FONT_MSG, bg=bg, fg=TEXT_MAIN,
                     wraplength=380, justify=tk.LEFT).pack(anchor="w")

        tk.Label(bubble, text=ts or time.strftime("%H:%M"), font=("Consolas", 8),
                 bg=bg, fg=TEXT_DIM).pack(anchor="e")

        root.after(50, scroll_bottom)

    def open_file(path: str):
        try:
            if platform.system() == "Windows":
                os.startfile(path)
            elif platform.system() == "Darwin":
                subprocess.Popen(["open", path])
            else:
                subprocess.Popen(["xdg-open", path])
        except Exception as e:
            messagebox.showerror("Erro", f"Não foi possível abrir o arquivo:\n{e}")

    def save_as(src_path: str, filename: str):
        ext = os.path.splitext(filename)[1]
        dest = filedialog.asksaveasfilename(
            title="Salvar arquivo como",
            initialfile=filename,
            defaultextension=ext,
            filetypes=[("Todos os arquivos", "*.*")]
        )
        if not dest:
            return
        try:
            import shutil
            shutil.copy2(src_path, dest)
            ui_status(f"✅ Arquivo salvo em: {dest}")
        except Exception as e:
            messagebox.showerror("Erro", f"Não foi possível salvar:\n{e}")

    # ── Status bar ────────────────────────────────────────────────────────────
    tk.Frame(window, bg=BORDER, height=1).pack(fill=tk.X)
    status_var = tk.StringVar(value="🌲 Conectado")
    tk.Label(window, textvariable=status_var, font=FONT_STATUS,
             bg=BG_PANEL, fg=TEXT_DIM, anchor="w", padx=12, pady=4).pack(fill=tk.X)
    tk.Frame(window, bg=BORDER, height=1).pack(fill=tk.X)

    # ── Entrada ───────────────────────────────────────────────────────────────
    input_area = tk.Frame(window, bg=BG_PANEL, pady=10)
    input_area.pack(fill=tk.X, padx=12)

    entry_wrap = tk.Frame(input_area, bg=BORDER, padx=1, pady=1)
    entry_wrap.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))
    msg_entry = tk.Entry(entry_wrap, font=FONT_INPUT, bg=BG_INPUT, fg=TEXT_MAIN,
                         insertbackground=ACCENT, relief=tk.FLAT, bd=6)
    msg_entry.pack(fill=tk.X)
    msg_entry.focus()

    def make_btn(text, cmd, color=ACCENT):
        b = tk.Button(input_area, text=text, font=FONT_BTN, bg=color, fg=BG_DARK,
                      activebackground=ACCENT2, activeforeground=BG_DARK,
                      relief=tk.FLAT, bd=0, padx=12, pady=7, cursor="hand2", command=cmd)
        b.pack(side=tk.LEFT, padx=(0, 6))
        return b

    make_btn("🌿 Enviar", lambda: send_text())
    make_btn("📁 Arquivo", lambda: send_file(), color="#2d5a27")

    # ── Envio de texto ────────────────────────────────────────────────────────

    def send_text(event=None):
        text = msg_entry.get().strip()
        if not text:
            return
        try:
            send_framed(client_sock, make_packet("text", text=text))
            add_bubble(username, text, "text")
        except OSError:
            ui_status("❌ Erro ao enviar mensagem.")
        msg_entry.delete(0, tk.END)

    msg_entry.bind("<Return>", lambda e: send_text())

    # ── Envio de arquivo ──────────────────────────────────────────────────────

    def _send_file_worker(file_path: str):
        filename = os.path.basename(file_path)
        try:
            with open(file_path, "rb") as f:
                file_data = f.read()
            header = f"FILE::{filename}::{len(file_data)}".encode()
            payload = header + b":DATA:" + file_data
            ui_status(f"⏳ Enviando {filename}...")
            send_framed(client_sock, payload)
            ui_status(f"✅ Enviado: {filename}")
            root.after(0, lambda: add_bubble(username, filename, "file"))
        except OSError as e:
            ui_status(f"❌ Erro: {e}")

    def send_file():
        file_path = filedialog.askopenfilename(title="Selecione um arquivo")
        if not file_path:
            return
        threading.Thread(target=_send_file_worker, args=(file_path,), daemon=True).start()

    # ── Helpers UI ────────────────────────────────────────────────────────────

    def ui_status(text: str):
        root.after(0, lambda: status_var.set(text))

    # ── Notificação de título ─────────────────────────────────────────────────

    def notify_unread():
        global unread_count
        if not window_focused:
            unread_count += 1
            root.after(0, lambda: window.title(f"({unread_count}) EcoChat 🌿"))

    # ── Thread de recebimento ─────────────────────────────────────────────────

    def receive():
        while True:
            try:
                data = recv_framed(client_sock)
                if not data:
                    break

                if data.startswith(b"FILE::"):
                    try:
                        header_str, file_data = data.split(b":DATA:", 1)
                        parts = header_str.decode().split("::")
                        filename = parts[1]
                    except (ValueError, IndexError):
                        continue
                    save_path = os.path.join(RECV_DIR, "recebido_" + os.path.basename(filename))
                    with open(save_path, "wb") as f:
                        f.write(file_data)
                    last_files[filename] = save_path
                    ui_status(f"📁 Arquivo salvo: recebidos/{os.path.basename(filename)}")
                    root.after(0, lambda fn=filename: add_bubble("", fn, "file"))
                    notify_unread()
                    continue

                try:
                    pkt = json.loads(data.decode())
                except (json.JSONDecodeError, UnicodeDecodeError):
                    continue

                kind = pkt.get("kind")

                if kind == "text":
                    uname = pkt.get("username", "?")
                    text  = pkt.get("text", "")
                    root.after(0, lambda u=uname, t=text: add_bubble(u, t, "text"))
                    notify_unread()

                elif kind == "system":
                    text = pkt.get("text", "")
                    root.after(0, lambda t=text: add_bubble("", t, "system"))

                elif kind == "users":
                    users = pkt.get("users", [])
                    root.after(0, lambda u=users: update_users_panel(u))

            except OSError:
                break

        root.after(0, lambda: add_bubble("", "⚠️ Desconectado do servidor.", "system"))
        ui_status("🔴 Desconectado")

    threading.Thread(target=receive, daemon=True).start()
    add_bubble("", f"🌿 Bem-vindo ao EcoChat, {username}!", "system")


# ── Main ──────────────────────────────────────────────────────────────────────

if show_connect_screen():
    build_main_window()
    root.deiconify()
    root.mainloop()
else:
    root.destroy()
