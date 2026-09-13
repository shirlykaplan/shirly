import socket
import threading
import hashlib
import tkinter as tk
from tkinter import Label, scrolledtext, Toplevel, Listbox, Button
from constants import IP, PORT, resource_path
from db_manager import DatabaseManager
from create_tables import create_all_tables, populate_media_menu
from hide_png import DataHider
from decode_png import ImageExtractor
from datetime import datetime
from PIL import Image, ImageTk
import os
import pygame
import time
from encrypt import Encryption

class Server:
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
        self.bg_image = None
        self.client_details_images = {}
        self.active_clients = {}
        self.active_clients_lock = threading.Lock()

    def play_audio(self):
        pygame.mixer.init()
        pygame.mixer.music.load(resource_path("intro.mp3"))
        pygame.mixer.music.play()
        pygame.mixer.music.queue(resource_path("montana skies.mp3"))

    def update_gui_log(self, message):
        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, message + "\n")
        self.log_text.config(state=tk.DISABLED)
        self.log_text.yview(tk.END)

    def update_client_list(self):
        self.client_listbox.delete(0, tk.END)
        with self.active_clients_lock:
            active_user_hashes = list(self.active_clients.values())
        for user_hash in active_user_hashes:
            client = self.db_manager.get_client_by_user_hash(user_hash)
            if client:
                self.client_listbox.insert(
                    tk.END,
                    f"{client[1]} | Files: {client[9]} | Hidden/Decoded: {client[10]}"
                )

        self.all_client_listbox.delete(0, tk.END)
        for client in self.db_manager.get_all_rows("clients"):
            self.all_client_listbox.insert(
                tk.END,
                f"{client[1]} | Files: {client[9]} | Hidden/Decoded: {client[10]}"
            )

    def show_client_details(self, user_hash):
        client = self.db_manager.get_client_by_user_hash(user_hash)
        if not client:
            return

        details_window = Toplevel()
        details_window.title(f"User {user_hash} Details")
        details_window.geometry("400x350")

        # Create and store image reference in the window itself to prevent garbage collection
        bg_image = ImageTk.PhotoImage(Image.open(resource_path("logo_cyber.jpeg")))
        bg_label = Label(details_window, image=bg_image)
        bg_label.image = bg_image  # Keep a reference to prevent garbage collection
        bg_label.place(relwidth=1, relheight=1)

        details = [
            f"ID: {client[0]}",
            f"Username: {client[1]}",
            f"User hash: {client[3]}",
            f"IP: {client[4]}",
            f"Port: {client[5]}",
            f"Last Seen: {client[6]}",
            f"Total Actions: {client[8]}",
            f"Status: {'Existing' if client[8] > 0 else 'New'}"
        ]

        for detail in details:
            lbl = Label(details_window, text=detail, fg='white', bg='black')
            lbl.pack(anchor="w", padx=10, pady=2)

        history_button = Button(details_window, text="History", command=lambda: self.show_client_history(user_hash), bg='gray', fg='white')
        history_button.pack(pady=10)

    def show_client_history(self, user_hash):
        history_window = Toplevel()
        history_window.title(f"User {user_hash} - History")
        history_window.geometry("600x400")

        # Create and store image reference in the window itself
        bg_image = ImageTk.PhotoImage(Image.open(resource_path("logo_cyber.jpeg")))
        bg_label = Label(history_window, image=bg_image)
        bg_label.image = bg_image  # Keep a reference to prevent garbage collection
        bg_label.place(relwidth=1, relheight=1)

        history_label = Label(history_window, text=f"User {user_hash} Image History", font=("Arial", 12, "bold"), fg="white", bg="black")
        history_label.pack(pady=5)

        image_listbox = Listbox(history_window, height=15, width=80, bg="black", fg="white", selectbackground="gray")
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

        clients = self.db_manager.get_all_rows("clients")
        index = selected_index[0]
        if index < len(clients):
            self.show_client_details(clients[index][3])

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

                user_hash = self.db_manager.authenticate_user(username, password_hash)
                if user_hash is None:
                    encryptor.send_encrypted_message(
                        client_socket,
                        "Invalid username or password"
                    )
                    continue
                break

            client_ip, client_port = client_socket.getpeername()
            with self.active_clients_lock:
                self.active_clients[client_socket] = user_hash

            existing_client = self.db_manager.get_client_by_user_hash(user_hash)
            total_actions = existing_client[8]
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
                    media_id, media_type, path = extractor.run()
                    self.db_manager.increment_client_statistics(
                        user_hash,
                        files_uploaded=1,
                        hidden_data_files=1 if path else 0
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

    def create_gui(self):
        self.play_audio()
        
        # Create splash screen
        splash = Toplevel()
        splash.geometry("400x400")
        splash.overrideredirect(True)

        # Load and keep reference to splash image
        logo = Image.open(resource_path("poke.jpg")).resize((400, 400))
        logo_photo = ImageTk.PhotoImage(logo)
        label = Label(splash, image=logo_photo)
        label.image = logo_photo  # Keep reference
        label.pack()

        splash.update()
        time.sleep(4)
        splash.destroy()

        # Destroy the initial withdrawn root and create a new one
        self.root.destroy()
        self.root = tk.Tk()
        self.root.title("Server GUI")
        self.root.geometry("500x500")

        # Load and keep reference to background image
        self.bg_image = ImageTk.PhotoImage(Image.open(resource_path("mizperamon1.png")))
        bg_label = Label(self.root, image=self.bg_image)
        bg_label.place(relwidth=1, relheight=1)

        # Create scrolled text for logs
        self.log_text = scrolledtext.ScrolledText(self.root, state=tk.DISABLED, wrap=tk.WORD, height=10, bg='black', fg='white')
        self.log_text.pack(expand=True, fill='both', padx=10, pady=5)

        # Create active clients list
        Label(self.root, text="Online / Active Users", font=("Arial", 14, "bold"), fg="white", bg="black").pack(pady=5)

        self.client_listbox = Listbox(self.root, bg='black', fg='white')
        self.client_listbox.pack(fill='x', padx=10, pady=5)
        self.client_listbox.bind(
            "<Double-Button-1>",
            lambda event: self.show_selected_active_client_details()
        )

        # Create all clients statistics list
        Label(self.root, text="All Users and Statistics", font=("Arial", 14, "bold"), fg="white", bg="black").pack(pady=5)
        self.all_client_listbox = Listbox(self.root, bg='black', fg='white')
        self.all_client_listbox.pack(expand=True, fill='both', padx=10, pady=5)
        self.all_client_listbox.bind(
            "<Double-Button-1>",
            lambda event: self.show_selected_all_client_details()
        )

        # Start server in a separate thread
        threading.Thread(target=self.start_server, daemon=True).start()
        self.root.mainloop()

if __name__ == "__main__":
    server = Server()
    server.create_gui()