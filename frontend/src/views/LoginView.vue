<script setup>
import { useAuth } from '../composables/useAuth'

const { username, password, pending, error, submit } = useAuth('login')
</script>

<template>
  <main class="account-page">
    <form class="account-form" :aria-busy="pending" @submit.prevent="submit">
      <h1>LOGIN</h1>

      <input
        v-model="username"
        name="username"
        aria-label="Username"
        :disabled="pending"
        type="text"
        placeholder="Username"
        autocomplete="username"
        maxlength="255"
        pattern=".*\S.*"
        required
      />

      <input
        v-model="password"
        name="password"
        aria-label="Password"
        :disabled="pending"
        type="password"
        placeholder="Password"
        autocomplete="current-password"
        required
      />

      <p v-if="error" role="alert">{{ error }}</p>

      <button :disabled="pending" type="submit" class="account-button">
        Log in
      </button>
    </form>
  </main>
</template>
