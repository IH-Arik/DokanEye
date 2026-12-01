<script setup lang="ts">
import { ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { api, ApiError } from "../api";
import { MOCK_LOGIN } from "../api/mock";
import EyeLogo from "../components/EyeLogo.vue";
import { signIn } from "../composables/session";

const router = useRouter();
const route = useRoute();
const username = ref("owner");
const password = ref("");
const showPw = ref(false);
const error = ref("");
const busy = ref(false);

async function submit() {
  error.value = "";
  busy.value = true;
  try {
    await signIn(username.value, password.value);
    const next = String(route.query.next ?? "/");
    router.push(next.startsWith("/") && !next.startsWith("//") ? next : "/");
  } catch (e) {
    if (e instanceof ApiError && e.status === 429) error.value = e.message;
    else if (e instanceof ApiError && e.status === 401) {
      const left = e.body.tries_left as number | undefined;
      error.value = left !== undefined ? `Username or password is wrong. ${left} tries left before a 5-minute lock.` : e.message;
    } else error.value = "Cannot reach DokanEye. Is the server running?";
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <div class="login">
    <section aria-label="About DokanEye" class="about">
      <div class="brand"><EyeLogo :size="40" /><span>DokanEye</span></div>
      <div class="pitch">
        <h1>The shop's extra eye.</h1>
        <p>Live alert when a product goes into a pocket instead of the basket, with a photo to check.</p>
      </div>
      <ul class="promises">
        <li>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#FCA311" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="4" y="10" width="16" height="11" rx="2" /><path d="M8 10V7a4 4 0 0 1 8 0v3" /></svg>
          Live video stays on this shop computer. Only alert photos and clips go, encrypted, to your phone and email.
        </li>
        <li>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#FCA311" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9" /><path d="M12 8v4" /><path d="M12 16h.01" /></svg>
          An alert means "please check", never "this person is a thief".
        </li>
      </ul>
    </section>

    <section aria-label="Sign in" class="form-side">
      <form class="form" @submit.prevent="submit">
        <div>
          <h2>Sign in</h2>
          <p class="sub">Shop owner account</p>
        </div>
        <div v-if="error" role="alert" class="error">{{ error }}</div>
        <div class="field">
          <label for="username">Username</label>
          <input id="username" v-model="username" name="username" autocomplete="username" required />
        </div>
        <div class="field">
          <label for="password">Password</label>
          <div class="pw">
            <input id="password" v-model="password" :type="showPw ? 'text' : 'password'" name="password" autocomplete="current-password" required />
            <button type="button" class="eye" :aria-label="showPw ? 'Hide password' : 'Show password'" @click="showPw = !showPw">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#5B6577" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z" /><circle cx="12" cy="12" r="3" /></svg>
            </button>
          </div>
        </div>
        <button type="submit" class="submit" :disabled="busy">{{ busy ? "Signing in…" : "Sign in" }}</button>
        <p v-if="api.mode === 'mock'" class="hint">Demo mode: {{ MOCK_LOGIN.username }} / {{ MOCK_LOGIN.password }}</p>
        <p class="hint">Forgot the password? Change <code>OWNER_PASSWORD</code> in <code>.env</code> on the shop computer and restart.</p>
      </form>
    </section>
  </div>
</template>

<style scoped>
.login {
  min-height: 100vh;
  display: flex;
  flex-wrap: wrap;
  background: var(--bg);
}
.about {
  flex: 1 1 420px;
  background: var(--ink);
  color: #fff;
  padding: 56px 48px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 40px;
}
.brand {
  display: flex;
  align-items: center;
  gap: 12px;
  font-family: var(--font-display);
  font-size: 28px;
  font-weight: 700;
}
.pitch {
  display: flex;
  flex-direction: column;
  gap: 16px;
  max-width: 460px;
}
.pitch h1 {
  margin: 0;
  font-family: var(--font-display);
  font-size: 44px;
  line-height: 1.1;
}
.pitch p {
  margin: 0;
  font-size: 17px;
  color: var(--on-ink-muted);
}
.promises {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 14px;
  font-size: 14px;
  color: var(--on-ink-muted);
}
.promises li {
  display: flex;
  gap: 10px;
  align-items: flex-start;
}
.promises svg {
  flex-shrink: 0;
  margin-top: 1px;
}
.form-side {
  flex: 1 1 420px;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 48px 24px;
}
.form {
  width: 100%;
  max-width: 400px;
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 16px;
  padding: 36px 32px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}
.form h2 {
  margin: 0;
  font-family: var(--font-display);
  font-size: 28px;
}
.sub {
  margin: 6px 0 0;
  font-size: 14px;
  color: var(--muted);
}
.error {
  background: var(--red-bg);
  color: var(--red-ink);
  border-radius: 10px;
  padding: 12px 14px;
  font-size: 14px;
  font-weight: 500;
}
.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
label {
  font-size: 14px;
  font-weight: 600;
}
input {
  width: 100%;
  font: 400 16px var(--font);
  padding: 12px 14px;
  min-height: 48px;
  border: 1px solid var(--control);
  border-radius: 10px;
  color: var(--ink);
}
.pw {
  position: relative;
}
.pw input {
  padding-right: 56px;
}
.eye {
  position: absolute;
  right: 4px;
  top: 2px;
  width: 44px;
  height: 44px;
  border: 0;
  background: transparent;
  display: flex;
  align-items: center;
  justify-content: center;
}
.submit {
  min-height: 48px;
  background: var(--ink);
  color: #fff;
  border: 0;
  border-radius: 10px;
  font-size: 16px;
  font-weight: 600;
}
.submit:disabled {
  opacity: 0.7;
}
.hint {
  margin: 0;
  font-size: 13px;
  color: var(--muted);
  line-height: 1.5;
}
code {
  font-size: 12px;
  background: var(--bg);
  padding: 2px 6px;
  border-radius: 4px;
}

@media (max-width: 720px) {
  .form-side {
    order: -1;
    padding: 24px 16px;
  }
  .form {
    padding: 24px 20px;
  }
  .about {
    padding: 28px 20px;
    gap: 20px;
  }
  .brand {
    font-size: 22px;
  }
  .pitch h1 {
    font-size: 28px;
  }
  .pitch p {
    font-size: 15px;
  }
}
</style>
