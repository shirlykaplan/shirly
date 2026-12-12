import socket
import threading
import hashlib
import random
import csv
import tkinter as tk
from tkinter import Label, scrolledtext, Toplevel, Listbox, Button
from constants import IP, PORT, resource_path
from db_manager import DatabaseManager
from create_tables import create_all_tables, populate_media_menu
from hide_png import DataHider
from decode_png import ImageExtractor
from datetime import datetime
import os
import pygame
import time
from encrypt import Encryption

class Server:
    # BLACKSPACE cyber theme
    BG = "#050810"
    PANEL_BG = "#0a0f1a"
    ACCENT = "#00ffc8"
    ACCENT2 = "#ff00e0"
    FG = "#c9ffd8"
    DIM = "#5f6b7a"
    MONO = ("Consolas", 10)
    MONO_BOLD = ("Consolas", 12, "bold")

    # Brute-force login protection
    MAX_LOGIN_ATTEMPTS = 5
    LOGIN_ATTEMPT_WINDOW_SECONDS = 60
    LOGIN_LOCKOUT_SECONDS = 60

    def __init__(self):
        # Initialize database connection
        self.db_manager = DatabaseManager("localhost", "root", "mysql123", "mysql")
        create_all_tables(self.db_manager)
        populate_media_menu(self.db_manager)
        
        # Initialize encryption
        self.encryptor = Encryption()
        
        # Initialize GUI components
        self.root = tk.Tk()
        self.root.withdraw()
        self.log_text = None
        self.client_listbox = None
        self.all_client_listbox = None
        self.client_details_images = {}
        self.active_clients = {}
        self.active_clients_lock = threading.Lock()

        # Brute-force login protection state
        self.failed_login_attempts = {}  # username -> [timestamps of recent failures]
        self.locked_usernames = {}       # username -> unlock timestamp
        self.login_guard_lock = threading.Lock()

    def play_audio(self):
        pygame.mixer.init()
        pygame.mixer.music.load(resource_path("personal_audio.mp3"))
        pygame.mixer.music.play()
        pygame.mixer.music.queue(resource_path("montana skies.mp3"))

    def update_gui_log(self, message):
        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, f"> {message}\n")
        self.log_text.config(state=tk.DISABLED)
        self.log_text.yview(tk.END)

    def is_login_locked(self, username):
        """Check whether a username is currently locked out due to too many failed logins."""
        with self.login_guard_lock:
            unlock_at = self.locked_usernames.get(username)
            if unlock_at is None:
                return False
            if time.time() >= unlock_at:
                del self.locked_usernames[username]
                self.failed_login_attempts.pop(username, None)
                return False
            return True

    def register_failed_login(self, username):
        """Record a failed login attempt. Returns True if this attempt just triggered a lockout."""
        now = time.time()
        with self.login_guard_lock:
            attempts = self.failed_login_attempts.setdefault(username, [])
            attempts[:] = [t for t in attempts if now - t < self.LOGIN_ATTEMPT_WINDOW_SECONDS]
            attempts.append(now)
            if len(attempts) >= self.MAX_LOGIN_ATTEMPTS:
                self.locked_usernames[username] = now + self.LOGIN_LOCKOUT_SECONDS
                return True
            return False

    def clear_failed_login(self, username):
        """Reset the failed-attempt counter after a successful login."""
        with self.login_guard_lock:
            self.failed_login_attempts.pop(username, None)
            self.locked_usernames.pop(username, None)

    def update_client_list(self):
        self.client_listbox.delete(0, tk.END)
        with self.active_clients_lock:
            active_user_hashes = list(self.active_clients.values())
        for user_hash in active_user_hashes:
            client = self.db_manager.get_client_by_user_hash(user_hash)
            if client:
                username = client.get("username") or f"User_{user_hash[:6]}"
                hidden_count = client.get("hidden_data_files") or 0
                decoded_count = client.get("files_decoded") or 0
                self.client_listbox.insert(
                    tk.END,
                    f"User: {username}  |  Hidden: {hidden_count}  |  Decoded: {decoded_count}"
                )

        self.all_client_listbox.delete(0, tk.END)
        for client in self.db_manager.get_all_clients():
            username = client.get("username") or f"User_{(client.get('user_hash') or 'Unknown')[:6]}"
            self.all_client_listbox.insert(tk.END, f"User: {username}")

    def export_statistics_report(self):
        """Export a CSV snapshot of every client's stats (personal feature: reporting)."""
        clients = self.db_manager.get_all_clients()
        if not clients:
            self.update_gui_log("[Report] No clients to export.")
            return

        fieldnames = [
            "username", "user_hash", "client_ip", "last_seen",
            "total_sent_media", "hidden_data_files", "files_decoded", "ddos_status"
        ]
        filename = f"statistics_report_{datetime.now().strftime('%Y%m%d%H%M%S')}.csv"
        report_path = resource_path(filename)

        with open(report_path, "w", newline="", encoding="utf-8") as csv_file:
            writer = csv.DictWriter(csv_file, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            for client in clients:
                writer.writerow(client)

        self.update_gui_log(f"[Report] Statistics exported to {filename}")

    def show_client_details(self, user_hash):
        client = self.db_manager.get_client_by_user_hash(user_hash)
        if not client:
            return

        details_window = Toplevel(bg=self.BG)
        details_window.title(f"User {user_hash} Details")
        details_window.geometry("420x380")
        details_window.configure(bg=self.BG)

        Label(
            details_window, text="[ CLIENT PROFILE ]", font=self.MONO_BOLD,
            fg=self.ACCENT, bg=self.BG
        ).pack(anchor="w", padx=14, pady=(14, 8))

        details = [
            f"ID: {client['client_id']}",
            f"Username: {client['username']}",
            f"User hash: {client['user_hash']}",
            f"IP: {client['client_ip']}",
            f"Port: {client['client_port']}",
            f"Last Seen: {client['last_seen']}",
            f"Total Actions: {client['total_sent_media']}",
            f"Files Hidden: {client.get('hidden_data_files') or 0}",
            f"Files Decoded: {client.get('files_decoded') or 0}",
            f"Status: {'Existing' if (client['total_sent_media'] or 0) > 0 else 'New'}"
        ]

        for detail in details:
            lbl = Label(details_window, text=f"> {detail}", font=self.MONO, fg=self.FG, bg=self.BG, anchor="w")
            lbl.pack(anchor="w", padx=20, pady=2, fill="x")

        history_button = Button(
            details_window, text="[ VIEW HISTORY ]", command=lambda: self.show_client_history(user_hash),
            bg=self.PANEL_BG, fg=self.ACCENT, font=self.MONO_BOLD, activebackground=self.ACCENT,
            activeforeground="black", relief="flat", highlightbackground=self.ACCENT, highlightthickness=1
        )
        history_button.pack(pady=16)

    def show_client_history(self, user_hash):
        history_window = Toplevel(bg=self.BG)
        history_window.title(f"User {user_hash} - History")
        history_window.geometry("600x400")
        history_window.configure(bg=self.BG)

        history_label = Label(
            history_window, text=f"[ IMAGE HISTORY :: {user_hash[:12]}... ]",
            font=self.MONO_BOLD, fg=self.ACCENT, bg=self.BG
        )
        history_label.pack(pady=10)

        image_listbox = Listbox(
            history_window, height=15, width=80, bg=self.PANEL_BG, fg=self.FG,
            font=self.MONO, selectbackground=self.ACCENT2, selectforeground="black",
            relief="flat", highlightbackground=self.ACCENT, highlightthickness=1
        )
        image_listbox.pack(padx=10, pady=5, expand=True, fill="both")

        images = self.db_manager.get_rows_with_value("decrypted_media", "user_id", user_hash)

        if not images:
            image_listbox.insert(tk.END, "No images found for this client.")
        else:
            image_paths = [img[2] for img in images]
            for path in image_paths:
                image_listbox.insert(tk.END, path)

            def open_selected_image(event):
                selected_index = image_listbox.curselection()
                if selected_index:
                    selected_path = resource_path(image_paths[selected_index[0]])
                    os.system(f'"{selected_path}"')

            image_listbox.bind("<Double-Button-1>", open_selected_image)

    def show_selected_active_client_details(self):
        selected_index = self.client_listbox.curselection()
        if not selected_index:
            return

        with self.active_clients_lock:
            active_user_hashes = list(self.active_clients.values())

        index = selected_index[0]
        if index < len(active_user_hashes):
            self.show_client_details(active_user_hashes[index])

    def show_selected_all_client_details(self):
        selected_index = self.all_client_listbox.curselection()
        if not selected_index:
            return

        clients = self.db_manager.get_all_clients()
        index = selected_index[0]
        if index < len(clients):
            self.show_client_details(clients[index]['user_hash'])

    def handle_client(self, client_socket):
        user_hash = 'unknown'
        encryptor = Encryption()
        try:
            encryptor.establish_server_session(client_socket)
            while True:
                auth_action = encryptor.receive_encrypted_message(client_socket)
                if auth_action not in ("REGISTER", "LOGIN"):
                    encryptor.send_encrypted_message(
                        client_socket,
                        "Please register or login first"
                    )
                    continue

                username = encryptor.receive_encrypted_message(client_socket)
                password_hash = encryptor.receive_encrypted_message(client_socket)
                user_hash = hashlib.sha256(username.encode()).hexdigest()
                client_ip, client_port = client_socket.getpeername()

                if auth_action == "REGISTER":
                    registered_id = self.db_manager.register_user(
                        username, password_hash, user_hash, client_ip, client_port
                    )
                    response = (
                        "Username already exists"
                        if registered_id is None
                        else "Registration successful"
                    )
                    encryptor.send_encrypted_message(client_socket, response)
                    continue

                if self.is_login_locked(username):
                    encryptor.send_encrypted_message(
                        client_socket,
                        f"Too many failed attempts. Account locked for {self.LOGIN_LOCKOUT_SECONDS} seconds."
                    )
                    continue

                user_hash = self.db_manager.authenticate_user(username, password_hash)
                if user_hash is None:
                    locked_now = self.register_failed_login(username)
                    if locked_now:
                        self.update_gui_log(
                            f"[Login Guard] '{username}' locked for {self.LOGIN_LOCKOUT_SECONDS}s "
                            f"after {self.MAX_LOGIN_ATTEMPTS} failed attempts (possible brute-force)."
                        )
                        message = f"Too many failed attempts. Account locked for {self.LOGIN_LOCKOUT_SECONDS} seconds."
                    else:
                        message = "Invalid username or password"
                    encryptor.send_encrypted_message(client_socket, message)
                    continue

                self.clear_failed_login(username)
                break

            client_ip, client_port = client_socket.getpeername()
            with self.active_clients_lock:
                self.active_clients[client_socket] = user_hash

            existing_client = self.db_manager.get_client_by_user_hash(user_hash)
            total_actions = existing_client['total_sent_media']
            self.db_manager.update_row(
                "clients",
                "user_hash",
                user_hash,
                ["client_ip", "client_port", "last_seen"],
                [client_ip, client_port, datetime.now()]
            )
            encryptor.send_encrypted_message(client_socket, "Login successful")
            client_status = "AUTHENTICATED"

            self.update_gui_log(f"User {user_hash} connected - Status: {client_status}")
            self.update_client_list()

            while True:
                encryptor.send_encrypted_message(client_socket, "\n1: Hide Data\n2: Decode Data\n3: Logout")
                option = encryptor.receive_encrypted_message(client_socket)

                if option == "1":
                    hider = DataHider(client_socket, self.db_manager, user_hash, encryptor)
                    result = hider.run()
                    if result:
                        media_id, media_type_id, path = result
                        self.db_manager.increment_client_statistics(
                            user_hash,
                            files_uploaded=1,
                            hidden_data_files=1
                        )
                        total_actions += 1
                        self.db_manager.update_row("clients", "user_hash", user_hash, ["total_sent_media"], [total_actions])
                        self.db_manager.insert_decrypted_media(user_hash, media_type_id, path)
                        self.update_client_list()
                elif option == "2":
                    extractor = ImageExtractor(client_socket, self.db_manager, user_hash, encryptor)
                    media_id, media_type, path, decoded_count = extractor.run()
                    self.db_manager.increment_client_statistics(
                        user_hash,
                        files_uploaded=1,
                        files_decoded=decoded_count
                    )
                    total_actions += 1
                    self.db_manager.update_row("clients", "user_hash", user_hash, ["total_sent_media"], [total_actions])
                    self.db_manager.insert_decrypted_media(user_hash, media_id, path)
                    self.update_client_list()
                elif option == "3":
                    self.update_gui_log(f"User {user_hash} disconnected.")
                    break
                else:
                    encryptor.send_encrypted_message(client_socket, "Invalid option.")
        except Exception as e:
            self.update_gui_log(f"Error handling user {user_hash}: {e}")
        finally:
            with self.active_clients_lock:
                self.active_clients.pop(client_socket, None)
            client_socket.close()
            self.update_client_list()

    def start_server(self):
        server_socket = socket.socket()
        server_socket.bind((IP, PORT))
        server_socket.listen()
        self.update_gui_log("Server started...")
        while True:
            client_socket, _ = server_socket.accept()
            threading.Thread(target=self.handle_client, args=(client_socket,), daemon=True).start()

    @staticmethod
    def _blend_colors(color_a, color_b, ratio):
        """Linearly interpolate between two '#rrggbb' colors."""
        ra, ga, ba = int(color_a[1:3], 16), int(color_a[3:5], 16), int(color_a[5:7], 16)
        rb, gb, bb = int(color_b[1:3], 16), int(color_b[3:5], 16), int(color_b[5:7], 16)
        r = int(ra + (rb - ra) * ratio)
        g = int(ga + (gb - ga) * ratio)
        b = int(ba + (bb - ba) * ratio)
        return f"#{r:02x}{g:02x}{b:02x}"

    def create_splash_screen(self):
        """Badass splash screen: matrix rain, glitch title, pulsing neon border, terminal loading bar."""
        width, height = 560, 420
        accent = "#00ffc8"
        magenta = "#ff00e0"
        glyphs = "01XYZ$#%&?!"
        title_text = "BLACKSPACE"
        subtitle_full = "> STEGANOGRAPHY & SECURE TRANSFER_"

        splash = Toplevel()
        splash.overrideredirect(True)
        splash.configure(bg="black")

        screen_x = (splash.winfo_screenwidth() - width) // 2
        screen_y = (splash.winfo_screenheight() - height) // 2
        splash.geometry(f"{width}x{height}+{screen_x}+{screen_y}")

        canvas = tk.Canvas(splash, width=width, height=height, highlightthickness=0, bg="black")
        canvas.pack(fill="both", expand=True)

        col_width = 16
        columns = width // col_width
        col_state = [
            {"y": random.randint(-height, 0), "speed": random.randint(6, 16), "len": random.randint(3, 6)}
            for _ in range(columns)
        ]

        total_frames = 42
        for frame in range(total_frames):
            canvas.delete("all")

            # Matrix-style falling code rain
            for col_index, state in enumerate(col_state):
                x = col_index * col_width + 6
                for row in range(state["len"]):
                    y = state["y"] - row * 16
                    if 0 <= y <= height:
                        char = random.choice(glyphs)
                        shade = max(0, 255 - row * 40)
                        color = "#c9ffd8" if row == 0 else f"#00{shade:02x}3c"
                        canvas.create_text(x, y, text=char, font=("Consolas", 12, "bold"), fill=color)
                state["y"] += state["speed"]
                if state["y"] - state["len"] * 16 > height:
                    state["y"] = random.randint(-height, 0)

            # Pulsing neon border
            pulse_ratio = abs((frame % 20) - 10) / 10
            border_color = self._blend_colors(accent, magenta, pulse_ratio)
            canvas.create_rectangle(4, 4, width - 4, height - 4, outline=border_color, width=4)
            canvas.create_rectangle(10, 10, width - 10, height - 10, outline="#102018", width=1)

            # Glitch title (jittering for the first frames, then settles)
            jitter = random.randint(-3, 3) if frame < 12 else 0
            canvas.create_text(width // 2 + 3 + jitter, 150, text=title_text, font=("Consolas", 44, "bold"), fill="#ff0060")
            canvas.create_text(width // 2 - 3 + jitter, 150, text=title_text, font=("Consolas", 44, "bold"), fill="#00e0ff")
            canvas.create_text(width // 2, 150, text=title_text, font=("Consolas", 44, "bold"), fill="white")

            # Typing-effect subtitle with blinking cursor
            chars_to_show = min(len(subtitle_full), int(len(subtitle_full) * (frame + 1) / (total_frames * 0.6)))
            cursor = "█" if frame % 6 < 3 else " "
            canvas.create_text(width // 2, 195, text=subtitle_full[:chars_to_show] + cursor, font=("Consolas", 13), fill=accent)

            # Footer: project author / version
            canvas.create_text(width // 2, 300, text="// Presented by: Shirly Kaplan", font=("Consolas", 14, "bold"), fill="white")
            canvas.create_text(width // 2, 322, text="v1.0", font=("Consolas", 11), fill="#7a8699")

            # Terminal-style loading bar
            percent = int(100 * (frame + 1) / total_frames)
            slots = 30
            filled = int(slots * percent / 100)
            bar_text = "[" + "█" * filled + "-" * (slots - filled) + f"] {percent:3d}%"
            canvas.create_text(width // 2, 370, text=bar_text, font=("Consolas", 13), fill=accent)
            canvas.create_text(width // 2, 392, text="INITIALIZING SECURE CHANNEL...", font=("Consolas", 10), fill="#5f6b7a")

            splash.update()
            time.sleep(0.09)

        splash.destroy()

    def create_gui(self):
        self.play_audio()
        self.create_splash_screen()

        self.root.destroy()
        self.root = tk.Tk()
        self.root.title("BLACKSPACE :: Command Center")
        self.root.geometry("560x620")
        self.root.configure(bg=self.BG)

        # Header banner
        header = tk.Frame(self.root, bg=self.BG)
        header.pack(fill="x", padx=16, pady=(14, 0))
        Label(
            header, text="BLACKSPACE", font=("Consolas", 22, "bold"),
            fg=self.ACCENT, bg=self.BG
        ).pack(side="left")
        Label(
            header, text="v1.0  //  Shirly Kaplan", font=self.MONO,
            fg=self.DIM, bg=self.BG
        ).pack(side="right", pady=(8, 0))
        tk.Frame(self.root, bg=self.ACCENT, height=2).pack(fill="x", padx=16, pady=(6, 12))

        # Export button pinned to the bottom of the window (packed first so it always
        # keeps its space, regardless of how much the expandable lists above grow).
        Button(
            self.root, text="[ EXPORT STATISTICS REPORT ]", command=self.export_statistics_report,
            bg=self.PANEL_BG, fg=self.ACCENT, font=self.MONO_BOLD, activebackground=self.ACCENT,
            activeforeground="black", relief="flat", highlightbackground=self.ACCENT, highlightthickness=1
        ).pack(side="bottom", pady=(8, 16))

        # Server log
        Label(self.root, text="[ SERVER LOG ]", font=self.MONO_BOLD, fg=self.ACCENT, bg=self.BG).pack(anchor="w", padx=16)
        self.log_text = scrolledtext.ScrolledText(
            self.root, state=tk.DISABLED, wrap=tk.WORD, height=10,
            bg="black", fg=self.ACCENT, insertbackground=self.ACCENT,
            font=self.MONO, relief="flat", highlightbackground=self.ACCENT, highlightthickness=1
        )
        self.log_text.pack(expand=True, fill='both', padx=16, pady=(4, 12))

        # Connected Clients
        Label(self.root, text="[ CONNECTED CLIENTS ]", font=self.MONO_BOLD, fg=self.ACCENT, bg=self.BG).pack(anchor="w", padx=16)
        self.client_listbox = Listbox(
            self.root, bg=self.PANEL_BG, fg=self.FG, font=self.MONO,
            selectbackground=self.ACCENT2, selectforeground="black",
            relief="flat", highlightbackground=self.ACCENT, highlightthickness=1
        )
        self.client_listbox.pack(fill='x', padx=16, pady=(4, 12))
        self.client_listbox.bind(
            "<Button-1>",
            lambda event: self.update_client_list()
        )
        self.client_listbox.bind(
            "<Double-Button-1>",
            lambda event: self.show_selected_active_client_details()
        )

        # All Clients
        Label(self.root, text="[ ALL CLIENTS ]", font=self.MONO_BOLD, fg=self.ACCENT, bg=self.BG).pack(anchor="w", padx=16)
        self.all_client_listbox = Listbox(
            self.root, bg=self.PANEL_BG, fg=self.FG, font=self.MONO,
            selectbackground=self.ACCENT2, selectforeground="black",
            relief="flat", highlightbackground=self.ACCENT, highlightthickness=1
        )
        self.all_client_listbox.pack(expand=True, fill='both', padx=16, pady=(4, 16))
        self.all_client_listbox.bind(
            "<Button-1>",
            lambda event: self.update_client_list()
        )
        self.all_client_listbox.bind(
            "<Double-Button-1>",
            lambda event: self.show_selected_all_client_details()
        )

        self.update_client_list()

        threading.Thread(target=self.start_server, daemon=True).start()
        self.root.mainloop()

if __name__ == "__main__":
    server = Server()
    server.create_gui()