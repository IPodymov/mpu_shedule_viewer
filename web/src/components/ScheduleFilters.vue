<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { fetchGroups, type GroupOption } from '../api/schedule'

defineProps<{ loading: boolean }>()
const emit = defineEmits<{ search: [group: string, date: string] }>()

const today = new Date()
const localDate = new Date(today.getTime() - today.getTimezoneOffset() * 60_000)
const group = ref('')
const groups = ref<GroupOption[]>([])
const loadingGroups = ref(true)

onMounted(async () => {
  try {
    groups.value = await fetchGroups()
    if (group.value && !groups.value.some((option) => option.group === group.value)) {
      group.value = ''
    }
  } catch {
    // The form also accepts manual entry when the catalog is unavailable.
  } finally {
    loadingGroups.value = false
  }
})
const day = ref(localDate.toISOString().slice(0, 10))

function suggestDate() {
  const selected = groups.value.find((option) => option.group === group.value)
  if (selected) day.value = selected.suggested_date
}

function showExample() {
  const example = groups.value.find((option) => option.group === '261-12') ?? groups.value[0]
  group.value = example?.group ?? '261-12'
  day.value = example?.suggested_date ?? '2026-09-28'
  emit('search', group.value, day.value)
}
</script>

<template>
  <form class="filters" @submit.prevent="emit('search', group.trim(), day)">
    <div class="fields">
      <label>
        Группа
        <select v-if="groups.length" v-model="group" required :disabled="loading" @change="suggestDate">
          <option value="" disabled>Выберите группу</option>
          <option v-for="option in groups" :key="option.group" :value="option.group">{{ option.group }}</option>
        </select>
        <input v-else v-model="group" required placeholder="261-12" :disabled="loading" />
      </label>
      <label>
        Дата
        <input v-model="day" type="date" required :disabled="loading" />
      </label>
      <button type="submit" :disabled="loading">Показать</button>
    </div>
    <small v-if="loadingGroups" role="status">Загружаем список групп…</small>
    <small v-else-if="!groups.length">Список недоступен. Можно ввести номер группы.</small>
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
select,
button {
  box-sizing: border-box;
  min-height: 2.75rem;
  border-radius: 0.4rem;
  padding: 0.5rem 0.75rem;
  font: inherit;
}

input,
select {
  width: 100%;
  min-width: 0;
  border: 1px solid #899aac;
  color: inherit;
}

small {
  display: block;
  margin-top: 0.5rem;
  color: var(--muted);
  font-weight: 400;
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
