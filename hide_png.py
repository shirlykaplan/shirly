from datetime import datetime
from constants import resource_path
from encrypt import Encryption

class DataHider:
    """
    A class to handle the process of receiving data from a client and hiding it in a base media file.
    """

    def __init__(self, client_socket, db_manager, user_id, encryptor=None):
        """
        Initializes the DataHider with necessary resources.

        """
        self.client_socket = client_socket
        self.db_manager = db_manager
        self.user_id = user_id
        self.encryptor = encryptor or Encryption()

    def fetch_media_menu(self):
        """
        Retrieves the media menu from the database and sends it to the client.

        :return: The selected media item as a row (tuple), or None if there's no available media.
        """
        media_menu = self.db_manager.get_all_rows("media_menu")
        if not media_menu:
            self.encryptor.send_encrypted_message(self.client_socket, "No media options available.")
            return None

        menu_str = "\n".join([f"{item[0]}: {item[1] or item[2] or item[3]}" for item in media_menu])
        self.encryptor.send_encrypted_message(self.client_socket, menu_str)

        selected_id = self.encryptor.receive_encrypted_message(self.client_socket)
        return next(item for item in media_menu if str(item[0]) == selected_id)

    def receive_data_to_hide(self):
        """
        Receives the size and the actual binary data from the client.

        :return: The binary data sent by the client.
        """
        size = int(self.encryptor.receive_encrypted_message(self.client_socket))
        data = self.encryptor.receive_encrypted_bytes(self.client_socket)
        if len(data) != size:
            raise ValueError("Received file size does not match the declared size")
        return data

    def create_hidden_file(self, media_path, data_to_hide):
        """
        Combines the base media with the hidden data and saves it to a new file.

        :param media_path: The path to the base media file.
        :param data_to_hide: The binary data to hide.
        :return: The path to the output file.
        """
        output_filename = f"hidden_{self.user_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}.jpg"
        output_path = resource_path(output_filename)

        with open(resource_path(media_path), "rb") as media_file:
            media_data = media_file.read()

        with open(output_path, "wb") as output_file:
            output_file.write(media_data + data_to_hide)

        return output_path

    def run(self):
        """
        The main method that orchestrates the hiding process.

        :return: Tuple with (media_id, media_type_id, output_path)
        """
        selected_media = self.fetch_media_menu()
        if not selected_media:
            return

        data_to_hide = self.receive_data_to_hide()

        media_path = selected_media[1] or selected_media[2] or selected_media[3]  # image_path / audio_path / video_path
        try:
            output_path = self.create_hidden_file(media_path, data_to_hide)
        except FileNotFoundError:
            self.encryptor.send_encrypted_message(
                self.client_socket,
                f"Selected media file '{media_path}' is missing on the server. Please choose another option."
            )
            return
        output_filename = output_path.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]

        self.db_manager.insert_decrypted_media(self.user_id, 1, output_filename)

        self.encryptor.send_encrypted_message(self.client_socket, f"Data successfully hidden in {output_filename}")
        return selected_media[0], 1, output_path