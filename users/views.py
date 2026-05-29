from django.shortcuts import render, redirect
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.forms import AuthenticationForm
from django.contrib import messages
from .forms import RegisterForm

def register_view(request):
    form = RegisterForm()
    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, 'Welcome to ElimuTalks! You are now logged in.')
            return redirect(request.GET.get('next') or 'forum_home')
    return render(request, 'users/register.html', {'form': form})


def login_view(request):
    next_url = request.GET.get('next', request.POST.get('next', ''))
    form = AuthenticationForm(request, data=request.POST or None)
    if request.method == "POST":
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, 'Login successful. Welcome back!')
            return redirect(next_url or 'forum_home')
        else:
            messages.error(request, 'Login failed. Check your username and password.')
    return render(request, 'users/login.html', {'form': form, 'next': next_url})


def logout_view(request):
    logout(request)
    messages.info(request, 'You have been logged out.')
    return redirect('login')