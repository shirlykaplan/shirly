import socket
import os
import glob
import hashlib
import tkinter as tk
from tkinter import Listbox, Label, Button, Frame, Entry, messagebox
from PIL import Image
from constants import IP, PORT, resource_path
from encrypt import Encryption

class Client:
    # BLACKSPACE cyber theme (shared look with the server GUI)
    BG = "#050810"
    PANEL_BG = "#0a0f1a"
    ACCENT = "#00ffc8"
    ACCENT2 = "#ff00e0"
    FG = "#c9ffd8"
    DIM = "#5f6b7a"
    MONO = ("Consolas", 10)
    MONO_BOLD = ("Consolas", 12, "bold")

    def __init__(self):
        self.usual_images = [
            resource_path("logo_cyber.jpeg"),
            resource_path("poke.jpg"),
            resource_path("mizperamon1.png")
        ]
        self.client_socket = None
        self.encryptor = Encryption()

        self.root = tk.Tk()
        self.root.title("BLACKSPACE :: Client")
        self.root.configure(bg=self.BG)

    # ---------- styling helpers ----------
    def clear_window(self):
        for widget in self.root.winfo_children():
            widget.destroy()

    def header(self, subtitle):
        Label(self.root, text="BLACKSPACE", font=("Consolas", 22, "bold"), bg=self.BG, fg=self.ACCENT).pack(pady=(20, 2))
        Label(self.root, text=subtitle, font=self.MONO, bg=self.BG, fg=self.DIM).pack(pady=(0, 16))

    def styled_button(self, parent, text, command):
        return Button(
            parent, text=text, command=command, bg=self.PANEL_BG, fg=self.ACCENT,
            font=self.MONO_BOLD, activebackground=self.ACCENT, activeforeground="black",
            relief="flat", highlightbackground=self.ACCENT, highlightthickness=1
        )

    def styled_listbox(self, parent, **kwargs):
        return Listbox(
            parent, bg=self.PANEL_BG, fg=self.FG, font=self.MONO,
            selectbackground=self.ACCENT2, selectforeground="black", exportselection=False,
            relief="flat", highlightbackground=self.ACCENT, highlightthickness=1, **kwargs
        )

    # ---------- connection ----------
    def connect_to_server(self):
        try:
            self.client_socket = socket.socket()
            self.client_socket.connect((IP, PORT))
            self.encryptor.establish_client_session(self.client_socket)
            return True
        except Exception as e:
            messagebox.showerror("Connection error", f"Could not connect to server: {e}")
            self.client_socket = None
            return False

    def send_option(self, option):
        self.encryptor.send_encrypted_message(self.client_socket, option)

    def receive_menu(self):
        try:
            return self.encryptor.receive_encrypted_message(self.client_socket)
        except Exception as e:
            messagebox.showerror("Connection error", str(e))
            return None

    # ---------- login screen ----------
    def show_login_screen(self):
        self.clear_window()
        self.root.geometry("380x300")
        self.header("Secure Steganography Client")

        form = Frame(self.root, bg=self.BG)
        form.pack(pady=6)

        Label(form, text="Username", font=self.MONO, bg=self.BG, fg=self.FG).grid(row=0, column=0, sticky="w", pady=6, padx=4)
        username_entry = Entry(form, font=self.MONO, bg=self.PANEL_BG, fg=self.FG, insertbackground=self.ACCENT, relief="flat")
        username_entry.grid(row=0, column=1, pady=6, padx=4)

        Label(form, text="Password", font=self.MONO, bg=self.BG, fg=self.FG).grid(row=1, column=0, sticky="w", pady=6, padx=4)
        password_entry = Entry(form, font=self.MONO, bg=self.PANEL_BG, fg=self.FG, insertbackground=self.ACCENT, relief="flat", show="*")
        password_entry.grid(row=1, column=1, pady=6, padx=4)

        def send_authentication(action):
            username = username_entry.get().strip()
            password = password_entry.get()
            if not username or not password:
                messagebox.showerror("Authentication error", "Username and password are required.")
                return

            if not self.client_socket and not self.connect_to_server():
                return

            try:
                self.encryptor.send_encrypted_message(self.client_socket, action)
                self.encryptor.send_encrypted_message(self.client_socket, username)
                password_hash = hashlib.sha256(password.encode()).hexdigest()
                self.encryptor.send_encrypted_message(self.client_socket, password_hash)
                response = self.encryptor.receive_encrypted_message(self.client_socket)
            except Exception as error:
                messagebox.showerror("Connection error", str(error))
                return

            if action == "REGISTER":
                if response == "Registration successful":
                    messagebox.showinfo("Register", response)
                else:
                    messagebox.showerror("Register", response)
                return

            if response == "Login successful":
                messagebox.showinfo("Login", response)
                self.show_menu_screen()
            else:
                messagebox.showerror("Login", response)

        btn_frame = Frame(self.root, bg=self.BG)
        btn_frame.pack(pady=20)
        self.styled_button(btn_frame, "[ REGISTER ]", lambda: send_authentication("REGISTER")).pack(side="left", padx=8, ipadx=6, ipady=4)
        self.styled_button(btn_frame, "[ LOGIN ]", lambda: send_authentication("LOGIN")).pack(side="left", padx=8, ipadx=6, ipady=4)

    # ---------- main menu ----------
    def show_menu_screen(self):
        menu = self.receive_menu()
        if menu is None:
            self.root.destroy()
            return

        self.clear_window()
        self.root.geometry("380x340")
        self.header("Main Menu")

        self.styled_button(self.root, "[ 1. HIDE DATA ]", lambda: self.select_option("1")).pack(pady=8, ipadx=10, ipady=6, fill="x", padx=60)
        self.styled_button(self.root, "[ 2. DECODE DATA ]", lambda: self.select_option("2")).pack(pady=8, ipadx=10, ipady=6, fill="x", padx=60)
        self.styled_button(self.root, "[ 3. LOGOUT ]", lambda: self.select_option("3")).pack(pady=8, ipadx=10, ipady=6, fill="x", padx=60)

    def select_option(self, option):
        self.send_option(option)
        if option == "1":
            self.show_hide_screen()
        elif option == "2":
            self.show_decode_screen()
        elif option == "3":
            self.logout()

    # ---------- hide data ----------
    def show_hide_screen(self):
        media_menu = self.encryptor.receive_encrypted_message(self.client_socket)
        if "No media options available." in media_menu:
            messagebox.showinfo("Hide Data", "No media options available on the server.")
            self.show_menu_screen()
            return

        media_lines = [line for line in media_menu.split("\n") if line.strip()]

        self.clear_window()
        self.root.geometry("460x480")
        self.header("Hide Data")

        Label(self.root, text="[ SELECT BASE MEDIA ]", font=self.MONO_BOLD, bg=self.BG, fg=self.ACCENT).pack(anchor="w", padx=20)
        media_listbox = self.styled_listbox(self.root, height=5)
        for line in media_lines:
            media_listbox.insert(tk.END, line)
        media_listbox.pack(fill="x", padx=20, pady=(4, 16))
        media_listbox.selection_set(0)

        Label(self.root, text="[ SELECT LOCAL FILE TO HIDE ]", font=self.MONO_BOLD, bg=self.BG, fg=self.ACCENT).pack(anchor="w", padx=20)
        image_listbox = self.styled_listbox(self.root, height=len(self.usual_images))
        for path in self.usual_images:
            image_listbox.insert(tk.END, os.path.basename(path))
        image_listbox.pack(fill="x", padx=20, pady=(4, 16))
        image_listbox.selection_set(0)

        def submit():
            media_selection = media_listbox.curselection()
            image_selection = image_listbox.curselection()
            if not media_selection or not image_selection:
                messagebox.showerror("Hide Data", "Please select both a base media and a file to hide.")
                return

            selected_media_id = media_lines[media_selection[0]].split(":")[0].strip()
            data_to_hide_path = self.usual_images[image_selection[0]]

            if not os.path.exists(data_to_hide_path):
                messagebox.showerror("Hide Data", "The selected file no longer exists.")
                return

            try:
                self.encryptor.send_encrypted_message(self.client_socket, selected_media_id)

                with open(data_to_hide_path, "rb") as file:
                    data_to_hide = file.read()

                self.encryptor.send_encrypted_message(self.client_socket, str(len(data_to_hide)))
                self.encryptor.send_encrypted_bytes(self.client_socket, data_to_hide)

                response = self.encryptor.receive_encrypted_message(self.client_socket)
            except Exception as error:
                messagebox.showerror("Connection error", str(error))
                return

            messagebox.showinfo("Hide Data", response)

            hidden_media_path = resource_path(response.split("in ")[-1].strip())
            if os.path.exists(hidden_media_path):
                try:
                    Image.open(hidden_media_path).show()
                except Exception as e:
                    messagebox.showerror("Preview error", str(e))

            self.show_menu_screen()

        btn_frame = Frame(self.root, bg=self.BG)
        btn_frame.pack(pady=10)
        self.styled_button(btn_frame, "[ HIDE ]", submit).pack(side="left", padx=8, ipadx=6, ipady=4)
        self.styled_button(btn_frame, "[ BACK TO MENU ]", self.show_menu_screen).pack(side="left", padx=8, ipadx=6, ipady=4)

    # ---------- decode data ----------
    def show_decode_screen(self):
        available_files = sorted(glob.glob(resource_path("hidden_*.jpg")))

        self.clear_window()
        self.root.geometry("460x480")
        self.header("Decode Data")

        if not available_files:
            Label(self.root, text="No files available to decode.", font=self.MONO, bg=self.BG, fg=self.DIM).pack(pady=20)
            self.styled_button(self.root, "[ BACK TO MENU ]", self.show_menu_screen).pack(pady=10, ipadx=6, ipady=4)
            return

        Label(self.root, text="[ SELECT FILE TO DECODE ]", font=self.MONO_BOLD, bg=self.BG, fg=self.ACCENT).pack(anchor="w", padx=20)
        file_listbox = self.styled_listbox(self.root)
        for path in available_files:
            file_listbox.insert(tk.END, os.path.basename(path))
        file_listbox.pack(fill="both", expand=True, padx=20, pady=(4, 16))
        file_listbox.selection_set(0)

        def submit():
            selection = file_listbox.curselection()
            if not selection:
                messagebox.showerror("Decode Data", "Please select a file.")
                return

            media_path = available_files[selection[0]]

            try:
                with open(media_path, "rb") as file:
                    data = file.read()

                self.encryptor.send_encrypted_message(self.client_socket, str(len(data)))
                self.encryptor.send_encrypted_bytes(self.client_socket, data)

                num_images = int(self.encryptor.receive_encrypted_message(self.client_socket))

                saved_paths = []
                for i in range(num_images):
                    image_size = int(self.encryptor.receive_encrypted_message(self.client_socket))
                    self.encryptor.send_encrypted_message(self.client_socket, "ACK")

                    image_data = self.encryptor.receive_encrypted_bytes(self.client_socket)
                    if len(image_data) != image_size:
                        raise ValueError("Received image size does not match the declared size")

                    decoded_file_path = resource_path(f"decoded_image_{i + 1}.jpg")
                    with open(decoded_file_path, "wb") as out_file:
                        out_file.write(image_data)
                    saved_paths.append(decoded_file_path)
            except Exception as error:
                messagebox.showerror("Connection error", str(error))
                return

            messagebox.showinfo("Decode Data", f"Found {num_images} hidden image(s).")
            for path in saved_paths:
                try:
                    Image.open(path).show()
                except Exception as e:
                    messagebox.showerror("Preview error", str(e))

            self.show_menu_screen()

        btn_frame = Frame(self.root, bg=self.BG)
        btn_frame.pack(pady=10)
        self.styled_button(btn_frame, "[ DECODE ]", submit).pack(side="left", padx=8, ipadx=6, ipady=4)
        self.styled_button(btn_frame, "[ BACK TO MENU ]", self.show_menu_screen).pack(side="left", padx=8, ipadx=6, ipady=4)

    # ---------- logout ----------
    def logout(self):
        # option "3" was already sent to the server by select_option()
        if self.client_socket:
            self.client_socket.close()
        self.root.destroy()

    def run(self):
        if not self.connect_to_server():
            self.root.destroy()
            return
        self.show_login_screen()
        self.root.mainloop()

if __name__ == "__main__":
    client = Client()
    client.run()
