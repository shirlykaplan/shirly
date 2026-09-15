import socket
import os
import glob
import hashlib
import tkinter as tk
from tkinter import messagebox
from PIL import Image
from constants import IP, PORT, CHUNK_SIZE, resource_path
from encrypt import Encryption

class Client:
    def __init__(self):
        self.usual_images = [
            resource_path("logo_cyber.jpeg"),
            resource_path("poke.jpg"),
            resource_path("mizperamon1.png")
        ]
        self.client_socket = None
        self.encryptor = Encryption()

    def connect_to_server(self):
        try:
            self.client_socket = socket.socket()
            self.client_socket.connect((IP, PORT))
            self.encryptor.establish_client_session(self.client_socket)
            print("Connected to server")
        except Exception as e:
            print(f"Error connecting to server: {e}")
            self.client_socket = None

    def authenticate(self):
        auth_window = tk.Tk()
        login_succeeded = False
        auth_window.title("Masker Authentication")
        auth_window.geometry("320x180")

        tk.Label(auth_window, text="Username").pack(pady=(10, 0))
        username_entry = tk.Entry(auth_window)
        username_entry.pack()

        tk.Label(auth_window, text="Password").pack(pady=(5, 0))
        password_entry = tk.Entry(auth_window, show="*")
        password_entry.pack()

        def send_authentication(action):
            username = username_entry.get().strip()
            password = password_entry.get()
            if not username or not password:
                messagebox.showerror("Authentication error", "Username and password are required.")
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
            elif response == "Login successful":
                nonlocal login_succeeded
                login_succeeded = True
                messagebox.showinfo("Login", response)
                auth_window.destroy()
            else:
                messagebox.showerror("Login", response)

        tk.Button(
            auth_window,
            text="Register",
            command=lambda: send_authentication("REGISTER")
        ).pack(side="left", padx=45, pady=15)
        tk.Button(
            auth_window,
            text="Login",
            command=lambda: send_authentication("LOGIN")
        ).pack(side="right", padx=45, pady=15)

        auth_window.mainloop()
        return login_succeeded

    def receive_menu(self):
        try:
            menu = self.encryptor.receive_encrypted_message(self.client_socket)
            print("\nOptions from server:\n")
            print(menu)
            return menu
        except Exception as e:
            print(f"Error receiving menu: {e}")
            return None

    def handle_hide_option(self):
        print("\nYou chose to hide data.")
        
        # Receive media menu
        media_menu = self.encryptor.receive_encrypted_message(self.client_socket)
        if "No media options available." in media_menu:
            print("No media options available to hide data. Returning to menu.")
            return

        print("\nAvailable media to hide data in:\n")
        print(media_menu)

        # Select media and inform server
        selected_media_id = input("Enter the media ID: ").strip()
        self.encryptor.send_encrypted_message(self.client_socket, selected_media_id)

        print("\nAvailable local images:")
        for index, image_path in enumerate(self.usual_images, start=1):
            print(f"{index}: {os.path.basename(image_path)}")

        while True:
            image_choice = input(
                f"Enter the image number (1-{len(self.usual_images)}): "
            ).strip()
            if image_choice.isdigit() and 1 <= int(image_choice) <= len(self.usual_images):
                data_to_hide_path = self.usual_images[int(image_choice) - 1]
                break
            print("Invalid image number. Please try again.")

        print("Data to hide:", data_to_hide_path)

        if not os.path.exists(data_to_hide_path):
            print("File to hide does not exist. Returning to menu.")
            return

        # Read binary file content
        with open(data_to_hide_path, "rb") as file:
            data_to_hide = file.read()

        # Send file size (encrypted)
        self.encryptor.send_encrypted_message(self.client_socket, str(len(data_to_hide)))

        # Send file content (raw, unencrypted)
        self.encryptor.send_encrypted_bytes(self.client_socket, data_to_hide)

        # Receive server response (encrypted)
        response = self.encryptor.receive_encrypted_message(self.client_socket)
        print(response)

        hidden_media_path = response.split("in ")[-1].strip()
        if os.path.exists(hidden_media_path):
            try:
                img = Image.open(hidden_media_path)
                img.show()
            except Exception as e:
                print(f"Error opening the hidden media: {e}")

    def handle_decode_option(self):
        print("\nYou chose to decode data.")

        available_files = sorted(glob.glob(resource_path("hidden_*.jpg")))
        if not available_files:
            print("No files available to decode. Returning to menu.")
            return

        print("\nAvailable files to decode:")
        for index, file_path in enumerate(available_files, start=1):
            print(f"{index}: {os.path.basename(file_path)}")

        while True:
            file_choice = input(
                f"Enter the file number (1-{len(available_files)}): "
            ).strip()
            if file_choice.isdigit() and 1 <= int(file_choice) <= len(available_files):
                media_path = available_files[int(file_choice) - 1]
                break
            print("Invalid file number. Please try again.")

        print("Selected file:", media_path)

        with open(media_path, "rb") as file:
            data = file.read()

        # Send length encrypted
        self.encryptor.send_encrypted_message(self.client_socket, str(len(data)))

        # Send raw binary data (unencrypted)
        self.encryptor.send_encrypted_bytes(self.client_socket, data)

        # Receive results
        num_images = int(self.encryptor.receive_encrypted_message(self.client_socket))
        print(f"Found {num_images} hidden images.")

        for i in range(num_images):
            image_size = int(self.encryptor.receive_encrypted_message(self.client_socket))
            self.encryptor.send_encrypted_message(self.client_socket, "ACK")

            image_data = self.encryptor.receive_encrypted_bytes(self.client_socket)
            if len(image_data) != image_size:
                raise ValueError("Received image size does not match the declared size")

            decoded_file_path = f"decoded_image_{i + 1}.jpg"
            with open(decoded_file_path, "wb") as file:
                file.write(image_data)

            print(f"Decoded image saved at {decoded_file_path}")
            if os.path.exists(decoded_file_path):
                try:
                    img = Image.open(decoded_file_path)
                    img.show()
                except Exception as e:
                    print(f"Error opening the decoded image: {e}")

    def run(self):
        self.connect_to_server()
        if not self.client_socket:
            return

        if not self.authenticate():
            self.client_socket.close()
            return

        while True:
            menu = self.receive_menu()
            if not menu:
                break

            option = input('Enter your option (1-3): ').strip()
            print("Chosen option:", option)
            self.encryptor.send_encrypted_message(self.client_socket, option)

            if option == "1":
                self.handle_hide_option()
            elif option == "2":
                self.handle_decode_option()
            elif option == "3":
                print("Logging out...")
                break
            else:
                print("Invalid option chosen.")

        self.client_socket.close()

if __name__ == "__main__":
    client = Client()
    client.run()