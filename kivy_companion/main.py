# Optional desktop companion UI. Web frontend remains the browser platform.
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
import requests

API = "http://127.0.0.1:8000"
class Companion(App):
    def build(self):
        layout=BoxLayout(orientation="vertical",padding=20,spacing=10)
        layout.add_widget(Label(text="Daily work · Companion",font_size=24))
        self.email=TextInput(hint_text="Email",multiline=False)
        self.password=TextInput(hint_text="Password",password=True,multiline=False)
        layout.add_widget(self.email);layout.add_widget(self.password)
        self.status=Label(text="Connect to your Daily work server")
        layout.add_widget(Button(text="Login",on_press=self.login))
        layout.add_widget(self.status)
        return layout
    def login(self,*_):
        try:
            r=requests.post(API+"/api/auth/login",json={"email":self.email.text,"password":self.password.text},timeout=10)
            r.raise_for_status();self.status.text="Login successful · Companion connected"
        except Exception as e:self.status.text=f"Connection failed: {e}"
if __name__=="__main__":Companion().run()
