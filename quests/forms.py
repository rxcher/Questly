from django import forms
from django.contrib.auth import authenticate, password_validation
from django.db import IntegrityError, transaction

from .models import User


class LoginForm(forms.Form):
    email = forms.EmailField(max_length=254, label='Электронная почта')
    password = forms.CharField(strip=False, max_length=128, widget=forms.PasswordInput, label='Пароль')

    def clean_email(self):
        return self.cleaned_data['email'].lower()

    def clean(self):
        data = super().clean()
        if not self.errors:
            self.user = authenticate(email=data['email'], password=data['password'])
            if self.user is None:
                raise forms.ValidationError('Неверная почта или пароль.')
        return data


class RegisterForm(forms.Form):
    email = forms.EmailField(max_length=254, label='Электронная почта')
    name = forms.CharField(max_length=32, label='Имя')
    password = forms.CharField(strip=False, max_length=128, widget=forms.PasswordInput, label='Пароль')

    def clean_password(self):
        password = self.cleaned_data['password']
        password_validation.validate_password(password)
        return password

    def clean_email(self):
        return self.cleaned_data['email'].lower()

    def register(self):
        try:
            with transaction.atomic():
                self.user = User.objects.create_user(**self.cleaned_data)
        except IntegrityError:
            self.add_error('email', 'Эта почта уже зарегистрирована.')
            return False
        return True


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['name', 'weekly_goal']

    def clean_name(self):
        return ' '.join(self.cleaned_data['name'].split())
