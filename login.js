import {request} from './net.js';

const $ = id => document.getElementById(id);
$('login-form').addEventListener('submit', async event => {
  event.preventDefault();
  $('login-msg').textContent = '正在登录…';
  try {
    await request('/api/login', {
      username: $('username').value.trim(),
      password: $('password').value
    });
    location.replace('/teacher');
  } catch (error) {
    $('login-msg').textContent = error.message;
  }
});
