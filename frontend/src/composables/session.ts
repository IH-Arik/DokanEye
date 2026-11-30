import { ref } from "vue";
import { api, type User } from "../api";

export const user = ref<User | null>(null);
let checked = false;

export async function ensureSession(): Promise<User | null> {
  if (!checked) {
    user.value = await api.me().catch(() => null);
    checked = true;
  }
  return user.value;
}

export async function signIn(username: string, password: string): Promise<void> {
  user.value = await api.login(username, password);
  checked = true;
}

export async function signOut(): Promise<void> {
  await api.logout().catch(() => {});
  user.value = null;
}
