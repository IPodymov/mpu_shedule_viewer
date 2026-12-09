<script setup lang="ts">
import { ref } from 'vue'

defineProps<{ loading: boolean }>()
const emit = defineEmits<{ search: [group: string, date: string] }>()

const today = new Date()
const localDate = new Date(today.getTime() - today.getTimezoneOffset() * 60_000)
const group = ref('')
const day = ref(localDate.toISOString().slice(0, 10))

function showExample() {
  group.value = '261-12'
  day.value = '2026-09-28'
  emit('search', group.value, day.value)
}
</script>

<template>
  <form class="filters" @submit.prevent="emit('search', group.trim(), day)">
    <div class="fields">
      <label>
        Группа
        <input v-model="group" required placeholder="261-12" :disabled="loading" />
      </label>
      <label>
        Дата
        <input v-model="day" type="date" required :disabled="loading" />
      </label>
      <button type="submit" :disabled="loading">Показать</button>
    </div>
    <button class="example" type="button" :disabled="loading" @click="showExample">Открыть пример расписания</button>
  </form>
</template>

<style scoped>
.filters {
  padding: clamp(1rem, 3vw, 1.5rem);
  background: white;
  border: 1px solid var(--border);
  border-radius: 0.75rem;
}

.fields {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr)) auto;
  align-items: end;
  gap: 0.75rem;
}

label {
  display: grid;
  min-width: 0;
  gap: 0.35rem;
  font-weight: 600;
}

input,
button {
  box-sizing: border-box;
  min-height: 2.75rem;
  border-radius: 0.4rem;
  padding: 0.5rem 0.75rem;
  font: inherit;
}

input {
  width: 100%;
  min-width: 0;
  border: 1px solid #899aac;
  color: inherit;
}

button {
  background: var(--primary);
  border: 1px solid transparent;
  color: white;
  font-weight: 600;
  cursor: pointer;
}

button:disabled {
  opacity: 0.7;
  cursor: wait;
}

.example {
  margin-top: 0.5rem;
  padding-inline: 0;
  background: transparent;
  color: var(--primary);
  text-decoration: underline;
  text-underline-offset: 0.2em;
}

@media (max-width: 32rem) {
  .fields {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
