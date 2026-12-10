from django.core.mail.backends.console import EmailBackend as ConsoleBackend

class PlainConsoleEmailBackend(ConsoleBackend):
    """Prints e-mails to the server console as plain text so reset links can be copied intact
    (Django's stock console backend quoted-printable-encodes the body and breaks long URLs)."""
    def write_message(self, message):
        self.stream.write(f"\n--- E-mail (console; set EMAIL_HOST to send real e-mail) ---\n"
                          f"To: {', '.join(message.to)}\nSubject: {message.subject}\n\n{message.body}\n"
                          f"--- end of e-mail ---\n")
