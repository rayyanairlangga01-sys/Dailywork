"""Optional read-only Kivy companion for Dailywork's task list."""
from threading import Thread

from kivy.app import App
from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput

from kivy_companion.client import DailyworkClient


class Companion(App):
    def build(self):
        self.root_layout = BoxLayout(orientation="vertical", padding=dp(18), spacing=dp(10))
        self.client = None
        self.user = None
        self._busy = False
        self.show_login()
        return self.root_layout

    def _status(self, text):
        if self.status_label:
            self.status_label.text = text

    def show_login(self, message=""):
        self.root_layout.clear_widgets()
        self.status_label = Label(text=message or "Connect to your Dailywork server", size_hint_y=None, height=dp(48))
        self.root_layout.add_widget(Label(text="Dailywork · Kivy Companion", font_size=dp(24), size_hint_y=None, height=dp(48)))
        self.server_input = TextInput(text="http://127.0.0.1:8000", hint_text="Server URL (use your server's LAN address on another device)", multiline=False, size_hint_y=None, height=dp(48))
        self.email_input = TextInput(hint_text="Email", multiline=False, size_hint_y=None, height=dp(48))
        self.password_input = TextInput(hint_text="Password", password=True, multiline=False, size_hint_y=None, height=dp(48))
        self.login_button = Button(text="Login", size_hint_y=None, height=dp(48))
        self.login_button.bind(on_press=self.login)
        for widget in (self.server_input, self.email_input, self.password_input, self.login_button, self.status_label):
            self.root_layout.add_widget(widget)

    def login(self, *_):
        if self._busy:
            return
        email, password = self.email_input.text.strip(), self.password_input.text
        if not email or not password:
            self._status("Email and password are required.")
            return
        try:
            client = DailyworkClient(self.server_input.text)
        except ValueError as exc:
            self._status(str(exc))
            return
        self._busy = True
        self.login_button.disabled = True
        self._status("Signing in…")

        def work():
            try:
                profile, tasks = client.login(email, password)
                Clock.schedule_once(lambda dt: self._login_done(client, profile, tasks), 0)
            except Exception as exc:
                Clock.schedule_once(lambda dt, message=str(exc): self._login_failed(client, message), 0)
        Thread(target=work, daemon=True).start()

    def _login_done(self, client, profile, tasks):
        self._busy = False
        self.client, self.user = client, profile
        self.password_input.text = ""
        self.show_tasks(tasks)

    def _login_failed(self, client, message):
        self._busy = False
        client.session.cookies.clear()
        self.login_button.disabled = False
        self._status(message)

    def show_tasks(self, tasks, message=""):
        self.root_layout.clear_widgets()
        header = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(8))
        header.add_widget(Label(text=f"Hi, {(self.user or {}).get('name', 'Student')} · Tasks", halign="left"))
        refresh_button = Button(text="Refresh", size_hint_x=None, width=dp(100))
        logout_button = Button(text="Logout", size_hint_x=None, width=dp(100))
        refresh_button.bind(on_press=lambda *_: self.refresh_tasks())
        logout_button.bind(on_press=lambda *_: self.logout())
        header.add_widget(refresh_button); header.add_widget(logout_button)
        self.root_layout.add_widget(header)
        self.status_label = Label(text=message, size_hint_y=None, height=dp(36))
        self.root_layout.add_widget(self.status_label)

        scroll = ScrollView()
        list_layout = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None, padding=(0, 0, 0, dp(8)))
        list_layout.bind(minimum_height=list_layout.setter("height"))
        ordered = sorted(tasks, key=lambda task: (task.get("due_date") or "9999-99-99", task.get("id", 0)))
        if not ordered:
            list_layout.add_widget(Label(text="No tasks yet.", size_hint_y=None, height=dp(70)))
        for task in ordered:
            row = Label(
                text=f"{task.get('title') or '(Untitled)'}\n{str(task.get('status') or 'pending').replace('_', ' ')} · {task.get('priority') or 'medium'} · Due: {task.get('due_date') or 'No deadline'}",
                halign="left", valign="middle", size_hint_y=None, height=dp(76),
            )
            row.bind(width=lambda widget, width: setattr(widget, "text_size", (width - dp(16), None)))
            list_layout.add_widget(row)
        scroll.add_widget(list_layout)
        self.root_layout.add_widget(scroll)

    def refresh_tasks(self):
        if self._busy or not self.client:
            return
        self._busy = True
        self._status("Refreshing tasks…")

        def work():
            try:
                tasks = self.client.get_tasks()
                Clock.schedule_once(lambda dt: self._refresh_done(tasks), 0)
            except Exception as exc:
                Clock.schedule_once(lambda dt, message=str(exc): self._refresh_failed(message), 0)
        Thread(target=work, daemon=True).start()

    def _refresh_done(self, tasks):
        self._busy = False
        self.show_tasks(tasks, f"Loaded {len(tasks)} tasks.")

    def _refresh_failed(self, message):
        self._busy = False
        self._status(message)

    def logout(self):
        if self._busy or not self.client:
            return
        self._busy = True
        client = self.client

        def work():
            try:
                client.logout()
            except Exception:
                pass
            Clock.schedule_once(lambda dt: self._logout_done(), 0)
        Thread(target=work, daemon=True).start()

    def _logout_done(self):
        self._busy = False
        self.client = self.user = None
        self.show_login("Logged out.")


if __name__ == "__main__":
    Companion().run()
